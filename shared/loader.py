"""Read a .csv or .xlsx file into a list of clean dicts."""
import csv
import datetime as dt
import re
from pathlib import Path


def _header(name):
    """'  Event Name ' -> 'event_name'. Empty/None -> ''."""
    if name is None:
        return ""
    return re.sub(r"\s+", "_", str(name).strip().lower())


def _cell(value):
    """Normalise one cell value."""
    if value is None:
        return None
    if isinstance(value, str):
        value = value.strip()
        return value or None
    if isinstance(value, bool):
        return value
    if isinstance(value, float) and value.is_integer():
        return int(value)
    if isinstance(value, dt.datetime):  # check before date: datetime is a subclass of date
        if value.time() == dt.time(0, 0):
            return value.strftime("%Y-%m-%d")
        return value.strftime("%Y-%m-%d %H:%M")
    if isinstance(value, dt.date):
        return value.strftime("%Y-%m-%d")
    if isinstance(value, dt.time):
        return value.strftime("%H:%M")
    return value


def _clean_row(pairs):
    """Build a dict from (header, value) pairs, dropping empty headers. None if the row is empty."""
    row = {}
    for key, value in pairs:
        key = _header(key)
        if key:
            row[key] = _cell(value)
    if all(v is None for v in row.values()):
        return None
    return row


def read_table(path, sheet=None):
    """Rows of a .csv or .xlsx file as dicts with normalised headers and cleaned cells.

    .xlsx: uses `sheet` if given, else the first sheet; the first row is the header.
    """
    path = Path(path)
    ext = path.suffix.lower()
    rows = []

    if ext == ".csv":
        with open(path, encoding="utf-8-sig", newline="") as f:
            for raw in csv.DictReader(f):
                # key None = extra cells beyond the header row; ignore them
                row = _clean_row((k, v) for k, v in raw.items() if k is not None)
                if row is not None:
                    rows.append(row)
        return rows

    if ext == ".xlsx":
        import openpyxl

        wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
        try:
            if sheet is not None:
                if sheet not in wb.sheetnames:
                    raise ValueError(f"{path.name}: sheet {sheet!r} not found (have {wb.sheetnames})")
                ws = wb[sheet]
            else:
                ws = wb.worksheets[0]
            values = ws.iter_rows(values_only=True)
            headers = next(values, ())
            for cells in values:
                row = _clean_row(zip(headers, cells))
                if row is not None:
                    rows.append(row)
        finally:
            wb.close()
        return rows

    raise ValueError(f"{path.name}: unsupported file type {ext or '(none)'} – use .csv or .xlsx")
