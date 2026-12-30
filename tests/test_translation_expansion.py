import hashlib
import json
import re
import unicodedata
from collections import Counter
from itertools import permutations
from pathlib import Path

import pytest

from src.audit_dataset import audit_records
from src.audit_translation import audit_translation_content
from src.expand_dataset import expand_intents, write_validated_dataset
from src.validate_data import EXPECTED_MATRIX, SCRIPT_RANGES, count_script, validate

ROOT = Path(__file__).resolve().parents[1]
PROMPTS = ROOT / "data/prompts"
INTENTS = ROOT / "data/intents"
BATCH = PROMPTS / "translation_expansion_candidate.jsonl"
BASES = [
    PROMPTS / "multilingual_expanded_v5_candidate.jsonl",
    PROMPTS / "chat_expansion_candidate.jsonl",
    PROMPTS / "factual_expansion_candidate.jsonl",
    PROMPTS / "summarization_expansion_candidate.jsonl",
]
SOURCES = [
    "all_intents_v5_candidate.json", "expansion_chat.json",
    "expansion_factual.json", "expansion_summarization.json",
    "expansion_translation.json",
]
BASE_HASHES = [
    "ea9a8160c3948656a25c3ae2bb42359faadf4fbb2af183ab02ba04fe4a89737e",
    "f6cc623dac747d3f1ad00e185d69902c71a37a2a22590c5cb1fa6754d2234b0f",
    "a1bded815f6aff46d98d383503de927732b0e184ae34e3fbdf73c89314b0d23c",
    "e7f9584c1e9ec1af4e6ea369e3adc9a6655f2448a9db72c9d05951d3aa81e73a",
]
LANGS = ("en", "te", "ta", "hi")
NUMERIC_FACTS = {
    "INT102": ["5"], "INT105": ["6"], "INT106": ["18"],
    "INT108": ["500", "48"], "INT109": ["10"], "INT110": ["12"],
    "INT111": ["120"], "INT112": ["9", "2"], "INT113": ["1500"],
}
# Pairs of literal evidence for key deadline, prohibition, condition and unit
# clauses. These catch accidental deletion or alteration, not mistranslations
# with the same tokens; linguistic assessment remains a separate gate.
CLAUSES = {
    "INT102": [("before 5 pm today", "आज शाम 5 बजे से पहले")],
    "INT103": [("సోమవారం", "on Monday"), ("ఇవ్వగలవా?", "Could you return")],
    "INT104": [("பக்கவாட்டுக் கதவு", "बगल के दरवाज़े")],
    "INT105": [("शाम 6 बजे", "மாலை 6 மணி"), ("अगर तुम्हें देर हो", "உனக்குத் தாமதமானால்")],
    "INT106": [("by 18 March", "మార్చి 18 నాటికి"), ("responsible for any damage", "ఏ నష్టానికైనా")],
    "INT107": [("ముందు మాత్రమే", "पहले ही"), ("మార్పు నమోదైనట్లు", "बदलाव दर्ज होने")],
    "INT108": [("சேதமின்றி", "without damage"), ("குறைந்தது 48 மணி நேரத்திற்கு முன்", "at least 48 hours before")],
    "INT109": [("केवल उस पर छपी तारीख", "ముద్రించిన తేదీకి మాత్రమే"), ("मना है", "నిషేధం"), ("10 या उससे अधिक", "10 మంది లేదా అంతకంటే ఎక్కువ")],
    "INT110": [("within 12 months", "12 மாதங்களுக்குள்"), ("even during that period", "அந்தக் காலத்தில்கூட"), ("original purchase receipt", "அசல் ரசீதை"), ("only after inspection", "ஆய்வில் உறுதி செய்யப்பட்ட பின்னரே")],
    "INT111": [("కనీసం 120 గంటలు", "குறைந்தது 120 மணி"), ("ఆమోదించాలి", "ஒப்புதல் அளிக்க வேண்டும்"), ("తుది నివేదికను కూడా", "இறுதி அறிக்கையையும்"), ("తర్వాత మాత్రమే", "பிறகே")],
    "INT112": [("செவ்வாய்க்கிழமை", "మంగళవారం"), ("காலை 9 மணி", "ఉదయం 9 గంటల"), ("பிற்பகல் 2 மணி", "మధ్యాహ్నం 2 గంటల"), ("மாறக்கூடும்", "మారవచ్చు"), ("நேரத்திற்குப் பிறகும்", "సమయం దాటినా")],
    "INT113": [("मूल टिकट या रसीदें", "Original tickets or receipts"), ("₹1500 से अधिक नहीं", "not exceed ₹1500"), ("पहले से लिखित अनुमति", "prior written approval"), ("कुल निर्धारित सीमा के भीतर", "within the same total limit")],
}


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def generate(intents):
    return expand_intents(
        intents, load(PROMPTS / "intent_allocation_full.json"),
        config=load(ROOT / "configs/dataset_expansion_full.json"),
        require_complete=False,
    )


