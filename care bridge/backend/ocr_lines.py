"""
Line-by-line OCR for photos and scans (needs OpenCV + NumPy).

Why: Tesseract's whole-page layout analysis falls apart on phone photos,
handwriting-style fonts, tilted pages and ruled lines. Reading one text line
at a time (and one column cell at a time) is far more reliable.

Steps
  1. flatten shadows / uneven light      2. straighten the page (deskew)
  3. find text lines, ignore ruled lines 4. split each line into cells
  5. OCR every cell in two ways, keep the better   6. extra pass for dose lines
"""

import os
import re
from concurrent.futures import ThreadPoolExecutor

import pytesseract

try:
    import cv2
    import numpy as np
    AVAILABLE = True
except Exception:  # pragma: no cover
    cv2 = np = None
    AVAILABLE = False

LINE_TARGET_H = 72      # text line height Tesseract likes (pixels)
MIN_CONF = 45           # per-word confidence kept in line mode
DOSE_RE = re.compile(r"^\s*[01]\s*-\s*[01]\s*-\s*[01]\b")


# ---------------------------------------------------------------- image steps

def flatten(gray):
    """Remove shadows: divide by an estimate of the paper background."""
    small = cv2.resize(gray, None, fx=0.25, fy=0.25, interpolation=cv2.INTER_AREA)
    bg = cv2.medianBlur(small, 31)
    bg = cv2.resize(bg, (gray.shape[1], gray.shape[0]), interpolation=cv2.INTER_LINEAR)
    return cv2.divide(gray, np.maximum(bg, 1), scale=255)


def _ink(gray):
    return cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)[1]


def _score_angle(ink_small, angle):
    h, w = ink_small.shape
    M = cv2.getRotationMatrix2D((w / 2, h / 2), angle, 1.0)
    rot = cv2.warpAffine(ink_small, M, (w, h), flags=cv2.INTER_NEAREST)
    rows = rot.sum(axis=1).astype(np.float64)
    return float(np.var(rows))


