"""Contract tests for the opt-in CI wrapper (POSIX shell)."""

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
from test_buildlens import ROOT

BASH = shutil.which("bash")


@pytest.mark.skipif(not BASH or os.name == "nt", reason="requires POSIX Bash")
@pytest.mark.parametrize(
    ("code", "category"),
    [(0, None), (17, "PIP_DEPENDENCY"), (18, "UNKNOWN")],
)
def test_wrapper_keeps_build_exit_and_discards_raw_log(tmp_path, code, category):
    directory = tmp_path / "report"
    payload = (
        "ERROR: No matching distribution found for demo token=fixture-secret"
        if code != 18
        else "Unrecognized synthetic failure"
    )
    result = subprocess.run(
        [
            BASH,
            str(ROOT / "tools/ci-triage.sh"),
            str(directory),
            "--",
            sys.executable,
            "-c",
            f"import sys; print({payload!r}); sys.exit({code})",
        ],
        capture_output=True,
        env=dict(os.environ, PYTHONPATH=str(ROOT / "src"), BUILDLENS_PYTHON=sys.executable),
        check=False,
        timeout=15,
    )
    assert result.returncode == code
    assert b"fixture-secret" not in result.stdout + result.stderr
    assert not list(directory.glob("*.log"))
    report = directory / "buildlens.json"
    if category is None:
        assert not report.exists()
    else:
        assert json.loads(report.read_text())["diagnoses"][0]["category"] == category
        assert "fixture-secret" not in report.read_text()


@pytest.mark.skipif(not BASH or os.name == "nt", reason="requires POSIX Bash")
def test_wrapper_keeps_failure_when_analyzer_cannot_start(tmp_path: Path):
    result = subprocess.run(
        [
            BASH,
            str(ROOT / "tools/ci-triage.sh"),
            str(tmp_path),
            "--",
            sys.executable,
            "-c",
            "raise SystemExit(23)",
        ],
        capture_output=True,
        env=dict(os.environ, BUILDLENS_PYTHON=str(tmp_path / "missing")),
        check=False,
        timeout=15,
    )
    assert result.returncode == 23
    assert not list(tmp_path.iterdir())
