import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import validate_data as v  # noqa: E402

PILOT = Path(__file__).resolve().parents[1] / "data" / "prompts" / "pilot.jsonl"

GOOD = {
    'schema_version': 2,
    "intent_id": "INT901", "prompt_id": "INT901_te_romanized", "language": "te",
    "form": "romanized", "task": "factual", "difficulty": "easy",
    "text": "Bharatadesha rajadhani edi?", "reference": "New Delhi",
    "reference_type": "short_answer", "provenance": "machine",
    "review_status": "unreviewed", "source_prompt_id": "INT901_en_english",
    "transliteration_tool": None, "source_license": None, "split": "train",
}
EN = dict(GOOD, prompt_id="INT901_en_english", language="en", form="english",
          text="What is the capital of India?", source_prompt_id=None)


def write(tmp_path, rows):
    p = tmp_path / "t.jsonl"
    p.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n", encoding="utf-8")
    return str(p)


def run(tmp_path, rows, **kw):
    return v.validate(write(tmp_path, rows), **kw)[1]


def test_valid_records_pass(tmp_path):
    assert run(tmp_path, [GOOD, EN]) == []


def test_pilot_file_is_valid_and_complete():
    assert PILOT.exists(), f"Pilot dataset missing: {PILOT}"
    n, errors = v.validate(str(PILOT), full_matrix=True)
    assert errors == []
    assert n == 50


def test_bad_enum_fails(tmp_path):
    assert run(tmp_path, [dict(GOOD, task="poetry"), EN])


def test_duplicate_id_fails(tmp_path):
    assert any("duplicate prompt_id" in e for e in run(tmp_path, [GOOD, GOOD, EN]))


def test_mislabeled_native_form_fails(tmp_path):
    bad = dict(GOOD, prompt_id="INT901_te_native", form="native")
    assert any("native" in e for e in run(tmp_path, [bad, EN]))


def test_script_in_romanized_form_fails(tmp_path):
    bad = dict(GOOD, text="భారతదేశ రాజధాని ఏది?")
    assert run(tmp_path, [bad, EN])


def test_split_must_match_within_intent(tmp_path):
    assert any("split" in e for e in run(tmp_path, [GOOD, dict(EN, split="test")]))


def test_machine_cannot_be_native_reviewed(tmp_path):
    assert run(tmp_path, [dict(GOOD, review_status="native_reviewed"), EN])


def test_missing_source_prompt_fails(tmp_path):
    assert any("not found" in e for e in run(tmp_path, [GOOD]))


def test_full_matrix_flags_missing_forms(tmp_path):
    assert any("missing rendering" in e for e in run(tmp_path, [GOOD, EN], full_matrix=True))


def test_invalid_json_line(tmp_path):
    p = tmp_path / "bad.jsonl"
    p.write_text("{not json}\n", encoding="utf-8")
    assert v.validate(str(p))[1]


def test_empty_dataset_fails(tmp_path):
    p = tmp_path / "empty.jsonl"
    p.write_text("", encoding="utf-8")

    n, errors = v.validate(str(p), full_matrix=True)

    assert n == 0
    assert "Dataset contains no valid records" in errors

def test_source_must_be_same_intent_english(tmp_path):
    bad = dict(GOOD, source_prompt_id="INT902_en_english")
    other = dict(
        EN,
        intent_id="INT902",
        prompt_id="INT902_en_english",
        text="Name the largest planet.",
        reference="Jupiter",
    )
    errors = run(tmp_path, [bad, EN, other])
    assert any("same intent" in e for e in errors)


def test_source_must_not_reference_non_english(tmp_path):
    bad = dict(GOOD, source_prompt_id=GOOD["prompt_id"])
    errors = run(tmp_path, [bad, EN])
    assert any("same intent" in e for e in errors)
def test_non_object_json_fails(tmp_path):
    for value in ([], None, 42, True, "invalid"):
        errors = run(tmp_path, [value])
        assert any("JSON record must be an object" in e for e in errors)

def test_whitespace_only_reference_fails(tmp_path):
    for value in (" ", "   ", "\t", "\n"):
        bad = dict(GOOD, reference=value)
        errors = run(tmp_path, [bad, EN])
        assert errors, "Whitespace-only reference must be rejected"


def test_difficulty_must_match_within_intent(tmp_path):
    errors = run(tmp_path, [GOOD, dict(EN, difficulty="hard")])
    assert any("difficulty" in e for e in errors)


def test_external_dataset_requires_license(tmp_path):
    for value in (None, '', '   '):
        bad = dict(GOOD, provenance='external_dataset', source_license=value)
        assert any('source_license' in e for e in run(tmp_path, [bad, EN]))


def test_external_dataset_with_license_passes(tmp_path):
    good = dict(GOOD, provenance='external_dataset', source_license='CC-BY-4.0')
    assert run(tmp_path, [good, EN]) == []


def test_native_requires_script_letter(tmp_path):
    bad = dict(GOOD, prompt_id='INT901_te_native', form='native', text=chr(0x0C67))
    assert any('native' in e for e in run(tmp_path, [bad, EN]))


def test_native_rejects_other_indic_script(tmp_path):
    bad = dict(GOOD, prompt_id='INT901_te_native', form='native', text=chr(0x0C05)+chr(0x0905))
    assert any('native' in e for e in run(tmp_path, [bad, EN]))


def test_native_allows_technical_term(tmp_path):
    good = dict(GOOD, prompt_id='INT901_te_native', form='native', text=chr(0x0C05)+chr(32)+'Python')
    assert run(tmp_path, [good, EN]) == []



def test_validator_normalized_duplicates(tmp_path):
    pairs = [
        ("Caf\u00e9", "Cafe\u0301"),
        ("Hello", "Hel\u200blo"),
        ("Hello", "Hel\ufefflo"),
        ("Hello", "Hel\u2060lo"),
        ("Stra\u00dfe", "STRASSE"),
        ("Hello", "  hello  "),
    ]

    for first, second in pairs:
        a = dict(EN, text=first)

        b = dict(
            EN,
            intent_id="INT904",
            prompt_id="INT904_en_english",
            text=second,
        )

        errors = run(tmp_path, [a, b])

        assert any(
            "duplicate text" in error
            for error in errors
        ), (first, second, errors)


def test_validator_preserves_joiners(tmp_path):
    for joiner in ("\u200c", "\u200d"):
        a = dict(EN, text="Hello")

        b = dict(
            EN,
            intent_id="INT904",
            prompt_id="INT904_en_english",
            text="Hel" + joiner + "lo",
        )

        assert run(tmp_path, [a, b]) == []



def test_latin_accented_letters_accepted(tmp_path):
    for text in (
        "Caf\u00e9",
        "Cafe\u0301",
        "Ma\u00f1ana",
        "M\u00fcnchen",
        "Namask\u0101ram",
    ):
        assert run(tmp_path, [dict(EN, text=text)]) == []


def test_non_latin_letters_rejected(tmp_path):
    for letter in (
        "\u0c05",
        "\u0b85",
        "\u0905",
        "\u4e2d",
        "\u0416",
        "\u03a9",
        "\u0627",
    ):
        errors = run(
            tmp_path,
            [dict(EN, text="Hello " + letter)],
        )

        assert any(
            "Latin script only" in error
            for error in errors
        )
