"""Local CPU semantic screening, not a leakage verdict or linguistic approval."""
import argparse
from collections import defaultdict, Counter
from itertools import combinations
import hashlib
import importlib.metadata
import json
import os
import platform
from pathlib import Path
import re
import sys
import tempfile

from src.audit_quality import DATASET, EXPECTED_SHA, groups, index
from src.consolidate_dataset import ROOT, canonical_digest, digest, read_json, require
from src.validate_data import validate

CONFIG = ROOT / "configs/embedding_audit.json"
CONCEPT_REPORT = ROOT / "data/reviews/full_quality_audit.json"
OUTPUT = ROOT / "runs/embedding_audit"
RUNTIME = ("numpy", "torch", "transformers", "huggingface-hub", "tokenizers",
           "safetensors", "sentencepiece")
PINNED = {"torch": "2.8.0+cpu", "transformers": "4.53.3",
          "huggingface-hub": "0.34.4", "tokenizers": "0.21.4",
          "safetensors": "0.6.2", "sentencepiece": "0.2.0"}


def build_views(rows):
    """Keep full prompts; separate translation instructions and unique payloads."""
    index(rows)
    views = {"full": [], "instruction": [], "payload": []}
    for iid, group in sorted(groups(rows).items()):
        for row in sorted(group, key=lambda r: r["prompt_id"]):
            item = {k: row[k] for k in ("intent_id", "split", "language", "form", "task")}
            item.update(id=row["prompt_id"], text=row["text"])
            views["full"].append(item)
            if row["task"] == "translate":
                require(row["text"] == row["instruction"] + "\n\n" + row["source_text"],
                        f"{row['prompt_id']}: inconsistent translation instruction/payload")
                views["instruction"].append({**item, "text": row["instruction"],
                                             "target_language": row["target_language"]})
        if group[0]["task"] == "translate":
            fields = ("source_text", "source_language", "reference", "target_language", "split")
            require(len({tuple(r[k] for k in fields) for r in group}) == 1,
                    f"{iid}: conflicting translation payload or split")
            row = group[0]
            for field, lang in (("source_text", "source_language"), ("reference", "target_language")):
                views["payload"].append(dict(id=f"{iid}.{field}", intent_id=iid,
                    text=row[field], language=row[lang], form=field, task="translate", split=row["split"]))
    return views


def validate_anchors(items, anchors):
    lookup = {x["id"]: x for x in items}
    seen = set()
    for a in anchors:
        ids = a["ids"]
        require(len(ids) == 2 and ids[0] != ids[1] and set(ids) <= lookup.keys(),
                "Invalid calibration IDs")
        key = tuple(sorted(ids))
        require(key not in seen, "Duplicate calibration pair")
        seen.add(key)
        x, y = [lookup[i] for i in ids]
        require(x["split"] in ("train", "val") and y["split"] in ("train", "val"),
                "Test data must not tune thresholds")
        require(a["label"] in ("positive", "negative") and bool(a["rationale"]),
                "Invalid calibration label")
        require((x["intent_id"] == y["intent_id"]) == (a["label"] == "positive"),
                "Calibration intent/label mismatch")
    require({a["label"] for a in anchors} == {"positive", "negative"}, "Both anchor classes required")