def batch_rows():
    return generate(load(INTENTS / SOURCES[-1]))


def test_translation_intents_match_briefs_and_all_directions():
    intents = load(INTENTS / SOURCES[-1])
    briefs = [row for row in load(INTENTS / "expansion_briefs.json")
              if row["task"] == "translate"]
    assert len(intents) == len(briefs) == 12
    assert [r["intent_id"] for r in intents] == [f"INT{i:03d}" for i in range(102, 114)]
    for intent, brief in zip(intents, briefs):
        assert all(intent[k] == brief[k] for k in ("intent_id", "task", "difficulty", "target_language"))
        assert {v["source_language"] for v in intent["variants"].values()} == {brief["source_language"]}
    assert Counter((r["source_language"], r["target_language"]) for r in batch_rows()) == {
        pair: 10 for pair in permutations(LANGS, 2)
    }


def test_translation_batch_rebuild_and_manifest(tmp_path):
    rows = batch_rows()
    rebuilt = tmp_path / "translation.jsonl"
    assert write_validated_dataset(rows, rebuilt) == 120
    assert rebuilt.read_bytes() == BATCH.read_bytes()
    assert validate(BATCH, full_matrix=True) == (120, [])
    assert Counter(r["intent_id"] for r in rows) == {f"INT{i:03d}": 10 for i in range(102, 114)}
    manifest = load(BATCH.with_suffix(".manifest.json"))
    assert manifest["dataset_file"] == BATCH.name
    assert manifest["dataset_sha256"] == digest(BATCH)
    assert manifest["intent_count"] == 12 and manifest["prompt_count"] == 120
    assert manifest["target_intents"] == 150 and manifest["target_prompts"] == 1500
    for field, expected in (
        ("language", {"en": 12, "te": 36, "ta": 36, "hi": 36}),
        ("form", {"english": 12, "native": 36, "romanized": 36, "codemixed": 36}),
        ("task", {"translate": 120}),
        ("split", {"train": 60, "val": 10, "test": 50}),
        ("provenance", {"machine": 120}),
        ("review_status", {"unreviewed": 120}),
    ):
        assert Counter(r[field] for r in rows) == expected
        assert manifest[f"{field}_counts"] == expected
    assert Counter(r["difficulty"] for r in rows) == {"easy": 40, "medium": 40, "hard": 40}


def test_only_instruction_varies_and_source_target_are_constant():
    base = load(INTENTS / SOURCES[0])
    templates = {
        i["target_language"]: {k: v["instruction"] for k, v in i["variants"].items()}
        for i in base if i["intent_id"] in ("INT030", "INT031", "INT032", "INT033")
    }
    rows = batch_rows()
    allocations = {r["intent_id"]: r["split"] for r in load(PROMPTS / "intent_allocation_full.json")}
    for iid in sorted({r["intent_id"] for r in rows}):
        group = [r for r in rows if r["intent_id"] == iid]
        assert {(r["language"], r["form"]) for r in group} == EXPECTED_MATRIX
        for field in ("source_text", "reference", "source_language", "target_language", "split"):
            assert len({r[field] for r in group}) == 1, (iid, field)
        assert len({r["instruction"] for r in group}) == 10
        for row in group:
            key = row["language"] + "_" + row["form"]
            assert row["instruction"] == templates[row["target_language"]][key]
            assert row["text"] == row["instruction"] + "\n\n" + row["source_text"]
            assert row["split"] == allocations[iid]
            assert row["schema_version"] == 2 and row["reference_type"] == "translation"
            assert row["source_prompt_id"] == (None if row["language"] == "en" else iid + "_en_english")


