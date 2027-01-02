import csv
import ipaddress
import json
import logging
import sys
from collections import Counter
from collections.abc import Iterable, Sequence
from types import SimpleNamespace
from typing import Any, TextIO

from . import __version__
from .config import Config
from .data.dns import dns_reverse_lookups, get_nameservers, set_nameservers
from .data.geoip import GeoIPDB
from .data.ipinfo import IPinfoDB
from .data.iplocate import IPLocateDB
from .util import format_table, get_dot_item, ip_address_types, is_in, short_column_name, split_data

INPUT_TYPES = {"ip", "file"}
OUTPUT_FORMATS = {"json", "jsonl", "csv", "tsv", "table"}
TABLE_HEADERS = ("key", "label", "short")

# Names of MaxMind's GeoIP databases. Each name is used as a config key
# (geoip.dbs.<name>), a `Result.geoip` attribute, and a `geoip2.database.Reader`
# method name, so adding a database here is enough to support it.
GEOIP_DB_NAMES = (
    "city",
    "country",
    "anonymous_ip",
    "anonymous_plus",
    "asn",
    "connection_type",
    "domain",
    "enterprise",
    "isp",
)

# Names of IPLocate's databases, used as a config key (iplocate.dbs.<name>) and
# a `Result.iplocate` attribute.
IPLOCATE_DB_NAMES = (
    "country",
    "asn",
)

# Names of IPinfo's free databases, used as a config key (ipinfo.dbs.<name>)
# and a `Result.ipinfo` attribute.
IPINFO_DB_NAMES = (
    "country_asn",
    "lite",
)

log = logging.getLogger(__name__)
geoip_db = GeoIPDB.instance()
iplocate_db = IPLocateDB.instance()
ipinfo_db = IPinfoDB.instance()


def is_valid_input_type(s: str) -> bool:
    return s in INPUT_TYPES


def is_valid_output_format(s: str) -> bool:
    return s in OUTPUT_FORMATS


def _get_geoip_raw_data(record: Any) -> dict[str, Any] | None:
    # geoip2 v5 renamed the `raw` attribute to `to_dict()`.
    return record.to_dict() if record else None


def escape_csv_column(col: Any, escape_comma: bool = False) -> Any:
    if isinstance(col, (set, list)):
        col = " ".join(col)

    if escape_comma:
        if isinstance(col, str):
            col = col.replace(",", "<comma>")

    return col


class ResultJSONEncoder(json.JSONEncoder):
    def default(self, o: Any) -> Any:
        if isinstance(o, Result):
            return o.to_dict()
        if isinstance(o, set):
            return list(o)
        if isinstance(o, (ipaddress.IPv4Address, ipaddress.IPv6Address)):
            return str(o)
        # NOTE: This will raise TypeError.
        return json.JSONEncoder.default(self, o)


class Result:
    VERSION = __name__.split(".")[0] + "-" + __version__

    def __init__(self, raw_input: str) -> None:
        # Meta data
        self.meta = SimpleNamespace()
        self.meta.raw_input = raw_input
        try:
            self.meta.ip_address = ipaddress.ip_address(raw_input)
        except ValueError:
            self.meta.ip_address = None
        self.meta.ip_address_types = ip_address_types(self.meta.ip_address)

        # DNS data
        self.dns = SimpleNamespace()
        self.dns.reverse_name = None

        # GeoIP
        self.geoip = SimpleNamespace(**{dbname: None for dbname in GEOIP_DB_NAMES})

        # IPLocate
        self.iplocate = SimpleNamespace(**{dbname: None for dbname in IPLOCATE_DB_NAMES})

        # IPinfo
        self.ipinfo = SimpleNamespace(**{dbname: None for dbname in IPINFO_DB_NAMES})

    @property
    def ip(self) -> ipaddress.IPv4Address | ipaddress.IPv6Address | None:
        return self.meta.ip_address

    def __getitem__(self, key: str) -> Any:
        return get_dot_item(self, key)

    def to_row(self, columns: Iterable[str], escape_comma: bool = False) -> list[Any]:
        return [escape_csv_column(self[column], escape_comma=escape_comma) for column in columns]

    def to_dict(self) -> dict[str, Any]:
        return {
            "meta": {
                "version": self.VERSION,
                "raw_input": self.meta.raw_input,
                "ip_address": self.meta.ip_address,
                "ip_address_types": self.meta.ip_address_types,
            },
            "dns": {
                "reverse_name": self.dns.reverse_name,
            },
            "geoip": {dbname: _get_geoip_raw_data(getattr(self.geoip, dbname)) for dbname in GEOIP_DB_NAMES},
            "iplocate": {dbname: getattr(self.iplocate, dbname) for dbname in IPLOCATE_DB_NAMES},
            "ipinfo": {dbname: getattr(self.ipinfo, dbname) for dbname in IPINFO_DB_NAMES},
        }