def load_plan():
    cfg = read_json(CONFIG)
    require(cfg["dataset_sha256"] == EXPECTED_SHA == digest(DATASET.read_bytes()), "Dataset checksum mismatch")
    require(cfg["model_id"] == "intfloat/multilingual-e5-small"
            and re.fullmatch(r"[0-9a-f]{40}", cfg["model_revision"])
            and re.fullmatch(r"[0-9a-f]{64}", cfg["weights_sha256"])
            and cfg["device"] == "cpu" and cfg["pooling"] == "attention_mask_mean_l2"
            and cfg["prefix"] == "query: " and cfg["dimension"] == 384
            and cfg["max_length"] == 512, "Unexpected model configuration")
    require(0 < cfg["batch_size"] <= 64 and 0 < cfg["threads"] <= 32
            and 0 < cfg["priority_margin"] < 1, "Invalid execution settings")
    require(validate(DATASET, full_matrix=True) == (1500, []), "Dataset validation failed")
    rows = [json.loads(line) for line in DATASET.read_text(encoding="utf-8").splitlines()]
    views = build_views(rows)
    require(len(groups(rows)) == 150 and {k:len(v) for k,v in views.items()}
            == {"full":1500,"instruction":200,"payload":40}, "Unexpected view counts")
    concept = read_json(CONCEPT_REPORT)
    require(canonical_digest(concept) == cfg["concept_report_sha256"]
            and concept["dataset_sha256"] == EXPECTED_SHA, "Concept baseline mismatch")
    pairs = {tuple(sorted(x["intents"])) for x in concept["semantic_leakage"]["candidate_pairs"]}
    require(len(pairs) == concept["semantic_leakage"]["candidate_count"] == 136, "Concept pair count mismatch")
    for name in ("full","payload"):
        validate_anchors(views[name], cfg["calibration"][name])
    return cfg, views, pairs


def runtime_versions():
    versions = {p: importlib.metadata.version(p) for p in RUNTIME}
    require(all(versions[p] == v for p,v in PINNED.items()),
            "Inference dependencies differ from pinned versions; see docs/embedding_audit.md")
    return versions


def model_snapshot(cfg, download=False):
    # Only the preparation step may contact Hugging Face, and sends no prompts.
    if not download:
        os.environ["HF_HUB_OFFLINE"] = "1"
        os.environ["TRANSFORMERS_OFFLINE"] = "1"
    from huggingface_hub import snapshot_download
    path = Path(snapshot_download(repo_id=cfg["model_id"], revision=cfg["model_revision"],
                     allow_patterns=cfg["model_files"], local_files_only=not download))
    require(path.name == cfg["model_revision"], "Unexpected model snapshot revision")
    hashes = {}
    for f in cfg["model_files"]:
        with (path / f).open("rb") as stream:
            hashes[f] = hashlib.file_digest(stream,"sha256").hexdigest()
    require(hashes["model.safetensors"] == cfg["weights_sha256"], "Model weight checksum mismatch")
    return path, hashes


class CPUEncoder:
    def __init__(self, path, cfg):
        import torch
        from transformers import AutoModel, AutoTokenizer
        self.torch = torch
        torch.set_num_threads(cfg["threads"])
        torch.manual_seed(0)
        self.tokenizer = AutoTokenizer.from_pretrained(path, local_files_only=True,
                                                       trust_remote_code=False, use_fast=True)
        self.model = AutoModel.from_pretrained(path, local_files_only=True,
                    trust_remote_code=False, use_safetensors=True).to("cpu").eval()
        self.cfg = cfg

    def __call__(self, texts):
        import numpy as np
        torch = self.torch
        vectors, lengths = [], []
        batch_size = self.cfg["batch_size"]
        for start in range(0,len(texts),batch_size):
            batch = [self.cfg["prefix"] + text for text in texts[start:start+batch_size]]
            # Record actual lengths before truncation, including special tokens.
            lengths.extend(map(len,self.tokenizer(batch, truncation=False,
                                                 add_special_tokens=True)["input_ids"]))
            tokens = self.tokenizer(batch, max_length=self.cfg["max_length"], padding=True,
                                    truncation=True, return_tensors="pt")
            with torch.inference_mode():
                hidden = self.model(**tokens).last_hidden_state
                mask = tokens["attention_mask"].unsqueeze(-1).bool()
                pooled = hidden.masked_fill(~mask,0).sum(1) / mask.sum(1)
                vectors.append(torch.nn.functional.normalize(pooled,p=2,dim=1).cpu().numpy())
            if start % (batch_size*10) == 0:
                print(f"  encoded {min(start+batch_size,len(texts))}/{len(texts)}", flush=True)
        return np.concatenate(vectors).astype(np.float32), np.array(lengths, dtype=np.int64)


