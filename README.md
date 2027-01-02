# ipref

[![Build and Release](https://github.com/md-irohas/ipref-py/actions/workflows/release.yml/badge.svg)](https://github.com/md-irohas/ipref-py/actions/workflows/release.yml)
[![Tests](https://github.com/md-irohas/ipref-py/actions/workflows/test.yml/badge.svg)](https://github.com/md-irohas/ipref-py/actions/workflows/test.yml)


`ipref-py` is a simple utility to look up IP addresses in MaxMind's
downloadable GeoIP databases, IPLocate's free databases, and IPinfo's free
databases, from the command line or from a web browser.

I often need to look up geolocation data for large numbers of IP addresses in
my research, but the existing tools did not fit that workflow well.
So I wrote `ipref-py`.

Note that the web interface is intended for internal use only, such as on your
own machine or within your lab. If you expose it publicly, it can be abused by
attackers and may also violate the terms of use or licenses of the databases.

Main features:

- Look up IP addresses in MaxMind's GeoIP databases, and in IPLocate's and
  IPinfo's free databases.
- Resolve hostnames of IP addresses by reverse DNS lookups.
- A command-line tool and a simple web interface.
- Configuration via YAML files.
- Flexible output formats (JSON, JSON-Lines, CSV, TSV, table).


## Requirements

- Python 3.10 or later
- Linux or macOS (It may work on Windows, but this has not been tested.)


## Installation

(Optional, but recommended) Create a Python virtual environment.

```sh
# /path/to/dir/ depends on your environment. e.g. /opt/ipref/
$ cd /path/to/dir/

# Create a virtual environment
$ python3 -m venv env

# Activate the virtual environment
$ source env/bin/activate
```

You can install `ipref-py` from PyPI. Wheel files are also available from the
[GitHub releases](https://github.com/md-irohas/ipref-py/releases) page.

```sh
# CLI only
(env) $ pip install ipref

# CLI and web interface
(env) $ pip install ipref[web]
```


## Configuration

Create a configuration file.
The following configuration templates are available:

- All options: https://github.com/md-irohas/ipref-py/blob/main/ipref/config.example.yaml
- GeoLite: https://github.com/md-irohas/ipref-py/blob/main/ipref/config-geolite.example.yaml
- IPLocate: https://github.com/md-irohas/ipref-py/blob/main/ipref/config-iplocate.example.yaml
- IPinfo: https://github.com/md-irohas/ipref-py/blob/main/ipref/config-ipinfo.example.yaml

Configuration files are loaded from the following paths:

- `~/.config/ipref.yaml`
- `~/.config/ipref.yml`
- `~/.ipref.yaml`
- `~/.ipref.yml`
- (environment variable `IPREF_CONF`)
- (command line argument [CLI only])

Settings from files listed later override those from earlier ones.

```sh
# Copy one of the configuration templates above and edit it.
$ vim ~/.config/ipref.yaml
...(edit)...
```


### Databases

`ipref-py` does not include any database. Download the MMDB files you need and
set their paths in the configuration file. MaxMind's, IPLocate's, and IPinfo's
databases can be used on their own or together. Then list the columns you need
in `output.columns` and `web.search`; the configuration templates show all of
them.


#### GeoIP

MaxMind offers two lines of GeoIP databases for looking up location and network
information by IP address. `ipref-py` supports both.

- **GeoIP2 (paid)** is subject to MaxMind's
  [End User License Agreement](https://www.maxmind.com/en/end-user-license-agreement),
  which restricts sharing data and lookup results with third parties.
- **[GeoLite (free)](https://dev.maxmind.com/geoip/geolite2-free-geolocation-data)**
  requires a MaxMind account to download. The
  [GeoLite End User License Agreement](https://www.maxmind.com/en/geolite2/eula)
  requires attribution to MaxMind.

The web interface links to MaxMind in the footer when a GeoIP database is loaded.

For example, to use GeoLite City and ASN, configure `geoip.dbs` as follows.

```yaml
geoip:
  dbs:
    city: /path/to/GeoLite2-City.mmdb
    asn: /path/to/GeoLite2-ASN.mmdb
```

The available names are `country`, `city`, `asn`, `anonymous_ip`,
`anonymous_plus`, `connection_type`, `domain`, `enterprise` and `isp`, and their
columns start with `geoip.<name>.`.


#### IPLocate

IPLocate offers paid and free databases for looking up location and network
information by IP address.

- **Paid databases** are unsupported.
- **Free databases** supported by `ipref-py` are IP to Country and IP to ASN.
  Download them from
  [GitHub](https://github.com/iplocate/ip-address-databases) without signing up
  or from [IPLocate](https://www.iplocate.io/free-databases).
  They are licensed under [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/).
  IPLocate requires a link to [IPLocate.io](https://iplocate.io) wherever the
  data is used.

The web interface links to IPLocate in the footer when an IPLocate database is loaded.

To use both free databases, configure `iplocate.dbs` as follows.

```yaml
iplocate:
  dbs:
    country: /path/to/ip-to-country.mmdb
    asn: /path/to/ip-to-asn.mmdb
```

The available names are `country` and `asn`, and their columns start with
`iplocate.<name>.`.


#### IPinfo

IPinfo offers paid and free databases for looking up location and network
information by IP address.

- **Paid databases** are unsupported, but will be supported
  ([#41](https://github.com/md-irohas/ipref-py/issues/41)).
- **Free databases** supported by `ipref-py` are
  [IPinfo Lite](https://ipinfo.io/products/free-ip-database) (`ipinfo_lite.mmdb`)
  and the legacy IP to Country ASN database (`country_asn.mmdb`).
  They require an IPinfo account to download and are licensed under
  [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/).
  IPinfo requires attribution with a link to [IPinfo](https://ipinfo.io)
  wherever the data is used.
  Note that IPinfo no longer offers the legacy database to new users.

The web interface links to IPinfo in the footer when an IPinfo database is loaded.

To use IPinfo Lite (or the legacy IP to Country ASN database), configure
`ipinfo.dbs` as follows.

```yaml
ipinfo:
  dbs:
    lite: /path/to/ipinfo_lite.mmdb
    # country_asn: /path/to/country_asn.mmdb
```

The available names are `lite` and `country_asn`, and their columns start with
`ipinfo.<name>.`.


## CLI Examples

### Usage

```sh
$ ipref --help

usage: ipref [-h] [-v] [-d] [-c CONFIG] [-I {ip,file}]
             [-O {tsv,json,jsonl,csv,table}] [--columns COLUMNS]
             [--exclude-header] [--table-header {key,label,short}]
             [--csv-escape-comma]
             [items ...]

positional arguments:
  items                 IP addresses or filenames. if input_type is file and
                        the items are empty, stdin is used. (default: None)

options:
  -h, --help            show this help message and exit
  -v, --version         show version and exit.
  -d, --debug           enable debug logging to stderr. (default: False)
  -c CONFIG, --config CONFIG
                        path to config file. (default: None)
  -I {ip,file}, --input-type {ip,file}
                        input type. (default: ip)
  -O {tsv,json,jsonl,csv,table}, --output-format {tsv,json,jsonl,csv,table}
                        output format. (default: json)
  --columns COLUMNS, --csv-columns COLUMNS
                        [csv|tsv|table] output columns separated by comma (,).
                        (default: None)
  --exclude-header, --csv-exclude-header
                        [csv|tsv|table] exclude a header (and the number of
                        rows of a table). (default: False)
  --table-header {key,label,short}
                        [table] column headers: column names (key), labels in
                        web.search (label), or the last part of column names
                        (short). (default: key)
  --csv-escape-comma    [csv|tsv] replace commas (,) to <comma> (useful when
                        using commands such as 'cut'). (default: False)
```


### Example-1: First steps

The following example looks up "1.1.1.1" and "8.8.8.8" from the command line and prints the results in CSV format.

```sh
$ ipref -O csv "1.1.1.1" "8.8.8.8"
meta.raw_input,meta.ip_address_types,geoip.city.continent.names.en,geoip.city.country.iso_code,geoip.city.country.names.en,geoip.city.city.names.en,geoip.city.postal.code,geoip.city.location.latitude,geoip.city.location.longitude,geoip.asn.autonomous_system_number,geoip.asn.autonomous_system_organization
1.1.1.1,public,,,,,,,,13335,CLOUDFLARENET
8.8.8.8,public,North America,US,United States,,,37.751,-97.822,15169,GOOGLE
```


### Example-2: Flexible output

You can specify which columns are printed in the CSV/TSV/table formats.
See the `output.columns` section in `config.example.yaml` for the list of column names.

```sh
$ ipref -O csv --csv-columns meta.raw_input,geoip.city.country.name "1.1.1.1" "8.8.8.8"
meta.raw_input,geoip.city.country.name
1.1.1.1,
8.8.8.8,United States
```

You can also set the columns in the configuration file.

The table format is easier to read in a terminal. Column names make it wide, so
`--table-header` can shorten the headers: `label` uses the labels in
`web.search`, and `short` uses the last part of the column names (ignoring
`.names.<locale>`). Columns without a label, or sharing a header, are shown with
their column names.

```sh
$ ipref -O table --table-header short --columns meta.raw_input,geoip.city.country.iso_code,geoip.city.country.names.en,geoip.asn.autonomous_system_number "1.1.1.1" "8.8.8.8"
 raw_input | iso_code |    country    | as_number
-----------+----------+---------------+-----------
 1.1.1.1   |          |               |     13335
 8.8.8.8   | US       | United States |     15169
(2 rows)
```


### Example-3: Bulk search

To look up many IP addresses at once, you can pass them via files.

```sh
# from stdin
$ cat ip-list.txt | ipref -O csv

# from files
$ ipref -I file -O csv file1.txt file2.txt ...
```


## Web Examples

A simple web app is also available.

![Screenshot](./screenshot.png)


### Example-4: Launch a web app

Launch ipref-web from the command line and open http://localhost:5000/.
You will see a simple web interface like the one in the figure above.

```sh
$ IPREF_CONF="path/to/config.yaml" ipref-web run
```

Enter IP addresses, select the checkboxes you need, and click the "Search" button.
The "Look-up Items" are also configurable in config.yaml.


### Example-5: Run as a production WSGI app

Use gunicorn to run ipref-web as a production WSGI app.

```sh
$ gunicorn --env IPREF_CONF="path/to/config.yaml" "ipref.web:create_app()"
```

Template files for systemd (as a unit) and nginx (as a reverse proxy) are also available:

- systemd unit file: [etc/ipref-web.service](etc/ipref-web.service)
- nginx configuration file: [etc/nginx.conf](etc/nginx.conf)


### Example-6: API search with cURL

You can retrieve geolocation data for IP addresses with the `curl` command (since v0.3.0).
Supported output formats are CSV (default), TSV, and JSON Lines.

```sh
$ curl -X POST -F columns=meta.raw_input,meta.ip_address_types -F data=@path/to/ip-list.txt http://127.0.0.1:5000/api/v1/search?csv_noheader=1\&csv_nocomma=1
```

- `format`: Output format: `csv`, `tsv`, or `jsonl` (default: `csv`).
- `columns`: List of column names separated by commas (,).
  Only the columns listed in `web.search` are available; other names are rejected with status 400.
  If omitted, the items whose `checked` values are true in `web.search` are used by default.
  For `jsonl`, all fields are always included, and `columns` only controls whether reverse DNS lookup is performed.
- `data`: Path to a file containing a list of IP addresses separated by newlines (\n).
- `csv_noheader`: If set to 1, the CSV/TSV header is not printed (default: 0). Ignored for `jsonl`.
- `csv_nocomma`: If set to 1, commas in CSV output are replaced by '\<comma\>' (default: 0).
  This is useful when you pass the results to commands such as `cut`. Ignored for `tsv` and `jsonl`.


## Alternatives

- mmdbinspect: https://github.com/maxmind/mmdbinspect (MaxMind's official command-line lookup tool)
- geoiplookup command


## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md) for how to contribute (bug reports,
feature requests, and pull requests), and [README-dev.md](README-dev.md) for
the development guide.


## License

MIT License (see [LICENSE](LICENSE)).


## Contact

mkt (E-mail: md.irohas at gmail.com)

