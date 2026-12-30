import ipaddress

import pytest

from ipref.data.geoip import GeoIPDB
from ipref.data.ipinfo import IPinfoDB
from ipref.data.iplocate import IPLocateDB

from .ipinfo import generate

TEST_DIR = "tests/ipinfo"


@pytest.fixture(name="db")
def ipinfo_db_setup():
    return IPinfoDB(
        country_asn=f"{TEST_DIR}/country-asn-test.mmdb",
        lite=f"{TEST_DIR}/ipinfo-lite-test.mmdb",
    )


def test_ipinfodb_instance():
    assert IPinfoDB.instance() is IPinfoDB.instance()
    # Each provider class must keep its own singleton.
    assert GeoIPDB.instance() is not IPinfoDB.instance()
    assert IPLocateDB.instance() is not IPinfoDB.instance()
    assert isinstance(IPinfoDB.instance(), IPinfoDB)


def test_ipinfodb_metadata(db):
    assert db.metadata["country_asn"].build_epoch == generate.BUILD_EPOCH
    assert db.metadata["lite"].build_epoch == generate.BUILD_EPOCH


@pytest.mark.parametrize(
    "addr, country_code, asn",
    (
        ("192.0.2.1", "JP", "AS64496"),
        ("2001:db8::1", "US", "AS64497"),
    ),
)
def test_ipinfodb_lookup(db, addr, country_code, asn):
    ip = ipaddress.ip_address(addr)
    country_asn = db.lookup("country_asn", ip)
    assert country_asn["country"] == country_code
    assert country_asn["asn"] == asn

    lite = db.lookup("lite", ip)
    assert lite["country_code"] == country_code
    assert lite["asn"] == asn


def test_ipinfodb_lookup_not_found(db):
    # Only country_asn has 198.51.100.0/24, and neither has 203.0.113.0/24.
    assert db.lookup("lite", "198.51.100.1") is None
    assert db.lookup("country_asn", "198.51.100.1")["asn"] == "AS64498"
    assert db.lookup("country_asn", "203.0.113.1") is None

    with pytest.raises(ValueError):
        db.lookup("not-dbname", "192.0.2.1")


@pytest.mark.parametrize("name", ("country-asn-test.mmdb", "ipinfo-lite-test.mmdb"))
def test_generated_files_are_up_to_date(tmp_path, name):
    generate.main(tmp_path)

    with open(f"{TEST_DIR}/{name}", "rb") as f:
        assert f.read() == (tmp_path / name).read_bytes()
