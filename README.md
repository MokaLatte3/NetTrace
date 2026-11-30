NetTrace

NetTrace is a Python command-line tool that shows your computer's **public IPv4 and IPv6 addresses**, along with information about that address: **city, region, country, ISP, and ASN**. It began as a prototype for network technicians in DEVASC Activity 3. Activity 4 adds local network details, TCP latency, structured output, and automated testing and releases.

## What it does

When you run NetTrace, it:

1. Gets your public IPv4 and IPv6 addresses from the [ipify](https://www.ipify.org/) API
2. Looks up IP metadata through [ip-api.com](https://ip-api.com/) and tries [ipapi.co](https://ipapi.co/) if the primary lookup fails.
3. Shows everything in a formatted table in the terminal

Unavailable fields appear as `N/A` in terminal tables and CSV files, and as `null` in JSON.

## Requirements

- Python 3.10 or newer
- Internet connection (for real lookups; the tests run offline)

## Setup

Clone the repo and create a virtual environment:

```bash
git clone https://github.com/MokaLatte3/NetTrace.git
cd NetTrace
python -m venv .venv
```

Activate it:

```bash
# Windows (PowerShell)
.venv\Scripts\activate

# macOS / Linux
source .venv/bin/activate
```

> If PowerShell says "running scripts is disabled", run
> `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` once, then activate again.

Install the dependencies:

```bash
pip install -r requirements.txt
```

## Activity 4 usage

| Option | Behavior |
|---|---|
| `--ipv4` or `--ipv6` | Detect only that version. These options are mutually exclusive. |
| `--target IP` | Look up a supplied IP address and skip public IP detection. |
| `--local` | Show the hostname, local IPv4 address, and whether it is private. |
| `--ping [IP]` | Measure average TCP connection time to the supplied IP. The default IP is `8.8.8.8`. |
| `--port PORT` | Set the TCP port for `--ping`. The default is `53`. |
| `--json` | Print results as JSON. |
| `--export FILE` | Save CSV when the filename ends in `.csv`, or JSON otherwise. |

`--target` selects the address for the metadata lookup. `--ping` and `--port` select the destination for the TCP latency check.

When used together, `--json` writes results to stdout and `--export` sends its status message to stderr. Missing result values appear as `null` in JSON and `N/A` in CSV.

```bash
python nettrace.py --target 1.1.1.1
python nettrace.py --ipv6
python nettrace.py --local --ping --export results.csv
python nettrace.py --ping 1.1.1.1 --port 443
python nettrace.py --target 2606:4700:4700::1111 --json --export results.json
```

## Default usage

```bash
python nettrace.py          # show your public IP info
python nettrace.py --help   # show usage
```

Example output:

```
          NetTrace - IP Addresses
┌──────────────┬──────────────────┐
│ Property     │ Value            │
├──────────────┼──────────────────┤
│ IPv4 Address │ 203.0.113.5      │
│ IPv6 Address │ N/A              │
│ City         │ Manila           │
│ Region       │ Metro Manila     │
│ Country      │ Philippines      │
│ ISP          │ Example Telecom  │
│ ASN          │ AS0000           │
└──────────────┴──────────────────┘
```

### Exit codes

| Code | Meaning |
|---|---|
| `0` | An IP was found or supplied, and any requested export succeeded |
| `1` | No IP was found or the export failed |
| `2` | Invalid arguments |

This lets other scripts check if NetTrace worked:

```powershell
python nettrace.py
echo $LASTEXITCODE
```

## Project structure

| File | What it does |
|---|---|
| `nettrace.py` | Main program. Handles `--help`, calls the other modules in order, and returns the exit code |
| `detection.py` | Gets the public IPv4/IPv6 address from ipify and checks it's a valid address |
| `ip_info.py` | Gets IP metadata from ip-api.com with ipapi.co as a backup |
| `formatter.py` | Displays the main table and optional sections using Rich |
| `netconfig.py` | Gets the hostname, local IPv4 address, and private address status |
| `latency.py` | Measures average TCP connection time for successful attempts |
| `exporter.py` | Saves results as JSON or CSV |
| `.github/workflows/` | Defines automated tests and tagged releases |
| `tests/` | Unit tests for each module, plus an integration test |
| `requirements.txt` | Python packages needed (`requests`, `rich`) |

## How the modules fit together (the contract)

Before coding, we agreed on the exact functions each module provides, so everyone could work at the same time:

```python
detection.get_public_ip(version) -> str | None
    # version is 4 or 6
    # returns the IP as a string, or None if it can't be found (never raises)

ip_info.get_metadata(ip) -> dict
    # returns {"city", "region", "country", "isp", "asn"}
    # any missing value or API failure becomes "N/A" (never raises)

formatter.show(ipv4, ipv6, metadata) -> None
    # prints the table; None or missing values are shown as "N/A"

formatter.show_section(title, data) -> None
netconfig.get_local_info() -> dict
latency.measure_latency(host="8.8.8.8", port=53, count=3, timeout=2) -> float | None
exporter.export(data, path, fmt="json") -> bool
nettrace.main(argv=None) -> int
    # Returns 0 or 1. Invalid CLI arguments cause argparse to exit with code 2.
```

If no IPv4 address is found, `nettrace.py` uses the IPv6 address for the metadata lookup. If neither is found, it skips the lookup entirely.

## Running the tests

```bash
python -m unittest discover -v
```

All API calls in the tests are **mocked** (faked), so the tests run without internet and don't use up the API's free limit.

- **Unit tests** check each module on its own.
- **Integration tests** (`tests/test_integration.py`) exercise the CLI and its real modules with mocked HTTP requests and sockets. The Activity 4 test also checks that the exported JSON matches the JSON printed by the CLI.

## Continuous integration and releases

GitHub Actions runs `python -m unittest discover -v` on Python 3.12 for pushes and pull requests. Pushing a tag that starts with `v` runs the same tests before creating the corresponding GitHub Release.

## Known limitations

- **Metadata availability:** If both providers fail or return unusable data, the affected metadata fields show `N/A` in terminal output.
- **TCP latency:** The result measures connection time to the selected IP and TCP port. If every attempt fails, the latency is unavailable.
- **IPv6:** many networks don't support IPv6, so the IPv6 row will often show `N/A`. This is expected.

## Future enhancements (backlog)

| Enhancement | Why |
|---|---|
| Cache the last successful lookup | Avoid calling the API on every run and reduce rate-limit problems |

## How to continue the project

1. Follow **Setup** above and run the tests to make sure everything passes.
2. Pick a module to change. As long as it still follows the **contract** above, the other modules keep working without changes.
3. Add or update tests for your change in `tests/`.
4. Create a branch, open a pull request into `main`, and have another member review it before merging.
