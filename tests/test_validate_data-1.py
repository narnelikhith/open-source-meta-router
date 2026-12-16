import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import validate_data as v  # noqa: E402

PILOT = Path(__file__).resolve().parents[1] / "data" / "prompts" / "pilot.jsonl"

GOOD = {
    "intent_id": "INT001", "prompt_id": "INT001_te_romanized", "language": "te",
    "form": "romanized", "task": "factual", "difficulty": "easy",
    "text": "Bharatadesha rajadhani edi?", "reference": "New Delhi",
    "reference_type": "short_answer", "provenance": "machine",
    "review_status": "unreviewed", "source_prompt_id": "INT001_en_english",
    "transliteration_tool": None, "source_license": None, "split": "train",
}
EN = dict(GOOD, prompt_id="INT001_en_english", language="en", form="english",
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
    if not PILOT.exists():
        return
    n, errors = v.validate(str(PILOT), full_matrix=True)
    assert errors == [] and n == 50


def test_bad_enum_fails(tmp_path):
    assert run(tmp_path, [dict(GOOD, task="poetry"), EN])


def test_duplicate_id_fails(tmp_path):
    assert any("duplicate prompt_id" in e for e in run(tmp_path, [GOOD, GOOD, EN]))


def test_mislabeled_native_form_fails(tmp_path):
    bad = dict(GOOD, prompt_id="INT001_te_native", form="native")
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
