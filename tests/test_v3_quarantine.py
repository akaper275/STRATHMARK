"""Unit tests enforcing the V2 production vs. quarantined V3 package boundary."""

from __future__ import annotations

import os
import subprocess
import sys
import textwrap
from pathlib import Path


def test_top_level_strathmark_exports_exclude_v3_and_v3_exposes_quarantine_metadata(
    tmp_path: Path,
) -> None:
    env = os.environ.copy()
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    env["PYTHONPATH"] = str(Path.cwd())
    script = textwrap.dedent(
        """
        import sys

        import strathmark

        assert "v3" not in strathmark.__all__
        assert not any("v3" in name.lower() for name in strathmark.__all__)
        assert "strathmark.v3" not in sys.modules

        import strathmark.v3 as v3

        assert v3.__experimental__ is True
        assert v3.__promoted__ is False
        assert v3.__authority__ == "non_production_quarantined"
        assert v3.__all__ == ()
        assert "strathmark.v3.composition" not in sys.modules
        """
    )
    completed = subprocess.run(
        [sys.executable, "-c", script],
        cwd=tmp_path,
        env=env,
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    assert completed.returncode == 0, completed.stderr
    assert list(tmp_path.iterdir()) == []
