"""Executable answer checks for the twelve new reasoning intent groups.

The structured fixtures describe the authored problem facts. Recomputing
their answers validates the logic, not natural-language equivalence.
Literal checks tie the facts, tables and computed answer blocks to the
rendered variants. See docs/reasoning_expansion.md for review limitations.
"""
import hashlib
import json
import math
import re
from collections import Counter
from itertools import combinations, product
from pathlib import Path

import pytest

from src.audit_dataset import audit_records
from src.audit_translation import audit_translation_content
from src.expand_dataset import expand_intents, write_validated_dataset
from src.validate_data import EXPECTED_MATRIX, validate

ROOT = Path(__file__).resolve().parents[1]
PROMPTS = ROOT / "data/prompts"
INTENTS = ROOT / "data/intents"
BATCH = PROMPTS / "reasoning_expansion_candidate.jsonl"
BASES = [
    PROMPTS / "multilingual_expanded_v5_candidate.jsonl",
    PROMPTS / "chat_expansion_candidate.jsonl",
    PROMPTS / "factual_expansion_candidate.jsonl",
    PROMPTS / "summarization_expansion_candidate.jsonl",
    PROMPTS / "translation_expansion_candidate.jsonl",
]
SOURCES = [
    "all_intents_v5_candidate.json", "expansion_chat.json",
    "expansion_factual.json", "expansion_summarization.json",
    "expansion_translation.json", "expansion_reasoning.json",
]
BASE_HASHES = [
    "ea9a8160c3948656a25c3ae2bb42359faadf4fbb2af183ab02ba04fe4a89737e",
    "f6cc623dac747d3f1ad00e185d69902c71a37a2a22590c5cb1fa6754d2234b0f",
    "a1bded815f6aff46d98d383503de927732b0e184ae34e3fbdf73c89314b0d23c",
    "e7f9584c1e9ec1af4e6ea369e3adc9a6655f2448a9db72c9d05951d3aa81e73a",
    "56e20be0af591ffa7aa3bc8ce275e4fe352a7052956186b2ddfafd4ccf153013",
]
IDS = [f"INT{i:03d}" for i in range(114, 126)]


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


CASES = load(INTENTS / "reasoning_reference_cases.json")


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


def minutes(t):
    h, m = map(int, t.split(":"))
    assert 0 <= h < 24 and 0 <= m < 60
    return h * 60 + m


def clock(t):
    return f"{t // 60:02d}:{t % 60:02d}"


def allocation_violations(allocation, minima, supply):
    violations = []
    for station, pair in minima.items():
        given = allocation[station]
        for i, resource in enumerate("XY"):
            if given[i] < pair[i] or type(given[i]) is not int or given[i] < 0:
                violations.append(f"{station}.{resource}.minimum")
    totals = [sum(pair[i] for pair in allocation.values()) for i in range(2)]
    for i, resource in enumerate("XY"):
        if totals[i] > supply[i]:
            violations.append(f"{resource}.supply")
    return violations, totals


