import csv
import io
import json

import pytest

from ipref.config import Config
from ipref.data.geoip import GeoIPDB
from ipref.data.ipinfo import IPinfoDB
from ipref.data.iplocate import IPLocateDB
from ipref.lookup import (
    INPUT_TYPES,
    OUTPUT_FORMATS,
    Result,
    ResultJSONEncoder,
    Runner,
    _get_geoip_raw_data,
    _lookup_geoip_db,
    escape_csv_column,
    is_valid_input_type,
    is_valid_output_format,
    parse_input_data,
    run,
)

from .conftest import TEST_CONFIG, TEST_CONFIG_FULL, TEST_IP_LIST


def test_is_valid_input_type():
    for input_type in INPUT_TYPES:
        assert is_valid_input_type(input_type) is True

    assert is_valid_input_type("invalid-type") is False


def test_is_valid_output_format():
    for output_format in OUTPUT_FORMATS:
        assert is_valid_output_format(output_format) is True

    assert is_valid_output_format("invalid-format") is False


def test__get_geoip_raw_data():
    db = GeoIPDB()
    db.setup_dbs(city="tests/maxmind/GeoIP2-City-Test.mmdb")

    assert _get_geoip_raw_data(db.lookup("city", "2001:218::")) is not None
    assert _get_geoip_raw_data(db.lookup("city", "192.0.2.0")) is None


def test_escape_csv_column():
    assert escape_csv_column(["a", "b"]) == "a b"
    assert escape_csv_column(0) == 0
    assert escape_csv_column("a,b,c") == "a,b,c"
    assert escape_csv_column("a,b,c", escape_comma=True) == "a<comma>b<comma>c"


def test_result_json_encoder(result_ip4, result_ip6, result_not_ip):
    assert json.dumps(result_ip4, cls=ResultJSONEncoder) is not None
    assert json.dumps(result_ip6, cls=ResultJSONEncoder) is not None
    assert json.dumps(result_not_ip, cls=ResultJSONEncoder) is not None

    with pytest.raises(TypeError):
        json.dumps(object(), cls=ResultJSONEncoder)


@pytest.fixture
def result_ip4():
    return Result("192.0.2.0")


@pytest.fixture
def result_ip6():
    return Result("2001:db8::")


@pytest.fixture
def result_not_ip():
    return Result("not-ip")


def test_result__init__(result_ip4, result_ip6, result_not_ip):
    assert result_ip4.meta.ip_address_types == {"private"}
    assert result_ip6.meta.ip_address_types == {"private"}
    assert result_not_ip.meta.ip_address_types == {"error"}


def test_result_ip(result_ip4, result_ip6, result_not_ip):
    assert result_ip4.ip is not None
    assert result_ip6.ip is not None
    assert result_not_ip.ip is None


def test_result__getitem__(result_ip4):
    assert result_ip4["meta.ip_address"] == result_ip4.meta.ip_address


def test_result_to_row(result_ip4, result_ip6, result_not_ip):
    columns = ["meta.raw_input", "meta.ip_address"]
    assert result_ip4.to_row(columns) == [
        result_ip4.meta.raw_input,
        result_ip4.meta.ip_address,
    ]
    assert result_ip6.to_row(columns) == [
        result_ip6.meta.raw_input,
        result_ip6.meta.ip_address,
    ]
    assert result_not_ip.to_row(columns) == [
        result_not_ip.meta.raw_input,
        result_not_ip.meta.ip_address,
    ]

    # To check escape_comma argument, use raw_input column.
    comma_result = Result("comma , include")
    assert comma_result.to_row(columns, escape_comma=True) == [
        "comma <comma> include",
        comma_result.meta.ip_address,
    ]


def test_result_to_dict(result_ip4, result_ip6, result_not_ip):
    assert result_ip4.to_dict()["meta"]["raw_input"] == result_ip4.meta.raw_input
    assert result_ip6.to_dict()["meta"]["ip_address"] == result_ip6.meta.ip_address
    assert result_not_ip.to_dict()["meta"]["ip_address_types"] == result_not_ip.meta.ip_address_types
    assert result_ip4.to_dict()["dns"]["reverse_name"] is None
    assert result_ip4.to_dict()["geoip"]["city"] is None


@pytest.fixture
def config():
    conf = Config()
    conf.load(TEST_CONFIG)
    return conf


@pytest.fixture
def runner(config):
    db = GeoIPDB.instance()
    db.setup_dbs(**config["geoip"]["dbs"])

    return Runner(config)


@pytest.fixture
def ips():
    # A public IP with a reverse name and an entry in the ISP test DB, a
    # non-public IP without either, and a non-IP input.
    return ["8.8.8.8", "192.0.2.0", "not-ip"]


def test__lookup_geoip_db(runner):
    assert _lookup_geoip_db("city", "2001:218::") is not None
    assert _lookup_geoip_db("not-dbname", "2001:218::") is None


