import json
from pathlib import Path

import pytest

from ipref import __version__
from ipref.data.geoip import GeoIPDB
from ipref.data.ipinfo import IPinfoDB
from ipref.data.iplocate import IPLocateDB
from ipref.web import (
    apiv1_columns,
    apiv1_data_in_request,
    apiv1_render_as_csv,
    columns_in_request,
    create_app,
    data_in_request,
    escape_column,
    get_data_providers,
    get_header_name,
    get_metadata,
    make_flag,
)

from .conftest import TEST_IP_LIST


def test_create_app():
    create_app()


############################################################################
# Context Processors
############################################################################


def test_get_header_name(app):
    with app.app_context():
        assert get_header_name("meta.raw_input") == "Input"

        with pytest.raises(ValueError):
            get_header_name("not-found")


def test_escape_column():
    assert escape_column(None) == "-"
    assert escape_column("") == "-"
    assert escape_column([]) == "-"
    # Falsy values which are not missing.
    assert escape_column(False) is False
    assert escape_column(0) == 0
    assert escape_column({"foo", "bar"}) in (
        "foo bar",
        "bar foo",
    )  # the order of "foo" "bar" is undefined
    assert escape_column(["foo", "bar"]) == "foo bar"
    assert escape_column("foo") == "foo"


def test_make_flag():
    assert make_flag(None) == ""
    assert make_flag("") == ""
    assert make_flag("JP") == "🇯🇵"


############################################################################
# Routes
############################################################################


def test_columns_in_request(app):
    with app.test_request_context(
        "/search",
        method="POST",
        data={
            "data": "a,b,c",
            "misc.include_national_flags": "on",
            "meta.raw_input": "on",
        },
    ):
        assert columns_in_request() == ["meta.raw_input"]


@pytest.mark.parametrize(
    "column",
    (
        "__class__.__init__.__globals__",
        "geoip.city.__class__.__init__.__globals__",
        "meta._attr",
        "meta..raw_input",
        "to_dict",
        "meta.raw_input.upper",
        # A valid attribute that `web.search` does not offer.
        "geoip.city.location.metro_code",
        "",
    ),
)
def test_invalid_column(client, column):
    resp = client.post("/search", data={"data": "192.0.2.0", column: "on"})
    assert resp.status_code == 400

    with Path("tests/data/ip-list.txt").open("rb") as f:
        resp = client.post("/api/v1/search", data={"data": f, "columns": f"meta.raw_input,{column}"})
    assert resp.status_code == 400


def test_all_configured_columns(app_full):
    search = app_full.config["IPREF"]["web"]["search"]
    columns = [item["data"] for category in search for item in category["items"]]

    with Path("tests/data/ip-list.txt").open("rb") as f:
        resp = app_full.test_client().post("/api/v1/search", data={"data": f, "columns": ",".join(columns)})
    assert resp.status_code == 200


def test_data_in_request(app):
    with app.test_request_context(
        "/search",
        method="POST",
        data={
            "data": "a, b,c , d ,",
        },
    ):
        assert data_in_request() == ["a", "b", "c", "d"]


def test_get_metadata(app):
    meta = get_metadata()
    assert "nameservers" in meta
    assert "city" in meta
    assert "anonymous_ip" not in meta
    assert "iplocate.country" not in meta
    assert "ipinfo.country_asn" not in meta


def test_get_metadata_with_iplocate(app_full):
    meta = get_metadata()
    assert "iplocate.country" in meta
    assert "iplocate.asn" in meta


def test_get_metadata_with_ipinfo(app_full):
    meta = get_metadata()
    assert "ipinfo.country_asn" in meta
    assert "ipinfo.lite" in meta


def test_web_index_get(client):
    res = client.get("/")
    assert res.headers["Location"] == "/search"


def test_web_search_get(client):
    assert client.get("/search").status_code == 200


def test_web_search_get_shows_version(client):
    res = client.get("/search")
    assert res.status_code == 200
    assert f"v{__version__}" in res.text


def test_web_search_get_shows_theme_switcher(client):
    res = client.get("/search")
    for theme in ("system", "light", "dark"):
        assert f'data-theme-value="{theme}"' in res.text
    assert 'src="/static/js/theme.js"' in res.text
    with client.get("/static/js/theme.js") as script:
        assert script.status_code == 200


MAXMIND = ("MaxMind", "https://www.maxmind.com")
IPLOCATE = ("IPLocate.io", "https://iplocate.io")
IPINFO = ("IPinfo", "https://ipinfo.io")


