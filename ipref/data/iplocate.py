"""A helper module for IPLocate's databases."""

from ipaddress import IPv4Address, IPv6Address
from typing import Any, ClassVar

from maxminddb import MODE_MEMORY, open_database

from .geoip import GeoIPDB


class IPLocateDB(GeoIPDB):
    """Load and look up IPLocate's databases.

    The databases are in the MMDB format, but geoip2 cannot read them because
    their database types and record fields differ from MaxMind's. Only the way
    to open and look up a database differs from GeoIPDB.
    """

    # Declared here so that instance() does not return the GeoIPDB singleton.
    _instance: ClassVar[Any] = None

    def _open(self, dbpath: str) -> Any:
        return open_database(dbpath, MODE_MEMORY)

    def lookup(self, dbname: str, addr: str | IPv4Address | IPv6Address) -> Any:
        if not self.has_db(dbname):
            raise ValueError(f"db not found: {dbname}")

        return self._dbs[dbname].get(addr)
