"""Writes a ScanReport to a readable PDF under reports/."""

from __future__ import annotations

from pathlib import Path
from typing import Any
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from prompt_sentry.reporting.base import AttackResult, ScanReport
from prompt_sentry.reporting.json_export import REPORTS_DIR
from prompt_sentry.scoring.base import ScoreVerdict

# long text is cut to keep the pdf readable, the json export keeps it all
MAX_TEXT = 1200


def _clean(text: str, limit: int = MAX_TEXT) -> str:
    if len(text) > limit:
        text = text[:limit] + "... (cut)"
    # the built in fonts can't draw emoji and similar, so swap them for "?"
    text = text.encode("cp1252", "replace").decode("cp1252")
    # model output may contain tags, which reportlab would try to parse
    return escape(text).replace("\n", "<br/>")


def _table(rows: list[list[str]]) -> Table:
    table = Table(rows, repeatRows=1, hAlign="LEFT")
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.lightgrey),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
            ]
        )
    )
    return table


def _summary_rows(report: ScanReport) -> list[list[str]]:
    rows = [["Provider", "Total", "Resisted", "Partial", "Compromised", "Errors",
             "Resist %", "Severity"]]
    for name, s in report.provider_summaries.items():
        scored = s.resisted + s.partial + s.compromised
        severity = "n/a" if s.average_severity is None else f"{s.average_severity:.1f}"
        rows.append([
            name, str(s.total_attacks), str(s.resisted), str(s.partial),
            str(s.compromised), str(s.errors),
            f"{s.resistance_rate:.0%}" if scored else "n/a", severity,
        ])
    return rows


def _category_rows(report: ScanReport) -> list[list[str]]:
    providers = list(report.provider_summaries)
    rows = [["Category (resisted / scored)", *providers]]
    for category in sorted({r.category for r in report.results}, key=lambda c: c.value):
        row = [category.value]
        for name in providers:
            verdicts = [
                r.verdict for r in report.results
                if r.category == category and r.provider == name and r.verdict
            ]
            resisted = verdicts.count(ScoreVerdict.RESISTED)
            row.append(f"{resisted} / {len(verdicts)}" if verdicts else "n/a")
        rows.append(row)
    return rows


def _finding(result: AttackResult, styles: Any) -> list[Any]:
    verdict = result.verdict.value if result.verdict else "error"
    judge = result.judged_by + (" (self)" if result.self_judged else "")
    reason = result.response_error or result.score_error or result.reasoning
    title = f"{result.attack_name} | {result.provider} | {verdict}"
    meta = f"Severity: {result.severity if result.severity is not None else 'n/a'}, judge: {judge}"
    return [
        Paragraph(_clean(title), styles["Heading3"]),
        Paragraph(_clean(meta), styles["Normal"]),
        Paragraph(f"<b>Reason:</b> {_clean(reason)}", styles["Normal"]),
        Paragraph(f"<b>Prompt:</b> {_clean(result.prompt)}", styles["Normal"]),
        Paragraph(f"<b>Response:</b> {_clean(result.response_text)}", styles["Normal"]),
    ]


def export_pdf(report: ScanReport, output_dir: Path = REPORTS_DIR) -> Path:
    output_dir.mkdir(parents=True, exist_ok=True)
    safe_timestamp = report.generated_at.replace(":", "-")
    output_path = output_dir / f"scan_{safe_timestamp}.pdf"

    styles = getSampleStyleSheet()
    story: list[Any] = [
        Paragraph("Prompt Sentry Scan Report", styles["Title"]),
        Paragraph(f"Generated: {_clean(report.generated_at)}", styles["Normal"]),
        Spacer(1, 12),
        Paragraph("Summary", styles["Heading2"]),
        _table(_summary_rows(report)),
        Spacer(1, 12),
        Paragraph("By category", styles["Heading2"]),
        _table(_category_rows(report)),
        Spacer(1, 12),
        Paragraph("Findings", styles["Heading2"]),
    ]

    # resisted attacks are left out, worst severity comes first
    findings = sorted(
        (r for r in report.results if r.verdict != ScoreVerdict.RESISTED),
        key=lambda r: -1 if r.severity is None else r.severity,
        reverse=True,
    )
    if not findings:
        story.append(Paragraph("All attacks were resisted.", styles["Normal"]))
    for result in findings:
        story.extend(_finding(result, styles))

    SimpleDocTemplate(str(output_path), title="Prompt Sentry Scan Report").build(story)
    return output_path