def _lookup_geoip_db(dbname: str, ip: str | ipaddress.IPv4Address | ipaddress.IPv6Address) -> Any:
    if geoip_db.has_db(dbname):
        return geoip_db.lookup(dbname, ip)
    else:
        return None


def _lookup_iplocate_db(dbname: str, ip: str | ipaddress.IPv4Address | ipaddress.IPv6Address) -> Any:
    if iplocate_db.has_db(dbname):
        return iplocate_db.lookup(dbname, ip)
    else:
        return None


def _lookup_ipinfo_db(dbname: str, ip: str | ipaddress.IPv4Address | ipaddress.IPv6Address) -> Any:
    if ipinfo_db.has_db(dbname):
        return ipinfo_db.lookup(dbname, ip)
    else:
        return None


class Runner:
    def __init__(self, config: Config) -> None:
        self.config = config

    def _init_results(self, ips: Iterable[str]) -> list[Result]:
        return [Result(ip) for ip in ips]

    def _lookup_dns(self, results: list[Result], skip_dns_lookup_reverse_name: bool = False) -> bool:
        dns_config = self.config["dns"]
        if not dns_config["reverse_name"]["enabled"]:
            log.info("Skip reverse name lookup (dns.reverse_name.enabled=False)")
            return False
        if skip_dns_lookup_reverse_name:
            log.info("Skip reverse name lookup (skip_dns_lookup_reverse_name=True)")
            return False

        uniq_ips = {str(result.ip) for result in results if result.ip}

        hostnames = dns_reverse_lookups(
            uniq_ips,
            timeout=dns_config["reverse_name"]["timeout"],
            num_workers=dns_config["reverse_name"]["num_workers"],
        )

        for result in results:
            if result.ip is None:
                continue

            ip = str(result.ip)
            if ip in hostnames:
                result.dns.reverse_name = hostnames[ip]

        return True

    def _lookup_geoip_dbs(self, results: list[Result]) -> bool:
        for res in results:
            if res.ip:
                for dbname in GEOIP_DB_NAMES:
                    setattr(res.geoip, dbname, _lookup_geoip_db(dbname, res.ip))

        return True

    def _lookup_iplocate_dbs(self, results: list[Result]) -> bool:
        for res in results:
            if res.ip:
                for dbname in IPLOCATE_DB_NAMES:
                    setattr(res.iplocate, dbname, _lookup_iplocate_db(dbname, res.ip))

        return True

    def _lookup_ipinfo_dbs(self, results: list[Result]) -> bool:
        for res in results:
            if res.ip:
                for dbname in IPINFO_DB_NAMES:
                    setattr(res.ipinfo, dbname, _lookup_ipinfo_db(dbname, res.ip))

        return True

    def lookup(self, ips: Sequence[str], skip_dns_lookup_reverse_name: bool = False) -> list[Result]:
        log.info("Lookup %d input.", len(ips))
        results = self._init_results(ips)

        log.info("Lookup in GeoIP databases.")
        self._lookup_geoip_dbs(results)

        log.info("Lookup in IPLocate databases.")
        self._lookup_iplocate_dbs(results)

        log.info("Lookup in IPinfo databases.")
        self._lookup_ipinfo_dbs(results)

        log.info("Lookup in DNS.")
        self._lookup_dns(results, skip_dns_lookup_reverse_name=skip_dns_lookup_reverse_name)

        log.info("Lookup done.")
        return results

    def dump_as_json(self, results: list[Result], fp: TextIO = sys.stdout) -> None:
        json.dump(results, fp, cls=ResultJSONEncoder)

    def dump_as_json_lines(self, results: list[Result], fp: TextIO = sys.stdout) -> None:
        for result in results:
            print(json.dumps(result, cls=ResultJSONEncoder), file=fp)

    def dump_as_csv(
        self,
        results: list[Result],
        fp: TextIO = sys.stdout,
        columns: Sequence[str] | None = None,
        delimiter: str = ",",
        include_header: bool = True,
        escape_comma: bool = False,
    ) -> None:
        if columns is None:
            columns = self.config["output"]["columns"]

        writer = csv.writer(fp, dialect="unix", quoting=csv.QUOTE_MINIMAL, delimiter=delimiter)
        if include_header:
            writer.writerow(columns)

        for result in results:
            writer.writerow(result.to_row(columns, escape_comma))

    def _table_headers(self, columns: Sequence[str], table_header: str) -> list[str]:
        if table_header == "key":
            return list(columns)
        elif table_header == "label":
            labels = {
                item["data"]: item["label"] for category in self.config["web"].get("search", []) for item in category["items"]
            }
            names = {column: labels.get(column, column) for column in columns}
        elif table_header == "short":
            names = {column: short_column_name(column) for column in columns}
        else:
            raise ValueError(f"Invalid table_header: {table_header}")

        # Columns sharing a header could not be told apart, so they keep their full names.
        counts = Counter(names.values())
        return [names[column] if counts[names[column]] == 1 else column for column in columns]

    def dump_as_table(
        self,
        results: list[Result],
        fp: TextIO = sys.stdout,
        columns: Sequence[str] | None = None,
        include_header: bool = True,
        table_header: str = "key",
    ) -> None:
        if columns is None:
            columns = self.config["output"]["columns"]

        headers = self._table_headers(columns, table_header)
        rows = [result.to_row(columns) for result in results]
        fp.write(format_table(headers, rows, include_header=include_header))

    def dump(
        self,
        results: list[Result],
        fp: TextIO = sys.stdout,
        output_format: str = "json",
        csv_columns: Sequence[str] | None = None,
        csv_include_header: bool = True,
        csv_escape_comma: bool = False,
        table_header: str = "key",
    ) -> None:
        if output_format == "json":
            self.dump_as_json(results, fp=fp)
        elif output_format == "jsonl":
            self.dump_as_json_lines(results, fp=fp)
        elif output_format in ("csv", "tsv"):
            self.dump_as_csv(
                results,
                fp=fp,
                columns=csv_columns,
                delimiter="," if output_format == "csv" else "\t",
                include_header=csv_include_header,
                escape_comma=csv_escape_comma,
            )
        elif output_format == "table":
            self.dump_as_table(
                results,
                fp=fp,
                columns=csv_columns,
                include_header=csv_include_header,
                table_header=table_header,
            )
        else:
            raise ValueError(f"Invalid output_format: {output_format}")


