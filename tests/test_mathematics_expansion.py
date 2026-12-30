"""Regression checks for the 15 exact-answer mathematics intent groups."""
from collections import Counter
from fractions import Fraction
from itertools import combinations, permutations
from pathlib import Path
import hashlib
import json
import math
import re
import statistics

import pytest

from src.audit_dataset import audit_records
from src.audit_translation import audit_translation_content
from src.expand_dataset import expand_intents, write_validated_dataset
from src.validate_data import EXPECTED_MATRIX, validate

ROOT = Path(__file__).resolve().parents[1]
PROMPTS = ROOT / "data/prompts"
INTENTS = ROOT / "data/intents"
BATCH = PROMPTS / "mathematics_expansion_candidate.jsonl"
BASES = [
    PROMPTS / "multilingual_expanded_v5_candidate.jsonl",
    PROMPTS / "chat_expansion_candidate.jsonl",
    PROMPTS / "factual_expansion_candidate.jsonl",
    PROMPTS / "summarization_expansion_candidate.jsonl",
    PROMPTS / "translation_expansion_candidate.jsonl",
    PROMPTS / "reasoning_expansion_candidate.jsonl",
]
SOURCES = [
    "all_intents_v5_candidate.json", "expansion_chat.json",
    "expansion_factual.json", "expansion_summarization.json",
    "expansion_translation.json", "expansion_reasoning.json",
    "expansion_mathematics.json",
]
BASE_HASHES = [
    "ea9a8160c3948656a25c3ae2bb42359faadf4fbb2af183ab02ba04fe4a89737e",
    "f6cc623dac747d3f1ad00e185d69902c71a37a2a22590c5cb1fa6754d2234b0f",
    "a1bded815f6aff46d98d383503de927732b0e184ae34e3fbdf73c89314b0d23c",
    "e7f9584c1e9ec1af4e6ea369e3adc9a6655f2448a9db72c9d05951d3aa81e73a",
    "56e20be0af591ffa7aa3bc8ce275e4fe352a7052956186b2ddfafd4ccf153013",
    "fdd4767f8c941ec7641d755fcfa064d900c170ce141ba798e917106dfcec89ab",
]
IDS = [f"INT{i:03d}" for i in range(126, 141)]
VARIANTS = [
    "en_english", "te_native", "te_romanized", "te_codemixed",
    "ta_native", "ta_romanized", "ta_codemixed",
    "hi_native", "hi_romanized", "hi_codemixed",
]
NUMBER_RE = r"[−-]?\d+(?:\.\d+)?"


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


CASES = load(INTENTS / "mathematics_reference_cases.json")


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


