import os
import socket
import sys
import unittest
from unittest.mock import MagicMock, patch

# so "import latency" works even when the tests are run from inside tests/
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import latency  # noqa: E402


# note: we patch "latency.time" instead of "time.perf_counter" so only
# latency.py gets the fake clock. unittest uses perf_counter too and we don't
# want to mess with it.
class TestMeasureLatency(unittest.TestCase):

    @patch("latency.socket.create_connection")
    @patch("latency.time")
    def test_all_succeed(self, mock_time, mock_connect):
        # the clock is read twice per try (start and end), in seconds
        # tries take 10ms, 20ms and 30ms so the average is 20
        mock_time.perf_counter.side_effect = [0.0, 0.010, 1.0, 1.020, 2.0, 2.030]

        self.assertEqual(latency.measure_latency(), 20.0)
        self.assertEqual(mock_connect.call_count, 3)

    @patch("latency.socket.create_connection")
    @patch("latency.time")
    def test_default_arguments(self, mock_time, mock_connect):
        mock_time.perf_counter.side_effect = [0.0, 0.010]

        latency.measure_latency(count=1)

        # make sure we connect to google DNS and actually pass the timeout
        mock_connect.assert_called_once_with(("8.8.8.8", 53), timeout=2)

    @patch("latency.socket.create_connection")
    @patch("latency.time")
    def test_rounds_to_one_decimal(self, mock_time, mock_connect):
        # 12.3456ms and 15ms average to 13.6728, should become 13.7
        mock_time.perf_counter.side_effect = [0.0, 0.0123456, 1.0, 1.015]

        self.assertEqual(latency.measure_latency(count=2), 13.7)

    @patch("latency.socket.create_connection")
    @patch("latency.time")
    def test_some_fail(self, mock_time, mock_connect):
        # 2nd try gets refused. a failed try only reads the clock once
        mock_connect.side_effect = [MagicMock(), ConnectionRefusedError(), MagicMock()]
        mock_time.perf_counter.side_effect = [0.0, 0.010, 1.0, 2.0, 2.030]

        # only the 10ms and 30ms count, the failed one isn't treated as 0
        self.assertEqual(latency.measure_latency(), 20.0)

    @patch("latency.socket.create_connection")
    @patch("latency.time")
    def test_all_fail(self, mock_time, mock_connect):
        mock_connect.side_effect = OSError("network unreachable")
        mock_time.perf_counter.return_value = 0.0

        self.assertIsNone(latency.measure_latency())
        # it should still try all 3 times before giving up
        self.assertEqual(mock_connect.call_count, 3)

    @patch("latency.socket.create_connection")
    @patch("latency.time")
    def test_timeout(self, mock_time, mock_connect):
        mock_connect.side_effect = socket.timeout("timed out")
        mock_time.perf_counter.return_value = 0.0

        self.assertIsNone(latency.measure_latency())

    @patch("latency.socket.create_connection")
    @patch("latency.time")
    def test_timeout_then_success(self, mock_time, mock_connect):
        mock_connect.side_effect = [socket.timeout("timed out"), MagicMock()]
        mock_time.perf_counter.side_effect = [0.0, 1.0, 1.025]

        self.assertEqual(latency.measure_latency(count=2), 25.0)

    @patch("latency.socket.create_connection")
    def test_count_zero(self, mock_connect):
        self.assertIsNone(latency.measure_latency(count=0))
        self.assertIsNone(latency.measure_latency(count=-1))
        # shouldn't even try to connect
        mock_connect.assert_not_called()

    @patch("latency.socket.create_connection")
    @patch("latency.time")
    def test_socket_gets_closed(self, mock_time, mock_connect):
        sockets = [MagicMock(), MagicMock(), MagicMock()]
        mock_connect.side_effect = sockets
        mock_time.perf_counter.side_effect = [0.0, 0.010, 1.0, 1.010, 2.0, 2.010]

        latency.measure_latency()

        # every socket we opened should be closed, no leftovers
        for s in sockets:
            s.close.assert_called_once()

    @patch("latency.socket.create_connection")
    @patch("latency.time")
    def test_weird_error_doesnt_crash(self, mock_time, mock_connect):
        mock_connect.side_effect = RuntimeError("something unexpected")
        mock_time.perf_counter.return_value = 0.0

        self.assertIsNone(latency.measure_latency())

    def test_bad_count_type(self):
        # wrong type for count should give None, not an error
        self.assertIsNone(latency.measure_latency(count="3"))


if __name__ == "__main__":
    unittest.main()