@pytest.mark.parametrize(
    "geoip_dbs, iplocate_dbs, ipinfo_dbs, expected",
    (
        ({}, {}, {}, []),
        ({"country": "tests/maxmind/GeoIP2-Country-Test.mmdb"}, {}, {}, [MAXMIND]),
        ({}, {"country": "tests/iplocate/ip-to-country-test.mmdb"}, {}, [IPLOCATE]),
        ({}, {}, {"country_asn": "tests/ipinfo/country-asn-test.mmdb"}, [IPINFO]),
        (
            {"asn": "tests/maxmind/GeoLite2-ASN-Test.mmdb"},
            {"asn": "tests/iplocate/ip-to-asn-test.mmdb"},
            {},
            [MAXMIND, IPLOCATE],
        ),
        (
            {"asn": "tests/maxmind/GeoLite2-ASN-Test.mmdb"},
            {"asn": "tests/iplocate/ip-to-asn-test.mmdb"},
            {"lite": "tests/ipinfo/ipinfo-lite-test.mmdb"},
            [MAXMIND, IPLOCATE, IPINFO],
        ),
    ),
)
def test_get_data_providers(geoip_dbs, iplocate_dbs, ipinfo_dbs, expected):
    GeoIPDB.instance().setup_dbs(**geoip_dbs)
    IPLocateDB.instance().setup_dbs(**iplocate_dbs)
    IPinfoDB.instance().setup_dbs(**ipinfo_dbs)

    assert get_data_providers() == expected


@pytest.mark.parametrize(
    "client_name, expected, expected_text",
    (
        ("client", [MAXMIND], '<a href="https://www.maxmind.com">MaxMind</a>'),
        (
            "client_full",
            [MAXMIND, IPLOCATE, IPINFO],
            '<a href="https://www.maxmind.com">MaxMind</a>, '
            '<a href="https://iplocate.io">IPLocate.io</a> and '
            '<a href="https://ipinfo.io">IPinfo</a>',
        ),
    ),
)
def test_web_search_get_shows_data_providers(request, client_name, expected, expected_text):
    text = request.getfixturevalue(client_name).get("/search").text

    for name, url in (MAXMIND, IPLOCATE, IPINFO):
        assert (f'<a href="{url}">{name}</a>' in text) == ((name, url) in expected)
    assert expected_text in text


@pytest.mark.parametrize("column", ("iplocate.country.country_code", "iplocate.asn.country_code"))
def test_web_search_post_with_iplocate_national_flags(client_full, column):
    res = client_full.post(
        "/search",
        data={"data": "192.0.2.1", column: "on", "misc.include_national_flags": "on"},
    )
    assert res.status_code == 200
    assert "JP 🇯🇵" in res.text


@pytest.mark.parametrize("column", ("ipinfo.country_asn.country", "ipinfo.lite.country_code"))
def test_web_search_post_with_ipinfo_national_flags(client_full, column):
    res = client_full.post(
        "/search",
        data={"data": "192.0.2.1", column: "on", "misc.include_national_flags": "on"},
    )
    assert res.status_code == 200
    assert "JP 🇯🇵" in res.text


def test_web_search_post_with_ipinfo_lite_country_name_has_no_flag(client_full):
    res = client_full.post(
        "/search",
        data={"data": "192.0.2.1", "ipinfo.lite.country": "on", "misc.include_national_flags": "on"},
    )
    assert res.status_code == 200
    assert "Japan" in res.text
    assert "🇯🇵" not in res.text


@pytest.mark.parametrize("column", ("iplocate.asn.domain", "ipinfo.country_asn.as_domain"))
def test_web_search_post_with_empty_value(client_full, column):
    # The test databases store an empty string for the domain of this network.
    res = client_full.post("/search", data={"data": "2001:db8::1", column: "on"})
    assert res.status_code == 200
    assert '<td class="text-center">-</td>' in res.text


def test_web_search_post(client):
    res = client.post(
        "/search",
        data={
            "data": "1.1.1.1 192.0.2.0 not-ip",
            "meta.raw_input": "on",
            "meta.ip_address_types": "on",
        },
    )
    assert res.status_code == 200
    assert "public" in res.text
    assert "private" in res.text
    assert "error" in res.text


def test_web_search_post_with_skip_dns_lookup_reverse_name(client_full):
    res = client_full.post(
        "/search",
        data={
            "data": "1.1.1.1",
            "meta.raw_input": "on",
            "dns.reverse_name": "on",
        },
    )
    assert res.status_code == 200
    assert "one.one.one.one." in res.text


