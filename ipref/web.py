import io
import logging
from collections.abc import Mapping, Sequence
from typing import Any

import click
import flag
from flask import (
    Blueprint,
    Flask,
    abort,
    make_response,
    redirect,
    render_template,
    request,
    url_for,
)
from flask.cli import FlaskGroup
from werkzeug.wrappers import Response

from . import __version__
from .__main__ import setup_logger
from .config import Config
from .data.dns import get_nameservers, set_nameservers
from .data.geoip import GeoIPDB
from .data.ipinfo import IPinfoDB
from .data.iplocate import IPLocateDB
from .lookup import Runner
from .util import get_dot_item, is_in, split_data, unixtime_to_datetime

bp = Blueprint("main", __name__)
apiv1_bp = Blueprint("apiv1", __name__, url_prefix="/api/v1")
config = Config()
log = logging.getLogger(__name__)


def create_app(debug: bool = False, test_config: Mapping[str, Any] | None = None) -> Flask:
    app = Flask(__name__)

    if debug or app.config["DEBUG"]:  # pragma: no cover
        setup_logger()
    if test_config is not None:
        app.config.from_mapping(test_config)

    app.config["IPREF"] = config

    config.load()
    if not config.is_loaded():
        app.logger.warning("no config file is loaded. the default config is used.")

    nameservers = config["dns"]["reverse_name"]["nameservers"]
    if nameservers:
        set_nameservers(nameservers)
        log.info("Set nameservers: %s", get_nameservers())
    else:
        log.info("The default nameservers are used: %s", get_nameservers())

    app.register_blueprint(bp)
    app.register_blueprint(apiv1_bp)

    geoip_db = GeoIPDB.instance()
    geoip_db.setup_dbs(**config["geoip"]["dbs"])
    iplocate_db = IPLocateDB.instance()
    iplocate_db.setup_dbs(**config["iplocate"]["dbs"])
    ipinfo_db = IPinfoDB.instance()
    ipinfo_db.setup_dbs(**config["ipinfo"]["dbs"])

    return app


############################################################################
# Context Processors
############################################################################


def get_header_name(s: str) -> str:
    for data in config["web"]["search"]:
        for item in data["items"]:
            if item["data"] == s:
                return item["label"]

    raise ValueError(f"invalid 'data' value in web.search: {s}")


def escape_column(s: Any) -> Any:
    if isinstance(s, (set, list)):
        s = " ".join(s)
    # Some databases store an empty string, instead of omitting the field, for a missing value.
    if s is None or s == "":
        return "-"
    return s


def make_flag(cc: str | None) -> str:
    if not cc:
        return ""
    return flag.flag(cc)


def get_data_providers() -> list[tuple[str, str]]:
    """Return the providers of the loaded databases as (name, URL) pairs.

    The footer links to them. GeoLite, IPLocate and IPinfo require attribution,
    and GeoIP2 is shown in the same way for consistency.
    """
    providers = (
        ("MaxMind", "https://www.maxmind.com", GeoIPDB),
        ("IPLocate.io", "https://iplocate.io", IPLocateDB),
        ("IPinfo", "https://ipinfo.io", IPinfoDB),
    )
    return [(name, url) for name, url, db in providers if db.instance().metadata]


@bp.app_context_processor
def register_context_processor() -> dict[str, Any]:
    return dict(
        version=__version__,
        get_dot_item=get_dot_item,
        get_header_name=get_header_name,
        escape_column=escape_column,
        make_flag=make_flag,
        data_providers=get_data_providers(),
    )


############################################################################
# Routes
############################################################################


def validate_columns(columns: list[str]) -> list[str]:
    # A column is resolved as a chain of attribute names, so an arbitrary one can reach
    # server-side data (e.g. through `__class__`). Only the columns that the
    # administrator offers in `web.search` are allowed.
    allowed = {item["data"] for category in config["web"]["search"] for item in category["items"]}
    if not allowed.issuperset(columns):
        abort(400)
    return columns


def columns_in_request() -> list[str]:
    columns = [key for key, value in request.form.items() if key != "data" and not key.startswith("misc.") and value == "on"]
    return validate_columns(columns)


def data_in_request() -> list[str]:
    return split_data(request.form["data"])


def get_metadata() -> dict[str, str]:
    data = {}

    # DNS
    if config["dns"]["reverse_name"]["enabled"]:
        data["nameservers"] = ", ".join(get_nameservers())

    # GeoIP
    geoip_db = GeoIPDB.instance()
    for k, v in geoip_db.metadata.items():
        data[k] = unixtime_to_datetime(v.build_epoch).isoformat()

    # IPLocate
    iplocate_db = IPLocateDB.instance()
    for k, v in iplocate_db.metadata.items():
        data[f"iplocate.{k}"] = unixtime_to_datetime(v.build_epoch).isoformat()

    # IPinfo
    ipinfo_db = IPinfoDB.instance()
    for k, v in ipinfo_db.metadata.items():
        data[f"ipinfo.{k}"] = unixtime_to_datetime(v.build_epoch).isoformat()

    return data


