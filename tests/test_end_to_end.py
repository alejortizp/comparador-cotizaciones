"""De principio a fin con los fixtures reales y los adaptadores reales."""
import json
import shutil
from dataclasses import replace
from decimal import Decimal

import pytest
from helpers import LLM_RESPONSES_DIR, QUOTES_DIR, REPO

from quotecompare.__main__ import build_use_case, main
from quotecompare.config import Config
from quotecompare.domain.model import DuplicateKind, FieldStatus, PowerStatus, PriceStatus


@pytest.fixture
def config(tmp_path):
    return Config(input_dir=QUOTES_DIR, output_dir=tmp_path / "out",
                  llm_responses_dir=LLM_RESPONSES_DIR)


@pytest.fixture
def comparison(config):
    return build_use_case(config).run()


def offer(comparison, offer_id):
    return next(o for o in comparison.offers if o.quote.offer_id == offer_id)


# --- Las cuatro pruebas pedidas -------------------------------------------------

def test_a2_is_detected_as_duplicate_of_a_and_excluded(comparison):
    (finding,) = comparison.duplicates
    assert (finding.offer_id, finding.duplicate_of) == ("A2", "A")
    assert finding.kind is DuplicateKind.EXACT
    assert finding.same_hash and finding.same_fields
    assert [q.offer_id for q in comparison.excluded] == ["A2"]
    assert [o.quote.offer_id for o in comparison.offers] == ["A", "B", "C"]


def test_b_is_not_verifiable_neither_meets_nor_fails(comparison):
    assert offer(comparison, "B").power.status is PowerStatus.NOT_VERIFIABLE
    assert offer(comparison, "A").power.status is PowerStatus.MEETS
    assert offer(comparison, "C").power.status is PowerStatus.MEETS


def test_c_is_converted_to_usd_187000_keeping_the_original(comparison):
    price = offer(comparison, "C").price
    assert price.status is PriceStatus.CONVERTED
    assert (price.base_currency, price.base_amount) == ("USD", Decimal("187000"))
    assert (price.original_currency, price.original_amount) == ("EUR", Decimal("170000"))


def test_missing_warranty_distinguishes_not_mentioned_from_declared(comparison):
    b = offer(comparison, "B").quote.get("warranty_months")
    c = offer(comparison, "C").quote.get("warranty_months")
    assert b.status is FieldStatus.NOT_MENTIONED
    assert c.status is FieldStatus.DECLARED_NOT_STATED
    assert b.value is None and c.value is None  # nunca un valor por defecto
    assert [f.name for f in offer(comparison, "B").missing] == ["warranty_months"]
    assert [f.name for f in offer(comparison, "C").missing] == ["warranty_months"]
    assert offer(comparison, "A").missing == ()


# --- Trazabilidad y salidas -----------------------------------------------------

def test_every_extracted_value_cites_text_that_exists_in_its_file(comparison):
    quotes = [o.quote for o in comparison.offers] + list(comparison.excluded)
    checked = 0
    for quote in quotes:
        lines = (QUOTES_DIR / quote.source_file).read_text(encoding="utf-8").splitlines()
        for field in quote.fields.values():
            if field.is_found:
                assert field.evidence, f"{quote.offer_id}.{field.name} sin evidencia"
            for evidence in field.evidence:
                assert evidence.fragment in lines[evidence.line - 1]
                checked += 1
    assert checked >= 27  # 7 campos x 4 documentos, menos la garantía ausente de B


def test_drafts_are_written_only_for_offers_with_open_questions(comparison, config):
    drafts = config.output_dir / "borradores"
    assert sorted(p.name for p in drafts.iterdir()) == ["consulta_B.md", "consulta_C.md"]
    topics = {i.offer_id: [q.topic for q in i.questions] for i in comparison.inquiries}
    assert topics == {"B": ["potencia", "factor de potencia", "garantía"], "C": ["garantía"]}
    assert "NO ENVIADO" in (drafts / "consulta_B.md").read_text(encoding="utf-8")


def test_decision_log_is_jsonl_with_what_why_and_evidence(comparison, config):
    lines = (config.output_dir / "decisiones.jsonl").read_text(encoding="utf-8").splitlines()
    entries = [json.loads(line) for line in lines]
    assert [e["seq"] for e in entries] == list(range(1, len(entries) + 1))
    for entry in entries:
        assert entry["decision"] and entry["motivo"]
        assert isinstance(entry["evidencia"], list)
    stages = {e["etapa"] for e in entries}
    assert {"extracción", "duplicados", "potencia", "moneda", "consulta", "reporte"} <= stages
    duplicate = next(e for e in entries if e["etapa"] == "duplicados")
    assert duplicate["sujeto"] == "A2" and "SHA-256" in duplicate["motivo"]


