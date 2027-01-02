import datetime
import ipaddress
import re
import unicodedata
from collections.abc import Container, Iterable, Sequence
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


def short_column_name(column: str) -> str:
    # MaxMind's localized names end with "names.<locale>", so the last part alone would be the locale.
    name = re.sub(r"\.names\.[^.]+$", "", column)
    return name.rsplit(".", 1)[-1]


def _display_width(s: str) -> int:
    width = 0
    for char in s:
        # Combining marks and format characters take no space on a terminal.
        if unicodedata.category(char) in ("Mn", "Me", "Cf"):
            continue
        width += 2 if unicodedata.east_asian_width(char) in ("W", "F") else 1
    return width


def _table_cell(value: Any) -> str:
    if value is None:
        return ""
    # Keep a line break or a terminal escape sequence in a value from breaking the layout.
    return "".join(repr(char)[1:-1] if unicodedata.category(char) == "Cc" else char for char in str(value))


def _is_numeric_column(values: Iterable[Any]) -> bool:
    values = [value for value in values if value not in (None, "")]
    return bool(values) and all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in values)


def _pad(s: str, width: int, align: str) -> str:
    # str.format() pads by the number of characters, which misaligns wide characters.
    space = width - _display_width(s)
    left = {"<": 0, ">": space, "^": space // 2}[align]
    return " " * left + s + " " * (space - left)


def format_table(headers: Sequence[str], rows: Sequence[Sequence[Any]], include_header: bool = True) -> str:
    """Format rows as a table in the style of psql.

    Args:
        headers: The column headers.
        rows: The values of each row, in the order of the headers.
        include_header: Whether to print the header and the number of rows.

    Returns:
        The table, ending with a newline.
    """
    head = [_table_cell(header) for header in headers]
    body = [[_table_cell(value) for value in row] for row in rows]
    printed = [head, *body] if include_header else body
    widths = [max((_display_width(row[i]) for row in printed), default=0) for i in range(len(head))]
    aligns = [">" if _is_numeric_column(row[i] for row in rows) else "<" for i in range(len(head))]

    def line(cells: list[str], cell_aligns: list[str]) -> str:
        return (" " + " | ".join(map(_pad, cells, widths, cell_aligns))).rstrip()

    lines = [line(row, aligns) for row in body]
    if include_header:
        separator = "+".join("-" * (width + 2) for width in widths)
        footer = f"({len(body)} {'row' if len(body) == 1 else 'rows'})"
        lines = [line(head, ["^"] * len(head)), separator, *lines, footer]

    return "".join(f"{text}\n" for text in lines)
