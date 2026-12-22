"""Synthetic compiler output exercising the CLI and evidence line numbers."""

import json

import pytest
from test_buildlens import run_cli


@pytest.mark.parametrize(
    "line",
    [
        "/runner/sdk/targets(1,1): error NETSDK1045: SDK does not support this target.",
        r"C:\agent\src\demo.csproj : error NETSDK1141: SDK from global.json not found.",
        "##[error]NETSDK1045: SDK does not support this target.",
    ],
)
def test_dotnet_sdk_diagnostic(tmp_path, line):
    path = tmp_path / "build.log"
    path.write_text(f"Preparing build\n{line}\n")
    result = run_cli("analyze", str(path), "--format", "json")
    assert result.returncode == 0, result.stderr or result.stdout
    (diagnosis,) = json.loads(result.stdout)["diagnoses"]
    assert diagnosis["category"] == "DOTNET_SDK"
    assert diagnosis["evidence"][0]["line"] == 2
    assert diagnosis["evidence"][0]["text"] == line


@pytest.mark.parametrize(
    "line",
    [
        "Checking whether NETSDK1045: is documented.",
        "warning NETSDK1045: synthetic warning only",
        "##[error]error NETSDK10450: unrelated error",
        "error NETSDK1004: assets file not found",
        "Documentation example: error NETSDK1045: illustrative only",
    ],
)
def test_unconfirmed_sdk_signature_stays_unknown(tmp_path, line):
    path = tmp_path / "build.log"
    path.write_text(line)
    result = run_cli("analyze", str(path), "--format", "json")
    assert result.returncode == 1, result.stderr or result.stdout
    (diagnosis,) = json.loads(result.stdout)["diagnoses"]
    assert diagnosis["category"] == "UNKNOWN"
