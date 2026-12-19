import os

import pytest

from ipref.config import DEFAULT_CONFIG, Config

from .conftest import TEST_CONFIG


@pytest.fixture(name="config")
def make_config():
    return Config()


def test_config_does_not_share_defaults(config):
    # Writing to one config must not reach DEFAULT_CONFIG, and therefore must
    # not reach any other config instance.
    other = Config()
    # DEFAULT_CONFIG is inferred from its literal, so its values are a union
    # that cannot be subscripted further. It is a plain dict at runtime.
    defaults: dict = DEFAULT_CONFIG

    config["dns"]["reverse_name"]["enabled"] = "mutated"

    assert other["dns"]["reverse_name"]["enabled"] is False
    assert defaults["dns"]["reverse_name"]["enabled"] is False
    assert Config()["dns"]["reverse_name"]["enabled"] is False


def test_config__check_and_abort(config):
    with pytest.raises(RuntimeError):
        config._check_and_abort({"version": 1})


def test_config__expand_path(config):
    # check if ~ is expanded.
    assert config._expand_path("~/foo/bar")[0] != "~"


def test_config__load(config):
    # not found (silent)
    config._load("not-found")

    # not found (not silent)
    config._load("not-found", silent=False)

    # found
    config._load(TEST_CONFIG)
    assert "output" in config


def test_config_is_loaded(config):
    assert config.is_loaded() is False

    config._load(TEST_CONFIG)

    assert config.is_loaded() is True


def test_config_load(config):
    # without filename / env
    config.load()

    # with ENV
    os.environ[config.CONFIG_VARNAME] = TEST_CONFIG
    config.load()
    del os.environ[config.CONFIG_VARNAME]

    # with filename
    config.load(TEST_CONFIG)
