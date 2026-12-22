"""Conservative, offline comparison of two bounded log analyses."""

import json
from dataclasses import asdict

from buildlens.models import Report
from buildlens.render import markdown_text, render


def compare_reports(baseline: Report, current: Report, format: str) -> tuple[str, int]:
    comparable = all(
        report.diagnoses[0].category != "UNKNOWN" and not report.warnings
        for report in (baseline, current)
    )
    old = {diagnosis.fingerprint for diagnosis in baseline.diagnoses}
    new = {diagnosis.fingerprint for diagnosis in current.diagnoses}
    categories = {
        "new": [item for item in current.diagnoses if item.fingerprint not in old],
        "recurring": [item for item in current.diagnoses if item.fingerprint in old],
        "not_observed": [item for item in baseline.diagnoses if item.fingerprint not in new],
    }
    if not comparable:
        categories = dict.fromkeys(categories, [])
    note = (
        "Exact normalized log evidence only. Not observed does not mean fixed."
        if comparable
        else "Inconclusive: at least one log has no recognized evidence or analysis warnings."
    )
    status = 0 if comparable else 1
    if format == "json":
        return (
            json.dumps(
                {
                    "schema_version": "compare-1.0",
                    "comparable": comparable,
                    "note": note,
                    **{key: [asdict(item) for item in items] for key, items in categories.items()},
                    "baseline": asdict(baseline),
                    "current": asdict(current),
                },
                ensure_ascii=True,
                indent=2,
            ),
            status,
        )
    md = format == "markdown"
    output = ["# BuildLens comparison" if md else "BuildLens comparison", note]
    if comparable:
        escape = markdown_text if md else str
        for key, label in (
            ("new", "New"),
            ("recurring", "Recurring"),
            ("not_observed", "Not observed in current log"),
        ):
            items = categories[key]
            output.extend(("", f"{'## ' if md else ''}{label} ({len(items)})"))
            for item in items:
                output.append(f"- {escape(item.category)}: {escape(item.next_step)}")
                output.extend(f"  - L{e.line}: {escape(e.text)}" for e in item.evidence)
    else:
        output.extend(("", "Baseline:", render(baseline, format), "", "Current:"))
        output.append(render(current, format))
    return "\n".join(output), status
