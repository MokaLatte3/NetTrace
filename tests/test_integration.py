import json
import unittest
from contextlib import redirect_stderr, redirect_stdout
from importlib.util import find_spec
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch, MagicMock

import requests

import nettrace


def fake_response(data):
    response = MagicMock()
    response.status_code = 200
    response.json.return_value = data
    return response


def fake_internet(url, timeout=None):
    # pretend to be ipify and ipapi.co; no IPv6 on this "network"
    if "api6.ipify" in url:
        raise requests.exceptions.ConnectionError()
    if "ipify" in url:
        return fake_response({"ip": "203.0.113.5"})
    if "ip-api.com" in url:
        return fake_response({"status": "success", "city": "Manila", "regionName": "NCR",
                              "country": "Philippines", "isp": "Test ISP", "as": "AS0000"})
    if "ipapi.co" in url:
        return fake_response({"city": "Manila", "region": "NCR",
                              "country_name": "Philippines",
                              "org": "Test ISP", "asn": "AS0000"})
    raise AssertionError("unexpected URL: " + url)


class TestIntegration(unittest.TestCase):
    # only the internet is fake: detection, ip_info and formatter are the real code

    @patch("requests.get", side_effect=fake_internet)
    def test_full_run_with_real_modules(self, mock_get):
        with patch("formatter.Console") as mock_console_class:
            exit_code = nettrace.main([])
        self.assertEqual(exit_code, 0)
        mock_console_class.return_value.print.assert_called_once()

    @patch("requests.get", side_effect=requests.exceptions.ConnectionError())
    def test_no_internet_does_not_crash(self, mock_get):
        with patch("formatter.Console"):
            self.assertEqual(nettrace.main([]), 1)

    @unittest.skipUnless(
        all(find_spec(name) for name in ("exporter", "latency", "netconfig"))
        and hasattr(nettrace.formatter, "show_section"),
        "Requires the team's Activity 4 modules",
    )
    def test_activity_4_with_real_modules(self):
        udp = MagicMock()
        udp.__enter__.return_value = udp
        udp.getsockname.return_value = ("192.168.1.10", 12345)
        tcp = MagicMock()
        tcp.__enter__.return_value = tcp
        with (
            TemporaryDirectory() as directory,
            patch("requests.get", side_effect=fake_internet),
            patch("socket.gethostname", return_value="test-host"),
            patch("socket.socket", return_value=udp),
            patch("socket.create_connection", return_value=tcp),
            redirect_stdout(StringIO()) as stdout,
            redirect_stderr(StringIO()),
        ):
            path = Path(directory) / "result.json"
            status = nettrace.main(["--local", "--ping", "--json", "--export", str(path)])
            self.assertEqual(status, 0)
            result = json.loads(stdout.getvalue())
            self.assertEqual(json.loads(path.read_text(encoding="utf-8")), result)
        latency_ms = result.pop("latency_ms")
        self.assertIsInstance(latency_ms, float)
        self.assertGreaterEqual(latency_ms, 0)
        self.assertEqual(result, {
            "ipv4": "203.0.113.5", "ipv6": None, "city": "Manila", "region": "NCR",
            "country": "Philippines", "isp": "Test ISP", "asn": "AS0000",
            "hostname": "test-host", "local_ip": "192.168.1.10", "is_private": "Yes",
        })


if __name__ == "__main__":
    unittest.main()
