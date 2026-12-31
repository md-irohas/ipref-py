"""Generate the test databases which mimic IPinfo's free databases.

Only the subset of the MMDB format which the test data needs is implemented.
See https://maxmind.github.io/MaxMind-DB/ for the specification.

The records are fictitious and use the addresses and AS numbers reserved for
documentation (RFC 5737, RFC 3849 and RFC 5398). After editing them, run:

    $ python tests/ipinfo/generate.py
"""

import ipaddress
import sys
from pathlib import Path

# Type numbers of the data section.
STRING, UINT16, UINT32, MAP, UINT64, ARRAY = 2, 5, 6, 7, 9, 11

# Fixed, so that regenerating the files does not change their bytes.
BUILD_EPOCH = 1_700_000_000

COUNTRY_ASN_COLUMNS = ("country", "country_name", "continent", "continent_name", "asn", "as_name", "as_domain")
COUNTRY_ASN_RECORDS = {
    network: dict(zip(COUNTRY_ASN_COLUMNS, values, strict=True))
    for network, values in {
        "192.0.2.0/24": ("JP", "Japan", "AS", "Asia", "AS64496", "Example, Inc.", "example.com"),
        "2001:db8::/32": ("US", "United States", "NA", "North America", "AS64497", "Example Org", ""),
        "198.51.100.0/24": ("JP", "Japan", "AS", "Asia", "AS64498", "Example Net", "example.net"),
    }.items()
}

LITE_COLUMNS = ("country_code", "country", "continent_code", "continent", "asn", "as_name", "as_domain")
LITE_RECORDS = {
    network: dict(zip(LITE_COLUMNS, values, strict=True))
    for network, values in {
        "192.0.2.0/24": ("JP", "Japan", "AS", "Asia", "AS64496", "Example, Inc.", "example.com"),
        "2001:db8::/32": ("US", "United States", "NA", "North America", "AS64497", "Example Org", ""),
    }.items()
}


def control(type_num, size):
    # Longer values need another encoding, which the test data does not use.
    assert size < 29
    if type_num < 8:
        return bytes([type_num << 5 | size])
    # "Extended" types keep the type number in the second byte.
    return bytes([size, type_num - 7])


def uint(type_num, value):
    payload = value.to_bytes((value.bit_length() + 7) // 8, "big")
    return control(type_num, len(payload)) + payload


def encode(value):
    if isinstance(value, bytes):  # already encoded
        return value
    if isinstance(value, str):
        payload = value.encode()
        return control(STRING, len(payload)) + payload
    if isinstance(value, list):
        return control(ARRAY, len(value)) + b"".join(map(encode, value))
    return control(MAP, len(value)) + b"".join(encode(k) + encode(v) for k, v in value.items())


def build_tree(records):
    """Build the search tree and the data section. Networks must not overlap."""
    root: list = [None, None]
    data = bytearray()
    for cidr, record in records.items():
        network = ipaddress.ip_network(cidr)
        address = int(network.network_address)
        # IPv4 networks live under ::/96 in an IPv6 tree.
        length = network.prefixlen + (96 if network.version == 4 else 0)

        node = root
        for depth in range(length - 1):
            bit = address >> (127 - depth) & 1
            node[bit] = node[bit] or [None, None]
            node = node[bit]
        node[address >> (128 - length) & 1] = len(data)
        data += encode(record)

    nodes = [root]
    for node in nodes:  # breadth-first; the list grows while iterating
        nodes.extend(child for child in node if isinstance(child, list))
    numbers = {id(node): number for number, node in enumerate(nodes)}

    def record_value(child):
        if child is None:
            return len(nodes)  # not found
        if isinstance(child, list):
            return numbers[id(child)]
        return len(nodes) + 16 + child  # offset in the data section

    tree = b"".join(record_value(child).to_bytes(3, "big") for node in nodes for child in node)
    return tree, len(nodes), bytes(data)


def write_mmdb(path, database_type, records):
    tree, node_count, data = build_tree(records)
    metadata = {
        "binary_format_major_version": uint(UINT16, 2),
        "binary_format_minor_version": uint(UINT16, 0),
        "build_epoch": uint(UINT64, BUILD_EPOCH),
        "database_type": database_type,
        "description": {"en": database_type},
        "ip_version": uint(UINT16, 6),
        "languages": ["en"],
        "node_count": uint(UINT32, node_count),
        "record_size": uint(UINT16, 24),
    }
    path.write_bytes(tree + bytes(16) + data + b"\xab\xcd\xefMaxMind.com" + encode(metadata))


def main(outdir):
    write_mmdb(outdir / "country-asn-test.mmdb", "ipinfo country-asn-test", COUNTRY_ASN_RECORDS)
    write_mmdb(outdir / "ipinfo-lite-test.mmdb", "ipinfo lite-test", LITE_RECORDS)


if __name__ == "__main__":
    main(Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).parent)
