"""Regression tests for the AI-assisted V4 dataset candidate.

These tests exercise observable, reproducible invariants and local reference
fixtures. They do not establish human linguistic accuracy or judge validity.
"""
from collections import Counter, defaultdict
from fractions import Fraction
from hashlib import sha256
from itertools import permutations, product
import json
from math import isqrt
from pathlib import Path

import pytest

from src.audit_dataset import audit_records
from src.expand_dataset import expand_intents, write_validated_dataset
from src.validate_data import EXPECTED_MATRIX, validate

ROOT = Path(__file__).resolve().parents[1]
PROMPTS = ROOT / "data/prompts"
V3 = PROMPTS / "multilingual_expanded_v3_candidate.jsonl"
V4 = PROMPTS / "multilingual_expanded_v4_candidate.jsonl"
CONFIG = ROOT / "configs/dataset_expansion_v4_candidate.json"
INTENTS = ROOT / "data/intents/all_intents_v4_candidate.json"
CORRECTIONS = ROOT / "data/reviews/ds06_v4_corrections.manifest.json"
AUDIT = ROOT / "data/reviews/ds06_v4_candidate_audit.json"
V3_SHA = "e501b658637b5b1011e8438346796de3ecad3c39d72b0e7e6cc4262bea2370eb"
V4_SHA = "0f4ac57fb8607f46fe6f0924c6122d3a65b722b832d97b63259d067fba15dbfb"


def load_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def rows(path):
    with path.open(encoding="utf-8") as stream:
        result = [json.loads(line) for line in stream]
    assert len({r["prompt_id"] for r in result}) == len(result)
    return {r["prompt_id"]: r for r in result}


@pytest.fixture(scope="module")
def candidate():
    return rows(V4)


@pytest.fixture(scope="module")
def source():
    return rows(V3)


@pytest.fixture(scope="module")
def ledger():
    return load_json(CORRECTIONS)


def test_v4_exact_hashes_and_full_matrix(source, candidate):
    assert digest(V3) == V3_SHA
    assert digest(V4) == V4_SHA
    count, errors = validate(V4, full_matrix=True)
    assert count == 600
    assert not errors
    assert list(source) == list(candidate)
    assert len(candidate) == 600
    groups = defaultdict(list)
    for row in candidate.values():
        groups[row["intent_id"]].append(row)
    assert len(groups) == 60
    assert Counter(r["split"] for r in candidate.values()) == {
        "train": 420, "val": 90, "test": 90}
    for group in groups.values():
        assert {(r["language"], r["form"]) for r in group} == EXPECTED_MATRIX
        assert len({r["split"] for r in group}) == 1


def test_v4_all_edits_are_logged_and_only_text_or_reference_changes(
        source, candidate, ledger):
    changes = {c["prompt_id"]: c for c in ledger["changes"]}
    assert len(changes) == len(ledger["changes"]) == 62
    assert set(changes) == {pid for pid in source if source[pid] != candidate[pid]}
    assert ledger["change_counts"] == {
        "records": 62, "intents": 16, "text": 42, "reference": 22, "both": 2,
        "additional_consistency_records": 23,
    }
    assert sum("text" in c["fields"] for c in changes.values()) == 42
    assert sum("reference" in c["fields"] for c in changes.values()) == 22
    assert len({c["intent_id"] for c in changes.values()}) == 16
    for pid, row in candidate.items():
        prior = source[pid]
        assert row.keys() == prior.keys()
        actual = {f: {"before": prior[f], "after": v}
                  for f, v in row.items() if prior[f] != v}
        assert set(actual) <= {"text", "reference"}
        assert actual == changes.get(pid, {}).get("fields", {})
        assert row["provenance"] == prior["provenance"] == "machine"
        assert row["review_status"] == prior["review_status"] == "unreviewed"
        if pid in changes:
            assert changes[pid]["intent_id"] == row["intent_id"]
            assert changes[pid]["reason"]
            assert changes[pid]["review_type"] == "ai_assisted"


