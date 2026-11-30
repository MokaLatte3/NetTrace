
import csv
import json


def export(data, path, fmt="json"):
    try:
        # Choosing the export format based on user input. Default is JSON, but CSV is also supported.
        if fmt == "json":
            # UTF-8 ensures exported data supports different characters.
            with open(path, "w", encoding="utf-8") as file:
                # Indents makes JSON files easier to read
                json.dump(data, file, indent=2)

        elif fmt == "csv":
            # newline = "" prevents extra blank lines in CSV files on Windows.
            with open(path, "w", newline="", encoding="utf-8") as file:
                writer = csv.writer(file)
                # Consistency in column names for exported records
                writer.writerow(["field", "value"])

                # Storing each dictionary entry as individual CSV Rows.
                for key, value in data.items():
                    writer.writerow([key, "N/A" if value is None else value])

        else:
            # Rejecting unsupported formats without attempting file creation.
            return False
        # Indication of successful export operation to the calling function.
        return True

    except Exception:
        # Preventing file and permission errors from interrupting the application.
        return False
