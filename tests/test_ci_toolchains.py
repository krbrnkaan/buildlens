import pytest

from buildlens.analyzer import analyze_text


@pytest.mark.parametrize(
    ("line", "category"),
    [
        (
            "ERROR: failed to solve: failed to compute cache key: failed to calculate "
            'checksum of ref fake::test: "/src/demo.c": not found',
            "DOCKER_CONTEXT",
        ),
        (
            "[ERROR] Failed to execute goal org.apache.maven.plugins:maven-compiler-plugin:"
            "3.14.0:compile (default-compile) on project demo: "
            "Fatal error compiling: error: release version 23 not supported",
            "JAVA_TARGET",
        ),
        (
            "error: the lock file /work/demo/Cargo.lock needs to be updated "
            "but --locked was passed to prevent this",
            "CARGO_LOCKFILE",
        ),
        ("go: updates to go.mod needed; to update it:", "GO_MODULE"),
        ("go: updates to go.mod needed, disabled by -mod=readonly", "GO_MODULE"),
        ("ERROR: failed to compute cache key: context canceled", "UNKNOWN"),
        ("[ERROR] release version 23 not supported", "UNKNOWN"),
        ("warning: Cargo.lock was updated", "UNKNOWN"),
        ("$ printf 'go: updates to go.mod needed; to update it:'", "UNKNOWN"),
    ],
)
def test_narrow_toolchain_failures(line, category):
    report = analyze_text("fixture", f"starting step\n{line}\n", [])
    diagnosis = report.diagnoses[0]
    assert diagnosis.category == category
    if category != "UNKNOWN":
        assert diagnosis.evidence[0].line == 2
        assert diagnosis.evidence[0].text == line
