A saved DNS SRV line needs valid fields before it can be used.

[![Checks](https://github.com/bde-labs/srv-rr-check/actions/workflows/checks.yml/badge.svg)](https://github.com/bde-labs/srv-rr-check/actions/workflows/checks.yml)
![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-blue)
![Zero dependencies](https://img.shields.io/badge/dependencies-zero-brightgreen)
![MIT](https://img.shields.io/badge/license-MIT-blue)

## Quickstart

```sh
uvx --from git+https://github.com/bde-labs/srv-rr-check srv-rr-check samples/clean.txt
```

```text
priority: 10
weight: 0
port: 443
target: desk.internal.
```

Alternatively install with `pipx install git+https://github.com/bde-labs/srv-rr-check`,
or run from a checkout with `python3 -B -m srv_rr_check samples/clean.txt`.

## What it checks

The input is one UTF-8 SRV RDATA line with an optional `SRV` prefix. The tool checks
priority, weight and port as unsigned 16-bit integers and validates the target's
ASCII labels and DNS wire length. A target of `.` means the service is unavailable.
The tool prints one error if the input is invalid.

## Scope and non-goals

The tool does not query DNS, does not choose a host, and does not read an owner name.
It does not interpret zone-file comments, escapes, TTLs or classes.

## Contributing

Issues, fixtures, and PRs are welcome. Run `bash check` before contributing.