@bp.route("/")
def index() -> Response:
    return redirect(url_for("main.search"))


@bp.route(
    "/search",
    methods=(
        "GET",
        "POST",
    ),
)
def search() -> str:
    metadata = get_metadata()
    columns = None
    results = None

    if request.method == "POST":
        columns = columns_in_request()
        data = data_in_request()
        skip_dns_lookup_reverse_name = not is_in("dns.reverse_name", columns)
        runner = Runner(config)
        results = runner.lookup(data, skip_dns_lookup_reverse_name=skip_dns_lookup_reverse_name)

    return render_template("search.html", metadata=metadata, columns=columns, results=results)


############################################################################
# API (v1)
############################################################################


def apiv1_columns() -> list[str]:
    if "columns" in request.form:
        columns = request.form["columns"].split(",")
        columns = map(lambda x: x.strip(), columns)
        return validate_columns(list(columns))
    else:
        columns = []
        for category in config["web"]["search"]:
            for item in category["items"]:
                if item["data"].startswith("misc."):
                    continue
                if item["checked"]:
                    columns.append(item["data"])
        return columns


def apiv1_data_in_request() -> list[str]:
    # NOTE: The read data is a bytes object.
    return split_data(request.files["data"].read().decode("utf-8"))


def apiv1_render_as_csv(
    columns: Sequence[str], data: Sequence[str], skip_dns_lookup_reverse_name: bool, include_header: bool, escape_comma: bool
) -> Response:
    runner = Runner(config)
    results = runner.lookup(data, skip_dns_lookup_reverse_name=skip_dns_lookup_reverse_name)

    buffer = io.StringIO()
    runner.dump_as_csv(
        results,
        fp=buffer,
        columns=columns,
        include_header=include_header,
        escape_comma=escape_comma,
    )

    resp = make_response(buffer.getvalue(), 200)
    resp.mimetype = "text/csv"
    return resp


def apiv1_render_as_tsv(
    columns: Sequence[str], data: Sequence[str], skip_dns_lookup_reverse_name: bool, include_header: bool
) -> Response:
    runner = Runner(config)
    results = runner.lookup(data, skip_dns_lookup_reverse_name=skip_dns_lookup_reverse_name)

    buffer = io.StringIO()
    runner.dump_as_csv(
        results,
        fp=buffer,
        columns=columns,
        delimiter="\t",
        include_header=include_header,
    )

    resp = make_response(buffer.getvalue(), 200)
    resp.mimetype = "text/tab-separated-values"
    return resp


def apiv1_render_as_json_lines(data: Sequence[str], skip_dns_lookup_reverse_name: bool) -> Response:
    runner = Runner(config)
    results = runner.lookup(data, skip_dns_lookup_reverse_name=skip_dns_lookup_reverse_name)

    buffer = io.StringIO()
    runner.dump_as_json_lines(results, fp=buffer)

    resp = make_response(buffer.getvalue(), 200)
    resp.mimetype = "application/x-ndjson"
    return resp


@apiv1_bp.route("/search", methods=("POST",))
def apiv1_search() -> Response:
    columns = apiv1_columns()
    data = apiv1_data_in_request()
    output_format = request.args.get("format", "csv")
    skip_dns_lookup_reverse_name = not is_in("dns.reverse_name", columns)
    try:
        csv_include_header = not int(request.args.get("csv_noheader", 0))
        csv_escape_comma = bool(int(request.args.get("csv_nocomma", 0)))
    except ValueError:
        # A malformed flag is a client error, not a server one. Note that
        # `?csv_nocomma=` (an empty value) reaches here too.
        abort(400)

    if output_format == "csv":
        return apiv1_render_as_csv(
            columns,
            data,
            skip_dns_lookup_reverse_name=skip_dns_lookup_reverse_name,
            include_header=csv_include_header,
            escape_comma=csv_escape_comma,
        )
    elif output_format == "tsv":
        return apiv1_render_as_tsv(
            columns,
            data,
            skip_dns_lookup_reverse_name=skip_dns_lookup_reverse_name,
            include_header=csv_include_header,
        )
    elif output_format == "jsonl":
        return apiv1_render_as_json_lines(
            data,
            skip_dns_lookup_reverse_name=skip_dns_lookup_reverse_name,
        )
    else:
        abort(400)


############################################################################
# Run
############################################################################


@click.group(cls=FlaskGroup, create_app=create_app)
def run_dev() -> None:  # pragma: no cover
    pass
