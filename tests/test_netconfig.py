"""Tests for netconfig.get_local_info. No real sockets are opened."""

import socket
import unittest
from unittest.mock import patch

import netconfig

EXPECTED_KEYS = {"hostname", "local_ip", "is_private"}


def fake_socket(mock_socket, ip):
    """Make the fake socket report ip as our local address."""
    sock = mock_socket.return_value
    sock.getsockname.return_value = (ip, 54321)
    return sock


# Both socket calls are faked in every test, so nothing touches the network.
# The bottom decorator's mock is passed first: mock_socket, then mock_hostname.
@patch("netconfig.socket.gethostname", return_value="lab-pc")
@patch("netconfig.socket.socket")
class GetLocalInfoTests(unittest.TestCase):

    def test_private_ip(self, mock_socket, mock_hostname):
        fake_socket(mock_socket, "192.168.1.10")

        info = netconfig.get_local_info()

        self.assertEqual(info, {
            "hostname": "lab-pc",
            "local_ip": "192.168.1.10",
            "is_private": "Yes",
        })

    def test_public_ip(self, mock_socket, mock_hostname):
        # Not 203.0.113.x: Python counts that documentation range as private.
        fake_socket(mock_socket, "8.8.4.4")

        info = netconfig.get_local_info()

        self.assertEqual(info["local_ip"], "8.8.4.4")
        self.assertEqual(info["is_private"], "No")

    def test_uses_udp_socket_with_timeout(self, mock_socket, mock_hostname):
        sock = fake_socket(mock_socket, "192.168.1.10")

        netconfig.get_local_info()

        mock_socket.assert_called_once_with(socket.AF_INET, socket.SOCK_DGRAM)
        sock.settimeout.assert_called_once_with(2)
        sock.connect.assert_called_once_with(("8.8.8.8", 80))

    def test_socket_error(self, mock_socket, mock_hostname):
        sock = mock_socket.return_value
        sock.connect.side_effect = OSError("Network is unreachable")

        info = netconfig.get_local_info()

        # The hostname doesn't need the network, so it still works.
        self.assertEqual(info, {
            "hostname": "lab-pc",
            "local_ip": "N/A",
            "is_private": "N/A",
        })

    def test_timeout(self, mock_socket, mock_hostname):
        mock_socket.return_value.connect.side_effect = socket.timeout

        info = netconfig.get_local_info()

        self.assertEqual(info["local_ip"], "N/A")
        self.assertEqual(info["is_private"], "N/A")

    def test_cannot_create_socket(self, mock_socket, mock_hostname):
        mock_socket.side_effect = OSError("no sockets available")

        info = netconfig.get_local_info()

        self.assertEqual(info["hostname"], "lab-pc")
        self.assertEqual(info["local_ip"], "N/A")
        self.assertEqual(info["is_private"], "N/A")

    def test_hostname_error(self, mock_socket, mock_hostname):
        fake_socket(mock_socket, "192.168.1.10")
        mock_hostname.side_effect = OSError("no hostname")

        info = netconfig.get_local_info()

        self.assertEqual(info["hostname"], "N/A")
        self.assertEqual(info["local_ip"], "192.168.1.10")
        self.assertEqual(info["is_private"], "Yes")

    def test_unspecified_ip_is_unknown(self, mock_socket, mock_hostname):
        fake_socket(mock_socket, "0.0.0.0")

        info = netconfig.get_local_info()

        self.assertEqual(info["local_ip"], "N/A")
        self.assertEqual(info["is_private"], "N/A")

    def test_socket_closed(self, mock_socket, mock_hostname):
        sock = fake_socket(mock_socket, "192.168.1.10")

        netconfig.get_local_info()

        sock.close.assert_called_once()

    def test_socket_closed_after_error(self, mock_socket, mock_hostname):
        sock = mock_socket.return_value
        sock.connect.side_effect = OSError("Network is unreachable")

        netconfig.get_local_info()

        sock.close.assert_called_once()

    def test_close_error_does_not_crash(self, mock_socket, mock_hostname):
        sock = fake_socket(mock_socket, "192.168.1.10")
        sock.close.side_effect = OSError("close failed")

        info = netconfig.get_local_info()

        self.assertEqual(info["local_ip"], "192.168.1.10")

    def test_always_exactly_three_string_values(self, mock_socket, mock_hostname):
        sock = fake_socket(mock_socket, "192.168.1.10")
        results = [netconfig.get_local_info()]  # everything works

        sock.connect.side_effect = OSError
        mock_hostname.side_effect = OSError
        results.append(netconfig.get_local_info())  # everything fails

        for info in results:
            with self.subTest(info=info):
                self.assertEqual(set(info), EXPECTED_KEYS)
                for value in info.values():
                    self.assertIsInstance(value, str)


if __name__ == "__main__":
    unittest.main()