"""A helper module for MaxMind's GeoIP databases."""

import logging
from ipaddress import IPv4Address, IPv6Address
from typing import Any, ClassVar, TypeVar

from geoip2.database import MODE_MEMORY, Reader
from geoip2.errors import AddressNotFoundError
from maxminddb.reader import Metadata

# NOTE: typing.Self requires Python 3.11.
GeoIPDBT = TypeVar("GeoIPDBT", bound="GeoIPDB")

log = logging.getLogger(__name__)


class GeoIPDB:
    _instance: ClassVar[Any] = None

    @classmethod
    def instance(cls: type[GeoIPDBT]) -> GeoIPDBT:
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def __init__(self, **kwargs: str | None) -> None:
        self._dbpaths: dict[str, str] = {}
        # NOTE: Any, because subclasses hold readers of other libraries.
        self._dbs: dict[str, Any] = {}

        self.setup_dbs(**kwargs)

    @property
    def metadata(self) -> dict[str, Metadata]:
        return {k: v.metadata() for k, v in self._dbs.items()}

    def setup_dbs(self, **kwargs: str | None) -> None:
        self.clear_dbs()

        for dbname, dbpath in kwargs.items():
            if dbpath is None:
                log.warning("'%s' includes empty path. skipped.", dbname)
                continue
            self._dbpaths[dbname] = dbpath

        self.reload_dbs()

    def _close_dbs(self) -> None:
        for db in self._dbs.values():
            db.close()

    def clear_dbs(self) -> None:
        self._close_dbs()
        self._dbpaths.clear()
        self._dbs.clear()

    def _open(self, dbpath: str) -> Any:
        return Reader(dbpath, mode=MODE_MEMORY)

    def reload_dbs(self) -> None:
        self._close_dbs()

        for dbname, dbpath in self._dbpaths.items():
            log.info("load database: %s: %s", dbname, dbpath)
            self._dbs[dbname] = self._open(dbpath)

    def has_db(self, dbname: str) -> bool:
        return dbname in self._dbs

    def lookup(self, dbname: str, addr: str | IPv4Address | IPv6Address) -> Any:
        if not self.has_db(dbname):
            raise ValueError(f"db not found: {dbname}")

        db = self._dbs[dbname]
        try:
            return getattr(db, dbname)(addr)
        except AddressNotFoundError:
            return None
