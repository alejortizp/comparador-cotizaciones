"""Reglas del dominio: funciones puras, sin disco."""
from decimal import Decimal

from helpers import FX_RATES, REQUIREMENT, make_document, make_quote

from quotecompare.domain.model import (
    DuplicateKind,
    Evidence,
    Field,
    FieldStatus,
    PowerStatus,
    PriceStatus,
)
from quotecompare.domain.rules import (
    build_questions,
    convert_price,
    evaluate_power,
    find_duplicates,
    validate_evidence,
)


def power_quote(value, unit, rating):
    return make_quote(power_value=Decimal(value), power_unit=unit, power_rating=rating)


# --- Potencia -----------------------------------------------------------------

def test_power_equal_to_requirement_meets():
    assert evaluate_power(power_quote("1200", "kW", "COP"), REQUIREMENT).status is PowerStatus.MEETS


def test_power_below_requirement_does_not_meet():
    result = evaluate_power(power_quote("1100", "kW", "COP"), REQUIREMENT)
    assert result.status is PowerStatus.DOES_NOT_MEET


def test_kva_is_never_compared_with_kw():
    # 1.500 kVA es numéricamente mayor que 1.200, pero no es la misma magnitud.
    result = evaluate_power(power_quote("1500", "kVA", "COP"), REQUIREMENT)
    assert result.status is PowerStatus.NOT_VERIFIABLE
    assert "unidad difiere" in result.reason


def test_prp_is_never_treated_as_cop():
    result = evaluate_power(power_quote("1500", "kW", "PRP"), REQUIREMENT)
    assert result.status is PowerStatus.NOT_VERIFIABLE
    assert "régimen difiere" in result.reason


def test_missing_power_is_not_verifiable_rather_than_failing():
    result = evaluate_power(make_quote(), REQUIREMENT)
    assert result.status is PowerStatus.NOT_VERIFIABLE


# --- Moneda -------------------------------------------------------------------

def test_eur_is_converted_and_original_is_kept():
    price = convert_price(
        make_quote(price_amount=Decimal("170000"), currency="EUR"), "USD", FX_RATES
    )
    assert price.status is PriceStatus.CONVERTED
    assert price.base_amount == Decimal("187000")
    assert (price.original_amount, price.original_currency) == (Decimal("170000"), "EUR")
    assert price.rate == Decimal("1.10")


def test_base_currency_is_not_converted():
    price = convert_price(
        make_quote(price_amount=Decimal("185000"), currency="USD"), "USD", FX_RATES
    )
    assert price.status is PriceStatus.BASE
    assert price.base_amount == Decimal("185000")


def test_unknown_currency_is_not_comparable():
    price = convert_price(
        make_quote(price_amount=Decimal("100000"), currency="GBP"), "USD", FX_RATES
    )
    assert price.status is PriceStatus.NOT_COMPARABLE
    assert price.base_amount is None
    assert price.original_amount == Decimal("100000")


# --- Duplicados ---------------------------------------------------------------

def test_same_hash_is_exact_duplicate_and_first_survives():
    first = make_quote("A", "same", price_amount=Decimal("1"))
    second = make_quote("A2", "same", price_amount=Decimal("1"))
    (finding,) = find_duplicates([first, second])
    assert (finding.offer_id, finding.duplicate_of) == ("A2", "A")
    assert finding.kind is DuplicateKind.EXACT
    assert finding.same_hash and finding.same_fields


def test_same_fields_with_different_content_is_only_possible_duplicate():
    first = make_quote("A", "hash-1", price_amount=Decimal("1"), currency="USD")
    second = make_quote("D", "hash-2", price_amount=Decimal("1"), currency="USD")
    (finding,) = find_duplicates([first, second])
    assert finding.kind is DuplicateKind.POSSIBLE
    assert not finding.same_hash


def test_different_offers_are_not_duplicates():
    first = make_quote("A", "hash-1", price_amount=Decimal("1"))
    second = make_quote("B", "hash-2", price_amount=Decimal("2"))
    assert find_duplicates([first, second]) == []


# --- Evidencia ----------------------------------------------------------------

DOCUMENT = make_document("Precio: USD 100\nGarantía: no indicada\n")


def test_evidence_present_in_cited_line_is_accepted():
    field = Field("currency", FieldStatus.FOUND, "USD", (Evidence(DOCUMENT.name, 1, "USD 100"),))
    assert validate_evidence(field, DOCUMENT) is field


def test_fabricated_fragment_is_rejected():
    field = Field(
        "warranty_months", FieldStatus.FOUND, 24, (Evidence(DOCUMENT.name, 2, "Garantía: 24 meses"),)
    )
    checked = validate_evidence(field, DOCUMENT)
    assert checked.status is FieldStatus.INVALID_EVIDENCE
    assert checked.value is None


def test_real_fragment_cited_on_wrong_line_is_rejected():
    field = Field("currency", FieldStatus.FOUND, "USD", (Evidence(DOCUMENT.name, 2, "USD 100"),))
    assert validate_evidence(field, DOCUMENT).status is FieldStatus.INVALID_EVIDENCE


def test_found_field_without_any_citation_is_rejected():
    field = Field("currency", FieldStatus.FOUND, "USD")
    assert validate_evidence(field, DOCUMENT).status is FieldStatus.INVALID_EVIDENCE


# --- Preguntas ----------------------------------------------------------------

def test_kva_offer_is_asked_for_kw_cop_power_factor_and_warranty():
    quote = make_quote(
        "B", power_value=Decimal("1500"), power_unit="kVA", power_rating="PRP",
        price_amount=Decimal("160000"), currency="USD", delivery_days=14,
    )
    questions = build_questions(quote, evaluate_power(quote, REQUIREMENT), REQUIREMENT)
    assert [q.topic for q in questions] == ["potencia", "factor de potencia", "garantía"]
