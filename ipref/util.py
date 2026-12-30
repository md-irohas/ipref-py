import datetime
import ipaddress
import re
from collections.abc import Container
from typing import Any


def is_ip_address(s: str) -> bool:
    try:
        ipaddress.ip_address(s)
        return True
    except ValueError:
        return False


def ip_address_types(ip: ipaddress.IPv4Address | ipaddress.IPv6Address | None) -> set[str]:
    if ip is None:
        return {"error"}

    # see http://docs.python.jp/3/library/ipaddress.html.
    ret = set()
    if ip.is_multicast:
        ret.add("multicast")
    if ip.is_private:
        ret.add("private")
    if ip.is_unspecified:
        ret.add("unspecified")
    if ip.is_reserved:
        ret.add("reserved")
    if ip.is_loopback:
        ret.add("loopback")
    if ip.is_link_local:
        ret.add("linklocal")

    if len(ret) == 0:
        ret.add("public")

    return ret


def get_dot_item(obj: Any, dot_key: str) -> Any:
    for item in dot_key.split("."):
        if isinstance(obj, dict):
            obj = obj.get(item, None)
        else:
            obj = getattr(obj, item, None)
    return obj


def split_data(s: str) -> list[str]:
    data = re.split(" |,|\t|\r|\n|\r\n", s)
    data = map(lambda x: x.strip(), data)
    data = filter(len, data)
    return list(data)


def unixtime_to_datetime(ts: float, tz: datetime.tzinfo | None = None) -> datetime.datetime:
    if tz is None:
        tz = datetime.timezone.utc

    return datetime.datetime.fromtimestamp(ts, tz=tz)


def is_in(val: str, *args: Container[object] | None) -> bool:
    for arg in args:
        if arg:
            return val in arg
    return False
