
import csv
import json
import os
import tempfile
import unittest

import exporter


class TestExporter(unittest.TestCase):

    def setUp(self):
        self.data = {
            "ipv4": "203.0.113.5",
            "ipv6": None,
            "city": "Manila",
            "latency_ms": 12.5
        }

    def test_json_export(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            path = os.path.join(temp_dir, "results.json")

            result = exporter.export(self.data, path, "json")

            self.assertTrue(result)

            with open(path, "r", encoding="utf-8") as file:
                saved_data = json.load(file)

            self.assertEqual(saved_data, self.data)

    def test_csv_export(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            path = os.path.join(temp_dir, "results.csv")

            result = exporter.export(self.data, path, "csv")

            self.assertTrue(result)

            with open(path, "r", newline="", encoding="utf-8") as file:
                rows = list(csv.reader(file))

            self.assertEqual(rows[0], ["field", "value"])
            self.assertEqual(rows[1:], [
                ["ipv4", "203.0.113.5"],
                ["ipv6", "N/A"],
                ["city", "Manila"],
                ["latency_ms", "12.5"]
            ])

    def test_unknown_format(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            path = os.path.join(temp_dir, "results.xml")

            result = exporter.export(self.data, path, "xml")

            self.assertFalse(result)

    def test_invalid_path(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            path = os.path.join(temp_dir, "missing", "results.json")

            result = exporter.export(self.data, path, "json")

            self.assertFalse(result)


if __name__ == "__main__":
    unittest.main()
