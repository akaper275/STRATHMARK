"""Regression tests for import_legacy.py workbook validation and dry-run CLI."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pandas as pd
import pytest

import import_legacy

_REPO_ROOT = Path(__file__).resolve().parent.parent
_WORKBOOK = _REPO_ROOT / "woodchopping_clean.xlsx"


def _write_workbook(
    path: Path,
    *,
    wood: pd.DataFrame,
    competitor: pd.DataFrame,
    results: pd.DataFrame,
) -> Path:
    with pd.ExcelWriter(path, engine="openpyxl") as writer:
        wood.to_excel(writer, sheet_name="Wood", index=False)
        competitor.to_excel(writer, sheet_name="Competitor", index=False)
        results.to_excel(writer, sheet_name="Results", index=False)
    return path


def test_load_and_validate_workbook_aliases_woodchopping_clean_columns(tmp_path: Path) -> None:
    workbook = _write_workbook(
        tmp_path / "sample.xlsx",
        wood=pd.DataFrame(
            {
                "species": ["eastern white pine"],
                "speciesID": ["S01"],
                "janka_hard": [380],
            }
        ),
        competitor=pd.DataFrame({"CompetitorID": ["C001"], "Name": ["Competitor C001"]}),
        results=pd.DataFrame(
            {
                "CompetitorID": ["C001", "C001", "C001"],
                "Event": ["SB", "UH", "SB"],
                "Time (seconds)": [25.5, "bad", -1.0],
                "Size (mm)": [300, 325, 300],
                "Species Code": ["S01", "S01", "S01"],
                "Date (optional)": ["2024-06-15", "2024-06-16", "2024-06-17"],
            }
        ),
    )

    wood_df, competitor_df, results_df, warnings = import_legacy.load_and_validate_workbook(
        str(workbook)
    )

    assert "species_id" in wood_df.columns
    assert "result_date" in results_df.columns
    assert "time_s" in results_df.columns
    assert "size_mm" in results_df.columns
    assert len(results_df) == 1
    assert results_df["time_s"].iloc[0] == pytest.approx(25.5)
    assert pd.api.types.is_datetime64_any_dtype(results_df["result_date"])
    assert any("dropped 2 rows" in w for w in warnings)
    assert import_legacy.check_referential_integrity(wood_df, competitor_df, results_df) == []


def test_load_and_validate_workbook_without_time_s_avoids_indexing_error(tmp_path: Path) -> None:
    workbook = _write_workbook(
        tmp_path / "missing_time.xlsx",
        wood=pd.DataFrame({"species": ["pine"], "speciesID": ["S01"], "janka_hard": [380]}),
        competitor=pd.DataFrame({"CompetitorID": ["C001", "C002"], "Name": ["A", "B"]}),
        results=pd.DataFrame(
            {
                "CompetitorID": ["C001", None],
                "Event": ["SB", "UH"],
                "Size (mm)": [300, 325],
                "Species Code": ["S01", "S01"],
            }
        ),
    )

    _, _, results_df, warnings = import_legacy.load_and_validate_workbook(str(workbook))
    assert len(results_df) == 1
    assert any("missing columns" in w for w in warnings)


def test_check_referential_integrity_prefers_speciesid_and_falls_back_to_species() -> None:
    competitor_df = pd.DataFrame({"competitor_id": ["C001"]})
    results_df = pd.DataFrame({"competitor_id": ["C001"], "species": ["S01"]})

    # Direct call with raw lowercased 'speciesid'
    wood_with_id = pd.DataFrame({"species": ["eastern white pine"], "speciesid": ["S01"]})
    assert import_legacy.check_referential_integrity(wood_with_id, competitor_df, results_df) == []

    # Fallback to 'species' when neither species_id nor speciesid is present
    wood_without_id = pd.DataFrame({"species": ["S01"]})
    assert (
        import_legacy.check_referential_integrity(wood_without_id, competitor_df, results_df) == []
    )

    # Orphaned species code detected against speciesid
    wood_other_id = pd.DataFrame({"species": ["S01"], "speciesid": ["S02"]})
    issues = import_legacy.check_referential_integrity(wood_other_id, competitor_df, results_df)
    assert len(issues) == 1
    assert issues[0]["type"] == "orphaned_species"


@pytest.mark.skipif(not _WORKBOOK.exists(), reason="woodchopping_clean.xlsx not present")
def test_import_legacy_dry_run_exits_zero_on_woodchopping_clean() -> None:
    completed = subprocess.run(
        [sys.executable, str(_REPO_ROOT / "import_legacy.py"), str(_WORKBOOK), "--dry-run"],
        cwd=_REPO_ROOT,
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    assert completed.returncode == 0, completed.stdout + completed.stderr
    assert "REFERENTIAL INTEGRITY ISSUES" not in completed.stdout
    assert "DRY RUN complete" in completed.stderr


def test_load_and_validate_workbook_mixed_year_and_iso_dates_preserves_iso(
    tmp_path: Path,
) -> None:
    workbook = _write_workbook(
        tmp_path / "mixed_dates.xlsx",
        wood=pd.DataFrame({"species": ["pine"], "speciesID": ["S01"], "janka_hard": [380]}),
        competitor=pd.DataFrame({"CompetitorID": ["C001"], "Name": ["Competitor C001"]}),
        results=pd.DataFrame(
            {
                "CompetitorID": ["C001", "C001", "C001"],
                "Event": ["SB", "UH", "SB"],
                "Time (seconds)": [25.0, 30.0, 28.0],
                "Size (mm)": [300, 325, 300],
                "Species Code": ["S01", "S01", "S01"],
                "Date (optional)": ["2024", "2023-05-14", None],
            }
        ),
    )

    _, _, results_df, warnings = import_legacy.load_and_validate_workbook(str(workbook))

    assert results_df["result_date"].iloc[0] == pd.Timestamp("2024-01-01")
    assert results_df["result_date"].iloc[1] == pd.Timestamp("2023-05-14")
    assert pd.isna(results_df["result_date"].iloc[2])
    assert any("1 rows have unparseable dates" in w for w in warnings)