def test_v4_review_decisions_account_for_all_205_without_human_claim(
        ledger, candidate):
    decisions = {d["prompt_id"]: d for d in ledger["source_decisions"]}
    assert len(decisions) == len(ledger["source_decisions"]) == 205
    assert ledger["annotation_count"] == ledger["source_row_bound_annotations"] == 205
    assert ledger["unique_prompt_count"] == 205
    assert ledger["review_type"] == "ai_assisted"
    assert ledger["independent_human_review_count"] == 0
    assert ledger["duplicate_annotation_ids"] == ledger["duplicate_prompt_ids"] == 0
    assert ledger["conflicting_annotation_decisions"] == 0
    assert Counter(d["source_assessment"] for d in decisions.values()) == {
        "accept": 166, "accept_with_corrections": 29, "uncertain": 10}
    assert Counter(d["decision"] for d in decisions.values()) == ledger["decision_counts"] == {
        "accepted_unchanged": 160, "applied_as_proposed": 25,
        "applied_with_refinement": 4, "adjudicated_ai_assisted": 10,
        "superseded_by_consistency_correction": 6}
    changed = {c["prompt_id"] for c in ledger["changes"]}
    assert changed & set(decisions) == {
        pid for pid, d in decisions.items() if d["decision"] != "accepted_unchanged"}
    assert all(pid in candidate for pid in decisions)
    assert Counter(candidate[pid]["split"] for pid in decisions) == {
        "train": 96, "val": 19, "test": 90}
    # Aggregate public ledger must not include private reviewer records.
    assert all(set(d) == {"prompt_id", "source_assessment", "decision"}
               for d in decisions.values())


def test_v4_regeneration_matches_bytes(tmp_path):
    rebuilt = expand_intents(
        load_json(INTENTS), load_json(PROMPTS / "intent_allocation.json"),
        config=load_json(CONFIG), require_complete=True)
    out = tmp_path / "rebuilt.jsonl"
    assert write_validated_dataset(rebuilt, out) == 600
    assert out.read_bytes() == V4.read_bytes()


def test_v4_manifest_and_recomputed_lexical_audit(candidate, ledger):
    manifest = load_json(V4.with_suffix(".manifest.json"))
    assert manifest["dataset_sha256"] == ledger["candidate_dataset_sha256"] == V4_SHA
    assert manifest["parent_dataset_sha256"] == ledger["source_dataset_sha256"] == V3_SHA
    assert manifest["correction_manifest"] == CORRECTIONS.name
    assert manifest["correction_manifest_sha256"] == digest(CORRECTIONS)
    assert manifest["review_type"] == "ai_assisted"
    assert manifest["independent_human_review_count"] == 0
    assert manifest["intent_count"] == 60
    assert manifest["prompt_count"] == 600
    assert manifest["split_counts"] == {"train": 420, "val": 90, "test": 90}
    assert manifest["review_status_counts"] == {"unreviewed": 600}
    recomputed = audit_records(list(candidate.values()))
    recomputed.update(dataset_file=V4.name, dataset_sha256=V4_SHA)
    assert recomputed == load_json(AUDIT)
    assert recomputed["cross_split_pairs"] == 83700
    assert all(n == 0 for n in recomputed["finding_counts"].values())


def test_translation_structure_and_int037_shared_reference(source, candidate, ledger):
    grouped = defaultdict(list)
    for row in candidate.values():
        if row["task"] == "translate":
            grouped[row["intent_id"]].append(row)
            # Only reference adjudication is allowed for the translation task.
            assert row["text"] == source[row["prompt_id"]]["text"]
            assert row["text"] == row["instruction"] + "\n\n" + row["source_text"]
    assert len(grouped) == 8
    for group in grouped.values():
        assert len(group) == 10
        for field in ("source_text", "source_language", "target_language", "reference"):
            assert len({r[field] for r in group}) == 1
    assert ledger["distinct_uncertain_reference_suggestions"] == 1
    uncertain = {d["prompt_id"] for d in ledger["source_decisions"]
                 if d["source_assessment"] == "uncertain"}
    assert uncertain == {r["prompt_id"] for r in grouped["INT037"]}
    for row in grouped["INT037"]:
        assert row["target_language"] == "ta"
        assert row["reference"].endswith("எனவே சீரான இடைவெளிகளில் கண்காணிப்பது அவசியம்.")
        assert "தேவையான தர அளவுகோல்களைப்" in row["reference"]
        assert "தொடர்ச்சியான கண்காணிப்பு" not in row["reference"]
        assert row["reference"] != source[row["prompt_id"]]["reference"]