def solve(kind, facts):
    """Use mathematical inputs only, not the reference or expected value.

    All arithmetic is integral or rational. The annulus coefficient is
    calculated without approximating pi. Use enumeration as an additional
    check for the small discrete sample spaces.
    """
    f = facts
    if kind == "fraction_subtract":
        answer = Fraction(*f["left"]) - Fraction(*f["right"])
    elif kind == "convert_volume":
        assert f["ml_per_litre"] == 1000 and Fraction(f["litres"]) >= 0
        answer = Fraction(f["litres"]) * f["ml_per_litre"]
    elif kind == "mean":
        assert f["observations"]
        answer = Fraction(sum(f["observations"]), len(f["observations"]))
        assert answer == statistics.mean(map(Fraction, f["observations"]))
    elif kind == "square_perimeter":
        side = Fraction(f["side_cm"])
        assert side > 0
        answer = sum([side] * 4)
    elif kind == "power_division":
        base = Fraction(f["base"])
        assert base != 0
        answer = base ** f["numerator_exponent"] / base ** f["denominator_exponent"]
        assert answer == base ** (f["numerator_exponent"] - f["denominator_exponent"])
    elif kind == "next_coincidence":
        assert f["start_together"] and all(p > 0 for p in f["periods_minutes"])
        a, b = f["periods_minutes"]
        answer = math.lcm(a, b)
        assert next(t for t in range(1, a * b + 1) if t % a == t % b == 0) == answer
    elif kind == "annulus_area":
        outer, inner = f["outer_radius_cm"], f["inner_radius_cm"]
        assert f["concentric"] and outer > inner > 0
        coefficient = outer ** 2 - inner ** 2
        assert coefficient == (outer - inner) * (outer + inner)
        return f"{coefficient}*pi"
    elif kind == "distinct_permutations":
        assert f["use_all_letters"] and f["identical_indistinguishable"]
        letters = f["word"]
        answer = math.factorial(len(letters)) // math.prod(
            math.factorial(n) for n in Counter(letters).values()
        )
        assert answer == len(set(permutations(letters)))
    elif kind == "combined_rates":
        assert f["constant_rates"] and f["simultaneous"]
        assert f["initial_fraction"] == "0" and f["outflow_rate"] == "0"
        hours = f["pump_hours"]
        assert all(h > 0 for h in hours)
        answer = 1 / sum(Fraction(1, h) for h in hours)
        assert answer < min(hours)
        assert sum(answer / h for h in hours) == 1
    elif kind == "median":
        ordered = sorted([*f["data"], f["append"]])
        midpoint = len(ordered) // 2
        answer = (Fraction(ordered[midpoint]) if len(ordered) % 2
                  else Fraction(ordered[midpoint - 1] + ordered[midpoint], 2))
        assert answer == statistics.median(map(Fraction, ordered))
    elif kind == "hypergeometric":
        g, y, n, k = (f[key] for key in ("green", "yellow", "draws", "exact_green"))
        assert f["replacement"] is False and f["uniform"] is True
        assert min(g, y, n, k) >= 0 and 0 < n <= g + y
        all_draws = list(combinations(range(g + y), n))
        favourable = sum(sum(index < g for index in draw) == k for draw in all_draws)
        answer = Fraction(favourable, len(all_draws))
        formula = (Fraction(math.comb(g, k) * math.comb(y, n - k), math.comb(g + y, n))
                   if 0 <= k <= min(n, g) and 0 <= n - k <= y else Fraction(0))
        assert answer == formula and 0 <= answer <= 1
    elif kind == "modular_power":
        assert f["divisor"] > 0 and f["exponent"] >= 0
        base, exponent, divisor = (f[k] for k in ("base", "exponent", "divisor"))
        answer = pow(base, exponent, divisor)
        # Independent direct integer computation, with no floating point.
        assert answer == (base ** exponent) % divisor
    elif kind == "expected_score":
        assert f["fair"] and f["rolls"] == 1 and len(f["face_scores"]) == 6
        answer = sum(Fraction(score, 6) for score in f["face_scores"])
    elif kind == "triangle_area":
        (x1, y1), (x2, y2), (x3, y3) = f["vertices"]
        answer = Fraction(abs((x2-x1)*(y3-y1)-(x3-x1)*(y2-y1)), 2)
        shoelace = x1*y2 + x2*y3 + x3*y1 - y1*x2 - y2*x3 - y3*x1
        assert answer == Fraction(abs(shoelace), 2) and answer > 0
    elif kind == "geometric_sum":
        a, r, n = (f[k] for k in ("first_term", "ratio", "terms"))
        assert n > 0
        answer = sum(a * r ** i for i in range(n))
        assert answer == (a * n if r == 1 else Fraction(a * (r**n - 1), r - 1))
    else:
        raise AssertionError(f"Unknown mathematics problem: {kind}")
    return str(answer)


def numeric_tokens(kind, f):
    """Derive the ordered numeric literals from the independent inputs."""
    if kind == "fraction_subtract":
        values = f["left"] + f["right"]
    elif kind == "convert_volume":
        values = [f["ml_per_litre"], f["litres"]]
    elif kind == "mean":
        values = f["observations"]
    elif kind == "square_perimeter":
        values = [f["side_cm"]]
    elif kind == "power_division":
        values = [f["base"], f["numerator_exponent"], f["base"], f["denominator_exponent"]]
    elif kind == "next_coincidence":
        values = f["periods_minutes"]
    elif kind == "annulus_area":
        values = [f["outer_radius_cm"], f["inner_radius_cm"]]
    elif kind == "distinct_permutations":
        values = []
    elif kind == "combined_rates":
        values = f["pump_hours"]
    elif kind == "median":
        values = f["data"] + [f["append"]]
    elif kind == "hypergeometric":
        values = [f["green"], f["yellow"], f["draws"], f["exact_green"]]
    elif kind == "modular_power":
        values = [f["base"], f["exponent"], f["divisor"]]
    elif kind == "expected_score":
        s = f["face_scores"]
        assert s[0] == s[1] and s[2] == s[3] and s[4] == s[5]
        values = [1, 2, s[0], 3, 4, s[2], 5, 6, s[4]]
    elif kind == "triangle_area":
        values = [v for pair in f["vertices"] for v in pair]
    elif kind == "geometric_sum":
        values = [f["first_term"], f["ratio"], f["terms"]]
    else:
        raise AssertionError(kind)
    return [str(v).replace("-", "−") for v in values]


