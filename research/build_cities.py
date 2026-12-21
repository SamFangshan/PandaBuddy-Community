"""Offline build from https://download.geonames.org/export/dump/cities15000.zip (CC BY 4.0)."""

import re
import sys
import zipfile
from pathlib import Path


def chinese(name):
    try:
        name.encode("gb2312")
    except UnicodeError:
        return False
    return bool(re.fullmatch("[一-龥]{2,9}", name))


def build(path):
    entries = {}
    with zipfile.ZipFile(path) as archive:
        info = archive.getinfo("cities15000.txt")
        if info.file_size > 128 * 1024 * 1024:
            raise ValueError("Unexpected size for the GeoNames cities extract")
        for raw in archive.open("cities15000.txt"):
            row = raw.decode().split("\t")
            if len(row) < 19:
                raise ValueError("Incomplete GeoNames row")
            if row[8] != "CN" or row[6] != "P":
                continue
            name, kind, pop = row[2], row[7], int(row[14])
            if kind not in ("PPLC", "PPLA", "PPLA2", "PPLA3") and pop < 100000:
                continue
            if not re.fullmatch("[A-Za-z][a-zA-Z' -]{3,30}", name):
                continue
            eligible = [
                x
                for x in row[3].split(",")
                if chinese(x) and not x.endswith(("区", "镇", "街道", "乡", "村"))
            ]
            if not eligible:
                continue
            cn = next((x[:-1] for x in eligible if x.endswith("市") and len(x) > 2), eligible[0])
            rank = (kind in ("PPLC", "PPLA"), kind == "PPLA2", pop)
            if cn not in entries or entries[cn][0] < rank:
                entries[cn] = (rank, name, row[4], row[5], row[0])
    rows = []
    for cn, (_rank, name, lat, lon, node) in sorted(
        entries.items(), key=lambda pair: pair[1][0], reverse=True
    ):
        rows.append("\t".join((cn, name, lat, lon, node)))
    if len(rows) < 400:
        raise ValueError("Dataset unexpectedly small")
    return "\n".join(rows) + "\n"


if __name__ == "__main__":
    data = build(sys.argv[1])
    Path(sys.argv[2]).write_text(data)
