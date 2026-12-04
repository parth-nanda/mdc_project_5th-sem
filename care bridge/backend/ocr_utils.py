"""
OCR helpers for CareBridge.

Goals
-----
1. Read photos / scans as well as Tesseract can (clean the image first).
2. Never hand garbage text to the report explainer. Every word has a
   confidence score; low-confidence words and junk lines are dropped.
3. Tell the caller how trustworthy the result is ("good" / "low" / "poor")
   so the UI can ask the user to check or re-take the photo.

Only Pillow + pytesseract are required. OpenCV is used when installed
(adaptive threshold gives better results on uneven lighting) but is optional.
"""

import re
from collections import defaultdict

import pytesseract
import ocr_lines
import ocr_vocab
from PIL import Image, ImageFilter, ImageOps

try:  # optional
    import cv2
    import numpy as np
except Exception:  # pragma: no cover
    cv2 = None
    np = None


MIN_WORD_CONF = 50          # drop words Tesseract is less sure about
MIN_LINE_KEEP_RATIO = 0.5   # drop lines where most words were rejected
TARGET_LONG_SIDE = 2600     # upscale small photos up to about this size
MAX_LONG_SIDE = 4200        # never go bigger (speed / memory)


# ------------------------------------------------------------------
# 1. Image clean-up
# ------------------------------------------------------------------

def _prepare_base(image):
    """Fix orientation, flatten to grayscale and resize to a good OCR size."""
    image = ImageOps.exif_transpose(image)
    if image.mode in ("RGBA", "LA", "P", "PA"):
        image = image.convert("RGBA")
        background = Image.new("RGBA", image.size, (255, 255, 255, 255))
        background.alpha_composite(image)
        image = background.convert("RGB")
    elif image.mode not in ("L", "RGB"):
        image = image.convert("RGB")
    gray = image.convert("L")

    long_side = max(gray.size)
    if long_side < TARGET_LONG_SIDE:
        scale = min(TARGET_LONG_SIDE / long_side, 3.0)
    elif long_side > MAX_LONG_SIDE:
        scale = MAX_LONG_SIDE / long_side
    else:
        scale = 1.0
    if abs(scale - 1.0) > 0.05:
        gray = gray.resize(
            (int(gray.width * scale), int(gray.height * scale)),
            Image.LANCZOS,
        )
    return gray


def _variant_contrast(gray):
    """Soft clean-up: stretch contrast + sharpen. Good for clean prints."""
    out = ImageOps.autocontrast(gray, cutoff=2)
    return out.filter(ImageFilter.UnsharpMask(radius=2, percent=120, threshold=3))


