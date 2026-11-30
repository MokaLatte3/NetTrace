# Tests for ip_info.py. requests.get is mocked everywhere so these never
# touch the internet.

import os
import sys
import unittest
from unittest.mock import MagicMock, patch

import requests

# so "import ip_info" works even when the tests are run from inside tests/
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import ip_info  # noqa: E402

KEYS = {"city", "region", "country", "isp", "asn"}
ALL_NA = {"city": "N/A", "region": "N/A", "country": "N/A", "isp": "N/A", "asn": "N/A"}

PRIMARY = "http://ip-api.com/json/8.8.8.8?fields=status,message,city,regionName,country,isp,as"
BACKUP = "https://ipapi.co/8.8.8.8/json/"

# what a good reply from each API looks like
IP_API_OK = {
    "status": "success",
    "city": "Imus",
    "regionName": "Cavite",
    "country": "Philippines",
    "isp": "Globe Telecom",
    "as": "AS9829 Globe Telecom Inc.",
}
IPAPI_CO_OK = {
    "city": "Manila",
    "region": "Metro Manila",
    "country_name": "Philippines",
    "org": "Example Telecom",
    "asn": "AS12345",
}
IPAPI_CO_RESULT = {
    "city": "Manila",
    "region": "Metro Manila",
    "country": "Philippines",
    "isp": "Example Telecom",
    "asn": "AS12345",
}


def fake_response(status=200, json_data=None, bad_json=False):
    # pretend to be the response object that requests.get would give back
    response = MagicMock()
    response.status_code = status
    if bad_json:
        response.json.side_effect = ValueError("not json")
    else:
        response.json.return_value = json_data
    return response


class TestPrimaryApi(unittest.TestCase):

    @patch("ip_info.requests.get")
    def test_full_success(self, mock_get):
        mock_get.return_value = fake_response(json_data=IP_API_OK)

        result = ip_info.get_metadata("8.8.8.8")

        self.assertEqual(result, {
            "city": "Imus",
            "region": "Cavite",
            "country": "Philippines",
            "isp": "Globe Telecom",
            "asn": "AS9829",
        })
        # it worked, so the backup should never be called
        mock_get.assert_called_once_with(PRIMARY, timeout=5)

    @patch("ip_info.requests.get")
    def test_asn_keeps_only_the_number(self, mock_get):
        # "AS9829 Globe Telecom Inc." should become "AS9829" like ipapi.co gives
        mock_get.return_value = fake_response(json_data=IP_API_OK)
        self.assertEqual(ip_info.get_metadata("8.8.8.8")["asn"], "AS9829")

    @patch("ip_info.requests.get")
    def test_partially_missing_fields(self, mock_get):
        # city is missing, region is empty, isp is null, as is missing
        mock_get.return_value = fake_response(json_data={
            "status": "success",
            "regionName": "",
            "country": "Philippines",
            "isp": None,
        })

        result = ip_info.get_metadata("8.8.8.8")

        self.assertEqual(set(result), KEYS)
        self.assertEqual(result["city"], "N/A")
        self.assertEqual(result["region"], "N/A")
        self.assertEqual(result["isp"], "N/A")
        self.assertEqual(result["asn"], "N/A")
        self.assertEqual(result["country"], "Philippines")
        # some fields missing still counts as working, no backup call
        self.assertEqual(mock_get.call_count, 1)


