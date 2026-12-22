import json
import os
import subprocess
import sys
from pathlib import Path


def compare(tmp_path, old, new, *args):
    baseline = tmp_path / "old.log"
    current = tmp_path / "new.log"
    baseline.write_text(old, encoding="utf-8")
    current.write_text(new, encoding="utf-8")
    return subprocess.run(
        [sys.executable, "-m", "buildlens", "compare", str(baseline), str(current), *args],
        capture_output=True,
        env={**os.environ, "PYTHONPATH": str(Path(__file__).resolve().parents[1] / "src")},
        text=True,
        check=False,
    )


def test_compare_groups_exact_matches_and_keeps_current_line_numbers(tmp_path):
    result = compare(
        tmp_path,
        "2026-12-20T01:01:01Z ModuleNotFoundError: No module named 'demo'\n"
        "error NETSDK1045: a target\n",
        "start\n2026-12-20T01:02:01Z ModuleNotFoundError: No module named 'demo'\n"
        "ERROR: No matching distribution found for demo\n",
        "--format",
        "json",
    )
    assert result.returncode == 0, result.stderr
    data = json.loads(result.stdout)
    assert data["schema_version"] == "compare-1.0"
    assert [d["category"] for d in data["new"]] == ["PIP_DEPENDENCY"]
    assert [d["category"] for d in data["recurring"]] == ["PYTHON_MODULE"]
    assert data["recurring"][0]["evidence"][0]["line"] == 2
    assert [d["category"] for d in data["not_observed"]] == ["DOTNET_SDK"]


def test_unrecognized_log_does_not_imply_new_or_resolved(tmp_path):
    result = compare(
        tmp_path,
        "unknown failure\n",
        "error NETSDK1045: a target\n",
        "--format",
        "json",
    )
    assert result.returncode == 1
    data = json.loads(result.stdout)
    assert not data["comparable"]
    assert data["new"] == data["not_observed"] == []
    assert data["current"]["diagnoses"][0]["category"] == "DOTNET_SDK"


def test_markdown_does_not_activate_markup(tmp_path):
    result = compare(
        tmp_path,
        "error NETSDK1045: a target\n",
        "error NETSDK1045: [link](https://example.test) <script>\n",
        "--format",
        "markdown",
    )
    assert result.returncode == 0
    assert "<script>" not in result.stdout
    assert "[link](" not in result.stdout
    assert "New" in result.stdout


def test_compare_preserves_bounded_input_contract(tmp_path):
    bad = tmp_path / "missing.log"
    probe = subprocess.run(
        [sys.executable, "-m", "buildlens", "compare", str(bad), str(bad), "--format", "json"],
        text=True,
        capture_output=True,
        env={**os.environ, "PYTHONPATH": str(Path(__file__).resolve().parents[1] / "src")},
        check=False,
    )
    assert probe.returncode == 2
    assert "error" in json.loads(probe.stdout)


def test_compare_with_partial_decode_keeps_diagnoses_but_makes_no_claims(tmp_path):
    baseline = tmp_path / "old.log"
    current = tmp_path / "new.log"
    baseline.write_bytes(b"error NETSDK1045: old\n\xff\n")
    current.write_text("error NETSDK1045: new\n", encoding="utf-8")
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "buildlens",
            "compare",
            str(baseline),
            str(current),
            "--format",
            "json",
        ],
        capture_output=True,
        env={**os.environ, "PYTHONPATH": str(Path(__file__).resolve().parents[1] / "src")},
        text=True,
        check=False,
    )
    assert result.returncode == 1
    data = json.loads(result.stdout)
    assert data["baseline"]["warnings"]
    assert data["new"] == data["not_observed"] == []


def test_report_does_not_leak_synthetic_secret(tmp_path):
    result = compare(
        tmp_path,
        "error NETSDK1045: old target\n",
        "error NETSDK1045: new target token=demo-secret-do-not-show\n",
        "--format",
        "json",
    )
    assert result.returncode == 0
    assert "demo-secret-do-not-show" not in result.stdout
    assert json.loads(result.stdout)["new"]
