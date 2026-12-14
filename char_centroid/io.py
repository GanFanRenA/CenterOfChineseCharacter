"""Atomic file writing and CSV/JSON helpers."""
from __future__ import annotations

import csv
import json
import os
import pathlib
import tempfile


def atomic_write(path: pathlib.Path, encoding: str, newline, writer) -> None:
    path = pathlib.Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=str(path.parent), prefix=path.name + ".", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding=encoding, newline=newline) as fh:
            writer(fh)
        os.replace(tmp, path)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def write_csv(path: pathlib.Path, header, rows, format_row) -> None:
    def writer(fh):
        w = csv.writer(fh)
        w.writerow(header)
        for row in rows:
            w.writerow(format_row(row))

    atomic_write(path, "utf-8-sig", "", writer)


def write_json(path: pathlib.Path, obj) -> None:
    def writer(fh):
        json.dump(obj, fh, ensure_ascii=False, indent=2)
        fh.write("\n")

    atomic_write(path, "utf-8", None, writer)


def read_json(path: pathlib.Path):
    with open(path, "r", encoding="utf-8") as fh:
        return json.load(fh)
