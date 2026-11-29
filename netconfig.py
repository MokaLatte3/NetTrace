"""Find this computer's hostname and local (LAN) IP address."""

import ipaddress
import socket

# Connecting a UDP socket sends no packets. It only makes the OS choose the
# network interface it would use to reach this address, which tells us our
# local IP. Any public address works; 8.8.8.8 is just easy to recognize.
PROBE_ADDRESS = ("8.8.8.8", 80)

# No packets are sent, so this should never wait, but the team rule is that
# every network call has a timeout, in case an unusual OS setup blocks.
TIMEOUT_SECONDS = 2

# The contract uses "N/A" for anything we couldn't find out.
UNKNOWN = "N/A"


def get_local_info():
    """Return the hostname, local IP, and whether that IP is private."""
    local_ip = _get_local_ip()
    return {
        "hostname": _get_hostname(),
        "local_ip": local_ip,
        "is_private": _is_private(local_ip),
    }


def _get_hostname():
    """Return this computer's name, or "N/A"."""
    try:
        name = socket.gethostname()
    except Exception:
        # The caller expects a value, never an exception.
        return UNKNOWN
    # An empty name tells the user nothing, so treat it as unknown.
    if not isinstance(name, str) or not name:
        return UNKNOWN
    return name


def _get_local_ip():
    """Ask the OS which local IPv4 address it uses for internet traffic."""
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    except Exception:
        return UNKNOWN

    try:
        sock.settimeout(TIMEOUT_SECONDS)
        sock.connect(PROBE_ADDRESS)
        ip = sock.getsockname()[0]
    except Exception:
        # No network, no route, or a timeout: we can't know the local IP.
        return UNKNOWN
    finally:
        # Runs on success and on error, so the socket is never left open.
        _close_quietly(sock)

    return _clean_ip(ip)


def _close_quietly(sock):
    """Close the socket, ignoring errors from the close itself."""
    try:
        sock.close()
    except Exception:
        # The IP is already read; a failed close shouldn't crash the CLI.
        pass


def _clean_ip(ip):
    """Return ip as a string if it is a real address, or "N/A"."""
    try:
        address = ipaddress.ip_address(ip)
    except ValueError:
        return UNKNOWN
    # With no network, some systems report 0.0.0.0, which means
    # "no address", not a real local IP.
    if address.is_unspecified:
        return UNKNOWN
    return str(address)


def _is_private(local_ip):
    """Return "Yes" if local_ip is private (LAN), "No" if public, else "N/A"."""
    # If we don't know the IP, we can't say whether it's private either.
    if local_ip == UNKNOWN:
        return UNKNOWN
    return "Yes" if ipaddress.ip_address(local_ip).is_private else "No"