def test_report_shows_all_offers_in_file_order_without_choosing(comparison, config):
    report = (config.output_dir / "reporte.md").read_text(encoding="utf-8")
    table = report.split("## Tabla comparativa")[1].split("## Estado frente al requisito")[0]
    rows = [line for line in table.splitlines() if line.startswith("| ")][1:]  # sin encabezado
    assert [row.split("|")[1].strip() for row in rows] == ["A", "B", "C"]
    assert "no ordena ni recomienda proveedor" in report
    assert "EUR 170.000" in report and "USD 187.000" in report
    assert "No verificable" in report
    for word in ("recomendamos", "mejor oferta", "ganador", "más barata"):
        assert word not in report.lower()


def test_two_runs_produce_identical_output(config, tmp_path):
    build_use_case(config).run()
    second = replace(config, output_dir=tmp_path / "out2")
    build_use_case(second).run()
    for name in ("reporte.md", "decisiones.jsonl", "borradores/consulta_B.md"):
        assert (config.output_dir / name).read_bytes() == (second.output_dir / name).read_bytes()


def test_versioned_sample_output_matches_a_fresh_run(comparison, config):
    """`output/` está versionado como muestra: debe ser lo que el código produce hoy."""
    sample = REPO / "output"
    names = ["reporte.md", "decisiones.jsonl", "borradores/consulta_B.md", "borradores/consulta_C.md"]
    for name in names:
        assert (sample / name).read_text(encoding="utf-8") == (
            config.output_dir / name
        ).read_text(encoding="utf-8"), f"output/{name} está desactualizado: ejecuta el pipeline"


# --- Fallos ---------------------------------------------------------------------

def test_unreadable_file_does_not_stop_the_run_and_exit_code_is_1(tmp_path, capsys):
    quotes = tmp_path / "quotes"
    shutil.copytree(QUOTES_DIR, quotes)
    (quotes / "cotizacion_D.txt").write_bytes(b"\xff\xfe\x00 no es UTF-8 \xff")
    out = tmp_path / "out"

    exit_code = main(["--input", str(quotes), "--output", str(out)])

    assert exit_code == 1
    report = (out / "reporte.md").read_text(encoding="utf-8")
    assert "cotizacion_D.txt" in report and "no procesados: 1" in report
    assert "| C | 1.250 kW COP | Cumple |" in report  # las demás siguen comparadas
    assert "NO PROCESADO" in capsys.readouterr().out


def test_missing_input_folder_is_a_configuration_error(tmp_path, capsys):
    exit_code = main(["--input", str(tmp_path / "no-existe"), "--output", str(tmp_path / "out")])
    assert exit_code == 2
    assert "Error de configuración" in capsys.readouterr().err


def test_invalid_rate_is_a_configuration_error(tmp_path, capsys):
    assert main(["--eur-usd", "cero", "--output", str(tmp_path / "out")]) == 2
    assert main(["--eur-usd", "-1", "--output", str(tmp_path / "out")]) == 2


def test_rate_is_a_parameter(tmp_path):
    out = tmp_path / "out"
    assert main(["--input", str(QUOTES_DIR), "--output", str(out), "--eur-usd", "1,20"]) == 0
    assert "USD 204.000" in (out / "reporte.md").read_text(encoding="utf-8")


# --- Modo LLM simulado ----------------------------------------------------------

def test_simulated_llm_mode_rejects_the_fabricated_citation(config):
    result = build_use_case(replace(config, extractor="llm")).run()
    assert "simulado" in result.extractor_label
    warranty_c = offer(result, "C").quote.get("warranty_months")
    assert warranty_c.status is FieldStatus.INVALID_EVIDENCE
    assert warranty_c.value is None  # el 24 inventado no entra a la comparación
    # El resto del análisis no cambia respecto al extractor por reglas.
    assert offer(result, "B").power.status is PowerStatus.NOT_VERIFIABLE
    assert offer(result, "C").price.base_amount == Decimal("187000")
    assert [q.offer_id for q in result.excluded] == ["A2"]
    report = (config.output_dir / "reporte.md").read_text(encoding="utf-8")
    assert "evidencia inválida" in report and "revisión humana" in report


def test_configuration_error_leaves_previous_output_untouched(tmp_path):
    out = tmp_path / "out"
    assert main(["--input", str(QUOTES_DIR), "--output", str(out)]) == 0
    before = (out / "decisiones.jsonl").read_bytes()
    assert main(["--input", str(tmp_path / "no-existe"), "--output", str(out)]) == 2
    assert (out / "decisiones.jsonl").read_bytes() == before
