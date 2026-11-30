import json
import sys
import unittest
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from unittest.mock import Mock, patch

import nettrace

FAKE_META = {"city": "Manila", "region": "NCR", "country": "Philippines",
             "isp": "Test ISP", "asn": "AS0000"}


@patch("nettrace.formatter.show")
@patch("nettrace.ip_info.get_metadata", return_value=FAKE_META)
@patch("nettrace.detection.get_public_ip")
class TestMain(unittest.TestCase):

    def test_both_ips_found(self, mock_ip, mock_meta, mock_show):
        mock_ip.side_effect = lambda v: "203.0.113.5" if v == 4 else "2001:db8::1"
        self.assertEqual(nettrace.main([]), 0)
        mock_meta.assert_called_once_with("203.0.113.5")
        mock_show.assert_called_once_with("203.0.113.5", "2001:db8::1", FAKE_META)

    def test_ipv6_only_uses_ipv6_for_metadata(self, mock_ip, mock_meta, mock_show):
        mock_ip.side_effect = lambda v: None if v == 4 else "2001:db8::1"
        self.assertEqual(nettrace.main([]), 0)
        mock_meta.assert_called_once_with("2001:db8::1")

    def test_no_ips_returns_1(self, mock_ip, mock_meta, mock_show):
        mock_ip.return_value = None
        self.assertEqual(nettrace.main([]), 1)
        mock_meta.assert_not_called()
        mock_show.assert_called_once_with(None, None, None)

    def test_help_exits_cleanly(self, mock_ip, mock_meta, mock_show):
        with self.assertRaises(SystemExit) as ctx:
            nettrace.main(["--help"])
        self.assertEqual(ctx.exception.code, 0)

    def test_version_flags(self, mock_ip, mock_meta, mock_show):
        for version, ip in [(4, "1.1.1.1"), (6, "2001:db8::1")]:
            with self.subTest(version=version):
                mock_ip.reset_mock()
                mock_ip.return_value = ip
                self.assertEqual(nettrace.main([f"--ipv{version}"]), 0)
                mock_ip.assert_called_once_with(version)

    def test_invalid_arguments(self, mock_ip, mock_meta, mock_show):
        for argv in [
            ["--target", "example.com"],
            ["--ipv4", "--ipv6"],
            ["--ping", "not-an-ip"],
            ["--ping", "1.1.1.1", "--port", "0"],
            ["--ping", "1.1.1.1", "--port", "70000"],
            ["--ping", "1.1.1.1", "--port", "abc"],
            ["--port", "443"],  # --port without --ping
        ]:
            with self.subTest(argv=argv), redirect_stderr(StringIO()):
                with self.assertRaises(SystemExit) as ctx:
                    nettrace.main(argv)
                self.assertEqual(ctx.exception.code, 2)
        mock_ip.assert_not_called()
        mock_meta.assert_not_called()
        mock_show.assert_not_called()

    def test_target_skips_detection(self, mock_ip, mock_meta, mock_show):
        self.assertEqual(nettrace.main(["--target", "2001:db8::1"]), 0)
        mock_ip.assert_not_called()
        mock_meta.assert_called_once_with("2001:db8::1")
        mock_show.assert_called_once_with(None, "2001:db8::1", FAKE_META)

    @patch("nettrace.formatter.show_section", create=True)
    def test_local_and_ping_sections(self, mock_section, mock_ip, mock_meta, mock_show):
        local = Mock()
        local.get_local_info.return_value = {
            "hostname": "test-host", "local_ip": "192.168.1.10", "is_private": "Yes",
        }
        latency = Mock()
        latency.measure_latency.return_value = 0.0
        with patch.dict(sys.modules, {"netconfig": local, "latency": latency}):
            self.assertEqual(nettrace.main(["--target", "1.1.1.1", "--local", "--ping"]), 0)
        local.get_local_info.assert_called_once_with()
        # plain --ping should still use the default 8.8.8.8:53
        latency.measure_latency.assert_called_once_with(host="8.8.8.8", port=53)
        self.assertEqual(mock_section.call_count, 2)
        mock_section.assert_any_call("Local Network", local.get_local_info.return_value)
        mock_section.assert_any_call("Latency", {
            "Target": "8.8.8.8:53", "Average latency": "0.0 ms",
        })

    @patch("nettrace.formatter.show_section", create=True)
    def test_ping_custom_target_and_port(self, mock_section, mock_ip, mock_meta, mock_show):
        latency = Mock()
        latency.measure_latency.return_value = 12.3
        with patch.dict(sys.modules, {"latency": latency}):
            self.assertEqual(nettrace.main(["--target", "1.1.1.1", "--ping", "1.1.1.1", "--port", "443"]), 0)
        latency.measure_latency.assert_called_once_with(host="1.1.1.1", port=443)
        mock_section.assert_called_once_with("Latency", {
            "Target": "1.1.1.1:443", "Average latency": "12.3 ms",
        })

    @patch("nettrace.formatter.show_section", create=True)
    def test_ping_ipv6_target_uses_brackets(self, mock_section, mock_ip, mock_meta, mock_show):
        latency = Mock()
        latency.measure_latency.return_value = None
        with patch.dict(sys.modules, {"latency": latency}):
            nettrace.main(["--target", "1.1.1.1", "--ping", "2001:4860:4860::8888"])
        latency.measure_latency.assert_called_once_with(host="2001:4860:4860::8888", port=53)
        # unreachable target: the latency row shows None, which the formatter turns into N/A
        mock_section.assert_called_once_with("Latency", {
            "Target": "[2001:4860:4860::8888]:53", "Average latency": None,
        })

    def test_ping_target_in_json(self, mock_ip, mock_meta, mock_show):
        latency = Mock()
        latency.measure_latency.return_value = 25.0
        with patch.dict(sys.modules, {"latency": latency}), redirect_stdout(StringIO()) as stdout:
            nettrace.main(["--target", "1.1.1.1", "--ping", "9.9.9.9", "--json"])
        latency.measure_latency.assert_called_once_with(host="9.9.9.9", port=53)
        self.assertEqual(json.loads(stdout.getvalue())["latency_ms"], 25.0)

    def test_json_contract(self, mock_ip, mock_meta, mock_show):
        mock_meta.return_value = {"city": "Manila", "asn": "N/A"}
        with redirect_stdout(StringIO()) as stdout:
            self.assertEqual(nettrace.main(["--target", "1.1.1.1", "--json"]), 0)
        self.assertEqual(json.loads(stdout.getvalue()), {
            "ipv4": "1.1.1.1", "ipv6": None, "city": "Manila", "region": None,
            "country": None, "isp": None, "asn": None,
        })
        mock_show.assert_not_called()

    def test_export_formats_and_status(self, mock_ip, mock_meta, mock_show):
        for path, fmt, saved in [("result.csv", "csv", True), ("result.json", "json", False)]:
            with self.subTest(fmt=fmt):
                exporter = Mock()
                exporter.export.return_value = saved
                with (
                    patch.dict(sys.modules, {"exporter": exporter}),
                    redirect_stdout(StringIO()) as stdout,
                    redirect_stderr(StringIO()) as stderr,
                ):
                    status = nettrace.main(["--target", "1.1.1.1", "--json", "--export", path])
                expected = {"ipv4": "1.1.1.1", "ipv6": None, **FAKE_META}
                self.assertEqual(json.loads(stdout.getvalue()), expected)
                exporter.export.assert_called_once_with(expected, path, fmt)
                self.assertEqual(status, 0 if saved else 1)
                self.assertEqual(stderr.getvalue().strip(), ("Saved to " if saved else "Could not save ") + path)


if __name__ == "__main__":
    unittest.main()