def validate_vectors(vectors, lengths, n, dimension):
    import numpy as np
    require(vectors.dtype == np.float32 and vectors.shape == (n, dimension)
            and np.isfinite(vectors).all(), "Invalid embedding matrix")
    require(lengths.shape == (n,) and lengths.dtype == np.int64
            and (lengths > 0).all(), "Invalid tokenizer lengths")
    require(np.allclose(np.linalg.norm(vectors,axis=1),1,atol=1e-5,rtol=0),
            "Invalid embedding normalization")


def cache_key(name, items, identity):
    return canonical_digest({"view":name,"items":items,"encoder":identity})


def matrix_digest(vectors, lengths):
    return hashlib.sha256(vectors.astype("<f4").tobytes()+lengths.astype("<i8").tobytes()).hexdigest()


def cached_encode(directory, name, items, identity, encoder):
    import numpy as np
    key = cache_key(name, items, identity)
    path = directory / f"{name}-{key}.npz"
    ids = [x["id"] for x in items]
    if path.exists():
        with np.load(path,allow_pickle=False) as data:
            require(set(data.files) == {"key","ids","vectors","lengths","matrix_sha256"},
                    "Invalid cache fields")
            require(data["key"].item() == key and data["ids"].tolist() == ids,
                    "Cache key or ID mismatch")
            vectors, lengths = data["vectors"], data["lengths"]
            require(data["matrix_sha256"].item() == matrix_digest(vectors,lengths),
                    "Cache content checksum mismatch")
        validate_vectors(vectors,lengths,len(items),identity["dimension"])
        return vectors,lengths,key,True
    vectors,lengths = encoder([x["text"] for x in items])
    validate_vectors(vectors,lengths,len(items),identity["dimension"])
    directory.mkdir(parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=directory,suffix=".npz",delete=False) as f:
        tmp = Path(f.name)
    try:
        np.savez_compressed(tmp,key=key,ids=np.array(ids),vectors=vectors,lengths=lengths,
                            matrix_sha256=matrix_digest(vectors,lengths))
        os.replace(tmp,path)
    finally:
        tmp.unlink(missing_ok=True)
    return vectors,lengths,key,False


def score_matrix(vectors):
    import numpy as np
    x = vectors.astype(np.float64)
    x /= np.linalg.norm(x,axis=1,keepdims=True)
    return np.clip(x @ x.T,-1,1)


def describe(values):
    import numpy as np
    if not len(values):
        return {"count":0}
    return {"count":len(values), **{name:float(value) for name,value in zip(
        ("min","p05","median","p95","max"),np.percentile(values,[0,5,50,95,100]))}}


def calibrate(items, scores, anchors, lengths, max_length):
    """Max balanced anchor accuracy; ties prefer recall then lower cutoff."""
    validate_anchors(items,anchors)
    lookup = {x["id"]:i for i,x in enumerate(items)}
    measured, excluded = [], []
    for a in anchors:
        i,j = [lookup[x] for x in a["ids"]]
        row = {**a,"cosine":float(scores[i,j])}
        if max(lengths[i],lengths[j]) > max_length:
            excluded.append(row)
        else:
            measured.append(row)
    pos = [a["cosine"] for a in measured if a["label"]=="positive"]
    neg = [a["cosine"] for a in measured if a["label"]=="negative"]
    require(pos and neg, "No usable calibration class after truncation")
    unique = sorted(set(pos+neg))
    thresholds = sorted({-1.0,1.0,*unique,*[(a+b)/2 for a,b in zip(unique,unique[1:])]})
    def metrics(t):
        tp = sum(s>=t for s in pos)
        tn = sum(s<t for s in neg)
        return {"threshold":t,"tp":tp,"fn":len(pos)-tp,"tn":tn,"fp":len(neg)-tn,
                "recall":tp/len(pos),"specificity":tn/len(neg),
                "balanced_accuracy":(tp/len(pos)+tn/len(neg))/2}
    grid = [metrics(t) for t in thresholds]
    best = max(grid,key=lambda m:(m["balanced_accuracy"],m["recall"],-m["threshold"]))
    return {"method":"maximize_balanced_anchor_accuracy_tie_recall_then_lower_threshold",
            "selected":best,"positive_scores":describe(pos),"negative_scores":describe(neg),
            "anchors":measured,"excluded_truncated_anchors":excluded,
            "sensitivity":[metrics(max(-1,min(1,best["threshold"]+d))) for d in (-.03,0,.03)],
            "label_scope":"AI-assisted development-set anchors; not leakage ground truth"}


