import ipaddress

import pytest

from ipref.data.geoip import GeoIPDB
from ipref.data.iplocate import IPLocateDB

from .iplocate import generate

TEST_DIR = "tests/iplocate"


@pytest.fixture(name="db")
def iplocate_db_setup():
    return IPLocateDB(country=f"{TEST_DIR}/ip-to-country-test.mmdb", asn=f"{TEST_DIR}/ip-to-asn-test.mmdb")


def test_iplocatedb_instance():
    assert IPLocateDB.instance() is IPLocateDB.instance()
    # The two classes must not share a singleton.
    assert GeoIPDB.instance() is not IPLocateDB.instance()
    assert isinstance(IPLocateDB.instance(), IPLocateDB)


def test_iplocatedb_metadata(db):
    assert db.metadata["country"].build_epoch == generate.BUILD_EPOCH


@pytest.mark.parametrize(
    "addr, country_code",
    (
        ("192.0.2.1", "JP"),
        ("2001:db8::1", "US"),
    ),
)
def test_iplocatedb_lookup(db, addr, country_code):
    assert db.lookup("country", ipaddress.ip_address(addr))["country_code"] == country_code


def test_iplocatedb_lookup_not_found(db):
    # Only the ASN database has 198.51.100.0/24, and neither has 203.0.113.0/24.
    assert db.lookup("country", "198.51.100.1") is None
    assert db.lookup("asn", "198.51.100.1")["asn"] == "64498"
    assert db.lookup("asn", "203.0.113.1") is None

    with pytest.raises(ValueError):
        db.lookup("not-dbname", "192.0.2.1")


@pytest.mark.parametrize("name", ("ip-to-country-test.mmdb", "ip-to-asn-test.mmdb"))
def test_generated_files_are_up_to_date(tmp_path, name):
    generate.main(tmp_path)

    with open(f"{TEST_DIR}/{name}", "rb") as f:
        assert f.read() == (tmp_path / name).read_bytes()