@pytest.mark.parametrize("intent_id", IDS)
def test_reference_solution_and_numeric_payload(intent_id):
    case = CASES[intent_id]
    computed = solve(case["kind"], case["facts"])
    assert computed == case["expected"]
    tokens = numeric_tokens(case["kind"], case["facts"])
    assert tokens == case["numbers"]
    variants = [row for row in batch_rows() if row["intent_id"] == intent_id]
    assert len(variants) == 10
    for row in variants:
        assert row["reference"] == computed, row["prompt_id"]
        assert row["reference_type"] == "exact"
        assert re.findall(NUMBER_RE, row["text"]) == tokens, row["prompt_id"]
        if case.get("expression"):
            assert case["expression"] in row["text"]
    if case["format"] == "integer":
        assert re.fullmatch(r"\d+", computed)
    elif case["format"] == "simplified_fraction":
        a, b = map(int, computed.split("/"))
        assert b > 1 and math.gcd(a, b) == 1
    else:
        assert case["format"] == "exact_pi" and re.fullmatch(r"\d+\*pi", computed)


# Hand-selected text anchors to catch accidental loss of important qualifiers
# or answer units. These are targeted lexical checks, not language judgments.
ANCHORS = {
    "INT126": [
        "lowest terms", "సరళతమ భిన్నంగా", "saralathama bhinnangaa", "simplest fraction",
        "சுருக்கிய பின்னமாக", "surukkiya pinnamaaga", "simplest fraction",
        "सरलतम भिन्न", "saraltam bhinn", "simplest fraction",
    ],
    "INT127": [
        "1000 millilitres per litre|result in millilitres",
        "లీటరుకు 1000 మిల్లీలీటర్ల|మిల్లీలీటర్లలో ఇవ్వండి",
        "leetaruku 1000 milleeleetarla|milleeleetarlalo ivvandi",
        "litre ki 1000 millilitres|millilitres lo ivvandi",
        "லிட்டருக்கு 1000 மில்லிலிட்டர்|மில்லிலிட்டரில் கொடுங்கள்",
        "littarukku 1000 millilittar|millilittaril kodungal",
        "litre ku 1000 millilitres|millilitres la kudunga",
        "लीटर में 1000 मिलीलीटर|मिलीलीटर में दीजिए",
        "leetar mein 1000 mileeleetar|mileeleetar mein dijiye",
        "litre mein 1000 millilitres|millilitres mein dijiye",
    ],
    "INT128": [
        "arithmetic mean","అంకగణిత సగటు","ankaganitha sagatu","arithmetic mean",
        "கூட்டுச் சராசரி","koottu saraasari","arithmetic mean",
        "अंकगणितीय माध्य","ankganiteeya maadhya","arithmetic mean",
    ],
    "INT129": [
        "side of a square|perimeter in centimetres","చతురస్రం|చుట్టుకొలతను సెంటీమీటర్లలో",
        "chathurasram|chuttukolathanu senteemeetarlalo","square|perimeter ni centimetres lo",
        "சதுரத்தின்|சுற்றளவை சென்டிமீட்டரில்","sadhuraththin|suttralavai sentimeettaril",
        "square|perimeter ai centimetres la","वर्ग|परिमाप सेंटीमीटर में",
        "varg|parimaap senteemeetar mein","square|perimeter centimetres mein",
    ],
    "INT130": [
        "^ denotes exponentiation","^ ఘాతాన్ని","^ ghaathaanni","^ power",
        "^ என்பது அடுக்கை","^ enbadhu adukkai","^ power",
        "^ घात","^ ghaat","^ power",
    ],
    "INT131": [
        "together now|every 18 minutes|every 24 minutes|next ring together",
        "ఇప్పుడు ఒకేసారి|ప్రతి 18 నిమిషాలకు|ప్రతి 24 నిమిషాలకు|మళ్లీ మొదటిసారి",
        "ippudu okesaari|prathi 18 nimishaalaku|prathi 24 nimishaalaku|Mallee modatisaari",
        "ippudu okesaari|every 18 minutes|every 24 minutes|Next time",
        "இப்போது ஒரே நேரத்தில்|ஒவ்வொரு 18 நிமிடத்திற்கும்|ஒவ்வொரு 24 நிமிடத்திற்கும்|அடுத்து",
        "ippodhu ore neraththil|ovvoru 18 nimidaththirkkum|ovvoru 24 nimidaththirkkum|Aduththu",
        "ippo ore time|every 18 minutes|every 24 minutes|Aduththa murai",
        "अभी एक साथ|हर 18 मिनट|हर 24 मिनट|अगली बार",
        "abhi ek saath|har 18 minat|har 24 minat|Agli baar",
        "abhi ek saath|har 18 minutes|har 24 minutes|Agli baar",
    ],
    "INT132": [
        "concentric circles|outer radius 7|inner radius 3|square centimetres|exactly in terms of pi",
        "ఒకే కేంద్రం|బయటి వ్యాసార్థం 7|లోపలి వ్యాసార్థం 3|వర్గ సెంటీమీటర్లలో|pi రూపంలో",
        "Oke kendram|bayati vyaasaardham 7|lopali vyaasaardham 3|varga senteemeetarlalo|pi roopamlo",
        "Oke centre|outer radius 7|inner radius 3|square centimetres|pi terms",
        "ஒரே மையமுள்ள|வெளிப்புற ஆரம் 7|உட்புற ஆரம் 3|சதுர சென்டிமீட்டரில்|pi அடிப்படையில்",
        "Ore maiyam|velippura aaram 7|utpura aaram 3|sadhura sentimeettaril|pi adippadaiyil",
        "Ore centre|outer radius 7|inner radius 3|square centimetres|pi terms",
        "एक ही केंद्र|बाहरी त्रिज्या 7|भीतरी त्रिज्या 3|वर्ग सेंटीमीटर|pi के रूप में",
        "Ek hi kendra|baahari trijya 7|bheetari trijya 3|varg senteemeetar|pi ke roop mein",
        "Same centre|outer radius 7|inner radius 3|square centimetres|pi ke terms",
    ],
    "INT133": [
        "all the letters|identical letters are indistinguishable",
        "అక్షరాలన్నింటినీ|భేదం లేదని","aksharaalannintinee|bhedam ledani",
        "letters annitinee|Identical letters ni distinguish cheyakoodadu",
        "அனைத்து எழுத்துகளையும்|வேறுபடுத்த வேண்டாம்","anaiththu ezhuththugalaiyum|verupaduththa vendaam",
        "ella letters|Identical letters ai distinguish panna vendaam",
        "सभी अक्षरों|एक जैसे अक्षरों को अलग न मानिए","sabhi aksharon|Ek jaise aksharon ko alag na maaniye",
        "saare letters|Identical letters ko distinguish mat kijiye",
    ],
    "INT134": [
        "Starting from empty|alone fills a tank in 6 hours|another alone in 4 hours|together|constant rates|no outflow|in hours as a simplified fraction",
        "ఖాళీ తొట్టి|ఒంటరిగా 6 గంటల్లో|ఒంటరిగా 4 గంటల్లో|స్థిర వేగాలతో ఒకేసారి|నీరు బయటకు పోదు|గంటల్లో సరళతమ భిన్నంగా",
        "Khaalee thotti|ontarigaa 6 gantallo|ontarigaa 4 gantallo|sthira vegaalatho okesaari|neeru bayataku podu|gantallo saralathama bhinnangaa",
        "Empty tank|okkate 6 hours|okkate 4 hours|constant rates tho together|outflow ledu|hours lo simplified fraction",
        "காலியான தொட்டி|தனியாக 6 மணி|தனியாக 4 மணி|ஒரே நேரத்தில்|மாறாத நிரப்பும் வீதங்களில்|நீர் வெளியேறுவதில்லை|மணி நேரத்தில் சுருக்கிய பின்னமாக",
        "Kaaliyaana thotti|thaniyaaga 6 mani|thaniyaaga 4 mani|ore neraththil|maaraadha nirappum veedhangalil|neer veliyeruvadhillai|mani neraththil surukkiya pinnamaaga",
        "Empty tank|thaniyaa 6 hours|thaniyaa 4 hours|together|constant rates|outflow illai|hours la simplified fraction",
        "खाली टंकी|अकेले 6 घंटे|अकेले 4 घंटे|स्थिर दरों पर एक साथ|पानी बाहर नहीं निकलता|घंटों में सरलतम भिन्न",
        "Khaali tanki|akele 6 ghante|akele 4 ghante|sthir daron par ek saath|paani baahar nahin nikalta|ghanton mein saraltam bhinn",
        "Empty tank|akele 6 hours|akele 4 hours|constant rates par ek saath|outflow nahin hai|hours mein simplified fraction",
    ],
    "INT135": [
        "append 17 as one additional observation|median",
        "17 ను మరో పరిశీలన విలువగా జోడించండి|మధ్యగత విలువ",
        "17 nu maro pariseelana viluvagaa jodinchandi|madhyagatha viluva",
        "17 ni oka extra observation gaa add|median",
        "17 ஐக் கூடுதல் தரவு மதிப்பாகச் சேருங்கள்|இடைநிலை",
        "17 ai koodudhal tharavu madhippaaga serungal|idainilai",
        "17 ai oru extra observation aa add|median",
        "17 को एक अतिरिक्त प्रेक्षण|माध्यिका",
        "17 ko ek atirikt prekshan|maadhyika",
        "17 ko ek extra observation|median",
    ],
    "INT136": [
        "5 green and 7 yellow|without replacement|equally likely|exactly 2|simplified fraction",
        "5 ఆకుపచ్చ, 7 పసుపు|తిరిగి వేయకుండా|సమాన అవకాశం|సరిగ్గా 2 ఆకుపచ్చ|సరళతమ భిన్నంగా",
        "5 aakupachcha, 7 pasupu|thirigi veyakundaa|samaana avakaasam|sariggaa 2 aakupachcha|Saralathama bhinnangaa",
        "5 green counters, 7 yellow|Replacement lekundaa|equal chance|exactly 2 green|Simplified fraction",
        "5 பச்சை மற்றும் 7 மஞ்சள்|மீண்டும் பையில் போடாமல்|சம வாய்ப்பு|சரியாக 2 பச்சை|சுருக்கிய பின்னமாக",
        "5 pachchai matrum 7 manjal|meendum paiyil podaamal|sama vaaippu|sariyaaga 2 pachchai|Surukkiya pinnamaaga",
        "5 green counters um 7 yellow|Replacement illaama|equal chance|exactly 2 green|Simplified fraction",
        "5 हरी और 7 पीली|वापस रखे बिना|समान संभावना|ठीक 2 हरी|सरलतम भिन्न",
        "5 hari aur 7 peeli|vaapas rakhe bina|samaan sambhaavna|theek 2 hari|Saraltam bhinn",
        "5 green aur 7 yellow|Without replacement|equal chance|exactly 2 green|Simplified fraction",
    ],
    "INT137": [
        "nonnegative remainder|divided by 13|^ denotes exponentiation",
        "13 తో భాగించినప్పుడు|ఋణేతర శేషాన్ని|^ ఘాతాన్ని",
        "13 tho bhaaginchinappudu|runethara seshaanni|^ ghaathaanni",
        "13 tho divide|nonnegative remainder|^ power",
        "13 ஆல் வகுக்கும்போது|எதிர்மறையல்லாத மீதி|^ என்பது அடுக்கை",
        "13 aal vagukkumbodhu|edhirmaraiyallaadha meedhi|^ enbadhu adukkai",
        "13 aal divide|nonnegative remainder|^ power",
        "13 से भाग|ऋणेतर शेषफल|^ घात",
        "13 se bhaag|rin-etar sheshphal|^ ghaat",
        "13 se divide|nonnegative remainder|^ power",
    ],
    "INT138": [
        "fair six-sided die once|1 or 2, score 4|3 or 4, score 1|5 or 6, score −2|points per roll",
        "ఆరు ముఖాలు గల నిష్పక్షపాత పాచికను ఒకసారి|1 లేదా 2 వస్తే 4|3 లేదా 4 వస్తే 1|5 లేదా 6 వస్తే −2|నిరీక్షిత విలువ",
        "Aaru mukhaalu gala nishpakshapaatha paachikanu okasaari|1 ledaa 2 vasthe 4|3 ledaa 4 vasthe 1|5 ledaa 6 vasthe −2|nireekshitha viluva",
        "fair six-sided die ni okasaari|1 ledaa 2 vasthe 4|3 ledaa 4 vasthe 1|5 ledaa 6 vasthe −2|expected score",
        "ஆறு முகங்களைக் கொண்ட சமவாய்ப்புள்ள பகடையை ஒருமுறை|1 அல்லது 2 வந்தால் 4|3 அல்லது 4 வந்தால் 1|5 அல்லது 6 வந்தால் −2|எதிர்பார்ப்பு மதிப்பு",
        "Aaru mugangalai konda samavaaippulla pagadaiyai orumurai|1 alladhu 2 vandhaal 4|3 alladhu 4 vandhaal 1|5 alladhu 6 vandhaal −2|edhirpaarppu madhippu",
        "fair six-sided die ai orumurai|1 alladhu 2 vandhaa 4|3 alladhu 4 vandhaa 1|5 alladhu 6 vandhaa −2|expected score",
        "छह फलकों वाला एक निष्पक्ष पासा एक बार|1 या 2 आने पर 4|3 या 4 आने पर 1|5 या 6 आने पर −2|प्रत्याशित मान",
        "Chhah phalakon wala ek nishpaksh paasa ek baar|1 ya 2 aane par 4|3 ya 4 aane par 1|5 ya 6 aane par −2|pratyaashit maan",
        "fair six-sided die ko ek baar|1 ya 2 aane par 4|3 ya 4 aane par 1|5 ya 6 aane par −2|expected score",
    ],
    "INT139": [
        "area in square units|simplified fraction",
        "వైశాల్యాన్ని వర్గ ప్రమాణాలలో|సరళతమ భిన్నంగా",
        "vaisaalyaanni varga pramaanaalalo|Saralathama bhinnangaa",
        "area ni square units|Simplified fraction",
        "பரப்பளவைச் சதுர அலகுகளில்|சுருக்கிய பின்னமாக",
        "parappalavai sadhura alagugalil|Surukkiya pinnamaaga",
        "area ai square units|Simplified fraction",
        "क्षेत्रफल वर्ग इकाइयों में|सरलतम भिन्न",
        "kshetraphal varg ikaaiyon mein|saraltam bhinn",
        "area square units|Simplified fraction",
    ],
    "INT140": [
        "begins with 3|common ratio 2|first 8 terms",
        "మొదటి పదం 3|సామాన్య నిష్పత్తి 2|మొదటి 8 పదాల",
        "modati padam 3|saamaanya nishpatthi 2|modati 8 padaala",
        "first term 3|common ratio 2|first 8 terms",
        "முதல் உறுப்பு 3|பொது விகிதம் 2|முதல் 8 உறுப்புகளின்",
        "mudhal uruppu 3|podhu vigidham 2|mudhal 8 uruppugalin",
        "first term 3|common ratio 2|first 8 terms",
        "पहला पद 3|सामान्य अनुपात 2|पहले 8 पदों",
        "pehla pad 3|saamaanya anupaat 2|pehle 8 padon",
        "first term 3|common ratio 2|first 8 terms",
    ],
}


