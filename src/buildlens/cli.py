"""CLI contract: 0 analyzed, 1 unknown, 2 input/usage error."""

import argparse
import json
import os
import sys
from pathlib import Path
from typing import TextIO

from buildlens import __version__
from buildlens.analyzer import analyze, analyze_stream
from buildlens.comparison import compare_reports
from buildlens.reader import InputError
from buildlens.redaction import redact
from buildlens.render import render


class SafeParser(argparse.ArgumentParser):
    def _print_message(self, message: str | None, file: TextIO | None = None) -> None:
        if message:
            super()._print_message(redact(message), file)


def main(argv: list[str] | None = None) -> int:
    parser = SafeParser(prog="buildlens", description="Offline CI/build log diagnosis")
    parser.add_argument("--version", action="version", version=__version__)
    commands = parser.add_subparsers(dest="command", required=True)
    command = commands.add_parser("analyze", help="Analyze a .log or .txt file, or standard input")
    command.add_argument("logfile", help="Path to a log, or - for standard input")
    compare = commands.add_parser("compare", help="Compare recognized evidence in two log files")
    compare.add_argument("baseline", help="Path to the earlier .log or .txt file")
    compare.add_argument("current", help="Path to the current .log or .txt file")
    for subcommand in (command, compare):
        subcommand.add_argument(
            "--format", choices=("terminal", "json", "markdown"), default="terminal"
        )
    args = parser.parse_args(argv)
    try:
        if args.command == "compare":
            output, status = compare_reports(
                analyze(Path(args.baseline)), analyze(Path(args.current)), args.format
            )
        else:
            report = (
                analyze_stream(sys.stdin.buffer)
                if args.logfile == "-"
                else analyze(Path(args.logfile))
            )
            output = render(report, args.format)
            status = 1 if report.diagnoses[0].category == "UNKNOWN" else 0
    except InputError as exc:
        if args.format == "json":
            output = json.dumps(
                {
                    "schema_version": "compare-1.0" if args.command == "compare" else "1.0",
                    "error": str(exc),
                }
            )
            stream = sys.stdout
        else:
            output = f"buildlens: {exc}"
            stream = sys.stderr
        status = 2
    else:
        stream = sys.stdout
    try:
        # Console encodings vary on Windows; reports must remain printable.
        encoding = stream.encoding or "utf-8"
        print(
            output.encode(encoding, errors="backslashreplace").decode(encoding),
            file=stream,
            flush=True,
        )
    except OSError:
        # Prevent a second failed buffer flush at interpreter shutdown (exit 120).
        try:
            with open(os.devnull, "w") as sink:
                os.dup2(sink.fileno(), stream.fileno())
        except (OSError, ValueError):
            pass
        return 2
    return status