def witness(items, scores, lengths, i, j, max_length):
    a,b = items[i],items[j]
    return {"ids":[a["id"],b["id"]],"languages":[a["language"],b["language"]],
            "forms":[a["form"],b["form"]],"tasks":[a["task"],b["task"]],
            "splits":[a["split"],b["split"]],"cosine":float(scores[i,j]),
            "truncated":bool(max(lengths[i],lengths[j])>max_length),
            "texts":[a["text"],b["text"]]}


def cross_split(items, scores, lengths, max_length, threshold, margin):
    # Exhaustively compare distinct splits; retain strongest witness per intent pair.
    best, counts, truncation = {}, Counter(), 0
    for i,j in combinations(range(len(items)),2):
        a,b = items[i],items[j]
        if a["split"] == b["split"]:
            continue
        require(a["intent_id"] != b["intent_id"], "Intent crosses splits")
        counts["compared"] += 1
        truncated = max(lengths[i],lengths[j]) > max_length
        truncation += int(truncated)
        key = tuple(sorted((a["intent_id"],b["intent_id"])))
        score = float(scores[i,j])
        if key not in best or score > best[key][0]:
            best[key] = (score,i,j)
        if score >= threshold:
            counts["above_threshold"] += 1
    candidates = []
    for key,(score,i,j) in sorted(best.items(),key=lambda kv:(-kv[1][0],kv[0])):
        if score < threshold:
            continue
        w = witness(items,scores,lengths,i,j,max_length)
        candidates.append({"intents":list(key),"witness":w,
            "priority":"high" if score >= threshold+margin and not w["truncated"] else "review",
            "status":"requires_semantic_adjudication"})
    return {"prompt_or_payload_pairs_compared":counts["compared"],
            "pairs_with_truncation":truncation,"intent_pairs_compared":len(best),
            "comparisons_above_threshold":counts["above_threshold"],
            "candidate_count":len(candidates),"threshold":threshold,
            "candidate_pairs":candidates,
            "sensitivity_intent_counts":[{"threshold":t,"candidate_count":sum(s>=t for s,_,_ in best.values())}
                 for t in (max(-1,threshold-margin),threshold,min(1,threshold+margin))],
            "confirmed_leakage_count":None}, best


def within_intent(items,scores,lengths,max_length,threshold=None):
    by_intent, by_form, by_language, by_task = (defaultdict(list) for _ in range(4))
    for i,x in enumerate(items):
        by_intent[x["intent_id"]].append(i)
    report = []
    for iid,inds in sorted(by_intent.items()):
        pairs = list(combinations(inds,2))
        for i,j in pairs:
            by_form[" / ".join(sorted((items[i]["form"],items[j]["form"])))].append(scores[i,j])
            by_language[" / ".join(sorted((items[i]["language"],items[j]["language"])))].append(scores[i,j])
            by_task[items[i]["task"]].append(scores[i,j])
        i,j = min(pairs,key=lambda p:(scores[p[0],p[1]],p))
        report.append({"intent_id":iid,"scores":describe([scores[i,j] for i,j in pairs]),
                       "lowest_pair":witness(items,scores,lengths,i,j,max_length),
                       "below_calibrated_threshold":None if threshold is None else
                           sum(bool(scores[i,j]<threshold) for i,j in pairs)})
    return {"pairs_compared":sum(x["scores"]["count"] for x in report),
            "by_form_pair":{k:describe(v) for k,v in sorted(by_form.items())},
            "by_language_pair":{k:describe(v) for k,v in sorted(by_language.items())},
            "by_task":{k:describe(v) for k,v in sorted(by_task.items())},
            "intents":report}


