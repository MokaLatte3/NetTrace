# ip_info.py
# Gets location and ISP info for an IP address. Tries ip-api.com first and
# uses ipapi.co as a backup if that doesn't work.

import requests

# ip-api's free plan only works over http, https needs a paid key.
# fields= asks only for what we use so the reply is smaller
PRIMARY_URL = "http://ip-api.com/json/{}?fields=status,message,city,regionName,country,isp,as"
BACKUP_URL = "https://ipapi.co/{}/json/"

TIMEOUT = 5


def _na_dict():
    # make a new dict every time so nobody edits a shared one by accident
    return {
        "city": "N/A",
        "region": "N/A",
        "country": "N/A",
        "isp": "N/A",
        "asn": "N/A",
    }


def _get_value(data, field):
    # the API sometimes skips a field or sends null / "", so fall back to N/A
    value = data.get(field)
    if value is None or str(value).strip() == "":
        return "N/A"
    return str(value).strip()


def _get_json(url):
    # returns the reply as a dict, or None if anything went wrong
    try:
        response = requests.get(url, timeout=TIMEOUT)

        # 429 means we got rate limited. Anything that isn't 200 counts as failed.
        if response.status_code != 200:
            return None

        data = response.json()
        if not isinstance(data, dict):
            return None
        return data

    except Exception:
        # timeout, no internet, bad JSON, whatever. returning None lets
        # get_metadata move on to the backup instead of crashing
        return None


def _from_ip_api(ip):
    data = _get_json(PRIMARY_URL.format(ip))

    # ip-api replies 200 even when it fails, it says so in "status" instead
    # (like "fail" for private IPs like 192.168.x.x)
    if data is None or data.get("status") != "success":
        return None

    # ip-api gives "as" like "AS9829 Globe Telecom", but ipapi.co only gives
    # "AS9829". keep just the number part so both APIs look the same in the table
    asn = _get_value(data, "as")
    if asn != "N/A":
        asn = asn.split()[0]

    return {
        "city": _get_value(data, "city"),
        "region": _get_value(data, "regionName"),
        "country": _get_value(data, "country"),
        "isp": _get_value(data, "isp"),
        "asn": asn,
    }


def _from_ipapi_co(ip):
    data = _get_json(BACKUP_URL.format(ip))

    # ipapi can reply 200 and still put "error": true in the body
    if data is None or data.get("error"):
        return None

    # ipapi's field names are different from ours (country_name, org)
    return {
        "city": _get_value(data, "city"),
        "region": _get_value(data, "region"),
        "country": _get_value(data, "country_name"),
        "isp": _get_value(data, "org"),
        "asn": _get_value(data, "asn"),
    }


def get_metadata(ip):
    # no IP = nothing to look up, and both free APIs have a request limit
    # so we don't waste a call
    if not ip or not str(ip).strip():
        return _na_dict()

    try:
        # only call the backup if the first one failed, so we don't use up
        # ipapi.co's daily limit for nothing
        result = _from_ip_api(ip)
        if result is None:
            result = _from_ipapi_co(ip)

        # both failed
        if result is None:
            return _na_dict()
        return result

    except Exception:
        # the helpers already catch their own errors, this is just in case.
        # the main program shouldn't crash because of this file
        return _na_dict()
