"""Tests for authored coding references, not arbitrary model-generated code."""
import ast
from collections import Counter
from copy import deepcopy
from fractions import Fraction
from functools import lru_cache
import hashlib
import inspect
from itertools import groupby, permutations, product
import json
import math
from pathlib import Path
import random
import re
import sys

import pytest
from pydantic import ValidationError

from src.audit_dataset import audit_records
from src.audit_translation import audit_translation_content
from src.expand_dataset import expand_intents, write_validated_dataset
from src.validate_data import EXPECTED_MATRIX, PromptRecord, validate

ROOT = Path(__file__).resolve().parents[1]
PROMPTS = ROOT / "data/prompts"
INTENTS = ROOT / "data/intents"
BATCH = PROMPTS / "coding_expansion_candidate.jsonl"
TASK_BATCHES = ["chat", "factual", "summarization", "translation", "reasoning", "mathematics"]
BASES = [PROMPTS / "multilingual_expanded_v5_candidate.jsonl"] + [
    PROMPTS / f"{task}_expansion_candidate.jsonl" for task in TASK_BATCHES
]
SOURCES = ["all_intents_v5_candidate.json"] + [
    f"expansion_{task}.json" for task in TASK_BATCHES + ["coding"]
]
BASE_HASHES = [
    "ea9a8160c3948656a25c3ae2bb42359faadf4fbb2af183ab02ba04fe4a89737e",
    "f6cc623dac747d3f1ad00e185d69902c71a37a2a22590c5cb1fa6754d2234b0f",
    "a1bded815f6aff46d98d383503de927732b0e184ae34e3fbdf73c89314b0d23c",
    "e7f9584c1e9ec1af4e6ea369e3adc9a6655f2448a9db72c9d05951d3aa81e73a",
    "56e20be0af591ffa7aa3bc8ce275e4fe352a7052956186b2ddfafd4ccf153013",
    "fdd4767f8c941ec7641d755fcfa064d900c170ce141ba798e917106dfcec89ab",
    "46ff5f6c1fe9fe25560e9f809257b9cb6a985f2e216002fb505d16313e888e9b",
]
IDS = [f"INT{i:03d}" for i in range(141, 156)]
FORMS = [
    "en_english", "te_native", "te_romanized", "te_codemixed",
    "ta_native", "ta_romanized", "ta_codemixed",
    "hi_native", "hi_romanized", "hi_codemixed",
]


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


CASES = load(INTENTS / "coding_expansion_reference_cases.json")


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def generate(intents, complete=False):
    return expand_intents(
        intents, load(PROMPTS / "intent_allocation_full.json"),
        config=load(ROOT / "configs/dataset_expansion_full.json"),
        require_complete=complete,
    )


@lru_cache(maxsize=1)
def batch_rows():
    return generate(load(INTENTS / SOURCES[-1]))


def function_from_row(row):
    """Load only our checked-in authored reference, never a sweep output.

    This is not a sandbox. A future evaluator for external model code needs
    process isolation, time/resource limits and disabled network access.
    """
    case = CASES[row["intent_id"]]
    name = case["signature"].split("(")[0]
    tree = ast.parse(row["reference"])
    assert len(tree.body) == 1
    assert isinstance(tree.body[0], ast.FunctionDef) and tree.body[0].name == name
    namespace = {}
    exec(compile(tree, row["prompt_id"] + "_reference.py", "exec"), namespace)
    function = namespace[name]
    assert name + str(inspect.signature(function)) == case["signature"]
    return function


def english_function(iid):
    return function_from_row(next(r for r in batch_rows() if r["prompt_id"] == iid + "_en_english"))


def is_valid_order(n, edges, order):
    if type(order) is not list or len(order) != n or any(type(v) is not int for v in order):
        return False
    if set(order) != set(range(n)):
        return False
    positions = {v: i for i, v in enumerate(order)}
    return all(positions[a] < positions[b] for a, b in edges)


def check_result(case, args, actual, expected):
    mode = case["comparison"]
    if mode == "topological":
        n, edges = args
        assert type(actual) is list
        if expected:
            assert is_valid_order(n, edges, actual)
        else:
            assert actual == []
    elif mode == "tuples":
        assert type(actual) is list and all(type(item) is tuple for item in actual)
        assert actual == [tuple(item) for item in expected]
    elif mode == "float":
        assert type(actual) in (int, float) and math.isfinite(actual)
        assert math.isclose(actual, expected, rel_tol=1e-12, abs_tol=1e-12)
    else:
        assert mode == "exact"
        assert type(actual) is type(expected)
        assert actual == expected


@pytest.mark.parametrize("iid", IDS)
def test_reference_fixture_on_all_variants(iid, capsys):
    group = [r for r in batch_rows() if r["intent_id"] == iid]
    case = CASES[iid]
    assert len(group) == 10
    assert len({r["reference"] for r in group}) == 1
    assert len(case["tests"]) >= 5
    for row in group:
        assert row["text"].splitlines()[1] == case["signature"]
        assert row["reference_type"] == "short_answer"
        f = function_from_row(row)
        for example in case["tests"]:
            args = deepcopy(example["args"])
            original = deepcopy(args)
            actual = f(*args)
            check_result(case, args, actual, example["expected"])
            assert args == original, (row["prompt_id"], "input mutated")
            if iid == "INT146":
                assert actual is not args[0]
            if iid == "INT148":
                assert actual is not args[0]
                assert all(type(r) is list for r in actual)
                assert all(r is not source for r in actual for source in args[0])
    captured = capsys.readouterr()
    assert captured.out == captured.err == ""