@pytest.fixture
def results(ips):
    return [Result(ip) for ip in ips]


def test_runner__init_results(runner, ips):
    assert len(runner._init_results(ips)) == len(ips)


def test_runner__lookup_dns(runner, results):
    def reverse_names():
        return [result.dns.reverse_name for result in results]

    runner.config["dns"]["reverse_name"]["enabled"] = False
    assert runner._lookup_dns(results) is False
    assert reverse_names() == [None, None, None]

    runner.config["dns"]["reverse_name"]["enabled"] = True
    assert runner._lookup_dns(results, skip_dns_lookup_reverse_name=True) is False
    assert reverse_names() == [None, None, None]

    assert runner._lookup_dns(results) is True
    assert reverse_names() == ["dns.google.", None, None]


def test_runner__lookup_geoip_dbs(runner, results):
    assert runner._lookup_geoip_dbs(results) is True

    assert [result.geoip.isp is not None for result in results] == [True, False, False]
    # country is not configured in TEST_CONFIG.
    assert [result.geoip.country for result in results] == [None, None, None]


def test_runner_lookup(runner, ips):
    results = runner.lookup(ips)

    assert [result.meta.raw_input for result in results] == ips


def test_runner_dump_as_json(runner, results, ips):
    fp = io.StringIO()
    runner.dump_as_json(results, fp=fp)

    data = json.loads(fp.getvalue())
    assert [item["meta"]["raw_input"] for item in data] == ips


def test_runner_dump_as_json_lines(runner, results, ips):
    fp = io.StringIO()
    runner.dump_as_json_lines(results, fp=fp)

    data = [json.loads(line) for line in fp.getvalue().splitlines()]
    assert [item["meta"]["raw_input"] for item in data] == ips


def test_runner_dump_as_csv(runner, results, ips):
    fp = io.StringIO()
    runner.dump_as_csv(results, fp=fp)

    rows = list(csv.reader(io.StringIO(fp.getvalue())))
    # The header falls back to output.columns in the config.
    assert rows[0] == runner.config["output"]["columns"]
    assert [row[0] for row in rows[1:]] == ips


def _dump(runner, results, output_format):
    fp = io.StringIO()
    runner.dump(results, fp=fp, output_format=output_format)
    return fp.getvalue()


def test_runner_dump(runner, results, ips):
    columns = runner.config["output"]["columns"]

    assert len(json.loads(_dump(runner, results, "json"))) == len(ips)
    assert len(_dump(runner, results, "jsonl").splitlines()) == len(ips)
    assert _dump(runner, results, "csv").splitlines()[0] == ",".join(columns)
    assert _dump(runner, results, "tsv").splitlines()[0] == "\t".join(columns)

    with pytest.raises(ValueError):
        runner.dump(results, output_format="not-supported")


def test_runner__lookup_iplocate_dbs(config):
    IPLocateDB.instance().setup_dbs(country="tests/iplocate/ip-to-country-test.mmdb")

    results = Runner(config).lookup(["192.0.2.1", "203.0.113.1", "not-ip"], skip_dns_lookup_reverse_name=True)

    assert [result["iplocate.country.country_code"] for result in results] == ["JP", None, None]
    # asn is not configured.
    assert [result.to_dict()["iplocate"]["asn"] for result in results] == [None, None, None]


def test_run_with_iplocate():
    fp = io.StringIO()
    columns = ["meta.raw_input", "iplocate.country.country_name", "iplocate.asn.asn", "iplocate.asn.org"]
    run(
        ["192.0.2.1", "2001:db8::1"],
        config_file=TEST_CONFIG_FULL,
        fp=fp,
        output_format="csv",
        csv_columns=columns,
        csv_include_header=False,
        csv_escape_comma=True,
    )

    assert fp.getvalue().splitlines() == [
        "192.0.2.1,Japan,64496,Example<comma> Inc.",
        "2001:db8::1,United States,64497,Example Org",
    ]


def test_runner__lookup_ipinfo_dbs(config):
    IPinfoDB.instance().setup_dbs(country_asn="tests/ipinfo/country-asn-test.mmdb")

    results = Runner(config).lookup(["192.0.2.1", "203.0.113.1", "not-ip"], skip_dns_lookup_reverse_name=True)

    assert [result["ipinfo.country_asn.country"] for result in results] == ["JP", None, None]
    # lite is not configured.
    assert [result.to_dict()["ipinfo"]["lite"] for result in results] == [None, None, None]


