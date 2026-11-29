import argparse
import ipaddress
import json
import sys

import detection
import formatter
import ip_info


METADATA_KEYS = ("city", "region", "country", "isp", "asn")
LOCAL_KEYS = ("hostname", "local_ip", "is_private")


def build_parser():
    parser = argparse.ArgumentParser(
        prog="nettrace",
        description="Show public IP addresses and network information.",
    )
    versions = parser.add_mutually_exclusive_group()
    versions.add_argument("--ipv4", action="store_true", help="Detect only IPv4.")
    versions.add_argument("--ipv6", action="store_true", help="Detect only IPv6.")
    parser.add_argument("--target", metavar="IP", help="Look up an IP without detecting your public addresses.")
    parser.add_argument("--local", action="store_true", help="Show local network information.")
    parser.add_argument("--ping", action="store_true", help="Measure TCP latency to 8.8.8.8:53.")
    parser.add_argument("--json", action="store_true", help="Print results as JSON.")
    parser.add_argument("--export", metavar="FILE", help="Save results as JSON or CSV.")
    return parser


def _result_fields(data, fields):
    # JSON and exports use None for missing values.
    values = {}
    for field in fields:
        value = data.get(field)
        values[field] = None if value in ("", "N/A") else value
    return values


def main(argv=None):
    parser = build_parser()
    args = parser.parse_args(argv)

    ipv4 = None
    ipv6 = None
    if args.target is not None:
        try:
            version = ipaddress.ip_address(args.target).version
        except ValueError:
            parser.error(f"invalid IP address: {args.target}")
        if version == 4:
            ipv4 = args.target
        else:
            ipv6 = args.target
    else:
        if not args.ipv6:
            ipv4 = detection.get_public_ip(4)
        if not args.ipv4:
            ipv6 = detection.get_public_ip(6)

    lookup_ip = ipv4 or ipv6
    metadata = ip_info.get_metadata(lookup_ip) if lookup_ip else None
    result = {"ipv4": ipv4, "ipv6": ipv6}
    result.update(_result_fields(metadata or {}, METADATA_KEYS))

    if args.local:
        import netconfig

        local_info = netconfig.get_local_info()
        result.update(_result_fields(local_info, LOCAL_KEYS))
    if args.ping:
        import latency

        latency_ms = latency.measure_latency()
        result["latency_ms"] = latency_ms

    if args.json:
        print(json.dumps(result, indent=2))
    else:
        formatter.show(ipv4, ipv6, metadata)
        if args.local:
            formatter.show_section("Local Network", local_info)
        if args.ping:
            formatter.show_section("Latency", {
                "Target": "8.8.8.8:53",
                "Average latency": f"{latency_ms} ms" if latency_ms is not None else None,
            })

    if args.export is not None:
        import exporter

        fmt = "csv" if args.export.lower().endswith(".csv") else "json"
        # Send the status to stderr so --json still prints valid JSON.
        stream = sys.stderr if args.json else sys.stdout
        if not exporter.export(result, args.export, fmt):
            print(f"Could not save {args.export}", file=stream)
            return 1
        print(f"Saved to {args.export}", file=stream)

    return 0 if lookup_ip else 1


if __name__ == "__main__":
    sys.exit(main())
