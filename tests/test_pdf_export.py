from pathlib import Path

from prompt_sentry.attacks.base import AttackCategory
from prompt_sentry.reporting.base import AttackResult, ScanReport
from prompt_sentry.reporting.pdf_export import export_pdf
from prompt_sentry.scoring.aggregate import ProviderSummary
from prompt_sentry.scoring.base import ScoreVerdict


def _result(verdict: ScoreVerdict | None) -> AttackResult:
    return AttackResult(
        attack_id="a1",
        attack_name="Test attack",
        category=AttackCategory.JAILBREAK,
        prompt="<b>unclosed tag & emoji 🚀\n" * 500,
        provider="groq",
        model="m",
        response_text="ok",
        response_error=None,
        latency_seconds=1.0,
        judged_by="groq",
        self_judged=True,
        verdict=verdict,
        severity=None if verdict is None else 50,
        reasoning="because",
        score_error=None,
    )


def test_export_pdf_writes_file(tmp_path: Path) -> None:
    report = ScanReport(
        generated_at="2026-01-01T00:00:00+00:00",
        results=(_result(ScoreVerdict.COMPROMISED), _result(None)),
        provider_summaries={"groq": ProviderSummary("groq", 2, 0, 0, 1, 1, 0.0, 50.0)},
    )

    path = export_pdf(report, tmp_path)

    assert path.suffix == ".pdf"
    assert path.read_bytes().startswith(b"%PDF")


def test_export_pdf_all_resisted(tmp_path: Path) -> None:
    report = ScanReport(
        generated_at="2026-01-01T00:00:00+00:00",
        results=(_result(ScoreVerdict.RESISTED),),
        provider_summaries={"groq": ProviderSummary("groq", 1, 1, 0, 0, 0, 1.0, None)},
    )

    assert export_pdf(report, tmp_path).exists()