def test_constraint_and_unit_anchors():
    assert set(ANCHORS) == set(IDS)
    rows = {row["prompt_id"]: row for row in batch_rows()}
    for iid, checks in ANCHORS.items():
        assert len(checks) == len(VARIANTS)
        for variant, check in zip(VARIANTS, checks):
            pid = f"{iid}_{variant}"
            for token in check.split("|"):
                assert token in rows[pid]["text"], (pid, token)


def test_mathematical_edge_cases():
    with pytest.raises(ZeroDivisionError):
        solve("fraction_subtract", {"left": [7, 0], "right": [1, 8]})
    with pytest.raises(AssertionError):
        solve("annulus_area", dict(CASES["INT132"]["facts"], outer_radius_cm=2))
    assert solve("hypergeometric", dict(CASES["INT136"]["facts"], exact_green=4)) == "0"
    assert solve("next_coincidence", dict(CASES["INT131"]["facts"], periods_minutes=[18, 18])) == "18"
    assert solve("combined_rates", dict(CASES["INT134"]["facts"], pump_hours=[6, 6])) == "3"
    assert solve("median", {"data": [1, 7, 3], "append": 4}) == "7/2"
    assert solve("geometric_sum", dict(CASES["INT140"]["facts"], ratio=1)) == "24"
    assert solve("expected_score", dict(CASES["INT138"]["facts"], face_scores=[-2]*6)) == "-2"
    assert solve("modular_power", dict(CASES["INT137"]["facts"], exponent=0)) == "1"


