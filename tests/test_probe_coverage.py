"""Reject shortened runs and corrupted evidence, including equal-size substitutions."""

import runpy
import sqlite3
from pathlib import Path

import pytest


def test_soak_coverage_and_reconciliation(tmp_path):
    probe = runpy.run_path(str(Path(__file__).parents[1] / "scripts/soak_test.py"))
    qualifies = probe["qualifies"]
    assert qualifies(43200, 43201, 700, 35)
    assert not qualifies(43200, 43201, 1, 1)
    assert not qualifies(43200, 43199, 700, 35)
    assert not qualifies(60, 43201, 700, 35)
    assert not qualifies(43200, 43201, 700, 0)
    db = sqlite3.connect(tmp_path / "collector.db")
    try:
        db.execute("CREATE TABLE fip_records(seq INTEGER PRIMARY KEY,record_id TEXT)")
        db.executemany("INSERT INTO fip_records VALUES (?,?)", [(1, "a"), (2, "b")])
        db.commit()
        probe["audit"](tmp_path, ["a", "b"])
        for mutated in (["b", "a"], ["a", "a"], ["a"], ["a", "c"]):
            with pytest.raises(RuntimeError, match="receipts"):
                probe["audit"](tmp_path, mutated)
    finally:
        db.close()
