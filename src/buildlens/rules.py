"""Explicit signatures, not an inferred root-cause model."""

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class Rule:
    id: str
    category: str
    pattern: re.Pattern[str]
    explanation: str
    next_step: str


def rule(id: str, category: str, pattern: str, explanation: str, next_step: str) -> Rule:
    return Rule(id, category, re.compile(pattern, re.I), explanation, next_step)


RULES = (
    rule(
        "disk-space",
        "DISK_SPACE",
        r"\b(?:no space left on device|ENOSPC|disk full|"
        r"not enough space on (?:the )?disk)\b",
        "The log reports exhausted storage or a storage quota; "
        "the affected resource is unverified.",
        "Check free space, inode availability, and quotas on the failing runner.",
    ),
    rule(
        "credentials",
        "AUTHENTICATION",
        r"\b(?:authentication failed|bad credentials|"
        r"invalid (?:authentication|access|api|bearer) token|unable to authenticate|E401|E403|"
        r"permission denied \(publickey\)|401 unauthorized|403 forbidden|"
        r"status code[: ]+(?:401|403)|could not read Username)(?!\w)",
        "The request appears to have been rejected for credentials or access rights.",
        "Verify credential availability, expiry, scope, and repository or registry access; "
        "do not print credentials.",
    ),
    rule(
        "permission",
        "PERMISSION",
        r"\b(?:permission denied|EACCES|EPERM|access is denied)\b",
        "The operation reports denied access; ownership, policy, or a file lock may be involved.",
        "Check the runner identity and permissions for the affected path or operation; "
        "avoid granting blanket administrator access.",
    ),
    rule(
        "python-module",
        "PYTHON_MODULE",
        r"\b(?:ModuleNotFoundError|ImportError):\s*No module named\b",
        "Python could not import a module in the active environment; "
        "the package or path may be missing.",
        "Check the interpreter, virtual environment, declared dependencies, "
        "and module search path.",
    ),
    rule(
        "pip-package-resolution",
        "PIP_DEPENDENCY",
        r"^\s*(?:##\[error\]\s*)?ERROR:\s*(?:Could not find a version that satisfies "
        r"the requirement|No matching distribution found for)\s+\S",
        "pip reports that it could not find a compatible distribution; "
        "the exact cause is unverified.",
        "Check the requirement, runner Python version and platform, and the package index "
        "configuration without printing credentials.",
    ),
    rule(
        "npm-lockfile",
        "NPM_LOCKFILE",
        r"(?:npm (?:ERR!|error).*\bELOCKVERIFY\b|"
        r"npm ci.*(?:requires|can only install|cannot|must).*(?:package-lock|lockfile)|"
        r"(?:package\.json|package-lock\.json).*\b(?:out of sync|to be in sync)\b|"
        r"npm (?:ERR!|error).*Missing: .* from lock file)",
        "npm reports a lockfile or clean-install precondition problem; "
        "inspect the paired error lines.",
        "Compare package.json with the committed lockfile and npm version; regenerate and review "
        "the lockfile in a trusted development environment if needed.",
    ),
    rule(
        "npm-dependency",
        "NPM_DEPENDENCY",
        r"npm (?:ERR!|error).*\b(?:ERESOLVE|ETARGET|E404)\b|"
        r"\bunable to resolve dependency tree\b|"
        r"npm (?:ERR!|error).*\bNo matching version found for\b",
        "npm reports a dependency resolution or package availability problem.",
        "Check package versions, peer dependency constraints, and the configured registry.",
    ),
    rule(
        "jvm-dependency",
        "JVM_DEPENDENCY",
        r"\b(?:Could not resolve all (?:files|dependencies)|"
        r"Could not (?:find|resolve) [\w.-]+:[\w.-]+:[\w.+-]+|"
        r"Could not resolve dependencies for project|Could not transfer artifact|"
        r"Could not find artifact|Failed to collect dependencies)\b",
        "Gradle or Maven reports an artifact resolution failure; availability, network, "
        "configuration, or access may be involved.",
        "Check artifact coordinates, repository configuration, connectivity, and any more specific "
        "authentication error in the report.",
    ),
    rule(
        "dotnet-sdk-version",
        "DOTNET_SDK",
        r"(?:^\s*|:\s*)(?:error\s+|##\[error\]\s*(?:error\s+)?)NETSDK(?:1045|1141)\s*:",
        "The .NET tooling reports that the selected SDK cannot target the project framework "
        "or resolve the SDK requested in global.json.",
        "On the failing runner, compare dotnet --list-sdks and dotnet --info with "
        "global.json (if present) and the project's target frameworks.",
    ),
    rule(
        "docker-build-context",
        "DOCKER_CONTEXT",
        r"\bfailed to compute cache key: failed to calculate checksum of ref\b[^\n]{0,800}"
        r": not found\s*$",
        "Docker BuildKit could not locate a path while computing the build cache key.",
        "Check COPY or ADD paths relative to the build context and review .dockerignore.",
    ),
    rule(
        "maven-jdk-release",
        "JAVA_TARGET",
        r"\bmaven-compiler-plugin:[\w.-]+:(?:compile|testCompile)\b[^\n]{0,800}"
        r"\brelease version \d+ not supported\b",
        "The Maven compiler reports that it does not support the requested Java release.",
        "Compare the JDK shown by mvn -v and the configured toolchain with maven.compiler.release.",
    ),
    rule(
        "cargo-locked",
        "CARGO_LOCKFILE",
        r"\berror:\s+the lock file\s+[^\n]{0,600}Cargo\.lock needs to be updated\s+"
        r"but --locked was passed\b",
        "Cargo reports that the lockfile must change but the build requires it to stay fixed.",
        "Review workspace manifest changes and regenerate Cargo.lock with the target toolchain.",
    ),
    rule(
        "go-module-readonly",
        "GO_MODULE",
        r"^\s*(?:\d{4}-\d\d-\d\dT[\d:.+Z-]+\s+)?"
        r"go: updates to go\.mod needed(?:; to update it:|, disabled by -mod=readonly)\s*$",
        "Go reports that module updates are required for this build.",
        "Review go.mod and go.sum changes after go mod tidy with the CI Go version.",
    ),
    rule(
        "github-action",
        "GITHUB_ACTIONS",
        r"(?:\bUnable to resolve action\b|"
        r"Can't find 'action\.ya?ml'|\bUnable to download action\b)",
        "The workflow reports an action resolution or metadata failure.",
        "Check the action owner, repository, pinned ref, metadata path, and runner access.",
    ),
)

# Only an explicit line label establishes example context; quotation alone does not.
DOCUMENTATION_EXAMPLE = re.compile(r"^\s*Documentation example:\s*", re.I)

GENERIC = re.compile(
    r"(?:##\[error\]|\bProcess completed with exit code [1-9]\d*|"
    r"\bexit (?:code|status)[: ]+[1-9]\d*|\bBUILD (?:FAILED|FAILURE)\b|"
    r"\b[A-Za-z_]\w*(?:Error|Exception):|"
    r"\b(?:Error|Exception|FAILED|fatal)\b)",
    re.I,
)
