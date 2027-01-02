import ipaddress
from types import SimpleNamespace

import pytest

from ipref.util import (
    format_table,
    get_dot_item,
    ip_address_types,
    is_in,
    is_ip_address,
    short_column_name,
    split_data,
    unixtime_to_datetime,
)


def test_ip_address():
    # IPv4
    assert is_ip_address("192.0.2.0") is True

    # IPv6
    assert is_ip_address("2001:db8::") is True

    # Not IP
    assert is_ip_address("not-ip") is False


# fmt: off
@pytest.mark.parametrize(
    ("ip", "types",),
    (
        (None, {"error"}, ),
        ("224.0.0.0", {"multicast"}, ),
        ("10.0.0.0", {"private"}, ),
        ("0.0.0.0", {"private", "unspecified"}, ),
        ("240.0.0.0", {"private", "reserved"}, ),
        ("127.0.0.0", {"private", "loopback"}, ),
        ("169.254.0.0", {"private", "linklocal"}, ),
        ("1.1.1.1", {"public"}, ),
    )
)
# fmt: on
def test_ip_address_types(ip, types):
    if ip:
        ip = ipaddress.ip_address(ip)
    assert ip_address_types(ip) == types


def test_get_dot_item():
    obj = SimpleNamespace()
    obj.data1 = {"key-1": "value-1"}
    obj.data2 = SimpleNamespace()
    obj.data2.key_2 = "value_2"

    assert get_dot_item(obj, "data1.key-1") == "value-1"
    assert get_dot_item(obj, "data2.key_2") == "value_2"


def test_split_data():
    assert split_data("a  b,c\r\nd\ne") == ["a", "b", "c", "d", "e"]


def test_unixtime_to_datetime():
    assert unixtime_to_datetime(0).isoformat() == "1970-01-01T00:00:00+00:00"


def test_is_in():
    assert is_in("foo", ["foo", "bar"]) is True
    assert is_in("foo", None, ["foo", "bar"]) is True
    assert is_in("foo", ["bar"], ["foo"]) is False
    assert is_in("foo", ["fizz", "buzz"]) is False
    assert is_in("foo", None, ["fizz", "buzz"]) is False
    assert is_in("foo", None, None) is False


@pytest.mark.parametrize(
    ("column", "name"),
    (
        ("meta.raw_input", "raw_input"),
        ("geoip.city.country.names.en", "country"),
        ("geoip.city.city.names.pt-BR", "city"),
        ("geoip.city.country.iso_code", "iso_code"),
    ),
)
def test_short_column_name(column, name):
    assert short_column_name(column) == name


def test_format_table():
    table = format_table(["name", "asn"], [["a", 13335], [None, 1]])
    assert table == (
        " name |  asn\n"
        "------+-------\n"
        " a    | 13335\n"
        "      |     1\n"
        "(2 rows)\n"
    )  # fmt: skip


def test_format_table_without_header():
    assert format_table(["long_header", "b"], [["a", True]], include_header=False) == " a | True\n"


def test_format_table_wide_and_control_characters():
    table = format_table(["v"], [["東京"], ["a\n\x1bb"]])
    assert table.splitlines() == [
        "    v",
        "----------",
        " 東京",
        " a\\n\\x1bb",
        "(2 rows)",
    ]


def test_format_table_combining_character():
    # "e" followed by a combining acute accent takes a single column.
    assert format_table(["v"], [["e\u0301"], ["ab"]]).splitlines()[1] == "----"


def test_format_table_single_row():
    assert format_table(["a"], [["b"]]).splitlines()[-1] == "(1 row)"