class TestFallback(unittest.TestCase):
    # in all of these ip-api fails in some way, so ipapi.co should be used

    @patch("ip_info.requests.get")
    def test_status_fail_uses_backup(self, mock_get):
        # ip-api says 200 but "fail", like when you look up a private IP
        mock_get.side_effect = [
            fake_response(json_data={"status": "fail", "message": "private range"}),
            fake_response(json_data=IPAPI_CO_OK),
        ]

        self.assertEqual(ip_info.get_metadata("8.8.8.8"), IPAPI_CO_RESULT)
        self.assertEqual(mock_get.call_count, 2)
        mock_get.assert_called_with(BACKUP, timeout=5)

    @patch("ip_info.requests.get")
    def test_rate_limit_uses_backup(self, mock_get):
        mock_get.side_effect = [fake_response(status=429), fake_response(json_data=IPAPI_CO_OK)]
        self.assertEqual(ip_info.get_metadata("8.8.8.8"), IPAPI_CO_RESULT)

    @patch("ip_info.requests.get")
    def test_timeout_uses_backup(self, mock_get):
        mock_get.side_effect = [requests.exceptions.Timeout(), fake_response(json_data=IPAPI_CO_OK)]
        self.assertEqual(ip_info.get_metadata("8.8.8.8"), IPAPI_CO_RESULT)

    @patch("ip_info.requests.get")
    def test_bad_json_uses_backup(self, mock_get):
        mock_get.side_effect = [fake_response(bad_json=True), fake_response(json_data=IPAPI_CO_OK)]
        self.assertEqual(ip_info.get_metadata("8.8.8.8"), IPAPI_CO_RESULT)

    @patch("ip_info.requests.get")
    def test_backup_missing_fields(self, mock_get):
        # city is missing, region is empty, org is null
        mock_get.side_effect = [
            fake_response(status=500),
            fake_response(json_data={
                "region": "",
                "country_name": "Philippines",
                "org": None,
                "asn": "AS12345",
            }),
        ]

        result = ip_info.get_metadata("8.8.8.8")

        self.assertEqual(set(result), KEYS)
        self.assertEqual(result["city"], "N/A")
        self.assertEqual(result["region"], "N/A")
        self.assertEqual(result["isp"], "N/A")
        self.assertEqual(result["country"], "Philippines")
        self.assertEqual(result["asn"], "AS12345")


class TestBothFail(unittest.TestCase):

    @patch("ip_info.requests.get")
    def test_no_internet(self, mock_get):
        mock_get.side_effect = requests.exceptions.ConnectionError()

        self.assertEqual(ip_info.get_metadata("8.8.8.8"), ALL_NA)
        # it should have tried both before giving up
        self.assertEqual(mock_get.call_count, 2)

    @patch("ip_info.requests.get")
    def test_both_rate_limited(self, mock_get):
        mock_get.return_value = fake_response(status=429)
        self.assertEqual(ip_info.get_metadata("8.8.8.8"), ALL_NA)

    @patch("ip_info.requests.get")
    def test_backup_error_true_in_body(self, mock_get):
        # status is 200 but the body says error, should still be all N/A
        mock_get.side_effect = [
            fake_response(status=500),
            fake_response(json_data={"error": True, "reason": "RateLimited", "city": "Manila"}),
        ]
        self.assertEqual(ip_info.get_metadata("8.8.8.8"), ALL_NA)

    @patch("ip_info.requests.get")
    def test_wrong_json_shape(self, mock_get):
        # valid json but a list instead of a dict
        mock_get.return_value = fake_response(json_data=["not", "a", "dict"])
        self.assertEqual(ip_info.get_metadata("8.8.8.8"), ALL_NA)

    @patch("ip_info.requests.get")
    def test_weird_error_doesnt_crash(self, mock_get):
        mock_get.side_effect = RuntimeError("something unexpected")
        self.assertEqual(ip_info.get_metadata("8.8.8.8"), ALL_NA)


class TestNoIp(unittest.TestCase):

    @patch("ip_info.requests.get")
    def test_ip_none_skips_api(self, mock_get):
        self.assertEqual(ip_info.get_metadata(None), ALL_NA)
        mock_get.assert_not_called()

    @patch("ip_info.requests.get")
    def test_ip_empty_skips_api(self, mock_get):
        self.assertEqual(ip_info.get_metadata(""), ALL_NA)
        self.assertEqual(ip_info.get_metadata("   "), ALL_NA)
        mock_get.assert_not_called()


if __name__ == "__main__":
    unittest.main()