def _variant_binary(gray):
    """Hard black/white. Good for photos with shadows / uneven light."""
    if cv2 is not None and np is not None:
        arr = np.array(gray)
        arr = cv2.fastNlMeansDenoising(arr, None, 12, 7, 21)
        arr = cv2.adaptiveThreshold(
            arr, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, 41, 15
        )
        return Image.fromarray(arr)

    # Pillow-only fallback: subtract a blurred copy (removes shadows),
    # then threshold.
    blurred = gray.filter(ImageFilter.GaussianBlur(radius=max(gray.width // 40, 10)))
    from PIL import ImageChops
    flat = ImageChops.subtract(ImageChops.add(gray, Image.new("L", gray.size, 40)), blurred)
    flat = ImageOps.autocontrast(flat, cutoff=1)
    return flat.point(lambda p: 255 if p > 150 else 0)


# ------------------------------------------------------------------
# 2. Word / line level filtering
# ------------------------------------------------------------------

_VOWELS = set("aeiouyAEIOUY")

# Short lowercase words are the easiest place for OCR junk to hide ("ot", "wre",
# "oM"), so they must be real, common words. Longer words are judged by shape.
_SHORT_WORDS = set(
    """a i am an as at be by do go he if in is it me my no of oh on or so to up us we
    mg ml mcg bd od hs ct er ip dr mr ms mrs ok
    and are but can day did due eat end for get had has her him his how its let may new
    non not now off old one our out per put say see she six ten the too two use was way
    who why yes you bid tid qid prn tab syp cap inj gel x x-ray""".split()
)

_NUM_OK = [
    re.compile(r"^\(?\d{1,2}\)?[.)]?$"),                      # 1) 2.
    re.compile(r"^\d{1,2}[/.\-]\d{1,2}[/.\-]\d{2,4}$"),         # 18/09/2025
    re.compile(r"^\d{1,2}[:.]\d{2}(am|pm)?$", re.I),             # 10:30
    re.compile(r"^\d+(\.\d+)?(mg|ml|mcg|g|kg|cm|mm|iu|%|c|f|mmhg|bpm)?$", re.I),  # 500mg
    re.compile(r"^[01]\s*-\s*[01]\s*-\s*[01]$"),                # 1-0-1
    re.compile(r"^\d{1,2}(st|nd|rd|th)$", re.I),
    re.compile(r"^\d{3,5}[\-\s]?\d{3,5}[\-\s]?\d{0,5}$"),            # phone / IDs
    re.compile(r"^\+?\d[\d\-]{6,}$"),
]


def _looks_like_word(token):
    """
    Cheap check used to reject OCR junk such as 'oa/iof2025', 'wre', 'oM',
    'Fm&{&(-SI'. Real numbers, dates, doses ('500mg', '1-0-1', '10:30') pass.
    """
    stripped = token.strip(".,:;()[]{}'\"!?-\u2013\u2014_/\\|*\u2022")
    if not stripped:
        return False

    # Devanagari (Hindi) text is accepted as it is
    if any("\u0900" <= ch <= "\u097f" for ch in stripped):
        return True

    # tokens containing digits must fit a known numeric shape
    if re.search(r"\d", stripped):
        if any(p.match(stripped) for p in _NUM_OK):
            return True
        # ID-like tokens such as IP45872 or No.78234 or Reg.
        return bool(re.match(r"^[A-Za-z]{1,4}\.?[\-#]?\d{3,}$", stripped))

    letters = re.sub(r"[^A-Za-z]", "", stripped)
    if len(letters) < len(stripped) * 0.8:
        return False  # many symbols mixed into the word
    if not letters:
        return False

    low = letters.lower()

    # words from the medical vocabulary / drug list are always real
    general, drugs = ocr_vocab._vocab()
    if low in general or low in drugs:
        return True

    if len(letters) == 1:
        return low in {"a", "i", "x"} or letters.isupper()      # "a", "I", "x" (1-0-1 x 5 days), initials
    if len(letters) <= 3:
        return low in _SHORT_WORDS or letters.isupper() or letters.istitle()
    # capitals in the middle of a word are a classic OCR sign ("oM", "cOld")
    if re.search(r"[a-z][A-Z]", letters):
        return False
    if not (_VOWELS & set(letters)):
        return False
    vowel_ratio = sum(ch in "aeiouy" for ch in low) / len(low)
    if vowel_ratio < 0.2 or vowel_ratio > 0.7:
        return False
    if re.search(r"(.)\1\1", low):
        return False
    if re.search(r"[bcdfghjklmnpqrstvwxz]{6,}", low):   # "instructions" has 4, "strengths" 5
        return False
    return True


def _ocr_pass(image, lang, psm):
    """One Tesseract run -> list of kept lines + stats."""
    data = pytesseract.image_to_data(
        image,
        lang=lang,
        config=f"--psm {psm} --oem 1",
        output_type=pytesseract.Output.DICT,
    )

    lines = defaultdict(list)
    total_words = 0
    for i, raw in enumerate(data["text"]):
        word = (raw or "").strip()
        if not word:
            continue
        try:
            conf = float(data["conf"][i])
        except (TypeError, ValueError):
            conf = -1
        if conf < 0:
            continue
        total_words += 1
        key = (data["page_num"][i], data["block_num"][i], data["par_num"][i], data["line_num"][i])
        lines[key].append((word, conf, data["left"][i]))

    kept_lines = []
    kept_words = 0
    kept_conf_sum = 0.0

    for key in sorted(lines.keys()):
        words = sorted(lines[key], key=lambda w: w[2])
        good = [w for w in words if w[1] >= MIN_WORD_CONF and _looks_like_word(w[0])]
        if not good:
            continue
        if len(good) / len(words) < MIN_LINE_KEEP_RATIO:
            continue
        kept_lines.append(" ".join(w[0] for w in good))
        kept_words += len(good)
        kept_conf_sum += sum(w[1] for w in good)

    return {
        "text": "\n".join(kept_lines),
        "kept_words": kept_words,
        "total_words": total_words,
        "mean_conf": (kept_conf_sum / kept_words) if kept_words else 0.0,
    }


def _score(result):
    """Prefer passes that keep many confident words."""
    return result["kept_words"] * (result["mean_conf"] / 100.0)


# ------------------------------------------------------------------
# 3. Common OCR mistakes in medical text
# ------------------------------------------------------------------

_FIXES = [
    # units
    (re.compile(r"(?<=\d)\s*(?:ma|mq|rng|rn9|mgs|mg\.|mc)\b", re.I), " mg"),
    (re.compile(r"(?<=\d)\s*(?:rnl|m1|mI)\b"), " ml"),
    (re.compile(r"(?<=\d)\s*(?:rncg|mcq)\b", re.I), " mcg"),
    # headings
    (re.compile(r"\bInstruct[il1!]ons?\b", re.I), "Instructions"),
    (re.compile(r"\bMed[il1]cat[il1]ons?\b", re.I), "Medications"),
    (re.compile(r"\bF[o0]ll[o0]w[\s\-]*[Uu]p\b"), "Follow Up"),
    (re.compile(r"\bD[il1]agnos[il1]s\b", re.I), "Diagnosis"),
    (re.compile(r"\bD[il1]scharge\b", re.I), "Discharge"),
    # dosing pattern 1 - 0 - 1 (OCR often turns | / l / I into 1 or inserts spaces)
    (re.compile(r"(?<![\d.])([01])\s*[-–—]\s*([01])\s*[-–—]\s*([01])(?![\d])"), r"\1-\2-\3"),
    # tablet / syrup
    (re.compile(r"\bTab[.,]?\s", re.I), "Tab. "),
    (re.compile(r"\bSyp[.,]?\s", re.I), "Syp. "),
]


def clean_ocr_text(text):
    # stray "!" or "|" glued to the end of a word (Paracetamol! -> Paracetamol)
    text = re.sub(r"(?<=[A-Za-z])[!|\u00a1]+(?=[\s,.;:]|$)", "", text)
    for pattern, repl in _FIXES:
        text = pattern.sub(repl, text)
    text = re.sub(r"[ \t]{2,}", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


# ------------------------------------------------------------------
# 4. Public API
# ------------------------------------------------------------------

def assess_quality(kept_words, total_words, mean_conf):
    """
    -> {"level": "good"|"low"|"poor", "score": 0-100, ...}
    good : safe to explain automatically
    low  : explain, but ask the user to check the text
    poor : do NOT explain; ask for a clearer photo / manual correction
    """
    keep_ratio = (kept_words / total_words) if total_words else 0.0
    score = round(min(100.0, mean_conf * (0.4 + 0.6 * keep_ratio)))

    if kept_words >= 25 and mean_conf >= 75 and keep_ratio >= 0.7:
        level = "good"
    elif kept_words >= 12 and mean_conf >= 60 and keep_ratio >= 0.4:
        level = "low"
    else:
        level = "poor"

    return {
        "level": level,
        "score": score,
        "words_kept": kept_words,
        "words_total": total_words,
        "words_dropped": max(total_words - kept_words, 0),
    }


def _page_level(gray, lang):
    """Old whole-page strategy. Used for clean scans and as a fallback."""
    plan = [(_variant_binary, (4, 6)), (_variant_contrast, (6,))]
    best = None
    for make_variant, psms in plan:
        variant = make_variant(gray)
        for psm in psms:
            try:
                result = _ocr_pass(variant, lang, psm)
            except pytesseract.TesseractError:
                continue
            if best is None or _score(result) > _score(best):
                best = result
        if best and best["kept_words"] >= 40 and best["mean_conf"] >= 80:
            break
    if best is None:
        best = {"text": "", "kept_words": 0, "total_words": 0, "mean_conf": 0.0}
    best["uncertain"] = []
    best["corrections"] = []
    best["engine"] = "tesseract-page"
    return best


def _line_level(gray, lang):
    """Line-by-line strategy (needs OpenCV). Returns None when unavailable."""
    if not ocr_lines.AVAILABLE:
        return None
    try:
        arr = ocr_lines.np.array(gray)
        res = ocr_lines.read(arr, lang, _looks_like_word, fixer=ocr_vocab.correct_word)
    except Exception:
        return None  # never break an upload because of an image edge case

    shaky = [
        ln["text"] for ln in res["lines"]
        if ln["conf"] < 70 or (ln["total"] and ln["words"] / ln["total"] < 0.75)
    ]
    uncertain = shaky[:8]
    return {
        "shaky_ratio": len(shaky) / max(len(res["lines"]), 1),
        "text": "\n".join(ln["text"] for ln in res["lines"]),
        "kept_words": res["kept_words"],
        "total_words": res["total_words"],
        "mean_conf": res["mean_conf"],
        "uncertain": uncertain,
        "corrections": res["corrections"][:12],
        "engine": "tesseract-lines",
    }


def read_image(image, lang="eng"):
    """
    OCR one PIL image with cleaning + filtering.
    Returns {"text": str, "quality": {...}}.

    1. optional cloud vision (only if the owner switched it on, see ocr_vision)
    2. line-by-line Tesseract (best for photos / handwriting-style fonts)
    3. whole-page Tesseract (fallback, and kept when it scores higher)
    """
    import ocr_vision

    if ocr_vision.enabled():
        text = ocr_vision.transcribe(image)
        if text:
            kept = len(text.split())
            quality = assess_quality(kept, kept, 90.0)
            quality["engine"] = "vision"
            return {"text": clean_ocr_text(ocr_vocab.fix_numbers(text)), "quality": quality}
        # vision failed (no network / bad key): carry on with the local engines

    gray = _prepare_base(image)

    best = _line_level(gray, lang)
    # whole-page only when the line reader is unavailable or found little
    if best is None or best["kept_words"] < 25 or best["mean_conf"] < 70:
        page = _page_level(gray, lang)
        if best is None or _score(page) > _score(best):
            best = page

    text = clean_ocr_text(ocr_vocab.fix_numbers(best["text"]))
    quality = assess_quality(best["kept_words"], best["total_words"], best["mean_conf"])
    quality["engine"] = best["engine"]
    quality["uncertain"] = best.get("uncertain", [])
    quality["shaky_ratio"] = round(best.get("shaky_ratio", 0.0), 2)
    quality["corrected"] = [list(pair) for pair in best.get("corrections", [])]
    # Many shaky lines (typical for hand-writing): never explain automatically.
    # The person checks the text first, because one wrong digit in a dose or a
    # date matters more than speed.
    if quality["shaky_ratio"] >= 0.2 and quality["level"] == "good":
        quality["level"] = "low"
    return {"text": text, "quality": quality}


def merge_quality(parts):
    """Combine per-page results into one overall quality dict."""
    kept = sum(p["quality"]["words_kept"] for p in parts)
    total = sum(p["quality"]["words_total"] for p in parts)
    if not parts:
        return assess_quality(0, 0, 0.0)
    weighted = (
        sum(p["quality"]["score"] * max(p["quality"]["words_kept"], 1) for p in parts)
        / max(sum(max(p["quality"]["words_kept"], 1) for p in parts), 1)
    )
    result = assess_quality(kept, total, weighted)
    result["engine"] = parts[0]["quality"].get("engine")
    result["uncertain"] = [ln for p in parts for ln in p["quality"].get("uncertain", [])][:8]
    result["corrected"] = [c for p in parts for c in p["quality"].get("corrected", [])][:12]
    # the worst page decides: one unreadable page must not look "good"
    order = {"good": 0, "low": 1, "poor": 2}
    worst = max((p["quality"]["level"] for p in parts), key=lambda lv: order[lv])
    if order[worst] > order[result["level"]]:
        result["level"] = worst
    return result


def sanitize_text(text):
    """
    Clean text that is already stored (older uploads that were OCR'd before
    the confidence filter existed). Drops junk lines and judges quality.
    Returns (clean_text, quality_dict). A normal typed / PDF text passes
    through unchanged.
    """
    kept_lines = []
    kept_tokens = 0
    total_tokens = 0

    for line in (text or "").splitlines():
        tokens = line.split()
        if not tokens:
            kept_lines.append("")
            continue
        good = [tok for tok in tokens if _looks_like_word(tok)]
        total_tokens += len(tokens)
        # keep a line when most of it is real words
        if len(good) / len(tokens) >= 0.6:
            kept_lines.append(line.strip())
            kept_tokens += len(tokens)

    clean = clean_ocr_text("\n".join(kept_lines))
    ratio = (kept_tokens / total_tokens) if total_tokens else 0.0

    if ratio >= 0.8 and kept_tokens >= 8:
        level = "good"
    elif ratio >= 0.55 and kept_tokens >= 12:
        level = "low"
    else:
        level = "poor"

    return clean, {
        "level": level,
        "score": round(ratio * 100),
        "words_kept": kept_tokens,
        "words_total": total_tokens,
        "words_dropped": max(total_tokens - kept_tokens, 0),
    }
