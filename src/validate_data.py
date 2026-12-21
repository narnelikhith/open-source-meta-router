"""Validate prompt datasets against docs/schema.md. Run before any model sweep.

Usage: python src/validate_data.py data/prompts/pilot.jsonl [--full-matrix]
Exit code 0 = valid, 1 = errors found.
"""
import argparse
import json
import re
import sys
from collections import defaultdict
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, ValidationError, model_validator

LANGS = ("te", "ta", "hi", "en")
FORMS = ("native", "romanized", "codemixed", "english")
SCRIPT_RANGES = {"te": (0x0C00, 0x0C7F), "ta": (0x0B80, 0x0BFF), "hi": (0x0900, 0x097F)}
ID_RE = re.compile(r"^INT\d{3,}_(te|ta|hi|en)_(native|romanized|codemixed|english)$")
EXPECTED_MATRIX = {("en", "english")} | {(l, f) for l in ("te", "ta", "hi") for f in ("native", "romanized", "codemixed")}


class PromptRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")

    intent_id: str
    prompt_id: str
    language: Literal["te", "ta", "hi", "en"]
    form: Literal["native", "romanized", "codemixed", "english"]
    task: Literal["chat", "factual", "summarize", "translate", "reasoning", "math", "coding"]
    difficulty: Literal["easy", "medium", "hard"]
    text: str
    reference: Optional[str]
    reference_type: Literal["exact", "short_answer", "translation", "none"]
    provenance: Literal["human", "machine", "machine_human_edited", "external_dataset"]
    review_status: Literal["unreviewed", "native_reviewed"]
    source_prompt_id: Optional[str]
    transliteration_tool: Optional[str]
    source_license: Optional[str]
    split: Literal["train", "val", "test"]

    @model_validator(mode="after")
    def check_record(self):
        errs = []
        if not ID_RE.match(self.prompt_id):
            errs.append("prompt_id must look like INT001_te_romanized")
        elif self.prompt_id != f"{self.intent_id}_{self.language}_{self.form}":
            errs.append("prompt_id must equal intent_id_language_form")
        if (self.language == "en") != (self.form == "english"):
            errs.append("form 'english' is required for language 'en' and only for it")
        if not self.text.strip():
            errs.append("text is empty")
        if self.reference_type == "none" and self.reference is not None:
            errs.append("reference must be null when reference_type is 'none'")
        if self.reference_type != "none" and (not self.reference or not self.reference.strip()):
            errs.append("reference is required when reference_type is not 'none'")
        if self.language != "en" and not self.source_prompt_id:
            errs.append("non-English prompts need source_prompt_id")
        if self.language == "en" and self.source_prompt_id is not None:
            errs.append("English prompts must have source_prompt_id null")
        if self.review_status == "native_reviewed" and self.provenance == "machine":
            errs.append("native_reviewed prompts must use provenance human or machine_human_edited")
        if self.provenance == "external_dataset" and (not self.source_license or not self.source_license.strip()):
            errs.append("source_license is required for external_dataset provenance")
        errs += script_errors(self)
        if errs:
            raise ValueError("; ".join(errs))
        return self


def count_script(text, lang):
    lo, hi = SCRIPT_RANGES[lang]
    return sum(lo <= ord(c) <= hi and c.isalpha() for c in text)


def script_errors(r):
    errs = []
    non_ascii_letters = [c for c in r.text if ord(c) > 127 and c.isalpha()]
    if r.form == "native":
        n = count_script(r.text, r.language)
        if n == 0:
            errs.append(f"native text has no {r.language} script characters")
        if any(count_script(r.text, lang) > 0 for lang in SCRIPT_RANGES if lang != r.language):
            errs.append("native text contains letters from another supported Indic script")
        latin_words = re.findall(r"[A-Za-z]{3,}", r.text)
        if len(latin_words) > 3:
            errs.append("native text contains many Latin words")
    elif r.form in ("romanized", "codemixed", "english"):
        if non_ascii_letters:
            errs.append(f"{r.form} text must be Latin script only")
    return errs


def load(path):
    records, errors = [], []
    with open(path, encoding="utf-8") as f:
        for n, line in enumerate(f, 1):
            if not line.strip():
                errors.append(f"line {n}: blank line")
                continue
            try:
                obj = json.loads(line)
            except json.JSONDecodeError as e:
                errors.append(f"line {n}: invalid JSON ({e})")
                continue
            if not isinstance(obj, dict):
                errors.append(f"line {n}: JSON record must be an object")
                continue
            try:
                records.append((n, PromptRecord(**obj)))
            except ValidationError as e:
                for err in e.errors():
                    loc = ".".join(str(x) for x in err["loc"]) or "record"
                    errors.append(f"line {n}: {loc}: {err['msg']}")
    return records, errors


def validate(path, full_matrix=False):
    records, errors = load(path)

    if not records:
        errors.append("Dataset contains no valid records")
        return 0, errors

    seen = {}
    for n, r in records:
        if r.prompt_id in seen:
            errors.append(f"line {n}: duplicate prompt_id {r.prompt_id} (first on line {seen[r.prompt_id]})")
        seen[r.prompt_id] = n
    by_intent = defaultdict(list)
    for n, r in records:
        by_intent[r.intent_id].append(r)
    texts = defaultdict(list)
    for n, r in records:
        texts[(r.language, r.form, r.text.strip().lower())].append(r.prompt_id)
        if r.source_prompt_id:
            if r.source_prompt_id not in seen:
                errors.append(f"line {n}: source_prompt_id {r.source_prompt_id} not found")
            elif r.source_prompt_id != f"{r.intent_id}_en_english":
                errors.append(f"line {n}: source_prompt_id must reference the English prompt of the same intent")
    for key, ids in texts.items():
        if len(ids) > 1:
            errors.append(f"duplicate text in {ids}")
    for iid, rs in by_intent.items():
        if len({r.split for r in rs}) > 1:
            errors.append(f"{iid}: renderings span more than one split")
        if len({r.task for r in rs}) > 1:
            errors.append(f"{iid}: renderings have different task values")
        if len({r.difficulty for r in rs}) > 1:
            errors.append(f"{iid}: renderings have different difficulty values")
        if full_matrix:
            have = {(r.language, r.form) for r in rs}
            for miss in sorted(EXPECTED_MATRIX - have):
                errors.append(f"{iid}: missing rendering {miss[0]}/{miss[1]}")
    return len(records), errors


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("path")
    p.add_argument("--full-matrix", action="store_true", help="require all 10 renderings per intent")
    a = p.parse_args(argv)
    n, errors = validate(a.path, a.full_matrix)
    if errors:
        print(f"INVALID: {len(errors)} problem(s) in {n} parsed record(s)")
        for e in errors:
            print(" -", e)
        return 1
    print(f"OK: {n} records valid")
    return 0


if __name__ == "__main__":
    sys.exit(main())