def test_web_search_post_with_full_client(client_full):
    res = client_full.post(
        "/search",
        data={
            "data": " ".join(TEST_IP_LIST),
            "meta.raw_input": "on",
            "meta.ip_address": "on",
            "meta.ip_address_types": "on",
            "dns.reverse_name": "on",
            "geoip.country.continent.names.en": "on",
            "geoip.country.country.iso_code": "on",
            "geoip.country.country.names.en": "on",
            "geoip.city.continent.names.en": "on",
            "geoip.city.country.iso_code": "on",
            "geoip.city.country.names.en": "on",
            "geoip.city.city.names.en": "on",
            "geoip.city.postal.code": "on",
            "geoip.city.location.latitude": "on",
            "geoip.city.location.longitude": "on",
            "geoip.anonymous_ip.is_anonymous": "on",
            "geoip.anonymous_ip.is_anonymous_vpn": "on",
            "geoip.anonymous_ip.is_hosting_provider": "on",
            "geoip.anonymous_ip.is_public_proxy": "on",
            "geoip.anonymous_ip.is_residential_proxy": "on",
            "geoip.anonymous_ip.is_tor_exit_node": "on",
            "geoip.connection_type.connection_type": "on",
            "geoip.domain.domain": "on",
            "geoip.enterprise.country.iso_code": "on",
            "geoip.enterprise.country.names.en": "on",
            "geoip.enterprise.city.names.en": "on",
            "geoip.enterprise.postal.code": "on",
            "geoip.enterprise.location.latitude": "on",
            "geoip.enterprise.location.longitude": "on",
            "geoip.isp.autonomous_system_number": "on",
            "geoip.isp.autonomous_system_organization": "on",
            "geoip.isp.isp": "on",
            "geoip.isp.organization": "on",
            "geoip.asn.autonomous_system_number": "on",
            "geoip.asn.autonomous_system_organization": "on",
            "misc.include_national_flags": "on",
        },
    )
    assert res.status_code == 200
    for word in [
        # Meta
        "nameservers: 8.8.8.8, 8.8.4.4",
        f"country: {get_metadata()['country']}",
        # Results
        "public",
        "in-addr.arpa",
        "Asia",
        "JP",
        "Japan",
        "🇯🇵",
        "35.68536",
        "139.75309",
        "True",
        "False",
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
        assert word in res.text


def test_web_search_post_with_full_client_without_national_flags(client_full):
    res = client_full.post(
        "/search",
        data={
            "data": " ".join(TEST_IP_LIST),
            "geoip.country.country.iso_code": "on",
        },
    )
    assert res.status_code == 200
    assert "🇯🇵" not in res.text


############################################################################
# API (v1)
############################################################################


def test_apiv1_columns(app):
    # with columns data
    with app.test_request_context(
        "/api/v1/search",
        method="POST",
        data={"columns": "meta.raw_input,meta.ip_address_types"},
    ):
        assert apiv1_columns() == ["meta.raw_input", "meta.ip_address_types"]

    # without columns data
    with app.test_request_context(
        "/api/v1/search",
        method="POST",
    ):
        assert apiv1_columns() == [
            "meta.raw_input",
            "meta.ip_address_types",
            "geoip.city.country.iso_code",
            "geoip.city.country.names.en",
            "geoip.city.city.names.en",
            "geoip.connection_type.connection_type",
            "geoip.domain.domain",
            "geoip.isp.autonomous_system_number",
            "geoip.isp.autonomous_system_organization",
            "geoip.isp.isp",
        ]


def test_apiv1_data_in_request(app):
    path = Path("tests/data/ip1.txt")
    with path.open("rb") as f:
        with app.test_request_context("/api/v1/search", method="POST", data={"data": f}):
            assert apiv1_data_in_request() == ["a"]


def test_apiv1_render_as_csv(app):
    with app.test_request_context():
        resp = apiv1_render_as_csv(
            ["meta.raw_input", "meta.ip_address_types"],
            ["192.0.2.0", "192.0.2.1"],
            skip_dns_lookup_reverse_name=False,
            include_header=True,
            escape_comma=True,
        )
        assert resp.mimetype == "text/csv"
        assert resp.get_data(as_text=True) == "meta.raw_input,meta.ip_address_types\n192.0.2.0,private\n192.0.2.1,private\n"


def test_apiv1_search(client):
    path = Path("tests/data/ip-list.txt")
    with path.open("rb") as f:
        resp = client.post(
            "/api/v1/search?csv_noheader=0&csv_nocomma=0",
            data={"data": f, "columns": "meta.raw_input,meta.ip_address_types"},
        )
        assert resp.status_code == 200
        assert resp.get_data(as_text=True) == "meta.raw_input,meta.ip_address_types\n192.0.2.0,private\n192.0.2.1,private\n"


def test_apiv1_search_noheader(client):
    path = Path("tests/data/ip-list.txt")
    with path.open("rb") as f:
        resp = client.post(
            "/api/v1/search?csv_noheader=1",
            data={"data": f, "columns": "meta.raw_input,meta.ip_address_types"},
        )
        assert resp.status_code == 200
        assert resp.get_data(as_text=True) == "192.0.2.0,private\n192.0.2.1,private\n"


@pytest.mark.parametrize(
    "query",
    (
        "csv_noheader=abc",
        "csv_nocomma=abc",
        # An empty value is easy to send by accident for a flag-like parameter.
        "csv_noheader=",
        "csv_nocomma=",
        "csv_noheader=1.5",
    ),
)
def test_apiv1_search_invalid_csv_flag(client, query):
    path = Path("tests/data/ip-list.txt")
    with path.open("rb") as f:
        resp = client.post(
            f"/api/v1/search?{query}",
            data={"data": f, "columns": "meta.raw_input,meta.ip_address_types"},
        )
        assert resp.status_code == 400


def test_apiv1_search_tsv(client):
    path = Path("tests/data/ip-list.txt")
    with path.open("rb") as f:
        resp = client.post(
            "/api/v1/search?format=tsv",
            data={"data": f, "columns": "meta.raw_input,meta.ip_address_types"},
        )
    assert resp.status_code == 200
    assert resp.mimetype == "text/tab-separated-values"
    assert resp.get_data(as_text=True) == "meta.raw_input\tmeta.ip_address_types\n192.0.2.0\tprivate\n192.0.2.1\tprivate\n"

    with path.open("rb") as f:
        resp = client.post(
            "/api/v1/search?format=tsv&csv_noheader=1",
            data={"data": f, "columns": "meta.raw_input,meta.ip_address_types"},
        )
    assert resp.status_code == 200
    assert resp.mimetype == "text/tab-separated-values"
    assert resp.get_data(as_text=True) == "192.0.2.0\tprivate\n192.0.2.1\tprivate\n"


def test_apiv1_search_tsv_ignores_nocomma(client_full):
    path = Path("tests/data/ip-list.txt")
    with path.open("rb") as f:
        resp = client_full.post(
            "/api/v1/search?format=tsv&csv_nocomma=1",
            data={"data": f, "columns": "meta.raw_input,iplocate.asn.org"},
        )
    assert resp.status_code == 200
    assert resp.mimetype == "text/tab-separated-values"
    assert resp.get_data(as_text=True) == (
        "meta.raw_input\tiplocate.asn.org\n192.0.2.0\tExample, Inc.\n192.0.2.1\tExample, Inc.\n"
    )


def test_apiv1_search_jsonl(client_full, mocker):
    mock_dns = mocker.patch("ipref.lookup.dns_reverse_lookups", return_value={"192.0.2.0": "example.invalid."})
    path = Path("tests/data/ip-list.txt")

    # Without dns.reverse_name in columns: reverse DNS is skipped, all fields are returned.
    with path.open("rb") as f:
        resp = client_full.post(
            "/api/v1/search?format=jsonl",
            data={"data": f, "columns": "meta.raw_input"},
        )
    assert resp.status_code == 200
    assert resp.mimetype == "application/x-ndjson"
    mock_dns.assert_not_called()
    records = [json.loads(line) for line in resp.get_data(as_text=True).splitlines()]
    assert [r["meta"]["raw_input"] for r in records] == ["192.0.2.0", "192.0.2.1"]
    assert [r["iplocate"]["country"]["country_code"] for r in records] == ["JP", "JP"]
    assert all(r["dns"]["reverse_name"] is None for r in records)
    assert {"meta", "dns", "geoip", "iplocate", "ipinfo"} <= records[0].keys()

    # With dns.reverse_name in columns: reverse DNS runs, all fields are still returned.
    with path.open("rb") as f:
        resp = client_full.post(
            "/api/v1/search?format=jsonl",
            data={"data": f, "columns": "dns.reverse_name"},
        )
    assert resp.status_code == 200
    assert resp.mimetype == "application/x-ndjson"
    mock_dns.assert_called_once()
    records = [json.loads(line) for line in resp.get_data(as_text=True).splitlines()]
    assert [r["meta"]["raw_input"] for r in records] == ["192.0.2.0", "192.0.2.1"]
    assert [r["iplocate"]["country"]["country_code"] for r in records] == ["JP", "JP"]
    assert [r["dns"]["reverse_name"] for r in records] == ["example.invalid.", None]


def test_apiv1_search_invalid_output_format(client):
    path = Path("tests/data/ip-list.txt")
    with path.open("rb") as f:
        resp = client.post(
            "/api/v1/search?format=json",
            data={"data": f, "columns": "meta.raw_input,meta.ip_address_types"},
        )
        assert resp.status_code == 400
