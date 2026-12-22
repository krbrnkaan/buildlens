"""Exercise BuildLens as a CI pipeline stage, with synthetic inputs only."""

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest
from test_buildlens import ROOT, run_cli


def pipe(payload: bytes) -> subprocess.CompletedProcess[bytes]:
    return subprocess.run(
        [sys.executable, "-m", "buildlens", "analyze", "-", "--format", "json"],
        input=payload,
        capture_output=True,
        env=dict(os.environ, PYTHONPATH=str(ROOT / "src")),
        check=False,
        timeout=15,
    )


def test_pipe_recognized_keeps_original_line_numbers_and_redacts():
    result = pipe(b"setup\r\nerror NETSDK1045: unsupported SDK token=pipe-secret\r\n")
    assert result.returncode == 0
    report = json.loads(result.stdout)
    assert report["source"] == "stdin"
    assert report["lines"] == 2
    assert report["diagnoses"][0]["evidence"][0]["line"] == 2
    assert b"pipe-secret" not in result.stdout + result.stderr


def test_pipe_unknown_preserves_exit_contract():
    result = pipe(b"BUILD FAILED\n")
    assert result.returncode == 1
    assert json.loads(result.stdout)["diagnoses"][0]["category"] == "UNKNOWN"


def test_pipe_enforces_same_size_limit():
    result = pipe(b"x" * (10 * 1024 * 1024 + 1))
    assert result.returncode == 2
    assert "10 MiB" in json.loads(result.stdout)["error"]


@pytest.mark.parametrize(
    "message",
    [
        "ERROR: Could not find a version that satisfies the requirement example==9001",
        "ERROR: No matching distribution found for example==9001",
    ],
)
def test_pip_resolution_diagnostics(tmp_path: Path, message: str):
    path = tmp_path / "build.log"
    path.write_text(f"Collecting packages\n{message}\n")
    result = run_cli("analyze", str(path), "--format", "json")
    assert result.returncode == 0
    (diagnosis,) = json.loads(result.stdout)["diagnoses"]
    assert diagnosis["category"] == "PIP_DEPENDENCY"
    assert diagnosis["evidence"][0]["line"] == 2


def test_pip_documentation_is_not_an_error(tmp_path: Path):
    path = tmp_path / "build.log"
    path.write_text("Hint: No matching distribution found for example is an example.")
    result = run_cli("analyze", str(path), "--format", "json")
    assert result.returncode == 1
    assert json.loads(result.stdout)["diagnoses"][0]["category"] == "UNKNOWN"
