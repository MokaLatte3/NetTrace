import argparse
import ipaddress
import json
import sys

import detection
import formatter
import ip_info


METADATA_KEYS = ("city", "region", "country", "isp", "asn")
LOCAL_KEYS = ("hostname", "local_ip", "is_private")

# google's DNS is fast and pretty much never down so we use it when no IP is given
DEFAULT_PING_HOST = "8.8.8.8"
DEFAULT_PING_PORT = 53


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
    # nargs="?" means you can do just --ping, or --ping 1.1.1.1 if you want a different IP
    parser.add_argument("--ping", nargs="?", const=DEFAULT_PING_HOST, metavar="IP",
                        help=f"Measure TCP latency to IP (default {DEFAULT_PING_HOST}).")
    parser.add_argument("--port", type=int, default=DEFAULT_PING_PORT,
                        help=f"Port for --ping (default {DEFAULT_PING_PORT}). Try 443 for web servers.")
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

    # check these first so a typo errors out right away instead of waiting on the network
    if args.ping is not None:
        try:
            ipaddress.ip_address(args.ping)
        except ValueError:
            parser.error(f"invalid IP address for --ping: {args.ping}")
    if not 1 <= args.port <= 65535:
        parser.error(f"invalid port: {args.port} (must be 1-65535)")
    if args.port != DEFAULT_PING_PORT and args.ping is None:
        parser.error("--port only works together with --ping")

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
    if args.ping is not None:
        import latency

        latency_ms = latency.measure_latency(host=args.ping, port=args.port)
        result["latency_ms"] = latency_ms

    if args.json:
        print(json.dumps(result, indent=2))
    else:
        formatter.show(ipv4, ipv6, metadata)
        if args.local:
            formatter.show_section("Local Network", local_info)
        if args.ping is not None:
            # ipv6 already has colons in it, so put it in [] or you can't tell where the port starts
            host = f"[{args.ping}]" if ":" in args.ping else args.ping
            formatter.show_section("Latency", {
                "Target": f"{host}:{args.port}",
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
