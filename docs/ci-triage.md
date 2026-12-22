# Offline triage in CI

BuildLens reports evidence, not proven root causes. A report exit code of 0
means it recognized a signature; **it does not mean the build passed**.

## Read from standard input

Once BuildLens is installed, analyze an existing file without copying it:

```sh
buildlens analyze - --format json < failed-build.log
```

Use a finite input. The same size, line-length, line-count and redaction rules
apply as for a file. Prefer file redirection over piping a live build directly
into the analyzer: the CI job needs to preserve the **build's** exit status.

## Optional failure-only triage (Linux/Bash)

With this repository checked out and BuildLens installed in the selected
Python environment:

```sh
scratch="$(mktemp -d)"
bash tools/ci-triage.sh "$scratch" -- python -m pytest -q
```

For a GitHub Actions runner that already checks out the project and installs
BuildLens, the equivalent step is:

```yaml
- name: Run tests with offline failure diagnosis
  shell: bash
  run: |
    report_dir="$(mktemp -d "${RUNNER_TEMP}/buildlens.XXXXXXXX")"
    bash tools/ci-triage.sh "$report_dir" -- python -m pytest -q
```

The wrapper runs exactly the command supplied after `--`. It captures output
locally in a private temporary directory and removes it on normal exit.
It does not upload reports or replay log text. On failure, it writes
`buildlens.json` only if analysis returns a report and the destination does
not already exist. Each invocation should use a fresh directory. The wrapper
suppresses raw build output; do not use it for commands that require live
progress or interactive input. On an abrupt runner termination cleanup is
not guaranteed. The analyzer's bounds do not cap the command's temporary
log on disk; use only with builds whose log size you can control.

Review the report before sharing: pattern-based redaction cannot detect
arbitrary sensitive values. In particular, do not copy the report into
GitHub workflow commands or auto-publish it. Use a private, synthetic or
already shareable log for the first trial. Native Windows users can run the
CLI directly on a `.log` file or use input redirection in Command Prompt;
the Bash wrapper was tested on Linux only.