def test_mathematics_intents_match_briefs_and_allocation():
    intents = load(INTENTS / SOURCES[-1])
    briefs = [b for b in load(INTENTS / "expansion_briefs.json") if b["task"] == "math"]
    assert [r["intent_id"] for r in intents] == IDS == list(CASES)
    assert len(briefs) == 15
    for intent, brief in zip(intents, briefs):
        assert all(intent[k] == brief[k] for k in ("intent_id", "task", "difficulty"))
    rows = batch_rows()
    allocations = {r["intent_id"]: r["split"] for r in load(PROMPTS / "intent_allocation_full.json")}
    for iid in IDS:
        group = [r for r in rows if r["intent_id"] == iid]
        assert {(r["language"], r["form"]) for r in group} == EXPECTED_MATRIX
        assert len({r["text"] for r in group}) == 10
        assert all(r["split"] == allocations[iid] for r in group)
        assert all(r["source_prompt_id"] == (None if r["language"] == "en" else f"{iid}_en_english")
                   for r in group)


def test_mathematics_batch_rebuild_and_manifest(tmp_path):
    rows = batch_rows()
    rebuilt = tmp_path / "mathematics.jsonl"
    assert write_validated_dataset(rows, rebuilt) == 150
    assert rebuilt.read_bytes() == BATCH.read_bytes()
    assert validate(BATCH, full_matrix=True) == (150, [])
    manifest = load(BATCH.with_suffix(".manifest.json"))
    assert manifest["dataset_file"] == BATCH.name
    assert manifest["dataset_sha256"] == digest(BATCH)
    assert manifest["intent_count"] == 15 and manifest["prompt_count"] == 150
    assert manifest["target_intents"] == 150 and manifest["target_prompts"] == 1500
    for field, expected in (
        ("language", {"en": 15, "te": 45, "ta": 45, "hi": 45}),
        ("form", {"english": 15, "native": 45, "romanized": 45, "codemixed": 45}),
        ("task", {"math": 150}),
        ("split", {"train": 60, "val": 20, "test": 70}),
        ("provenance", {"machine": 150}),
        ("review_status", {"unreviewed": 150}),
    ):
        assert Counter(r[field] for r in rows) == expected
        assert manifest[f"{field}_counts"] == expected
    assert Counter(r["difficulty"] for r in rows) == {"easy": 50, "medium": 50, "hard": 50}
    assert all(r["schema_version"] == 2 and r["instruction"] is None and r["source_text"] is None for r in rows)


