# ChangeLog

## v0

### v0.5

- v0.5.1 / 2026-12-31
    - fix: fix information disclosure through the `columns` parameter of the search API (GHSA-82h4-pmj3-3rp9) (WEB)
    - fix: accept only the columns listed in `web.search` in the web interface and the search API (WEB)
    - fix: show "-" for empty values in the web interface (WEB)
- v0.5.0 / 2026-12-31
    - feat: support IPinfo's free IP to Country ASN and Lite databases (CLI/WEB)

### v0.4

- v0.4.0 / 2026-12-30
    - feat: support IPLocate's free IP to Country and IP to ASN databases (CLI/WEB)
    - feat: support GeoIP Anonymous Plus and add documented GeoIP fields (CLI/WEB)
    - feat: add dark mode with a system/light/dark theme switcher (WEB)
    - feat: link to the database providers in the footer (WEB)
    - feat: add type hints and a py.typed marker
    - build: add a Dockerfile for a demo with IPLocate's free databases
    - build: require geoip2 5.1.0 or later
    - chore: rename config templates from `*.yaml.orig` to `*.example.yaml`

### v0.3

- v0.3.1 / 2026-12-19
    - build: drop support for Python 3.9 and earlier
    - feat: show the version number in the footer (WEB)
    - fix: make `python -m ipref` run the CLI (CLI)
    - fix: return 400 instead of 500 for malformed `csv_noheader` / `csv_nocomma` in API v1 (WEB)
- v0.3.0 / 2023-08-23
    - feat: add API (v1) to look up IP addresses (WEB)

### v0.2

- v0.2.1 / 2023-05-01
    - fix: expand tildes in filenames (CLI/WEB)
- v0.2.0 / 2023-01-18
    - feat: add an option to specify nameservers for DNS lookups (`dns.reverse_name.nameservers` in config.yaml.orig) (CLI/WEB)
    - feat: add the version number to config.yaml.orig (CLI/WEB)
    - feat: show the nameservers (WEB)
    - feat: add an option to show national flags after country codes (`web.search[{name: Misc}]` in config.yaml.orig) (WEB)

### v0.1

- v0.1.0 / 2023-01-12
    - feat: support TSV as an output format (CLI)
    - feat: add a simple web interface (WEB)
    - perf: send DNS queries only when they are needed (CLI/WEB)

### v0.0

- v0.0.0
    - feat: implement a command to look up IP addresses in GeoIP databases (CLI)