@pytest.mark.parametrize("iid", IDS)
def test_reference_differential_against_independent_oracle(iid):
    """Small exhaustive and seeded randomized cases beyond the fixed fixture."""
    rng = random.Random(155)
    f = english_function(iid)
    if iid == "INT141":
        for n in range(4):
            for chars in product("aAİé y", repeat=n):
                s = "".join(chars)
                assert f(s) == len(re.findall(r"[aeiouAEIOU]", s))
    elif iid == "INT142":
        for c in [0, -40, 0.125] + [rng.randrange(-10000, 10000) / 37 for _ in range(100)]:
            expected = Fraction(9,5) * Fraction(c) + 32
            assert f(c) == 9*c/5+32
            assert math.isclose(f(c), float(expected), rel_tol=1e-12, abs_tol=1e-12)
    elif iid == "INT143":
        for n in list(range(-100,101)) + [10**100 + 7, -(10**90 + 17)]:
            assert f(n) == sum(int(ch) for ch in str(abs(n)))
    elif iid == "INT144":
        for n in range(4):
            for chars in product("a \n\t\u00a0\u200b", repeat=n):
                s = "".join(chars)
                assert f(s) == len(re.findall(r"\S+", s))
    elif iid == "INT145":
        for n in range(9):
            m = [[rng.randrange(-20,21) for _ in range(n)] for _ in range(n)]
            assert f(m) == sum(x for i,row in enumerate(m) for j,x in enumerate(row) if i == j)
    elif iid == "INT146":
        for n in range(9):
            nums = list(range(n))
            for k in list(range(2*n+3)) + [10**25]:
                expected = nums[:]
                if expected:
                    for _ in range(k % n):
                        expected.insert(0, expected.pop())
                actual = f(nums, k)
                assert actual == expected and actual is not nums and nums == list(range(n))
    elif iid == "INT147":
        for n in range(5):
            for chars in product("aA ", repeat=n):
                s = "".join(chars)
                expected = [(ch, len(list(run))) for ch,run in groupby(s)]
                assert f(s) == expected
                assert "".join(ch * count for ch,count in f(s)) == s
    elif iid == "INT148":
        for nr,nc in product(range(1,7), repeat=2):
            m = [[rng.randrange(-20,21) for _ in range(nc)] for _ in range(nr)]
            assert f(m) == [[m[i][j] for i in range(nr)] for j in range(nc)]
            assert f(f(m)) == m
    elif iid == "INT149":
        for a,b in product(range(-15,16), repeat=2):
            assert f(a,b) == math.gcd(a,b)
    elif iid == "INT150":
        for n in range(5):
            for chars in product("aA é", repeat=n):
                s = "".join(chars)
                assert f(s) == next((i for i,ch in enumerate(s) if s.count(ch)==1),-1)
    elif iid == "INT151":
        # Floyd-Warshall independently checks directed shortest paths.
        for n in range(1,6):
            for _ in range(12):
                graph = {i: [j for j in range(n) if rng.randrange(3)==0] for i in range(n)}
                distances = [[0 if i==j else 1 if j in graph[i] else math.inf
                              for j in range(n)] for i in range(n)]
                for k,i,j in product(range(n), repeat=3):
                    distances[i][j] = min(distances[i][j], distances[i][k]+distances[k][j])
                for i,j in product(range(n), repeat=2):
                    expected = distances[i][j]
                    assert f(graph,i,j) == (-1 if expected==math.inf else expected)
    elif iid == "INT152":
        # Choose positions of the 2-step moves among all moves.
        for n in range(101):
            expected = sum(math.comb(n-k,k) for k in range(n//2+1))
            assert f(n) == expected
    elif iid == "INT153":
        for n in range(6):
            for _ in range(25):
                edges = [(i,j) for i,j in product(range(n),repeat=2) if rng.randrange(4)==0]
                exists = any(is_valid_order(n,edges,list(order)) for order in permutations(range(n)))
                result = f(n,edges)
                assert is_valid_order(n,edges,result) if exists else result == []
    elif iid == "INT154":
        for n in range(1,6):
            for values in product((-3,-1,0,2), repeat=n):
                nums = list(values)
                expected = max(sum(nums[i:j]) for i in range(n) for j in range(i+1,n+1))
                assert f(nums) == expected
    elif iid == "INT155":
        @lru_cache(None)
        def oracle(a,b):
            if not a or not b:
                return len(a)+len(b)
            return min(1+oracle(a[1:],b), 1+oracle(a,b[1:]),
                       (a[0]!=b[0])+oracle(a[1:],b[1:]))
        words = ["".join(s) for n in range(4) for s in product("aB ",repeat=n)]
        for a,b in product(words, repeat=2):
            assert f(a,b) == oracle(a,b)
    else:
        raise AssertionError(iid)


def line_events(function, *args):
    """Deterministic Python line-event count; not wall time or a Big-O proof."""
    count = 0
    target = function.__code__.co_filename
    previous = sys.gettrace()
    def trace(frame, event, arg):
        nonlocal count
        if frame.f_code.co_filename == target and event == "line":
            count += 1
        return trace
    try:
        sys.settrace(trace)
        function(*args)
    finally:
        sys.settrace(previous)
    return count


@pytest.mark.parametrize("iid,sizes,limit", [
    ("INT141",(100,200),2.3),
    ("INT143",(100,200),2.3),
    ("INT145",(30,60),2.3),
    ("INT147",(100,200),2.3),
    ("INT149",(100,200),2.3),
    ("INT150",(100,200),2.3),
    ("INT151",(100,200),2.3),
    ("INT152",(100,200),2.3),
    ("INT153",(100,200),2.3),
    ("INT154",(100,200),2.3),
    ("INT155",(25,50),4.3),
])
def test_reference_operation_growth(iid, sizes, limit):
    def args(n):
        if iid in ("INT141","INT147","INT150"):
            return ("aA "*n,)
        if iid=="INT143":
            return (10**n-1,)
        if iid=="INT145":
            return ([[1]*n for _ in range(n)],)
        if iid=="INT149":
            a,b=1,1
            for _ in range(n):
                a,b=b,a+b
            return (b,a)
        if iid=="INT151":
            return ({i: [i+1] if i+1<n else [] for i in range(n)}, 0,n-1)
        if iid=="INT152":
            return (n,)
        if iid=="INT153":
            return (n,[(i,i+1) for i in range(n-1)])
        if iid=="INT154":
            return ([-2,3]*n,)
        if iid=="INT155":
            return ("a"*n, "b"*n)
        raise AssertionError(iid)
    f=english_function(iid)
    small,big=[line_events(f,*args(n)) for n in sizes]
    assert 0 < small <= big <= limit*small, (iid,small,big)


def test_required_algorithm_storage_and_queue_structure():
    # Source checks complement the growth probes for the required algorithms.
    refs={r["intent_id"]:r["reference"] for r in batch_rows() if r["language"]=="en"}
    for iid in ("INT152","INT154"):
        tree=ast.parse(refs[iid])
        assert not any(isinstance(node,(ast.List,ast.Dict,ast.Set,ast.ListComp,
                                        ast.DictComp,ast.SetComp,ast.Slice))
                       for node in ast.walk(tree))
        assert not any(isinstance(node,ast.Call) and isinstance(node.func,ast.Name)
                       and node.func.id==CASES[iid]["signature"].split("(")[0]
                       for node in ast.walk(tree))
    assert "popleft()" in refs["INT151"] and "seen.add(neighbor)" in refs["INT151"]
    assert "popleft()" in refs["INT153"] and "indegree" in refs["INT153"]
    assert "a % b" in refs["INT149"]
    assert "previous = current" in refs["INT155"]
    # A large case guards against recursion-depth failures in climbing stairs.
    assert english_function("INT152")(2000)==sum(math.comb(2000-k,k) for k in range(1001))
    assert english_function("INT154")([-1]*2000)==-1


def test_coding_signature_exception_is_narrow():
    row=next(r for r in batch_rows() if r["prompt_id"]=="INT151_te_native")
    assert PromptRecord.model_validate(row).text==row["text"]
    assert len(re.findall(r"[A-Za-z]{3,}",row["text"]))>3
    for mutated in (
        dict(row,text=row["text"]+"\nThis entire English sentence is unrelated."),
        dict(row,text=row["text"].replace("shortest_distance(graph, start, goal)",
                                          "shortest_distance(graph, start, goal) extra")),
        dict(row,reference=row["reference"].replace("def shortest_distance","def different_function")),
        dict(row,task="math"),
        dict(row,text=row["text"]+"\nதமிழ்"),
    ):
        with pytest.raises(ValidationError):
            PromptRecord.model_validate(mutated)
    romanized=next(r for r in batch_rows() if r["prompt_id"]=="INT151_te_romanized")
    with pytest.raises(ValidationError, match="Latin script only"):
        PromptRecord.model_validate(dict(romanized,text=romanized["text"]+" తెలుగు"))


# Independently selected constraint anchors in the localized specifications.
# Literal checks flag drift; they are not a substitute for language expertise.
ANCHORS = {
    "INT141": [
        "ASCII vowels|ignoring case|repeated vowels|exclude y|empty string",
        "ASCII అచ్చులు|పెద్ద, చిన్న|పునరావృతాలను|y ను లెక్కించవద్దు|ఖాళీ స్ట్రింగ్",
        "ASCII achchulu|Pedda, chinna|punaraavrutthaalanu|y nu lekkinchavaddu|Khaalee string",
        "ASCII vowels|case ignore|Repeated vowels|y ni exclude|Empty string",
        "ASCII உயிரெழுத்துகளான|பெரிய, சிறிய|மீண்டும் வரும்|y ஐ விலக்குங்கள்|வெற்றுச் சரத்திற்கு",
        "ASCII uyirezhuththugalaana|Periya, siriya|meendum varum|y ai vilakkungal|Vetru saraththirku",
        "ASCII vowels|case ignore|Repeated vowels|y ai exclude|Empty string",
        "ASCII स्वर|बड़े और छोटे|बार-बार|y को न गिनें|खाली स्ट्रिंग",
        "ASCII swar|Bade aur chhote|baar-baar|y ko na ginein|Khaali string",
        "ASCII vowels|Case ignore|repeats|y exclude|Empty string",
    ],
    "INT142": [
        "finite real|9*c/5+32|finite floating-point range|do not round",
        "పరిమిత వాస్తవ|9*c/5+32|పరిధిలో|రౌండ్ చేయవద్దు",
        "Parimitha vaasthava|9*c/5+32|paridhilo|round cheyavaddu",
        "Finite real|9*c/5+32|finite floating-point range|round cheyakandi",
        "வரையறுக்கப்பட்ட மெய்யெண்|9*c/5+32|வரம்புக்குள்|தோராயமாக்க வேண்டாம்",
        "Varaiyarukkappatta meyyen|9*c/5+32|varambukkul|thoraayamaakka vendaam",
        "Finite real|9*c/5+32|finite floating-point range|round panna vendaam",
        "सीमित वास्तविक|9*c/5+32|परास में|पूर्णांकन न करें",
        "Seemit vaastavik|9*c/5+32|paraas mein|round na karein",
        "Finite real|9*c/5+32|finite floating-point range|round mat kijiye",
    ],
    "INT143": [
        "signed integer|decimal digits|absolute value",
        "సున్నా పూర్ణాంకాన్ని|నిరపేక్ష విలువ|దశాంశ అంకెల",
        "sunnaa poornaankaanni|nirapeksha viluva|dasaamsa ankela",
        "Signed integer|absolute value|decimal digits",
        "குறியுடன் கூடிய முழு|தனிமதிப்பின்|தசம இலக்கங்களின்",
        "Kuriyudan koodiya muzhu|thanimadhippin|thasama ilakkangal",
        "Signed integer|absolute value|decimal digits",
        "चिह्न सहित पूर्णांक|निरपेक्ष मान|दशमलव अंकों",
        "Chihn sahit poornank|nirapeksh maan|dashmalav ankon",
        "Signed integer|absolute value|decimal digits",
    ],
    "INT144": [
        "default str.split()|nonempty words|Unicode whitespace|whitespace-only",
        "str.split()|ఖాళీ కాని పదాలను|యూనికోడ్|కేవలం ఖాళీ అక్షరాలు",
        "str.split()|khaalee kaani padaalanu|Unicode|kevalam khaalee aksharaalu",
        "default str.split()|nonempty words|Unicode whitespace|whitespace-only",
        "str.split()|வெற்றல்லாத சொற்களை|யூனிகோட்|வெற்றிடங்கள் மட்டுமே",
        "str.split()|vetrallaadha sorgalai|Unicode|vettridangal mattume",
        "default str.split()|nonempty words|Unicode whitespace|whitespace-only",
        "str.split()|गैर-खाली शब्द|यूनिकोड|केवल रिक्तियों",
        "str.split()|gair-khaali shabd|Unicode|keval riktiyon",
        "default str.split()|nonempty words|Unicode whitespace|whitespace-only",
    ],
    "INT145": [
        "square matrix|list of lists of integers|only its main diagonal|upper left to lower right",
        "చతురస్ర మాత్రిక|పూర్ణాంకాల జాబితాల జాబితా|ప్రధాన కర్ణంలోని|ఎడమ ఎగువ మూల నుంచి కుడి దిగువ మూల",
        "chathurasra maathrika|Poornaankaala jaabithaala jaabithaa|pradhaana karnamloni|edama eguva moola nunchi kudi diguva moola",
        "square matrix|Integers list of lists|main diagonal|top-left nunchi bottom-right",
        "சதுர அணி|முழு எண்களின் பட்டியல்|முதன்மை மூலைவிட்ட|மேல் இடமிருந்து கீழ் வலம்",
        "sadhura ani|Muzhu engalin pattiyal|mudhanmai moolaivitta|mel idamirundhu keezh valam",
        "square matrix|Integer list of lists|main diagonal|top-left irundhu bottom-right",
        "वर्ग आव्यूह|पूर्णांकों की सूचियों|मुख्य विकर्ण|ऊपर बाएँ से नीचे दाएँ",
        "varg aavyooh|Poornankon ki soochiyon|mukhya vikarn|oopar baayen se neeche daayen",
        "square matrix|Integers ki list of lists|main diagonal|top-left se bottom-right",
    ],
    "INT146": [
        "nonnegative integer k|new list|to the right|wrapping the end|Do not modify|greater than the length|empty lists",
        "ఋణేతర పూర్ణాంకం k|కొత్త జాబితా|కుడివైపు|చివరి అంశాలు మొదటికి|అసలు జాబితాను మార్చవద్దు|పొడవు కంటే ఎక్కువ|ఖాళీగా",
        "runethara poornaankam k|kottha jaabithaa|kudivaipu|chivari amsaalu modatiki|Asalu jaabithaanu maarchavaddu|podavu kante ekkuva|khaaleegaa",
        "nonnegative integer k|new list|right ki|end elements start ki wrap|mutate cheyakandi|length kante ekkuva|empty list",
        "எதிர்மறையல்லாத முழு எண் k|புதிய பட்டியலை|வலப்புறம்|இறுதி உறுப்புகள் தொடக்கத்திற்கு|மூலப் பட்டியலை மாற்ற வேண்டாம்|நீளத்தைவிட அதிகமாக|வெற்றாக",
        "edhirmaraiyallaadha muzhu en k|pudhiya pattiyal|valappuram|irudhi uruppugal thodakkaththirku|Moola pattiyalai maatra vendaam|neelaththaivida adhigamaaga|vetraaga",
        "nonnegative integer k|new list|right la|end elements beginning ku wrap|mutate panna vendaam|length vida perusa|empty list",
        "ऋणेतर पूर्णांक k|नई सूची|दाईं ओर|अंतिम अवयवों को शुरुआत|मूल सूची न बदलें|लंबाई से बड़ा|सूची खाली",
        "rin-etar poornank k|nayi soochi|daayin or|antim avayavon ko shuruaat|Mool soochi na badlein|lambai se bada|soochi khaali",
        "nonnegative integer k|new list|right mein|end elements ko start par wrap|mutate mat karein|length se bada|list empty",
    ],
    "INT147": [
        "consecutive runs|(character, count) tuples|original order|Preserve spaces|uppercase and lowercase",
        "వరుసగా వచ్చే|టపుల్స్|అసలు క్రమంలో|ఖాళీ స్థలాలను వదలవద్దు|పెద్ద, చిన్న",
        "varusagaa vachche|tuples|asalu kramamlo|Khaalee sthalaalanu vadalavaddu|pedda, chinna",
        "consecutive same character runs|(character, count) tuples|original order|Spaces ni preserve|uppercase lowercase",
        "அடுத்தடுத்து வரும்|டூப்பிள்|அசல் வரிசையில்|இடைவெளிகளைப் பாதுகாத்து|பெரிய மற்றும் சிறிய",
        "aduththaduththu varum|tuplegalin|asal varisaiyil|Idaiveligalai paadhugaaththu|periya matrum siriya",
        "consecutive same character runs|(character, count) tuples|original order|Spaces ai preserve|uppercase lowercase",
        "लगातार आए|टपलों|मूल क्रम|रिक्त स्थान बनाए रखें|बड़े तथा छोटे",
        "lagaataar aaye|tuples|mool kram|Rikt sthaan banaaye rakhein|bade tatha chhote",
        "consecutive same character runs|(character, count) tuples|original order|Spaces preserve|uppercase lowercase",
    ],
    "INT148": [
        "nonempty rectangular|equal row lengths|at least 1 column|new list of lists|do not mutate",
        "ఖాళీ కాని దీర్ఘచతురస్రాకార|సమాన పొడవుల|కనీసం 1 నిలువు వరుస|కొత్త జాబితాల జాబితా|ఇన్పుట్‌ను మార్చవద్దు",
        "khaalee kaani deerghachathurasraakaara|samaana podavula|kaneesam 1 niluvu varusa|kottha jaabithaala jaabithaa|input nu maarchavaddu",
        "nonempty rectangular|equal row lengths|at least 1 column|new list of lists|mutate cheyakandi",
        "வெற்றல்லாத செவ்வக|சம நீளமுள்ள|குறைந்தது 1 நிரலும்|புதிய பட்டியல்களின் பட்டியலாக|உள்ளீட்டை மாற்ற வேண்டாம்",
        "vetrallaadha sevvaga|sama neelamulla|kuraindhadhu 1 niral|pudhiya pattiyalgalin pattiyal|ulleettai maatra vendaam",
        "nonempty rectangular|equal row lengths|at least 1 column|new list of lists|mutate panna vendaam",
        "गैर-खाली आयताकार|बराबर लंबाई|कम से कम 1 स्तंभ|नई सूचियों की सूची|इनपुट न बदलें",
        "gair-khaali aayataakaar|baraabar lambai|kam se kam 1 stambh|nayi soochiyon ki soochi|input na badlein",
        "nonempty rectangular|equal row lengths|at least 1 column|new list of lists|mutate mat karein",
    ],
    "INT149": [
        "signed integers|nonnegative|Euclid's algorithm|gcd(0, 0)",
        "సున్నాతో సహా|యూక్లిడ్ అల్గోరిథమ్|ఋణేతర|gcd(0, 0)",
        "Sunnaatho sahaa|Euclid algorithm|runethara|gcd(0, 0)",
        "signed integers|nonnegative|Euclid's algorithm|gcd(0, 0)",
        "குறியுடன் கூடிய|யூக்ளிட் படிமுறை|எதிர்மறையல்லாத|gcd(0, 0)",
        "Kuriyudan koodiya|Euclid padimurai|edhirmaraiyallaadha|gcd(0, 0)",
        "signed integers|nonnegative|Euclid's algorithm|gcd(0, 0)",
        "चिह्न सहित|यूक्लिड|ऋणेतर|gcd(0, 0)",
        "chihn sahit|Euclid|rin-etar|gcd(0, 0)",
        "signed integers|nonnegative|Euclid's algorithm|gcd(0, 0)",
    ],
    "INT150": [
        "0-based index|exactly once|Count spaces|distinguish case|O(n)",
        "0-ఆధారిత|సరిగ్గా ఒక్కసారి|ఖాళీ స్థలాలను కూడా|పెద్ద చిన్న|O(n)",
        "0-aadhaaritha|sariggaa okkasaari|Khaalee sthalaalanu koodaa|pedda chinna|O(n)",
        "0-based index|exactly once|Spaces ni count|case-sensitive|O(n)",
        "0-அடிப்படை|சரியாக ஒருமுறை|இடைவெளிகளையும்|பெரிய சிறிய|O(n)",
        "0-adippadai|sariyaaga orumurai|Idaiveligalaiyum|periya siriya|O(n)",
        "0-based index|exactly once|Spaces ai count|case-sensitive|O(n)",
        "0-आधारित|ठीक एक बार|रिक्त स्थान भी|बड़े छोटे|O(n)",
        "0-aadhaarit|theek ek baar|Rikt sthaan bhi|bade chhote|O(n)",
        "0-based index|exactly once|Spaces count|case-sensitive|O(n)",
    ],
    "INT151": [
        "every vertex|outgoing neighbors|directed and unweighted|endpoints are vertices|breadth-first search (BFS)|minimum edge count|unreachable|endpoints are equal",
        "ప్రతి శీర్షాన్ని|బయలుదేరే|దిశాత్మకమైనవి|బరువులు లేనివి|నిఘంటువులో ఉన్నాయి|(BFS)|కనీస అంచుల సంఖ్య|చేరలేకపోతే|రెండూ ఒకటే",
        "prathi seershaanni|bayaludere|disaathmakamainavi|baruvulu lenivi|nighantuvulo unnaayi|(BFS)|kaneesa anchula sankhya|Cheralekapothe|rendoo okate",
        "prathi vertex|outgoing neighbors|directed, unweighted|dictionary vertices|(BFS)|minimum edge count|Unreachable|endpoints same",
        "ஒவ்வொரு முனையையும்|அதிலிருந்து செல்லும்|திசையுடையவை|எடையற்றவை|அகராதியில் உள்ளன|(BFS)|குறைந்தபட்ச விளிம்பு எண்ணிக்கை|அடைய முடியாவிட்டால்|ஒரே முனையாக",
        "ovvoru munaiyaiyum|adhilirundhu sellum|dhisaiyudaiyavai|edaiyatravai|agaraadhiyil ullana|(BFS)|kuraindhapatcha vilimbu ennikkai|Adaiya mudiyaavittaal|ore munaiyaaga",
        "ovvoru vertex|outgoing neighbors|directed, unweighted|dictionary la vertices|(BFS)|minimum edge count|Unreachable|endpoints same",
        "हर शीर्ष|बाहर जाने वाले|दिशित|भाररहित|शब्दकोश के शीर्ष|(BFS)|धारों की न्यूनतम संख्या|पहुँच न हो|दोनों समान",
        "har sheersh|baahar jaane wale|disheet|bhaarrahit|shabdkosh ke sheersh|(BFS)|dhaaron ki nyoonatam sankhya|Pahunch na ho|donon samaan",
        "har vertex|outgoing neighbors|directed aur unweighted|dictionary ke vertices|(BFS)|minimum edge count|Unreachable|endpoints same",
    ],
    "INT152": [
        "nonnegative integer n|size 1 or 2|sum to n|Different orders count separately|empty sequence|O(n)|O(1)|stored integers",
        "ఋణేతర పూర్ణాంకం n|1 లేదా 2|మొత్తం n|భిన్నమైన క్రమాలను విడిగా|ఖాళీ క్రమం|O(n)|O(1)|నిల్వ చేసే పూర్ణాంకాల",
        "Runethara poornaankam n|1 ledaa 2|moththam n|Bhinnamaina kramaalanu vidigaa|khaalee kramam|O(n)|O(1)|nilva chese poornaankaala",
        "Nonnegative integer n|1 ledaa 2|sum n|Different orders|empty sequence|O(n)|O(1)|stored integers",
        "எதிர்மறையல்லாத முழு எண் n|1 அல்லது 2|கூட்டுத்தொகை n|வெவ்வேறு வரிசைகளைத் தனித்தனியாக|வெற்று வரிசை|O(n)|O(1)|சேமிக்கும் முழு எண்களின்",
        "Edhirmaraiyallaadha muzhu en n|1 alladhu 2|koottuthogai n|Vevveru varisaigalai thaniththaniyaaga|vetru varisai|O(n)|O(1)|semikkum muzhu engalin",
        "Nonnegative integer n|1 alladhu 2|sum n|Different orders|empty sequence|O(n)|O(1)|stored integers",
        "ऋणेतर पूर्णांक n|1 या 2|योग n|अलग-अलग क्रम अलग|खाली क्रम|O(n)|O(1)|संग्रहीत पूर्णांकों",
        "Rin-etar poornank n|1 ya 2|yog n|Alag-alag kram alag|khaali kram|O(n)|O(1)|sangrahit poornankon",
        "Nonnegative integer n|1 ya 2|sum n|Different orders|empty sequence|O(n)|O(1)|stored integers",
    ],
    "INT153": [
        "0 through n-1|unique directed edge pairs|prerequisite to dependent|each vertex exactly once|precedes its dependent|directed cycle|Multiple valid orders",
        "0 నుంచి n-1|పునరావృతం కావు|దిశాత్మక అంచుల జతలు|ప్రతి శీర్షం ఒక్కసారి|కంటే ముందు|దిశాత్మక చక్రం|ఒకటి కంటే ఎక్కువ సరైన క్రమాలు",
        "0 nunchi n-1|punaraavrutham kaavu|disaathmaka anchula jathalu|Prathi seersham okkasaari|kante mundu|Disaathmaka chakram|Okati kante ekkuva saraina kramaalu",
        "0 nunchi n-1|unique directed edge pairs|prerequisite nunchi dependent|exactly once|dependent kante mundu|Directed cycle|Multiple valid orders",
        "0 முதல் n-1|மீண்டும் வராது|திசையுடைய விளிம்பு|சரியாக ஒருமுறை|முன்னால் வரும்|திசைச் சுழற்சி|ஒன்றுக்கு மேற்பட்ட செல்லத்தக்க வரிசைகள்",
        "0 mudhal n-1|meendum varaadhu|dhisaiyudaiya vilimbu|sariyaaga orumurai|munnaal varum|Dhisai suzharchi|Ondrukku merpatta sellaththakka varisaigal",
        "0 la irundhu n-1|unique directed edge pairs|prerequisite lendhu dependent|exactly once|dependent ku munnaadi|Directed cycle|Multiple valid orders",
        "0 से n-1|अलग-अलग दिशित धार युग्म|पूर्वापेक्षा से आश्रित|हर शीर्ष ठीक एक बार|से पहले आए|दिशित चक्र|एक से अधिक वैध क्रम",
        "0 se n-1|alag-alag disheet dhaar yugm|poorvaapeksha se aashrit|har sheersh theek ek baar|se pehle aaye|Disheet chakra|Ek se adhik vaidh kram",
        "0 se n-1|unique directed edge pairs|prerequisite se dependent|exactly once|dependent se pehle|Directed cycle|Multiple valid orders",
    ],
    "INT154": [
        "nonempty list|nonempty contiguous slice|all values are negative|O(n)",
        "ఖాళీ కాని పూర్ణాంకాల జాబితా|వరుసగా ఉన్న ఖాళీ కాని|అన్ని విలువలు ఋణాత్మకంగా|O(n)",
        "khaalee kaani poornaankaala jaabithaa|varusagaa unna khaalee kaani|Anni viluvalu runaathmakangaa|O(n)",
        "Nonempty signed integer list|nonempty contiguous slice|anni negative|O(n)",
        "வெற்றல்லாத|தொடர்ச்சியான வெற்றல்லாத|எல்லா மதிப்புகளும் எதிர்மறையாக|O(n)",
        "Vetrallaadha|thodarchiyaana vetrallaadha|Ellaa madhippugalum edhirmaraiyaaga|O(n)",
        "Nonempty signed integer list|nonempty contiguous slices|Ella values um negative|O(n)",
        "गैर-खाली सूची|गैर-खाली संलग्न खंड|सभी मान ऋणात्मक|O(n)",
        "gair-khaali soochi|gair-khaali sanlagn khand|Sabhi maan rinaatmak|O(n)",
        "Nonempty signed integer list|nonempty contiguous slice|Saari values negative|O(n)",
    ],
    "INT155": [
        "case-sensitive strings|single-character insertions, deletions and substitutions|costing 1|dynamic programming|either string being empty",
        "పెద్ద, చిన్న అక్షరాల భేదం|ఒక్కో అక్షరం|చేర్పులు, తొలగింపులు, ప్రత్యామ్నాయాల|ఖర్చు 1|డైనమిక్ ప్రోగ్రామింగ్|ఏ స్ట్రింగ్ అయినా ఖాళీగా",
        "Pedda, chinna aksharaala bhedam|okko aksharam|cherpulu, tholagimpulu, prathyaamnaayaala|kharchu 1|Dynamic programming|Ye string ayinaa khaaleegaa",
        "case-sensitive strings|single-character insertions, deletions, substitutions|cost 1|Dynamic programming|Ye string empty",
        "பெரிய, சிறிய எழுத்து வேறுபாடு|ஒற்றை எழுத்துச் சேர்ப்புகள், நீக்கங்கள், மாற்றீடுகளின்|செலவு 1|இயக்கநிலை நிரலாக்கத்தை|எந்தச் சரம் வெற்றாக",
        "Periya, siriya ezhuththu verupaadu|otrai ezhuththu serppugal, neekkangal, maatreedugal|selavu 1|Iyakkanilai niralaakkaththai|Endha saram vetraaga",
        "case-sensitive strings|single-character insertions, deletions, substitutions|cost 1|Dynamic programming|Endha string empty",
        "बड़े छोटे अक्षरों में भेद|एकल अक्षर जोड़ने, हटाने और बदलने|लागत 1|गतिशील प्रोग्रामन|कोई भी स्ट्रिंग खाली",
        "Bade chhote aksharon mein bhed|ekal akshar jodne, hataane aur badalne|laagat 1|Gatisheel programming|Koi bhi string khaali",
        "case-sensitive strings|single-character insertions, deletions aur substitutions|cost 1|Dynamic programming|Koi bhi string empty",
    ],
}


def test_cross_language_signature_numeric_and_constraint_anchors():
    rows={r["prompt_id"]:r for r in batch_rows()}
    assert set(ANCHORS)==set(CASES)==set(IDS)
    base_headers={}
    for line in BASES[0].read_text(encoding="utf-8").splitlines():
        r=json.loads(line)
        if r["intent_id"]=="INT056":
            base_headers[r["language"]+"_"+r["form"]]=r["text"].splitlines()[0]
    assert set(base_headers)==set(FORMS)
    for iid,checks in ANCHORS.items():
        english=rows[iid+"_en_english"]["text"].splitlines()[2]
        numbers=re.findall(r"-?\d+",english)
        assert len(checks)==len(FORMS)
        for variant,check in zip(FORMS,checks):
            pid=iid+"_"+variant
            header,sig,body=rows[pid]["text"].splitlines()
            assert header==base_headers[variant]
            assert sig==CASES[iid]["signature"]
            assert re.findall(r"-?\d+",body)==numbers
            for token in check.split("|"):
                assert token in body,(pid,token)
            if iid=="INT141":
                assert "a, e, i, o, u" in body
            if iid=="INT142":
                assert "9*c/5+32" in body
            if iid in ("INT145","INT147","INT153"):
                assert "[]" in body


def test_batch_matrix_allocation_rebuild_and_manifest(tmp_path):
    intents=load(INTENTS/SOURCES[-1])
    briefs=[r for r in load(INTENTS/"expansion_briefs.json") if r["task"]=="coding"]
    assert [r["intent_id"] for r in intents]==IDS==list(CASES)
    assert len(briefs)==15
    for intent,brief in zip(intents,briefs):
        assert all(intent[k]==brief[k] for k in ("intent_id","task","difficulty"))
    rows=batch_rows()
    allocations={r["intent_id"]:r["split"] for r in load(PROMPTS/"intent_allocation_full.json")}
    for iid in IDS:
        group=[r for r in rows if r["intent_id"]==iid]
        assert len(group)==10 and {(r["language"],r["form"]) for r in group}==EXPECTED_MATRIX
        assert len({r["text"] for r in group})==10
        assert all(r["split"]==allocations[iid] for r in group)
        assert all(r["source_prompt_id"]==(None if r["language"]=="en" else iid+"_en_english") for r in group)
    rebuilt=tmp_path/"coding.jsonl"
    assert write_validated_dataset(rows,rebuilt)==150
    assert rebuilt.read_bytes()==BATCH.read_bytes()
    assert validate(BATCH,full_matrix=True)==(150,[])
    manifest=load(BATCH.with_suffix(".manifest.json"))
    assert manifest["dataset_file"]==BATCH.name and manifest["dataset_sha256"]==digest(BATCH)
    assert manifest["intent_count"]==15 and manifest["prompt_count"]==150
    assert manifest["target_intents"]==150 and manifest["target_prompts"]==1500
    for field,expected in (
        ("language",{"en":15,"te":45,"ta":45,"hi":45}),
        ("form",{"english":15,"native":45,"romanized":45,"codemixed":45}),
        ("task",{"coding":150}),
        ("split",{"train":60,"val":20,"test":70}),
        ("provenance",{"machine":150}),
        ("review_status",{"unreviewed":150}),
    ):
        assert Counter(r[field] for r in rows)==expected
        assert manifest[field+"_counts"]==expected
    assert Counter(r["difficulty"] for r in rows)=={"easy":50,"medium":50,"hard":50}
    assert all(r["schema_version"]==2 and r["instruction"] is None and r["source_text"] is None for r in rows)


def test_full_candidate_rebuild_validation_and_audits(tmp_path):
    assert [digest(p) for p in BASES]==BASE_HASHES
    rows=generate([r for source in SOURCES for r in load(INTENTS/source)],complete=True)
    combined=tmp_path/"combined.jsonl"
    components=BASES+[BATCH]
    assert write_validated_dataset(rows,combined)==1500
    assert combined.read_bytes()==b"".join(p.read_bytes() for p in components)
    assert validate(combined,full_matrix=True)==(1500,[])
    assert Counter(r["split"] for r in rows)=={"train":840,"val":180,"test":480}
    assert Counter(r["task"] for r in rows)=={
        "chat":200,"factual":200,"summarize":200,"translate":200,"reasoning":200,"math":250,"coding":250}
    assert len({r["prompt_id"] for r in rows})==1500
    assert len({r["intent_id"] for r in rows})==150
    report=audit_records(rows)
    report.update(
        dataset_file="V5 + chat + factual + summarization + translation + reasoning + mathematics + coding (concatenation)",
        dataset_sha256=digest(combined),
        component_sha256={p.name:digest(p) for p in components},
        translation_content_audit=audit_translation_content(rows),
    )
    assert report==load(ROOT/"data/reviews/coding_expansion_audit.json")
    assert report["cross_split_pairs"]==640800
    assert all(v==0 for v in report["finding_counts"].values())
    assert report["translation_content_audit"]["cross_split_pairs"]==432
    assert all(v==0 for v in report["translation_content_audit"]["finding_counts"].values())