def solve(kind, f):
    """Compute the answer from facts only; never read the expected answer."""
    if kind == "weekday":
        days = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
        assert f["cycle"] == len(days) and f["today_index"] == 0
        weeks, remainder = divmod(f["offset"], len(days))
        return dict(weekday=days[(days.index(f["start"]) + remainder) % len(days)],
                    weeks=weeks, remaining_days=remainder)
    if kind == "container":
        remaining = {label: capacity - f["volume"] for label, capacity in f["capacities"].items()}
        valid = [label for label, space in remaining.items() if space >= f["free_min"] >= 0]
        return dict(valid=valid, remaining=remaining)
    if kind == "contradiction":
        # Exhaust all admissible states of this one lamp at this one instant.
        assert set(f["states"]) == {"on", "off"}
        minutes(f["time"])
        return dict(jointly_true=any(s == f["statement_A"] and s == f["statement_B"] for s in f["states"]))
    if kind == "stock":
        assert f["issued"] <= f["start"]
        remaining = f["start"] - f["issued"] + f["received"]
        return dict(final=remaining, met=remaining >= f["minimum"],
                    shortfall=max(0, f["minimum"] - remaining))
    if kind == "intervals":
        ps, pe = map(minutes, f["appointment"])
        assert ps < pe
        overlaps, durations = {}, {}
        for label, interval in f["meetings"].items():
            start, end = map(minutes, interval)
            assert start < end
            lo, hi = max(start, ps), min(end, pe)
            durations[label] = max(0, hi - lo)
            if lo < hi:
                overlaps[label] = [clock(lo), clock(hi)]
        return dict(overlaps=overlaps, duration_minutes=durations)
    if kind == "points":
        totals = {team: sum(n * p for n, p in zip(results, f["points"]))
                  for team, results in f["teams"].items()}
        ranks = {team: (total, f["teams"][team][0]) for team, total in totals.items()}
        first = [team for team, rank in ranks.items() if rank == max(ranks.values())]
        return dict(totals=totals, first=first)
    if kind == "necessary_conditions":
        ruled_out = {}
        # Enumerate truth assignments. H => observation, never the converse.
        for plant, observations in f["plants"].items():
            hypotheses = list(f["requires"])
            compatible = [
                assignment for assignment in product((False, True), repeat=len(hypotheses))
                if all(not active or observations[f["requires"][h][0]] == f["requires"][h][1]
                       for h, active in zip(hypotheses, assignment))
            ]
            ruled_out[plant] = [h for i, h in enumerate(hypotheses) if not any(a[i] for a in compatible)]
            assert tuple(False for _ in hypotheses) in compatible
        return dict(ruled_out=ruled_out, cause_proven=False)
    if kind == "subset":
        weights, under_limit, valid = {}, [], []
        for labels in combinations(f["items"], f["size"]):
            name = "".join(labels)
            weight = sum(f["items"][label][0] for label in labels)
            capabilities = set().union(*(set(f["items"][label][1]) for label in labels))
            weights[name] = weight
            if weight <= f["limit"]:
                under_limit.append(name)
                if set(f["required"]) <= capabilities:
                    valid.append(name)
        return dict(under_limit=under_limit, valid=valid, weights=weights)
    if kind == "path":
        costs = {}
        # Exhaust the allowed directed paths; a path cannot repeat a vertex.
        # The fixture is acyclic, so no repeated-vertex walk can improve it.
        def visit(path, travel):
            if path[-1] == f["target"]:
                costs["→".join(path)] = travel + f["penalty"] * (len(path) - 2)
                return
            for a, b, duration in f["edges"]:
                if a == path[-1]:
                    assert b not in path, "fixture must be acyclic"
                    assert duration >= 0
                    visit(path + [b], travel + duration)
        visit([f["source"]], 0)
        best = [path for path, cost in costs.items() if cost == min(costs.values())]
        return dict(costs=costs, best=best)
    if kind == "inclusion_exclusion":
        union = f["a"] + f["b"] - f["both"]
        assert 0 <= f["both"] <= min(f["a"], f["b"])
        assert max(f["a"], f["b"]) <= union <= f["total"]
        return dict(union=union,
                    inconsistent="reported_union" if f["reported_union"] != union else None,
                    neither=f["total"] - union)
    if kind == "allocation":
        violations, totals = allocation_violations(f["proposal"], f["minima"], f["supply"])
        # Feasible construction; unused resources are allowed. Prove it
        # satisfies every inequality instead of assuming it is unique.
        example = f["minima"]
        errors, example_totals = allocation_violations(example, f["minima"], f["supply"])
        assert not errors
        return dict(feasible=not violations, violations=violations, proposal_totals=totals,
                    example=example, example_totals=example_totals)
    if kind == "counterexample":
        # Divisibility truth values repeat with this period.
        divisors, conclusion = f["premise_divisors"], f["conclusion_divisor"]
        period = math.lcm(*divisors, conclusion)
        smallest = next(n for n in range(1, period + 1)
                        if all(n % d == 0 for d in divisors) and n % conclusion != 0)
        return dict(smallest=smallest, quotients=[smallest // d for d in divisors],
                    remainder=smallest % conclusion)
    raise AssertionError(f"unknown reasoning task: {kind}")


def render_blocks(kind, f, answer):
    """Reconstruct invariant numeric/symbolic passages from the solved facts."""
    prompt, reference = "", ""
    if kind == "weekday":
        reference = f'{f["offset"]} = {answer["weeks"]} × {f["cycle"]} + {answer["remaining_days"]}'
    elif kind == "container":
        prompt = "\n".join(f"{k}: {v}" for k, v in f["capacities"].items())
        volume, free = f["volume"], f["free_min"]
        lines = []
        for k, capacity in f["capacities"].items():
            remaining = answer["remaining"][k]
            if remaining < 0:
                lines.append(f"{k}: {capacity} < {volume}")
            else:
                line = f"{k}: {capacity} − {volume} = {remaining}"
                if remaining < free:
                    line += f" < {free}"
                lines.append(line)
        reference = "\n".join(lines)
    elif kind == "stock":
        reference = (f'{f["start"]} − {f["issued"]} + {f["received"]} = {answer["final"]}\n'
                     f'{f["minimum"]} − {answer["final"]} = {answer["shortfall"]}')
    elif kind == "intervals":
        intervals = dict(f["meetings"], P=f["appointment"])
        prompt = "\n".join(f"{k}: [{v[0]}, {v[1]})" for k, v in intervals.items())
    elif kind == "points":
        prompt = "\n".join(f"{k}: " + ", ".join(map(str, v)) for k, v in f["teams"].items())
        reference = "\n".join(
            f"{k}: " + " + ".join(f"{n} × {p}" for n, p in zip(v, f["points"]))
            + f' = {answer["totals"][k]}' for k, v in f["teams"].items()
        )
    elif kind == "necessary_conditions":
        prompt = "\n".join(f"{k}: {v[0]}, {v[1]}" for k, v in f["plants"].items())
    elif kind == "subset":
        prompt = "\n".join(f"{k}: {v[0]}, " + ", ".join(v[1]) for k, v in f["items"].items())
        reference = "\n".join(f"{k}: {v}" for k, v in answer["weights"].items())
    elif kind == "path":
        prompt = "\n".join(f"{a}→{b}: {t}" for a, b, t in f["edges"])
        lookup = {(a, b): t for a, b, t in f["edges"]}
        lines = []
        for path, total in answer["costs"].items():
            nodes = path.split("→")
            durations = [lookup[pair] for pair in zip(nodes, nodes[1:])]
            transfers = len(nodes) - 2
            if transfers == 0:
                line = f"{path}: {total}"
            else:
                penalty = str(f["penalty"]) if transfers == 1 else f'{transfers} × {f["penalty"]}'
                line = f"{path}: " + " + ".join(map(str, durations)) + f" + {penalty} = {total}"
            lines.append(line)
        reference = "\n".join(lines)
    elif kind == "inclusion_exclusion":
        prompt = (f'N = {f["total"]}\nA = {f["a"]}\nB = {f["b"]}\n'
                  f'A∩B = {f["both"]}\nA∪B = {f["reported_union"]}')
        reference = (f'{f["a"]} + {f["b"]} − {f["both"]} = {answer["union"]} ≤ {f["total"]}\n'
                     f'{f["reported_union"]} ≠ {answer["union"]}')
    elif kind == "allocation":
        def lines(values):
            return [f"{k}: ({v[0]}, {v[1]})" for k, v in values.items()]
        prompt = "\n".join([f'({f["supply"][0]}, {f["supply"][1]})']
                           + lines(f["minima"]) + lines(f["proposal"]))
        def total_lines(allocation, totals):
            result = []
            for i, k in enumerate("XY"):
                expression = " + ".join(str(v[i]) for v in allocation.values())
                op = "≤" if totals[i] <= f["supply"][i] else ">"
                result.append(f"{k}: {expression} = {totals[i]} {op} {f['supply'][i]}")
            return result
        reference = "\n".join(total_lines(f["proposal"], answer["proposal_totals"])
                              + [f'A: {f["proposal"]["A"][1]} < {f["minima"]["A"][1]}', ""]
                              + lines(answer["example"])
                              + total_lines(answer["example"], answer["example_totals"]))
    elif kind == "counterexample":
        n = answer["smallest"]
        reference = (str(n) + " = " + " = ".join(f"{d} × {q}" for d, q in zip(f["premise_divisors"], answer["quotients"]))
                     + f'\n0 < {n} < {f["conclusion_divisor"]}')
    return prompt, reference


@pytest.mark.parametrize("intent_id", IDS)
def test_reasoning_reference_solution(intent_id):
    case = CASES[intent_id]
    solution = solve(case["kind"], case["facts"])
    assert solution == case["expected"]
    # Block generation uses the newly computed answer, not frozen expected
    # strings. Verify that the authored data actually contains those blocks.
    prompt, reference = render_blocks(case["kind"], case["facts"], solution)
    assert prompt == case["prompt_block"]
    assert reference == case["reference_block"]
    variants = [r for r in batch_rows() if r["intent_id"] == intent_id]
    assert len(variants) == 10
    for row in variants:
        if prompt:
            assert row["text"].endswith("\n\n" + prompt)
        if reference:
            assert row["reference"].endswith("\n\n" + reference)


def test_reasoning_intents_match_briefs_and_allocation():
    intents = load(INTENTS / SOURCES[-1])
    briefs = [b for b in load(INTENTS / "expansion_briefs.json") if b["task"] == "reasoning"]
    assert [r["intent_id"] for r in intents] == IDS == list(CASES)
    assert len(briefs) == 12
    for intent, brief in zip(intents, briefs):
        assert all(intent[k] == brief[k] for k in ("intent_id", "task", "difficulty"))
    rows = batch_rows()
    allocations = {r["intent_id"]: r["split"] for r in load(PROMPTS / "intent_allocation_full.json")}
    for iid in IDS:
        group = [r for r in rows if r["intent_id"] == iid]
        assert {(r["language"], r["form"]) for r in group} == EXPECTED_MATRIX
        assert len({r["text"] for r in group}) == 10
        assert all(r["split"] == allocations[iid] for r in group)
        assert all(r["reference_type"] == "short_answer" for r in group)


def test_reasoning_batch_rebuild_and_manifest(tmp_path):
    rows = batch_rows()
    rebuilt = tmp_path / "reasoning.jsonl"
    assert write_validated_dataset(rows, rebuilt) == 120
    assert rebuilt.read_bytes() == BATCH.read_bytes()
    assert validate(BATCH, full_matrix=True) == (120, [])
    manifest = load(BATCH.with_suffix(".manifest.json"))
    assert manifest["dataset_file"] == BATCH.name
    assert manifest["dataset_sha256"] == digest(BATCH)
    assert manifest["intent_count"] == 12 and manifest["prompt_count"] == 120
    assert manifest["target_intents"] == 150 and manifest["target_prompts"] == 1500
    for field, expected in (
        ("language", {"en": 12, "te": 36, "ta": 36, "hi": 36}),
        ("form", {"english": 12, "native": 36, "romanized": 36, "codemixed": 36}),
        ("task", {"reasoning": 120}),
        ("split", {"train": 60, "val": 10, "test": 50}),
        ("provenance", {"machine": 120}),
        ("review_status", {"unreviewed": 120}),
    ):
        assert Counter(r[field] for r in rows) == expected
        assert manifest[f"{field}_counts"] == expected
    assert Counter(r["difficulty"] for r in rows) == {"easy": 40, "medium": 40, "hard": 40}
    assert all(r["schema_version"] == 2 and r["instruction"] is None and r["source_text"] is None for r in rows)


def test_number_multisets_and_non_numeric_answer_anchors():
    # Allow localized word order to differ; exact block assertions above
    # ensure each number stays attached to the correct row or label.
    weekday_names = {
        "en_english": ("Wednesday", "Friday"),
        "te_native": ("బుధవారం", "శుక్రవారం"),
        "te_romanized": ("Budhavaaram", "Sukravaaram"),
        "te_codemixed": ("Budhavaaram", "Friday"),
        "ta_native": ("புதன்கிழமை", "வெள்ளிக்கிழமை"),
        "ta_romanized": ("Budhankizhamai", "Vellikizhamai"),
        "ta_codemixed": ("Budhankizhamai", "Friday"),
        "hi_native": ("बुधवार", "शुक्रवार"),
        "hi_romanized": ("Budhvaar", "Shukravaar"),
        "hi_codemixed": ("Wednesday", "Friday"),
    }
    negative = {"en": "No", "te": ("కాదు", "లేదు", "Kaadu", "Ledu"),
                "ta": ("முடியாது", "இல்லை", "Mudiyaadhu", "Illai", "Illa"),
                "hi": ("नहीं", "Nahin")}
    for row in batch_rows():
        iid = row["intent_id"]
        case = CASES[iid]
        assert Counter(re.findall(r"\d+", row["text"])) == Counter(case["prompt_numbers"]), row["prompt_id"]
        assert Counter(re.findall(r"\d+", row["reference"])) == Counter(case["reference_numbers"]), row["prompt_id"]
        if iid == "INT114":
            start, answer = weekday_names[row["language"] + "_" + row["form"]]
            assert start in row["text"]
            assert answer in re.split(r"[.।!?]", row["reference"], maxsplit=1)[0]
        if iid in ("INT116", "INT117", "INT124"):
            assert row["reference"].startswith(negative[row["language"]])
        if iid == "INT115":
            assert "C" in row["reference"] and "A" in row["reference"] and "B" in row["reference"]
        if iid == "INT118":
            assert "B" in row["reference"] and "10:00" in row["reference"] and "10:45" in row["reference"]
        if iid == "INT120":
            assert all(word in row["reference"] for word in ("A", "B", "C", "H1", "H2"))
        if iid == "INT122":
            assert row["reference"].startswith("S→A→T")


def test_reasoning_edge_cases_and_alternative_allocations():
    # Check that answer logic responds to changes in inputs rather than
    # returning constants for a particular intent.
    f = CASES["INT118"]["facts"]
    assert solve("intervals", f)["duration_minutes"] == {"A": 0, "B": 45, "C": 0}
    assert solve("intervals", dict(f, appointment=["10:45", "11:00"]))["overlaps"] == {}
    f = CASES["INT119"]["facts"]
    assert solve("points", dict(f, teams={"A": [3, 2, 1], "B": [3, 2, 1]}))["first"] == ["A", "B"]
    f = CASES["INT121"]["facts"]
    assert solve("subset", dict(f, limit=7))["valid"] == ["AC", "AD", "BC"]
    f = CASES["INT124"]["facts"]
    # A different feasible allocation is legal: no unique answer is required.
    assert allocation_violations({"A": [4, 2], "B": [4, 3], "C": [2, 5]},
                                 f["minima"], f["supply"]) == ([], [10, 10])


def test_reasoning_combined_dataset_and_audits(tmp_path):
    assert [digest(p) for p in BASES] == BASE_HASHES
    rows = generate([r for source in SOURCES for r in load(INTENTS / source)])
    combined = tmp_path / "combined.jsonl"
    assert write_validated_dataset(rows, combined) == 1200
    components = BASES + [BATCH]
    assert combined.read_bytes() == b"".join(p.read_bytes() for p in components)
    assert validate(combined, full_matrix=True) == (1200, [])
    assert Counter(r["split"] for r in rows) == {"train": 720, "val": 140, "test": 340}
    assert Counter(r["task"] for r in rows)["reasoning"] == 200
    assert len({r["prompt_id"] for r in rows}) == 1200
    report = audit_records(rows)
    report.update(
        dataset_file="V5 + chat + factual + summarization + translation + reasoning (concatenation)",
        dataset_sha256=digest(combined),
        component_sha256={p.name: digest(p) for p in components},
        translation_content_audit=audit_translation_content(rows),
    )
    assert report == load(ROOT / "data/reviews/reasoning_expansion_audit.json")
    assert report["cross_split_pairs"] == 393200
    assert all(v == 0 for v in report["finding_counts"].values())
    assert report["translation_content_audit"]["cross_split_pairs"] == 432
    assert all(v == 0 for v in report["translation_content_audit"]["finding_counts"].values())