def test_run_with_ipinfo():
    fp = io.StringIO()
    columns = [
        "meta.raw_input",
        "ipinfo.country_asn.country_name",
        "ipinfo.country_asn.asn",
        "ipinfo.country_asn.as_name",
        "ipinfo.lite.country",
        "ipinfo.lite.as_domain",
    ]
    run(
        ["192.0.2.1", "2001:db8::1"],
        config_file=TEST_CONFIG_FULL,
        fp=fp,
        output_format="csv",
        csv_columns=columns,
        csv_include_header=False,
        csv_escape_comma=True,
    )

    assert fp.getvalue().splitlines() == [
        "192.0.2.1,Japan,AS64496,Example<comma> Inc.,Japan,example.com",
        "2001:db8::1,United States,AS64497,Example Org,United States,",
    ]


def test_parse_input_data(capsys, monkeypatch):
    # ip
    assert parse_input_data(["a", "b", "c"], "ip") == ["a", "b", "c"]

    # files
    assert parse_input_data(["tests/data/ip1.txt", "tests/data/ip2.txt", "tests/data/ip3.txt"], "file") == ["a", "b", "c", "d"]

    # file (stdin)
    monkeypatch.setattr("sys.stdin", io.StringIO("a b c"))
    assert parse_input_data([], "file") == ["a", "b", "c"]

    with pytest.raises(ValueError):
        parse_input_data([], "not-supported")


def test_run():
    run(["192.0.2.0", "not-ip"], input_type="ip")
    run([], input_type="ip")


def test_run_with_skip_dns_lookup_reverse_name():
    fp = io.StringIO()
    run(["1.1.1.1"], config_file=TEST_CONFIG, fp=fp)
    result = fp.getvalue().lower()
    assert "one.one.one.one." in result

    fp = io.StringIO()
    run(["1.1.1.1"], config_file=TEST_CONFIG, fp=fp, csv_columns=["meta.raw_input", "dns.reverse_name"])
    result = fp.getvalue().lower()
    assert "one.one.one.one." in result

    fp = io.StringIO()
    run(["1.1.1.1"], config_file=TEST_CONFIG, fp=fp, csv_columns=["meta.raw_input"])
    result = fp.getvalue().lower()
    assert "one.one.one.one." not in result


@pytest.mark.parametrize(
    "output_format",
    (
        "json",
        "jsonl",
        "csv",
        "tsv",
    ),
)
def test_run_with_full(output_format):
    fp = io.StringIO()
    run(TEST_IP_LIST, config_file=TEST_CONFIG_FULL, fp=fp, output_format=output_format)

    result = fp.getvalue().lower()
    for word in [
        "public",
        "in-addr.arpa",
        "Asia",
        "JP",
        "Japan",
        "35.68536",
        "139.75309",
        "True",
        # "False",  # False is not found in anonymous_ip database
        "2025-04-14",  # anonymous_plus.network_last_seen
        "West Berkshire",  # subdivisions.most_specific
        "Cable/DSL",
        "15169",
        "Google Inc.",
        "maxmind.com",
        "Europe",
        "GB",
        "United Kingdom",
        "Boxford",
        "OX1",
        "1221",
        "Telstra Pty Ltd",
        "Telstra Internet",
        "error",
    ]:
        assert word.lower() in result


@pytest.mark.parametrize(
    ("table_header", "headers"),
    (
        ("key", ["meta.raw_input", "geoip.city.country.iso_code", "geoip.country.country.iso_code"]),
        # The first column has a label in the default config, and the others have none.
        ("label", ["Input", "geoip.city.country.iso_code", "geoip.country.country.iso_code"]),
        # The last two would both be "iso_code", so they keep their full names.
        ("short", ["raw_input", "geoip.city.country.iso_code", "geoip.country.country.iso_code"]),
    ),
)
def test_runner__table_headers(table_header, headers):
    columns = ["meta.raw_input", "geoip.city.country.iso_code", "geoip.country.country.iso_code"]

    assert Runner(Config())._table_headers(columns, table_header) == headers


def test_runner__table_headers_duplicated_labels():
    config = Config()
    config["web"] = {"search": [{"name": "c", "items": [{"label": "X", "data": "a.b"}, {"label": "X", "data": "c.d"}]}]}

    assert Runner(config)._table_headers(["a.b", "c.d"], "label") == ["a.b", "c.d"]


def test_runner__table_headers_without_web_search():
    config = Config()
    config["web"] = {"title": "ipref"}

    assert Runner(config)._table_headers(["meta.raw_input"], "label") == ["meta.raw_input"]


def test_runner__table_headers_invalid():
    with pytest.raises(ValueError):
        Runner(Config())._table_headers(["meta.raw_input"], "not-supported")


def test_runner_dump_as_table():
    runner = Runner(Config())
    fp = io.StringIO()
    runner.dump(runner.lookup(["192.0.2.1"]), fp=fp, output_format="table", table_header="short")

    assert fp.getvalue() == (
        " raw_input | ip_address_types\n"
        "-----------+------------------\n"
        " 192.0.2.1 | private\n"
        "(1 row)\n"
    )  # fmt: skip