def deskew(gray):
    """Rotate so text lines are horizontal (searches +-7 degrees)."""
    scale = 700.0 / max(gray.shape)
    small = cv2.resize(gray, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
    ink = _ink(small)
    best = max(np.arange(-7, 7.01, 0.5), key=lambda a: _score_angle(ink, a))
    best = max(np.arange(best - 0.5, best + 0.51, 0.1), key=lambda a: _score_angle(ink, a))
    if abs(best) < 0.15:
        return gray, 0.0
    h, w = gray.shape
    M = cv2.getRotationMatrix2D((w / 2, h / 2), best, 1.0)
    out = cv2.warpAffine(gray, M, (w, h), flags=cv2.INTER_CUBIC,
                         borderMode=cv2.BORDER_CONSTANT, borderValue=255)
    return out, float(best)


def find_blocks(ink, min_gap=18):
    """Split the page into text blocks separated by clearly empty rows."""
    prof = ink.sum(axis=1) / 255.0
    rows = prof > max(prof.max() * 0.004, 1.0)
    blocks, start, gap = [], None, 0
    for y, on in enumerate(rows):
        if on:
            if start is None:
                start = y
            gap, last = 0, y
        elif start is not None:
            gap += 1
            if gap >= min_gap:
                blocks.append((start, last + 1))
                start = None
    if start is not None:
        blocks.append((start, last + 1))
    return [b for b in blocks if b[1] - b[0] >= 14]


def block_angle(ink_block):
    """Local tilt of one block. Hand-written lines often slope on their own."""
    if ink_block.shape[0] < 70:
        return 0.0
    scale = min(700.0 / max(ink_block.shape), 1.0)
    small = cv2.resize(ink_block, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA) if scale < 1 else ink_block
    # make room so rotation does not cut ink off
    pad = int(max(small.shape) * 0.15)
    small = cv2.copyMakeBorder(small, pad, pad, pad, pad, cv2.BORDER_CONSTANT, value=0)
    angles = np.arange(-8, 8.01, 0.5)
    scores = [_score_angle(small, a) for a in angles]
    i = int(np.argmax(scores))
    base = _score_angle(small, 0.0)
    if abs(angles[i]) < 1.5 or scores[i] < base * 1.15:
        return 0.0
    fine = np.arange(angles[i] - 0.5, angles[i] + 0.51, 0.1)
    return float(max(fine, key=lambda a: _score_angle(small, a)))


def _rotate_block(img, angle, pad, fill):
    img = cv2.copyMakeBorder(img, pad, pad, 0, 0, cv2.BORDER_CONSTANT, value=fill)
    h, w = img.shape
    M = cv2.getRotationMatrix2D((w / 2, h / 2), angle, 1.0)
    return cv2.warpAffine(img, M, (w, h), flags=cv2.INTER_CUBIC,
                          borderMode=cv2.BORDER_CONSTANT, borderValue=fill)


def _remove_rules(ink):
    """Delete long horizontal ruled lines / underlines from the ink mask."""
    k = cv2.getStructuringElement(cv2.MORPH_RECT, (max(ink.shape[1] // 10, 80), 1))
    rules = cv2.morphologyEx(ink, cv2.MORPH_OPEN, k)
    return cv2.subtract(ink, cv2.dilate(rules, np.ones((3, 3), np.uint8)))


def find_lines(ink):
    """-> list of (top, bottom) row bands that contain text."""
    prof = ink.sum(axis=1) / 255.0
    prof = np.convolve(prof, np.ones(5) / 5, mode="same")
    thr = max(prof.max() * 0.035, 3.0)
    rows = prof > thr

    bands, start = [], None
    for i, on in enumerate(rows):
        if on and start is None:
            start = i
        elif not on and start is not None:
            if i - start >= 12:
                bands.append((start, i))
            start = None
    if start is not None and len(rows) - start >= 12:
        bands.append((start, len(rows)))

    # a band much taller than normal is probably two lines glued together: split at the thinnest row
    if len(bands) >= 3:
        med = float(np.median([b - a for a, b in bands]))
        out = []
        for a, b in bands:
            if (b - a) > med * 2.3:
                lo, hi = a + int((b - a) * 0.3), a + int((b - a) * 0.7)
                cut = lo + int(np.argmin(prof[lo:hi]))
                out += [(a, cut), (cut, b)]
            else:
                out.append((a, b))
        bands = out
    return bands


def split_cells(ink_band, min_gap):
    """Split a text line at wide empty gaps (e.g. hospital name | address)."""
    cols = ink_band.sum(axis=0) > 0
    cells, start, gap = [], None, 0
    for x, on in enumerate(cols):
        if on:
            if start is None:
                start = x
            gap = 0
            last = x
        elif start is not None:
            gap += 1
            if gap >= min_gap:
                cells.append((start, last + 1))
                start = None
    if start is not None:
        cells.append((start, last + 1))
    return [c for c in cells if c[1] - c[0] >= 18]


# --------------------------------------------------------------------- OCR

def _prep_cell(gray_crop, binary):
    h = gray_crop.shape[0]
    f = LINE_TARGET_H / h if h < LINE_TARGET_H else 1.0
    if f != 1.0:
        gray_crop = cv2.resize(gray_crop, None, fx=f, fy=f, interpolation=cv2.INTER_CUBIC)
    if binary:
        gray_crop = cv2.threshold(gray_crop, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)[1]
    return cv2.copyMakeBorder(gray_crop, 12, 12, 16, 16, cv2.BORDER_CONSTANT, value=255)


def _words(img, lang, extra=""):
    data = pytesseract.image_to_data(
        img, lang=lang, config=f"--psm 7 --oem 1 {extra}",
        output_type=pytesseract.Output.DICT,
    )
    out = []
    for i, raw in enumerate(data["text"]):
        w = (raw or "").strip()
        if not w:
            continue
        try:
            conf = float(data["conf"][i])
        except (TypeError, ValueError):
            continue
        if conf >= 0:
            out.append((w, conf))
    return out


def _judge(words, looks_like_word):
    """Keep confident, word-shaped tokens. -> dict(kept, dropped, score, conf)."""
    kept = [(w, c) for w, c in words if c >= MIN_CONF and looks_like_word(w)]
    score = sum(c for _, c in kept) / 100.0
    return {
        "kept": kept,
        "total": len(words),
        "score": score,
        "conf": (sum(c for _, c in kept) / len(kept)) if kept else 0.0,
    }


def _ocr_cell(gray_crop, lang, looks_like_word, fixer=None):
    a = _judge(_words(_prep_cell(gray_crop, False), lang), looks_like_word)
    best = a
    # second opinion on weak cells only (keeps clean pages fast)
    if a["conf"] < 82 or len(a["kept"]) < a["total"]:
        b = _judge(_words(_prep_cell(gray_crop, True), lang), looks_like_word)
        if b["score"] > best["score"]:
            best = b

    # spelling help ONLY for words the engine itself was unsure about
    fixes = []
    words = []
    for w, c in best["kept"]:
        if fixer is not None and c < 78:
            new = fixer(w)
            if new and new != w:
                fixes.append((w, new))
                w = new
        words.append(w)

    text = " ".join(words)

    # "x ? days": the number was not read as a digit -> try digits only, else show "?"
    if re.search(r"\b(days?|weeks?|months?)\b", text, re.I) and not re.search(r"\d", text):
        dur = _duration_text(gray_crop, lang)
        if dur:
            return dur, [60.0] * 3, 3, fixes
        text = re.sub(r"\bx\s+[A-Za-z]{1,2}\s+(days?|weeks?|months?)\b", r"x ? \1", text, flags=re.I)

    # hand-written "1-0-1": read the marks themselves when normal OCR could not
    if not DOSE_RE.match(text) and (not best["kept"] or best["conf"] < 70):
        pattern = _dose_glyphs(gray_crop, lang)
        if pattern:
            return pattern, [60.0] * 3, 3, []   # 60 = "please double-check" level
        # "x 5 days": digits + unit only
        if not best["kept"] or best["conf"] < 70:
            dur = _duration_text(gray_crop, lang)
            if dur:
                return dur, [60.0] * 3, 3, []
    if (not DOSE_RE.match(text)) and _dose_candidate(gray_crop, best):
        try:
            dose = _words(
                _prep_cell(gray_crop, False), lang,
                "-c tessedit_char_whitelist=0123456789-xXdaysDAYSweksmont()/PRNfor.",
            )
            joined = " ".join(w for w, c in dose if c >= 40)
            if DOSE_RE.match(joined):
                return joined, [c for _, c in dose if c >= 40], len(dose), []
        except pytesseract.TesseractError:
            pass
    return text, [c for _, c in best["kept"]], best["total"], fixes


def _dose_glyphs(gray_crop, lang):
    """
    Read a hand-written dose pattern such as 1-0-1 from the SHAPES of its marks:
    three digits separated by dashes. Returns "1-0-1" or None.
    A "1" is a tall narrow stroke; anything rounder is read as a single digit.
    """
    h, w = gray_crop.shape
    if not (2.0 <= w / max(h, 1) <= 7.0):
        return None
    ink = cv2.threshold(gray_crop, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)[1]
    ink = cv2.morphologyEx(ink, cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8))
    n, _, stats, _ = cv2.connectedComponentsWithStats(ink, connectivity=8)
    comps = [tuple(stats[i][:4]) for i in range(1, n) if stats[i][4] >= 0.002 * h * w]
    if len(comps) < 5:
        return None
    tallest = max(c[3] for c in comps)
    glyphs = sorted([c for c in comps if c[3] >= 0.45 * tallest and c[2] <= 1.3 * c[3]], key=lambda c: c[0])
    dashes = [c for c in comps if c[2] >= 1.3 * c[3] and c[3] < 0.45 * tallest]
    if len(glyphs) != 3 or len(dashes) < 2:
        return None
    digits = []
    for (x, y, gw, gh) in glyphs:
        if gw / gh < 0.5:
            digits.append("1")
            continue
        piece = gray_crop[y:y + gh, x:x + gw]
        piece = cv2.copyMakeBorder(piece, 20, 20, 20, 20, cv2.BORDER_CONSTANT, value=255)
        try:
            out = pytesseract.image_to_string(
                piece, lang=lang,
                config="--psm 10 -c tessedit_char_whitelist=0123456789",
            ).strip()
        except pytesseract.TesseractError:
            out = ""
        digits.append(out[0] if out[:1].isdigit() else "0")
    return "-".join(digits)


_DURATION_CELL = re.compile(r"x?\s*(\d{1,3})\s*(days?|weeks?|months?)", re.I)


def _duration_text(gray_crop, lang):
    """Read cells like 'x 5 days' with a restricted alphabet. Returns text or None."""
    for binary in (True, False):
        try:
            out = pytesseract.image_to_string(
                _prep_cell(gray_crop, binary), lang=lang,
                config="--psm 7 -c tessedit_char_whitelist=0123456789xXdaysDAYSweksmont ()PRNfor.",
            ).strip()
        except pytesseract.TesseractError:
            continue
        m = _DURATION_CELL.search(out)
        if m:
            unit = m.group(2).lower().rstrip("s") + "s"
            return f"x {m.group(1)} {unit}"
    return None


def _dose_candidate(gray_crop, best):
    """Short, weakly-read line that is mostly digits / dashes: probably a dose line."""
    if best["conf"] >= 85 and best["kept"]:
        return False
    h, w = gray_crop.shape
    return w / max(h, 1) > 4  # long thin strip


def read(gray, lang, looks_like_word, fixer=None):
    """
    gray: uint8 numpy array (already resized). Returns dict
      lines:[{text, conf, words, total}], kept_words, total_words, mean_conf, angle
    """
    gray = flatten(gray)
    gray, angle = deskew(gray)
    ink = _remove_rules(_ink(gray))
    pad = max(int(gray.shape[0] * 0.004), 8)
    min_gap = max(int(gray.shape[1] * 0.045), 60)

    jobs = []
    for bi, (y0, y1) in enumerate(find_blocks(ink)):
        g_blk, k_blk = gray[y0:y1], ink[y0:y1]
        local = block_angle(k_blk)
        if local:
            margin = int((y1 - y0) * 0.25) + 20
            g_blk = _rotate_block(g_blk, local, margin, 255)
            k_blk = _rotate_block(k_blk, local, margin, 0)
        for (a, b) in find_lines(k_blk):
            a2, b2 = max(a - pad, 0), min(b + pad, g_blk.shape[0])
            for (x1, x2) in split_cells(k_blk[a:b, :], min_gap):
                xa, xb = max(x1 - pad, 0), min(x2 + pad, g_blk.shape[1])
                jobs.append((bi * 100000 + a, x1, g_blk[a2:b2, xa:xb]))

    def run(job):
        top, left, crop = job
        try:
            text, confs, total, fixes = _ocr_cell(crop, lang, looks_like_word, fixer)
        except pytesseract.TesseractError:
            text, confs, total, fixes = "", [], 0, []
        return top, left, text, confs, total, fixes

    workers = max(1, min(4, (os.cpu_count() or 2)))
    with ThreadPoolExecutor(max_workers=workers) as pool:
        results = list(pool.map(run, jobs))

    # join cells that share a line (same band) left-to-right
    by_band = {}
    corrections = []
    for top, left, text, confs, total, fixes in results:
        by_band.setdefault(top, []).append((left, text, confs, total))
        corrections += fixes

    lines, kept_words, total_words, conf_sum = [], 0, 0, 0.0
    for top in sorted(by_band):
        cells = sorted(by_band[top], key=lambda c: c[0])
        text = "   ".join(t for _, t, _, _ in cells if t)
        confs = [c for _, _, cs, _ in cells for c in cs]
        total = sum(t for _, _, _, t in cells)
        total_words += total
        if not text:
            continue
        kept_words += len(confs)
        conf_sum += sum(confs)
        lines.append({
            "text": text,
            "conf": (sum(confs) / len(confs)) if confs else 0.0,
            "words": len(confs),
            "total": total,
        })

    return {
        "lines": lines,
        "kept_words": kept_words,
        "total_words": total_words,
        "mean_conf": (conf_sum / kept_words) if kept_words else 0.0,
        "angle": angle,
        "corrections": corrections,
    }
