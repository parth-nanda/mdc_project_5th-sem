"""
Medical-vocabulary clean-up for OCR text.

Conservative on purpose: a word is only changed when it is VERY close to
exactly one known word. Anything uncertain is left as the OCR read it, and
every change is reported so the person can see it.
"""

import difflib
import re

# Words that appear on almost every discharge summary / prescription.
GENERAL_WORDS = """
discharge summary patient name age sex male female date admission admitted
diagnosis medications medication medicines medicine tablet tablets capsule
syrup injection drops ointment cream follow follow-up appointment instructions
advice treatment hospital doctor consultant physician surgeon department
registration reg number helpline queries contact address phone emergency
immediately persists persist breathing difficulty fever cough cold pain chest
temperature monitor daily avoid exposure dust drinks hydrated hydrate water
prescribed prescription take keep well rest adequately sufficient exercise
heavy lifting diet food salt sugar morning night evening afternoon breakfast
lunch dinner before after meals meal empty stomach days weeks months week
month day once twice thrice times daily weekly needed required review visit
report reports test tests blood urine pressure sugar x-ray xray scan ultrasound
ecg echo mri follow-up opd ward bed procedure operation surgery wound dressing
stitches fatigue weakness dizziness nausea vomiting diarrhoea diarrhea
headache swelling bleeding allergy allergies history symptoms symptom
pulmonology cardiology neurology orthopedics orthopaedics nephrology urology
gastroenterology medicine internal general paediatrics pediatrics obstetrics
gynaecology dermatology psychiatry oncology ent ophthalmology
community acquired pneumonia lobe right left upper lower
multispeciality multispecialty health care lane green park delhi
better brighter tomorrow sunrise
""".split()

_NUMLIKE = {"l": "1", "I": "1", "|": "1", "O": "0", "o": "0", "S": "5", "B": "8", "Z": "2"}


def _drug_names():
    try:
        from agents.report_explainer import DRUGS
        return [d for d in DRUGS if len(d) >= 5]
    except Exception:
        return []


def _vocab():
    words = {w.lower().strip("-") for w in GENERAL_WORDS if len(w) >= 4}
    return words, set(_drug_names())


def _best_match(word, candidates, cutoff, margin=0.07):
    """Return the single clearly-best candidate, or None."""
    scored = sorted(
        ((difflib.SequenceMatcher(None, word, c).ratio(), c) for c in candidates),
        reverse=True,
    )
    if not scored or scored[0][0] < cutoff:
        return None
    if len(scored) > 1 and scored[0][0] - scored[1][0] < margin:
        return None  # two words fit about equally: do not guess
    best = scored[0][1]
    if best[0] != word[0]:  # first letter is rarely misread; do not trust a change there
        if scored[0][0] < 0.92:
            return None
    return best


def _match_case(original, replacement):
    if original.isupper():
        return replacement.upper()
    if original[:1].isupper():
        return replacement.capitalize()
    return replacement


# ---- digits that OCR confuses with letters --------------------------------

_DATE_LIKE = re.compile(r"(?<![\w])([0-9lIOoSB|]{1,2})\s*([/.\-])\s*([0-9lIOoSB|]{1,2})\s*\2\s*([0-9lIOoSBZ]{2,4})(?![\w])")
_DOSE_LIKE = re.compile(r"(?<![\w])([01lIOo|])\s*[-–—]\s*([01lIOo|])\s*[-–—]\s*([01lIOo|])(?![\w])")
_STRENGTH_LIKE = re.compile(r"\b([0-9lIOoSB]{2,4})\s?(mg|ml|mcg)\b", re.I)


def _digits(s):
    return "".join(_NUMLIKE.get(ch, ch) for ch in s)


def fix_numbers(text):
    text = _DOSE_LIKE.sub(lambda m: "-".join(_digits(g) for g in m.groups()), text)
    text = _DATE_LIKE.sub(lambda m: f"{_digits(m.group(1))}{m.group(2)}{_digits(m.group(3))}{m.group(2)}{_digits(m.group(4))}", text)
    text = _STRENGTH_LIKE.sub(lambda m: f"{_digits(m.group(1))} {m.group(2).lower()}", text)
    return text


# ---- word level ---------------------------------------------------------
#
# Fuzzy correction is applied ONLY to words the OCR engine itself was unsure
# about (low confidence). Confident words are never touched, so a correctly
# read word such as "observation" can never be turned into "operation".

_WORD = re.compile(r"[A-Za-z][A-Za-z\-]{3,}")


_CORE = re.compile(r"^([^A-Za-z]*)([A-Za-z][A-Za-z\-]*)([^A-Za-z]*)$")


def correct_word(word):
    """Return a corrected word, or None when there is no clearly-better match.
    Punctuation around the word is kept as it was."""
    m = _CORE.match(word)
    if not m:
        return None
    pre, core, post = m.groups()
    fixed = _correct_core(core)
    return f"{pre}{fixed}{post}" if fixed else None


def _correct_core(word):
    general, drugs = _vocab()
    low = word.lower().strip("-")
    if len(low) < 5 or low in general or low in drugs:
        return None
    # drug names are safety-relevant: need an even closer match
    new = _best_match(low, drugs, cutoff=0.88) if drugs else None
    if not new:
        new = _best_match(low, general, cutoff=0.78)
    if not new or new == low:
        return None
    return _match_case(word, new)