def instruction_diagnostics(items,scores):
    by_target = defaultdict(list)
    for i,j in combinations(range(len(items)),2):
        a,b = items[i],items[j]
        if a["split"] != b["split"]:
            by_target["same_target" if a["target_language"]==b["target_language"] else
                      "different_target"].append(scores[i,j])
    return {"cross_split":{k:describe(v) for k,v in sorted(by_target.items())},
            "interpretation":"Instruction similarity alone is not a leakage candidate; payload matters."}


def analyse(cfg, views, concepts, matrices, lengths):
    scores = {k:score_matrix(v) for k,v in matrices.items()}
    output, maxima = {}, {}
    for name in ("full","payload"):
        calibration = calibrate(views[name],scores[name],cfg["calibration"][name],
                                lengths[name],cfg["max_length"])
        threshold = calibration["selected"]["threshold"]
        cross,best = cross_split(views[name],scores[name],lengths[name],cfg["max_length"],
                                 threshold,cfg["priority_margin"])
        output[name] = {"calibration":calibration,"cross_split":cross,
                        "within_intent":within_intent(views[name],scores[name],lengths[name],
                                                      cfg["max_length"],threshold)}
        maxima[name] = best
    output["instruction"] = {"within_intent":within_intent(views["instruction"],scores["instruction"],
                                lengths["instruction"],cfg["max_length"]),
                             **instruction_diagnostics(views["instruction"],scores["instruction"])}
    hits = {name:{tuple(x["intents"]) for x in output[name]["cross_split"]["candidate_pairs"]}
            for name in ("full","payload")}
    union = hits["full"] | hits["payload"]
    for name in ("full","payload"):
        for candidate in output[name]["cross_split"]["candidate_pairs"]:
            key = tuple(candidate["intents"])
            candidate["also_in_concept_screen"] = key in concepts
            candidate["also_in_other_embedding_view"] = key in hits["payload" if name=="full" else "full"]
    def pairlist(seq):
        return [list(k) for k in sorted(seq)]
    comparison = {"concept_count":len(concepts),"embedding_union_count":len(union),
                  "overlap_count":len(union&concepts),"new_count":len(union-concepts),
                  "concept_only_count":len(concepts-union),
                  "overlap":pairlist(union&concepts),"new":pairlist(union-concepts),
                  "concept_only":pairlist(concepts-union),
                  "concept_pair_scores":[{"intents":list(k),**{name: maxima[name][k][0]
                      if k in maxima[name] else None for name in maxima}} for k in sorted(concepts)]}
    # Rank new pairs by largest margin above their own view threshold, not
    # raw scores across dissimilar views. This is a triage order only.
    ranked = {}
    for name in ("full","payload"):
        for candidate in output[name]["cross_split"]["candidate_pairs"]:
            key = tuple(candidate["intents"])
            if key in concepts:
                continue
            score = candidate["witness"]["cosine"] - output[name]["cross_split"]["threshold"]
            entry = ranked.setdefault(key,{"intents":list(key),"evidence":[],"max_margin":-2})
            entry["max_margin"] = max(entry["max_margin"],score)
            entry["evidence"].append({"view":name, "cosine_margin":score,
                                      "priority":candidate["priority"],"witness":candidate["witness"]})
    ranked_new = sorted(ranked.values(),key=lambda x:(-x["max_margin"],x["intents"]))
    return {"views":output,"concept_comparison":comparison,"ranked_new_pairs":ranked_new,
            "confirmed_leakage_count":None,"independent_human_verification":False,
            "status":"embedding_screening_complete_adjudication_pending",
            "dataset_frozen":False}