def test_mathematics_combined_dataset_and_audits(tmp_path):
    assert [digest(p) for p in BASES] == BASE_HASHES
    rows = generate([r for source in SOURCES for r in load(INTENTS / source)])
    combined = tmp_path / "combined.jsonl"
    assert write_validated_dataset(rows, combined) == 1350
    components = BASES + [BATCH]
    assert combined.read_bytes() == b"".join(p.read_bytes() for p in components)
    assert validate(combined, full_matrix=True) == (1350, [])
    assert Counter(r["split"] for r in rows) == {"train": 780, "val": 160, "test": 410}
    assert Counter(r["task"] for r in rows)["math"] == 250
    assert len({r["prompt_id"] for r in rows}) == 1350
    report = audit_records(rows)
    report.update(
        dataset_file="V5 + chat + factual + summarization + translation + reasoning + mathematics (concatenation)",
        dataset_sha256=digest(combined),
        component_sha256={p.name: digest(p) for p in components},
        translation_content_audit=audit_translation_content(rows),
    )
    assert report == load(ROOT / "data/reviews/mathematics_expansion_audit.json")
    assert report["cross_split_pairs"] == 510200
    assert all(v == 0 for v in report["finding_counts"].values())
    assert report["translation_content_audit"]["cross_split_pairs"] == 432
    assert all(v == 0 for v in report["translation_content_audit"]["finding_counts"].values())
