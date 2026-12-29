"""A helper module for MaxMind's GeoIP databases."""

import logging

from geoip2.database import MODE_MEMORY, Reader
from geoip2.errors import AddressNotFoundError

log = logging.getLogger(__name__)


class GeoIPDB:
    _instance = None

    @classmethod
    def instance(cls):
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def __init__(self, **kwargs):
        self._dbpaths = {}
        self._dbs = {}

        self.setup_dbs(**kwargs)

    @property
    def metadata(self):
        return {k: v.metadata() if v else None for k, v in self._dbs.items()}

    def setup_dbs(self, **kwargs):
        self.clear_dbs()

        for dbname, dbpath in kwargs.items():
            if dbpath is None:
                log.warning("'%s' includes empty path. skipped.", dbname)
                continue
            self._dbpaths[dbname] = dbpath

        self.reload_dbs()

    def _close_dbs(self):
        for db in self._dbs.values():
            db.close()

    def clear_dbs(self):
        self._close_dbs()
        self._dbpaths.clear()
        self._dbs.clear()

    def _open(self, dbpath):
        return Reader(dbpath, mode=MODE_MEMORY)

    def reload_dbs(self):
        self._close_dbs()

        for dbname, dbpath in self._dbpaths.items():
            log.info("load database: %s: %s", dbname, dbpath)
            self._dbs[dbname] = self._open(dbpath)

    def has_db(self, dbname):
        return dbname in self._dbs

    def lookup(self, dbname, addr):
        if not self.has_db(dbname):
            raise ValueError(f"db not found: {dbname}")

        db = self._dbs[dbname]
        try:
            return getattr(db, dbname)(addr)
        except AddressNotFoundError:
            return None