def test_payload_scripts_follow_source_and_target_not_instruction():
    def check(text, language):
        assert text.strip() == text and text
        if language == "en":
            assert all(not c.isalpha() or "LATIN" in unicodedata.name(c, "") for c in text)
        else:
            assert count_script(text, language) > 0
            assert all(count_script(text, other) == 0 for other in SCRIPT_RANGES if other != language)
            lo, hi = SCRIPT_RANGES[language]
            assert all(not c.isalpha() or lo <= ord(c) <= hi for c in text)

    for row in batch_rows():
        check(row["source_text"], row["source_language"])
        check(row["reference"], row["target_language"])


def test_numeric_facts_and_key_clauses_preserved():
    for row in batch_rows():
        iid = row["intent_id"]
        source, ref = row["source_text"], row["reference"]
        assert re.findall(r"\d+", source) == NUMERIC_FACTS.get(iid, [])
        assert re.findall(r"\d+", ref) == NUMERIC_FACTS.get(iid, [])
        assert re.findall(r"₹\d+", source) == re.findall(r"₹\d+", ref)
        for source_clause, reference_clause in CLAUSES[iid]:
            assert source_clause in source, (iid, source_clause)
            assert reference_clause in ref, (iid, reference_clause)
        # Each source sentence has a corresponding reference sentence in this batch.
        assert len(re.findall(r"[.।!?](?=\s|$)", source)) == len(re.findall(r"[.।!?](?=\s|$)", ref))


def test_translation_combined_dataset_and_audits(tmp_path):
    assert [digest(p) for p in BASES] == BASE_HASHES
    rows = generate([row for source in SOURCES for row in load(INTENTS / source)])
    combined = tmp_path / "combined.jsonl"
    assert write_validated_dataset(rows, combined) == 1080
    components = BASES + [BATCH]
    assert combined.read_bytes() == b"".join(p.read_bytes() for p in components)
    assert validate(combined, full_matrix=True) == (1080, [])
    assert Counter(r["split"] for r in rows) == {"train": 660, "val": 130, "test": 290}
    assert Counter(r["task"] for r in rows)["translate"] == 200
    assert len({r["prompt_id"] for r in rows}) == 1080
    report = audit_records(rows)
    report.update(
        dataset_file="V5 + chat + factual + summarization + translation (concatenation)",
        dataset_sha256=digest(combined),
        component_sha256={p.name: digest(p) for p in components},
        translation_content_audit=audit_translation_content(rows),
    )
    assert report == load(ROOT / "data/reviews/translation_expansion_audit.json")
    assert report["cross_split_pairs"] == 314900
    assert all(v == 0 for v in report["finding_counts"].values())
    payload_audit = report["translation_content_audit"]
    assert payload_audit["translation_intent_count"] == 20
    assert payload_audit["payload_count"] == 40
    assert payload_audit["cross_split_pairs"] == 432
    assert all(v == 0 for v in payload_audit["finding_counts"].values())


def sample_row(iid, split, source, ref, source_lang="en", target_lang="hi"):
    return {
        "intent_id": iid, "task": "translate", "schema_version": 2, "split": split,
        "source_text": source, "source_language": source_lang, "reference": ref,
        "target_language": target_lang,
    }


@pytest.mark.parametrize("other, expected", [
    ("Return the borrowed camera by Friday afternoon.", "exact_duplicates"),
    ("  return the borrowed camera by friday afternoon.  ", "normalized_duplicates"),
    ("Return the borrowed camera by Friday afternoon!", "near_duplicates"),
])
def test_payload_audit_detects_cross_field_reuse(other, expected):
    # The English source of the train item resembles the English reference
    # of the test item; their direction and instructions may differ.
    a = sample_row("A", "train", "Return the borrowed camera by Friday afternoon.", "पहला वाक्य।")
    b = sample_row("B", "test", "दूसरा वाक्य।", other, "hi", "en")
    # Multiple instruction variants of A must not multiply comparisons.
    report = audit_translation_content([a, dict(a), b])
    assert report["cross_split_pairs"] == 4
    assert report["payload_count"] == 4
    assert report["finding_counts"][expected] == 1
    assert report[expected][0]["prompt_a"] == "A.source_text"
    assert report[expected][0]["prompt_b"] == "B.reference"


def test_payload_audit_rejects_conflicting_intent_data():
    a = sample_row("A", "train", "First passage.", "पहला वाक्य।")
    with pytest.raises(ValueError, match="inconsistent translation payload or split"):
        audit_translation_content([a, dict(a, reference="बदला हुआ वाक्य।")])
    with pytest.raises(ValueError, match="inconsistent translation payload or split"):
        audit_translation_content([a, dict(a, split="test")])