def atomic_json(path, value):
    path.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as f:
        tmp = Path(f.name)
        f.write((json.dumps(value,ensure_ascii=False,sort_keys=True,indent=2,allow_nan=False)+"\n").encode("utf-8"))
    try:
        os.replace(tmp,path)
    finally:
        tmp.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--check",action="store_true",help="Validate snapshot, views and calibration; no embeddings")
    mode.add_argument("--prepare-model",action="store_true",help="Download pinned public model only")
    mode.add_argument("--run",action="store_true",help="Run CPU inference offline; reuse exact cache")
    args = parser.parse_args()
    try:
        cfg,views,concepts = load_plan()
        print("OK: 1500 full prompts, 200 translation instructions, 40 unique payloads; 136 concept candidates.")
        if args.check:
            print("Plan validated; no model inference or leakage verdict.")
            return 0
        versions = runtime_versions()
        path,hashes = model_snapshot(cfg,download=args.prepare_model)
        if args.prepare_model:
            print("Pinned model snapshot downloaded and weight checksum verified; no inference performed.")
            return 0
        identity = {k:cfg[k] for k in ("dataset_sha256","model_id","model_revision","dimension",
                    "max_length","prefix","pooling","device","batch_size","threads")}
        identity.update(model_file_sha256=hashes,runtime_versions=versions,
                        python=sys.version,platform=platform.platform(),implementation_sha256=digest(Path(__file__).read_bytes()))
        matrices,lengths,cache = {},{},{}
        encoder = None
        def encode(texts):
            nonlocal encoder
            if encoder is None:
                encoder = CPUEncoder(path,cfg)
            return encoder(texts)
        for name,items in views.items():
            print(f"Processing {name}: {len(items)} records",flush=True)
            matrices[name],lengths[name],key,hit = cached_encode(OUTPUT/"cache",name,items,identity,encode)
            cache[name] = {"key":key,"cache_hit":hit,"count":len(items),
                           "matrix_sha256":matrix_digest(matrices[name],lengths[name]),
                           "truncated_ids":[x["id"] for i,x in enumerate(items) if lengths[name][i]>cfg["max_length"]],
                           "token_lengths":describe(lengths[name])}
        report = analyse(cfg,views,concepts,matrices,lengths)
        require(digest(DATASET.read_bytes())==EXPECTED_SHA,"Dataset changed during audit")
        report.update(dataset_sha256=EXPECTED_SHA,source_commit_owner_confirmed=cfg["source_commit_owner_confirmed"],
                      encoder=identity,configuration_sha256=canonical_digest(cfg),cache=cache,
                      concept_report_sha256=cfg["concept_report_sha256"],
                      limitations=["Similarity is not proof of equivalent tasks or leakage.",
                          "Anchor calibration is small, AI-assisted and not an independent held-out evaluation.",
                          "Romanized/code-mixed and low-resource language performance is not guaranteed.",
                          "Truncated text and common task boilerplate may obscure semantic differences.",
                          "No dataset modification, human verification or freeze."])
        atomic_json(OUTPUT/"report.json",report)
        summary = {**report["concept_comparison"]}
        for k in ("overlap","new","concept_only","concept_pair_scores"):
            summary.pop(k)
        summary.update(full_candidates=report["views"]["full"]["cross_split"]["candidate_count"],
                       payload_candidates=report["views"]["payload"]["cross_split"]["candidate_count"],
                       full_threshold=report["views"]["full"]["calibration"]["selected"]["threshold"],
                       payload_threshold=report["views"]["payload"]["calibration"]["selected"]["threshold"],
                       truncated={k:len(v["truncated_ids"]) for k,v in cache.items()},
                       confirmed_leakage_count=None)
        print(json.dumps(summary,indent=2))
        print("Report:",OUTPUT/"report.json")
        return 0
    except (ValueError,OSError,ImportError,RuntimeError,KeyError) as exc:
        print(f"Embedding audit failed: {exc}",file=sys.stderr)
        return 1


if __name__=="__main__":
    sys.exit(main())
