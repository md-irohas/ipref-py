import os

import pytest

from ipref.config import Config
from ipref.data.dns import get_nameservers, set_nameservers
from ipref.data.geoip import GeoIPDB
from ipref.data.ipinfo import IPinfoDB
from ipref.data.iplocate import IPLocateDB
from ipref.web import create_app

TEST_IP_LIST = [
    "81.2.69.0",  # anonymous ip
    "1.2.0.1",  # anonymous plus
    "2001:218::",  # city
    "1.0.0.0",  # connection type
    "2001:218::",  # country
    "1.2.0.0",  # domain
    "2.125.160.216",  # enterprise
    "1.128.0.0",  # isp
    "1.0.0.0",  # asn
    "not-ip",
]

TEST_CONFIG = "tests/etc/config.yaml"
TEST_CONFIG_FULL = "tests/etc/config-full.yaml"


@pytest.fixture(autouse=True)
def reset_global_state():
    # ipref keeps DNS nameservers and the DBs in module-level singletons,
    # so changes made by one test would otherwise leak into the next.
    nameservers = get_nameservers()

    yield

    set_nameservers(nameservers)
    GeoIPDB.instance().clear_dbs()
    IPLocateDB.instance().clear_dbs()
    IPinfoDB.instance().clear_dbs()


@pytest.fixture
def app():
    os.environ[Config.CONFIG_VARNAME] = TEST_CONFIG
    app = create_app(
        test_config={
            "TESTING": True,
        }
    )

    yield app

    del os.environ[Config.CONFIG_VARNAME]


@pytest.fixture
def app_full():
    os.environ[Config.CONFIG_VARNAME] = TEST_CONFIG_FULL
    app = create_app(
        test_config={
            "TESTING": True,
        }
    )

    yield app

    del os.environ[Config.CONFIG_VARNAME]


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def client_full(app_full):
    return app_full.test_client()
