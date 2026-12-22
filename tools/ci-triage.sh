#!/usr/bin/env bash
# Optional CI example. Run only a command explicitly supplied by the caller.
# Build output is data; it is never evaluated by this script or BuildLens.
set -u
if (( $# < 3 )) || [[ "$2" != -- ]]; then
    printf 'Usage: bash tools/ci-triage.sh REPORT_DIR -- COMMAND [ARG ...]\n' >&2
    exit 2
fi
report_dir=$1
shift 2
umask 077
mkdir -p -- "$report_dir" || exit 2
scratch=$(mktemp -d -- "$report_dir/.buildlens.XXXXXXXX") || exit 2
trap 'rm -rf -- "$scratch"' EXIT
if "$@" >"$scratch/build.log" 2>&1; then
    exit 0
else
    build_status=$?
fi
analysis_status=0
"${BUILDLENS_PYTHON:-python}" -m buildlens analyze "$scratch/build.log" --format json \
    >"$scratch/report.json" 2>/dev/null || analysis_status=$?
if [[ "$analysis_status" == 0 || "$analysis_status" == 1 ]]; then
    if ln -- "$scratch/report.json" "$report_dir/buildlens.json"; then
        printf 'BuildLens report written. Review it before sharing.\n' >&2
    fi
else
    printf 'BuildLens could not analyze the output; keeping original build status.\n' >&2
fi
exit "$build_status"