def test_e_waste_reference_correction_applied_to_every_form(source, candidate):
    group = [r for r in candidate.values() if r["intent_id"] == "INT027"]
    assert len(group) == 10
    for row in group:
        old = source[row["prompt_id"]]
        assert row["text"] == old["text"]
        assert row["reference"] != old["reference"]
        # A semicolon separates the repair clause from the recycling clause.
        assert ";" in row["reference"]
        assert row["reference"].count("।" if row["form"] == "native"
                                      and row["language"] == "hi" else ".") == 2
    english = candidate["INT027_en_english"]["reference"]
    assert "Repairing usable devices extends their lifespan;" in english
    assert "authorized recycling facilities can recover valuable materials" in english


@pytest.mark.parametrize("intent", ["INT056", "INT058", "INT059", "INT060", "INT062", "INT064"])
def test_tamil_integer_domain_explicit(intent, candidate):
    native = candidate[f"{intent}_ta_native"]["text"]
    roman = candidate[f"{intent}_ta_romanized"]["text"]
    assert "எதிர்மறை" in native and "பூச்சிய" in native and "நேர்மறை" in native
    assert "edhirmarai" in roman and "poochiy" in roman and "nermarai" in roman


def test_all_interval_forms_preserve_signature_constraint_and_reference(
        source, candidate):
    group = [r for r in candidate.values() if r["intent_id"] == "INT064"]
    assert len(group) == 10
    for row in group:
        assert row["text"] != source[row["prompt_id"]]["text"]
        assert "merge_intervals(intervals)" in row["text"]
        assert "<=" in row["text"]
        assert "1" in row["text"]
        assert row["reference"] == source[row["prompt_id"]]["reference"]
    assert "disjoint intervals" in candidate["INT064_en_english"]["text"]
    assert "1 less than the start" in candidate["INT064_en_english"]["text"]


def test_mathematical_references_all_forms(candidate):
    # Compute independently from the English control parameters.
    x = Fraction(19 + 9, 14)  # 2x + 3(4x-3) = 19
    y = 4*x - 3
    expected = {
        "INT046": 48 + 36 - 19,
        "INT047": 1200 * Fraction(85, 100),
        "INT048": Fraction(64 * 3, 8),
        "INT049": Fraction(25 - 4 + 15, 6),
        "INT050": Fraction(sum(a+b == 8 for a,b in product(range(1,7), repeat=2)), 36),
        "INT051": isqrt(9**2 + 12**2),
        "INT052": sum(7+4*i for i in range(20)),
        "INT053": x+y,
        "INT054": Fraction(40*5, 60*2+40*5),
        # Completing the square: w(60-2w)=450-2(w-15)^2.
        "INT055": Fraction(60**2, 8),
    }
    count = 0
    for row in candidate.values():
        if row["task"] == "math":
            assert Fraction(row["reference"]) == expected[row["intent_id"]]
            count += 1
    assert count == 100


def test_reasoning_constraints_independent_enumeration(candidate):
    orders = [p for p in permutations("ABCD")
              if p.index("A") < p.index("C") < p.index("D")
              and p.index("B") == p.index("A")+1]
    assert orders == [tuple("ABCD")]
    qualifies = [name for name, marks, attendance, before in
                 [("Asha",85,92,True), ("Ravi",95,85,True), ("Meena",88,95,False)]
                 if marks >= 80 and attendance >= 90 and before]
    assert qualifies == ["Asha"]
    solutions = [p for p in "ABC" if sum((p!="A", p=="C", p!="C"))==1]
    assert solutions == ["A"]
    assert candidate["INT041_en_english"]["reference"].startswith("A, B, C, D.")
    assert candidate["INT043_en_english"]["reference"].startswith("Only Asha qualifies.")
    assert candidate["INT045_en_english"]["reference"].startswith("Box A contains the prize.")
    for r in candidate.values():
        if r["intent_id"] == "INT043":
            assert all(n in r["text"] for n in ["80","90","85","92","95","88"])