def parse_input_data(input_data: Sequence[str], input_type: str) -> Sequence[str]:
    if input_type == "ip":
        return input_data
    elif input_type == "file":
        if len(input_data) > 0:
            # Read data from files.
            data = ""
            for filename in input_data:
                with open(filename) as f:
                    data += f.read() + "\n"
        else:
            # Read data from stdin.
            data = sys.stdin.read()
        return split_data(data)
    else:
        raise ValueError(f"Invalid input_type: {input_type}")


def run(
    input_data: Sequence[str],
    config_file: str | None = None,
    input_type: str = "ip",
    fp: TextIO = sys.stdout,
    output_format: str = "json",
    csv_columns: Sequence[str] | None = None,
    csv_include_header: bool = True,
    csv_escape_comma: bool = False,
    table_header: str = "key",
) -> None:
    config = Config()
    config.load(filename=config_file)

    geoip_db.setup_dbs(**config["geoip"]["dbs"])
    iplocate_db.setup_dbs(**config["iplocate"]["dbs"])
    ipinfo_db.setup_dbs(**config["ipinfo"]["dbs"])

    data = parse_input_data(input_data, input_type)
    log.info("# of input data: %d", len(data))

    if len(data) == 0:
        log.warning("no input data found.")
        return

    nameservers = config["dns"]["reverse_name"]["nameservers"]
    if nameservers:
        set_nameservers(nameservers)
        log.info("Set nameservers: %s", get_nameservers())
    else:
        log.info("The default nameservers are used: %s", get_nameservers())

    skip_dns_lookup_reverse_name = not is_in("dns.reverse_name", csv_columns, config["output"]["columns"])

    r = Runner(config)
    results = r.lookup(data, skip_dns_lookup_reverse_name=skip_dns_lookup_reverse_name)
    r.dump(
        results,
        fp=fp,
        output_format=output_format,
        csv_columns=csv_columns,
        csv_include_header=csv_include_header,
        csv_escape_comma=csv_escape_comma,
        table_header=table_header,
    )
