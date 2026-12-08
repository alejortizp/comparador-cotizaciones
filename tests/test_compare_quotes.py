"""Caso de uso con adaptadores en memoria: ni disco ni formatos de salida."""
from helpers import (
    FX_RATES,
    REQUIREMENT,
    CapturingDraftWriter,
    CapturingReportWriter,
    InMemorySource,
    ListDecisionLog,
    make_document,
)

from quotecompare.adapters.rule_extractor import RuleBasedExtractor
from quotecompare.application.compare_quotes import CompareQuotes
from quotecompare.application.ports import ExtractionError
from quotecompare.domain.model import Evidence, Field, FieldStatus, ProcessingFailure

QUOTE_OK = "Potencia: 1.300 kW COP\nPrecio: USD 100.000\nEntrega: 10 días\nGarantía: 12 meses\n"


def run(items, extractor=None):
    log, report, drafts = ListDecisionLog(), CapturingReportWriter(), CapturingDraftWriter()
    comparison = CompareQuotes(
        source=InMemorySource(items),
        extractor=extractor or RuleBasedExtractor(),
        decision_log=log,
        report_writer=report,
        draft_writer=drafts,
        requirement=REQUIREMENT,
        base_currency="USD",
        fx_rates=FX_RATES,
    ).run()
    return comparison, log, report, drafts


def test_complete_offer_produces_no_inquiry_and_one_report():
    comparison, log, report, drafts = run([make_document(QUOTE_OK, "cotizacion_A.txt")])
    assert [o.quote.offer_id for o in comparison.offers] == ["A"]
    assert comparison.inquiries == ()
    assert drafts.inquiries == []
    assert report.comparisons == [comparison]
    assert all(d.decision and d.reason for d in log.decisions)


def test_read_failure_is_isolated_and_logged():
    failure = ProcessingFailure("cotizacion_Z.txt", "lectura", "ilegible")
    comparison, log, _, _ = run([failure, make_document(QUOTE_OK, "cotizacion_A.txt")])
    assert comparison.failures == (failure,)
    assert len(comparison.offers) == 1
    assert any(d.subject == "cotizacion_Z.txt" for d in log.decisions)


def test_extraction_error_is_isolated_per_document():
    class FailingOnB(RuleBasedExtractor):
        def extract(self, document):
            if document.offer_id == "B":
                raise ExtractionError("respuesta ilegible")
            return super().extract(document)

    comparison, _, _, _ = run(
        [make_document(QUOTE_OK, "cotizacion_A.txt"), make_document("x kW\n", "cotizacion_B.txt")],
        FailingOnB(),
    )
    assert [o.quote.offer_id for o in comparison.offers] == ["A"]
    assert [(f.name, f.stage) for f in comparison.failures] == [("cotizacion_B.txt", "extracción")]


def test_core_rejects_uncited_data_from_any_extractor():
    """La frontera de confianza está en el núcleo, no en cada adaptador."""

    class LyingExtractor:
        label = "extractor que inventa"

        def extract(self, document):
            return {"warranty_months": Field(
                "warranty_months", FieldStatus.FOUND, 60,
                (Evidence(document.name, 1, "Garantía: 60 meses"),),
            )}

    comparison, log, _, _ = run([make_document(QUOTE_OK, "cotizacion_A.txt")], LyingExtractor())
    warranty = comparison.offers[0].quote.get("warranty_months")
    assert warranty.status is FieldStatus.INVALID_EVIDENCE
    assert warranty.value is None
    assert any("rechazado" in d.decision for d in log.decisions)


def test_possible_duplicate_stays_in_the_comparison_flagged():
    same_fields_other_text = "Oferta\n" + QUOTE_OK
    comparison, _, _, _ = run([
        make_document(QUOTE_OK, "cotizacion_A.txt"),
        make_document(same_fields_other_text, "cotizacion_D.txt"),
    ])
    assert [o.quote.offer_id for o in comparison.offers] == ["A", "D"]
    assert comparison.offers[1].possible_duplicate_of == "A"
    assert comparison.excluded == ()