def reference_function(candidate, intent, name):
    # Only trusted repository reference fixtures are executed, not model output.
    group = [r for r in candidate.values() if r["intent_id"] == intent]
    assert len(group) == 10
    assert len({r["reference"] for r in group}) == 1
    assert all(name + "(" in r["text"] for r in group)
    ns = {}
    exec(compile(group[0]["reference"], intent, "exec"), ns)
    return ns[name]


@pytest.mark.parametrize("intent,name,cases", [
    ("INT056","is_even", [((-11,),False),((-10,),True),((0,),True),((9,),False)]),
    ("INT057","reverse_string", [(("",),""),(("a త ம",),"ம త a")]),
    ("INT058","find_max", [(([-9,-3,-7],),-3),(([0],),0)]),
    ("INT059","binary_search", [(([-7,-3,0,5],-7),0),(([-7,-3,0,5],5),3),
                             (([-7,-3,0,5],-2),-1),(([],2),-1)]),
    ("INT060","is_prime", [((-11,),False),((0,),False),((1,),False),((2,),True),((49,),False),((97,),True)]),
    ("INT061","char_frequency", [(("Aa A",),{"A":2,"a":1," ":1}),(("",),{})]),
    ("INT062","remove_duplicates", [(([-2,-1,-2,0,-1],),[-2,-1,0]),(([],),[])]),
    ("INT063","is_balanced", [(("([]{})",),True),(("([)]",),False),(("]",),False),(("",),True)]),
    ("INT064","merge_intervals", [(([[1,2],[2,5]],),[[1,5]]),(([[1,2],[3,4]],),[[1,2],[3,4]]),
                                 (([[-5,-2],[-2,0],[1,2]],),[[-5,0],[1,2]]),
                                 (([[3,4],[1,1],[1,3]],),[[1,4]]),(([],),[])]),
    ("INT065","longest_unique_substring", [(("abba",),2),(("abcabcbb",),3),(("",),0),(("aaaa",),1)]),
])
def test_coding_reference_shared_and_executable(candidate, intent, name, cases):
    fn = reference_function(candidate, intent, name)
    for args, expected in cases:
        actual = fn(*args)
        assert type(actual) is type(expected)
        assert actual == expected


def test_exhaustive_small_brackets(candidate):
    fn = reference_function(candidate, "INT063", "is_balanced")
    for n in range(6):
        for chars in product("()[]{}", repeat=n):
            s = "".join(chars)
            rest = s
            while any(pair in rest for pair in ("()", "[]", "{}")):
                for pair in ("()", "[]", "{}"):
                    rest = rest.replace(pair, "")
            assert fn(s) is (rest == "")


def test_exhaustive_small_prime_and_signed_evenness(candidate):
    prime = reference_function(candidate, "INT060", "is_prime")
    even = reference_function(candidate, "INT056", "is_even")
    for n in range(-100, 301):
        assert prime(n) is (n >= 2 and all(n%d != 0 for d in range(2,n)))
        assert even(n) is (n in range(-100, 301, 2))


def test_exhaustive_small_unique_substrings(candidate):
    fn = reference_function(candidate, "INT065", "longest_unique_substring")
    for n in range(7):
        for chars in product("abc", repeat=n):
            s = "".join(chars)
            expected = max(j-i for i in range(n+1) for j in range(i,n+1)
                           if len(set(s[i:j])) == j-i)
            assert fn(s) == expected


@pytest.fixture
def review_evidence(tmp_path, source, ledger):
    from src.review_dataset import _json_hash, _source_row
    pid = "INT009_hi_native"
    r = source[pid]
    change = next(c for c in ledger["changes"] if c["prompt_id"] == pid)
    annotation = {
        "annotation_id": "fixture-only", "prompt_id": pid,
        "intent_id": r["intent_id"], "schema_version": r["schema_version"],
        "dataset_fingerprint": V3_SHA, "dataset_version": V3.stem,
        "reviewer_id": "REV_999", "review_type": "ai_assisted",
        "timestamp": "2026-12-29T00:00:00+00:00",
        "source_row_fingerprint": _json_hash(_source_row(r, source)),
        "grammar_quality": "pass", "naturalness_quality": "pass",
        "script_correctness": "pass", "semantic_equivalence": "fail",
        "english_control_id": r["source_prompt_id"],
        "reference_correctness": "not_applicable",
        "overall_assessment": "accept_with_corrections",
        "notes": "Synthetic fixture for the verifier.",
        "suggested_text_correction": change["fields"]["text"]["after"],
    }
    mini = {**ledger, "annotation_count": 1, "source_decisions": [
        {"prompt_id": pid, "source_assessment": "accept_with_corrections",
         "decision": "applied_as_proposed"}], "changes": [change],
        "source_assessment_counts": {"accept_with_corrections": 1},
        "decision_counts": {"applied_as_proposed": 1}}
    manifest = tmp_path / "manifest.json"
    manifest.write_text(json.dumps(mini, ensure_ascii=False), encoding="utf-8")
    path = tmp_path / "annotations.jsonl"
    return manifest, path, annotation


def write_annotations(path, annotations):
    path.write_text("".join(json.dumps(a, ensure_ascii=False)+"\n"
                            for a in annotations), encoding="utf-8")


def test_private_annotation_manifest_verifier(review_evidence):
    from src.verify_review_manifest import verify_review_manifest
    manifest, path, a = review_evidence
    write_annotations(path, [a])
    report = verify_review_manifest(V3, manifest, [path])
    assert report["verified_annotations"] == 1
    assert not report["independent_human_verification"]


@pytest.mark.parametrize("mutation,message", [
    ("duplicate_id", "Duplicate/conflicting annotation ID"),
    ("duplicate_prompt", "Duplicate/conflicting prompt decision"),
    ("fingerprint", "Source binding mismatch"),
    ("row_fingerprint", "Source binding mismatch"),
    ("human", "Review type mismatch"),
    ("missing", "Annotation set does not match"),
    ("changed_proposal", "Reconciliation decision mismatch"),
])
def test_private_annotation_verifier_rejects_inconsistent_evidence(
        review_evidence, mutation, message):
    from src.verify_review_manifest import verify_review_manifest
    manifest, path, a = review_evidence
    records = [a]
    if mutation == "duplicate_id":
        records.append(dict(a))
    elif mutation == "duplicate_prompt":
        records.append({**a, "annotation_id": "other"})
    elif mutation == "fingerprint":
        a["dataset_fingerprint"] = "0"*64
    elif mutation == "row_fingerprint":
        a["source_row_fingerprint"] = "0"*64
    elif mutation == "human":
        a["review_type"] = "human"
    elif mutation == "missing":
        records = []
    elif mutation == "changed_proposal":
        a["suggested_text_correction"] += " Another proposal."
    write_annotations(path, records)
    with pytest.raises(ValueError, match=message):
        verify_review_manifest(V3, manifest, [path])


def test_numeric_tokens_across_all_forms(candidate):
    # Check every non-English row against its English control. INT044 uses
    # the localized word for "third" rather than the ASCII digit 3.
    import re
    third = {
        "INT044_hi_native": "तीसरी", "INT044_hi_romanized": "teesri",
        "INT044_ta_native": "மூன்றாவது", "INT044_ta_romanized": "moondraavadhu",
        "INT044_te_native": "మూడవ", "INT044_te_romanized": "moodava",
    }
    compared = 0
    for pid, row in candidate.items():
        if row["language"] == "en":
            continue
        expected = Counter(re.findall(r"\d+", candidate[row["source_prompt_id"]]["text"]))
        actual = Counter(re.findall(r"\d+", row["text"]))
        if pid in third:
            assert third[pid] in row["text"]
            actual["3"] += 1
        assert actual == expected, pid
        compared += 1
    assert compared == 540
