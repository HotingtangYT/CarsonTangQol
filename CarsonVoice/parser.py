"""Phraseology parser: push-colour + taxi clearances.

Airline matching is generic against ICAO telephony (fuzzy + phonetic),
not per-airline hardcoding.
"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field
from difflib import SequenceMatcher

NUMBER_WORDS = {
    "zero": "0", "oh": "0", "o": "0",
    "one": "1", "two": "2", "too": "2", "tool": "2",  # STT: two→tool/too
    "three": "3", "tree": "3",
    "treat": "3",  # STT often hears "three" as "treat"
    "four": "4", "five": "5", "fife": "5",
    "six": "6", "seven": "7", "eight": "8",
    "niner": "9", "nine": "9", "nineer": "9",  # STT: niner→nineer
}

LETTER_WORDS = {
    "alpha": "A", "alfa": "A",
    # STT: bravo→braffle/brothel/broth
    "bravo": "B", "braffle": "B", "brothel": "B", "broth": "B",
    "charlie": "C",
    "delta": "D", "echo": "E", "foxtrot": "F", "fox": "F", "golf": "G",
    "hotel": "H", "india": "I", "juliet": "J", "juliett": "J",
    "kilo": "K", "lima": "L", "mike": "M", "november": "N",
    "oscar": "O", "papa": "P", "quebec": "Q", "romeo": "R",
    "sierra": "S", "tango": "T",
    "uniform": "U", "victor": "V", "vector": "V", "factor": "V",  # STT: victor→factor
    # STT often writes whisky (no e) or whiskey
    "whiskey": "W", "whisky": "W", "xray": "X", "x-ray": "X",
    "yankee": "Y", "zulu": "Z",
}


_KEYWORD_BLOCK = {
    "startup", "start", "up", "approve", "approved", "approving", "proof",
    "pushback", "push", "back", "colour", "color", "red", "blue", "green",
    "taxi", "via", "hold", "short", "holdshort", "holding", "holdingpoint",
    "point", "of", "runway", "run", "way", "line", "takeoff", "cleared",
    "left", "right", "center", "centre",
    "correct", "correction", "corrected",
    "stand", "bay", "choice", "to", "and",
    # STT fragments that must never become multi-letter taxiways
    "was", "key", "keys", "the", "for", "with",
}


@dataclass
class ParseResult:
    ok: bool
    filtered: str = ""
    callsign: str | None = None
    colour: str | None = None
    fail_reason: str | None = None
    action: str | None = None
    kind: str | None = None  # pushcolour | taxi
    corrections: list[str] = field(default_factory=list)
    scratch: str | None = None


def _normalize(text: str) -> str:
    # Café → Cafe (strip accents) so fuzzy telephony does not prefer CAFEX
    t = unicodedata.normalize("NFKD", text)
    t = "".join(ch for ch in t if not unicodedata.combining(ch))
    t = t.lower()
    t = t.replace("-", " ")
    t = re.sub(r"[^\w\s#]", " ", t)
    t = re.sub(r"\s+", " ", t).strip()
    return t


def apply_phrase_corrections(
    text: str,
    corrections: list[list[str]] | None,
) -> tuple[str, list[str]]:
    t = _normalize(text)
    applied: list[str] = []
    if not corrections:
        return t, applied
    ordered = sorted(
        ((str(a).lower().strip(), str(b).lower().strip()) for a, b in corrections if a and b),
        key=lambda ab: len(ab[0]),
        reverse=True,
    )
    for src, dst in ordered:
        new_t, n = re.subn(rf"\b{re.escape(src)}\b", dst, t)
        if n:
            applied.append(f"{src}->{dst}x{n}")
            t = new_t
    return re.sub(r"\s+", " ", t).strip(), applied


def strip_fillers(text: str, fillers: list[str]) -> str:
    t = _normalize(text)
    ordered = sorted((f.lower().strip() for f in fillers), key=len, reverse=True)
    for f in ordered:
        if not f:
            continue
        t = re.sub(rf"\b{re.escape(f)}\b", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def has_startup_approve(text: str) -> bool:
    if "startup" not in text:
        return False
    if re.search(r"\bapprov", text):
        return True
    if re.search(r"\bof\s+proof\b", text) or re.search(r"\ba\s+proof\b", text):
        return True
    return False


def extract_flight_digits(tokens: list[str], start: int) -> tuple[str, int]:
    digits: list[str] = []
    i = start
    while i < len(tokens):
        tok = tokens[i]
        if tok.isdigit():
            digits.append(tok)
            i += 1
            continue
        if tok in NUMBER_WORDS:
            digits.append(NUMBER_WORDS[tok])
            i += 1
            continue
        break
    return "".join(digits), i


def _expand_glued_callsign_tokens(
    tokens: list[str],
    icao_codes: set[str],
) -> list[str]:
    """Split spoken/typed 'CPA421' into ['cpa', '421'] when prefix is known ICAO."""
    out: list[str] = []
    for tok in tokens:
        m = re.fullmatch(r"([A-Za-z]{2,3})(\d{1,5})", tok)
        if m and m.group(1).upper() in icao_codes:
            out.append(m.group(1).lower())
            out.append(m.group(2))
        else:
            out.append(tok)
    return out


def _fold_confusions(s: str) -> str:
    """Generic letter confusions (not airline-specific)."""
    s = s.upper()
    for a, b in (
        ("PH", "F"), ("TH", "F"), ("GH", "G"), ("CK", "K"),
        ("QU", "K"), ("X", "KS"),
    ):
        s = s.replace(a, b)
    # C/K often swapped by STT (Cafe/Cathay, Kilo/…)
    s = s.replace("C", "K")
    s = re.sub(r"[^A-Z]", "", s)
    return s


def _consonant_key(s: str) -> str:
    s = _fold_confusions(s)
    return re.sub(r"[AEIOUY]", "", s)


def score_telephony(heard: str, telephony: str) -> float:
    """0..1 similarity; works for any airline telephony designator."""
    a = heard.upper().strip()
    b = telephony.upper().strip()
    if not a or not b:
        return 0.0
    if a == b:
        return 1.0

    # Also try TH→F spoken collapse on the telephony side (Cathay→Cafe-class errors)
    # without naming any airline — any designator containing TH benefits.
    tel_variants = [b]
    if "TH" in b:
        tel_variants.append(b.replace("TH", "F"))

    best = 0.0
    for tel_var in tel_variants:
        fa, fb = _fold_confusions(a), _fold_confusions(tel_var)
        if not fb:
            continue
        if fa == fb:
            best = max(best, 0.98)
            continue

        seq = SequenceMatcher(None, fa, fb).ratio()
        # Compare to same-length prefix of telephony (STT often truncates endings).
        if len(fb) > len(fa) >= 3:
            seq = max(seq, SequenceMatcher(None, fa, fb[: len(fa)]).ratio())
            seq = max(seq, SequenceMatcher(None, fa, fb[: len(fa) + 1]).ratio())

        stem = 0.0
        if len(fa) >= 3 and len(fb) >= 3 and (fb.startswith(fa[:3]) or fa.startswith(fb[:3])):
            stem = 0.14
        elif len(fa) >= 2 and len(fb) >= 2 and (fb.startswith(fa[:2]) or fa.startswith(fb[:2])):
            stem = 0.06

        ca, cb = _consonant_key(a), _consonant_key(tel_var)
        phon = 0.0
        if ca and cb:
            if ca == cb:
                phon = 0.50 + 0.40 * seq
            else:
                phon = 0.50 * SequenceMatcher(None, ca, cb).ratio()

        raw = max(seq + stem, phon)
        # False friend: heard is exact prefix of a barely-longer name (cafe⊂CAFEX).
        if fb.startswith(fa) and 1 <= (len(fb) - len(fa)) <= 2 and len(fa) <= 5:
            raw = min(raw, 0.80)
        lr = min(len(fa), len(fb)) / max(len(fa), len(fb))
        # Slight preference when telephony is longer (truncated speech).
        trunc = 0.05 if len(fb) > len(fa) >= 3 and fb.startswith(fa[:3]) else 0.0
        best = max(best, min(1.0, raw * (0.88 + 0.12 * lr) + trunc))
    return best


def best_telephony_match(
    phrase: str,
    telephony_to_icao: dict[str, str],
    cutoff: float,
) -> tuple[str | None, float, str]:
    ranked: list[tuple[float, int, str, str]] = []
    heard_len = len(_fold_confusions(phrase))
    for tel, icao in telephony_to_icao.items():
        sc = score_telephony(phrase, tel)
        if sc < cutoff:
            continue
        # Tie-break: higher score, then closer length to heard.
        len_pen = abs(len(_fold_confusions(tel)) - heard_len)
        ranked.append((sc, -len_pen, tel, icao))
    if not ranked:
        # Still report best score for diagnostics.
        best = 0.0
        best_tel = ""
        for tel, _icao in telephony_to_icao.items():
            sc = score_telephony(phrase, tel)
            if sc > best:
                best = sc
                best_tel = tel
        return None, best, best_tel
    ranked.sort(reverse=True)
    sc, _lp, tel, icao = ranked[0]
    return icao, sc, tel


def _is_flight_digit_token(tok: str) -> bool:
    return tok.isdigit() or tok in NUMBER_WORDS


def resolve_callsign_prefix(
    tokens: list[str],
    telephony_to_icao: dict[str, str],
    icao_codes: set[str],
    aliases: dict[str, str] | None = None,
    fuzzy_cutoff: float = 0.58,
    fuzzy_strict: float = 0.78,
) -> tuple[str | None, int, str | None]:
    """
    Generic airline resolve: exact ICAO / telephony, optional user aliases,
    then fuzzy+phonetic against ALL telephony designators.

    Digits / number-words are NEVER part of the airline phrase
    (fixes STT 'cafe 1 0 2 0' → airline 'cafe 1 0 2' + flight '0').
    """
    aliases = {k.lower(): v.upper() for k, v in (aliases or {}).items()}
    if not tokens:
        return None, 0, None

    tokens = _expand_glued_callsign_tokens(tokens, icao_codes)

    # Collect non-digit airline tokens only (up to 4 words).
    airline_toks: list[str] = []
    i = 0
    while i < len(tokens) and len(airline_toks) < 4:
        tok = tokens[i]
        if _is_flight_digit_token(tok) or tok.lower() in _KEYWORD_BLOCK:
            break
        airline_toks.append(tok)
        i += 1
    if not airline_toks:
        return None, 0, None

    flight, after = extract_flight_digits(tokens, i)
    has_flight = bool(flight)
    cut = fuzzy_cutoff if has_flight else fuzzy_strict
    n = len(airline_toks)
    # next index for flight extraction caller = i (start of digits)
    next_i = i

    # Try longest airline phrase first (multi-word telephony).
    for use_n in range(n, 0, -1):
        phrase = " ".join(airline_toks[:use_n])
        phrase_l = phrase.lower()
        phrase_u = phrase.upper()
        # If we only consume use_n airline tokens, digit start shifts
        digit_at = use_n
        # airline_toks are tokens[0:n], so digit_at in original = use_n
        fl, _ = extract_flight_digits(tokens, use_n)
        ok_flight = bool(fl) if has_flight else True

        if phrase_l in aliases:
            alias = aliases[phrase_l]
            if alias in icao_codes:
                return alias, use_n, f"alias:{phrase}->{alias}"
            if alias in telephony_to_icao:
                return telephony_to_icao[alias], use_n, f"alias:{phrase}->{alias}"

        if phrase_u in icao_codes and fl:
            return phrase_u, use_n, f"icao:{phrase_u}"
        if phrase_u in telephony_to_icao and (fl or not has_flight):
            return telephony_to_icao[phrase_u], use_n, f"exact:{phrase_u}"

        if fl or not has_flight:
            icao, score, tel = best_telephony_match(phrase, telephony_to_icao, cut)
            if icao and fl:
                
                return icao, use_n, f"fuzzy:{phrase}->{tel}/{icao}@{score:.2f}"

    return None, 0, None


def _split_callsign_head(filtered: str, markers: tuple[str, ...]) -> list[str]:
    head = filtered
    for marker in markers:
        idx = head.find(marker)
        if idx > 0:
            head = head[:idx]
            break
    return head.strip().split()


def parse_pushcolour(
    filtered: str,
    telephony_to_icao: dict[str, str],
    icao_codes: set[str],
    colours: list[str],
    aliases: dict[str, str],
    fuzzy_cutoff: float,
    fuzzy_strict: float,
    corrections: list[str],
) -> ParseResult:
    if not has_startup_approve(filtered):
        return ParseResult(ok=False, filtered=filtered, fail_reason="missing_startup_approve",
                           corrections=corrections)

    colour_match = re.search(
        r"\b(?:pushback|push)\b.{0,40}\b(?:colour|color)\b.{0,20}\b(red|blue)\b",
        filtered,
    ) or re.search(r"\b(?:colour|color)\b\s+(red|blue)\b", filtered)
    if not colour_match:
        return ParseResult(ok=False, filtered=filtered, fail_reason="missing_pushback_colour",
                           corrections=corrections)
    colour_word = colour_match.group(1).lower()
    if colour_word not in colours:
        return ParseResult(ok=False, filtered=filtered,
                           fail_reason=f"unsupported_colour:{colour_word}",
                           corrections=corrections)
    colour = colour_word.upper()

    tokens = _split_callsign_head(
        filtered, ("startup", "pushback", " push ", "colour", "color", "approved", "approve"),
    )
    if not tokens:
        return ParseResult(ok=False, filtered=filtered, colour=colour,
                           fail_reason="missing_callsign", corrections=corrections)

    tokens = _expand_glued_callsign_tokens(tokens, icao_codes)
    icao, next_i, note = resolve_callsign_prefix(
        tokens, telephony_to_icao, icao_codes, aliases, fuzzy_cutoff, fuzzy_strict,
    )
    if note:
        corrections = list(corrections) + [note]
    if not icao:
        return ParseResult(ok=False, filtered=filtered, colour=colour,
                           fail_reason="unknown_airline", corrections=corrections)

    flight, _ = extract_flight_digits(tokens, next_i)
    if not flight:
        return ParseResult(ok=False, filtered=filtered, colour=colour,
                           fail_reason="missing_flight_number", corrections=corrections)

    callsign = f"{icao}{flight}"
    return ParseResult(
        ok=True, filtered=filtered, callsign=callsign, colour=colour,
        action=f"PUSHCOLOUR {callsign} {colour}", kind="pushcolour",
        corrections=corrections,
    )


def _parse_runway_token(tokens: list[str], i: int) -> tuple[str | None, int]:
    """Parse 07R / zero seven right / seven left etc. Returns (07R, next_i)."""
    if i >= len(tokens):
        return None, i
    tok = tokens[i].upper()
    if re.fullmatch(r"0?[0-9]{1,2}[LCR]", tok):
        num = tok[:-1]
        side = tok[-1]
        if len(num) == 1:
            num = "0" + num
        return num + side, i + 1

    # Spoken: (zero|oh)? DIGIT DIGIT? (left|right|center)
    j = i
    digits: list[str] = []
    if tokens[j] in ("zero", "oh", "o") and j + 1 < len(tokens):
        # leading zero for runway 07…
        j += 1
    while j < len(tokens) and (tokens[j] in NUMBER_WORDS or tokens[j].isdigit()):
        if tokens[j].isdigit():
            digits.extend(list(tokens[j]))
        else:
            digits.append(NUMBER_WORDS[tokens[j]])
        j += 1
        if len(digits) >= 2:
            break
    if not digits or j >= len(tokens):
        return None, i
    side_word = tokens[j].lower()
    side = {"left": "L", "right": "R", "center": "C", "centre": "C"}.get(side_word)
    if not side:
        return None, i
    num = "".join(digits)
    if len(num) == 1:
        num = "0" + num
    if len(num) > 2:
        num = num[-2:]
    return num + side, j + 1


def _taxiway_token(tok: str) -> str | None:
    t = tok.lower()
    if t in LETTER_WORDS:
        return LETTER_WORDS[t]
    u = tok.upper()
    if t in _KEYWORD_BLOCK or u in {"OF", "VIA", "TO", "AND"}:
        return None
    # Single letter (A) or letter+digits (B7, A1, U3, S1R). Never pure
    # multi-letter words like WAS/KEY from STT — those are not VHHH TWYs.
    if re.fullmatch(r"[A-Z]", u) or re.fullmatch(r"[A-Z][0-9]{1,2}[A-Z]?", u):
        return u
    if t in NUMBER_WORDS:
        return None
    return None


def _looks_like_stand(tok: str) -> bool:
    u = tok.upper()
    return bool(re.fullmatch(r"[A-Z]{1,2}[0-9]{1,3}[A-Z]?", u))


# STT inserts these between letter and digits: "broth for nine" → B9
_LETTER_NUM_FILLERS = frozenset({"for", "the", "a"})


def _resolve_letter_tok(tok: str) -> str | None:
    """Exact letter-word / single letter, then fuzzy (broth≈brothel/bravo)."""
    t = tok.lower()
    if t in LETTER_WORDS:
        return LETTER_WORDS[t]
    if len(t) == 1 and t.isalpha():
        return t.upper()
    if len(t) < 3 or t in _KEYWORD_BLOCK or t in NUMBER_WORDS:
        return None
    best_sc, best = 0.0, None
    for word, letter in LETTER_WORDS.items():
        sc = SequenceMatcher(None, t, word).ratio()
        if len(t) >= 4 and word.startswith(t):
            sc = max(sc, 0.88)
        elif len(t) >= 4 and t.startswith(word[:4]):
            sc = max(sc, 0.78)
        if sc > best_sc:
            best_sc, best = sc, letter
    if best is not None and best_sc >= 0.72:
        
        return best
    return None


def _consume_letter_number(tokens: list[str], i: int) -> tuple[str | None, int]:
    """
    letter (+ up to 2 number words/digits) → 'B', 'B7', 'B12'.
    Returns (twy, next_index) or (None, i) if tokens[i] is not a letter.
    """
    if i >= len(tokens):
        return None, i
    letter = _resolve_letter_tok(tokens[i])
    if not letter:
        return None, i
    j = i + 1
    # "hold short broth for nine" — skip filler between letter and digits
    while j < len(tokens) and tokens[j] in _LETTER_NUM_FILLERS:
        j += 1
    digits: list[str] = []
    while j < len(tokens) and len(digits) < 2:
        nxt = tokens[j]
        if nxt in NUMBER_WORDS:
            digits.append(NUMBER_WORDS[nxt])
            j += 1
            continue
        if nxt.isdigit():
            for ch in nxt:
                if len(digits) >= 2:
                    break
                if ch.isdigit():
                    digits.append(ch)
            j += 1
            continue
        break
    out = letter + "".join(digits)
    return out, j


def _resolve_holdshort_twy(rest: list[str]) -> str | None:
    if not rest:
        return None
    # STT "was key" for whiskey (also covered by phrase_corrections)
    if len(rest) >= 2 and rest[0] == "was" and rest[1] in ("key", "keys"):
        
        return "W"
    # Bravo nine / B9 — letter + digits (not only first token)
    tw, consumed = _consume_letter_number(rest, 0)
    if tw and consumed > 0:
        
        return tw
    tw = _taxiway_token(rest[0])
    
    return tw


def _collect_route_taxiways(route_toks: list[str]) -> list[str]:
    route: list[str] = []
    i = 0
    while i < len(route_toks):
        tw, nxt = _consume_letter_number(route_toks, i)
        if tw is not None:
            route.append(tw)
            
            i = nxt
            continue
        tw = _taxiway_token(route_toks[i])
        if tw:
            route.append(tw)
        i += 1
    return route


def parse_taxi_route(tokens: list[str]) -> tuple[str | None, str | None]:
    """
    Returns (scratch, fail_reason).
    Scratch examples: 'A B #C' (hold short) or 'A B1 A1 HP' (holding point;
    runway may be spoken for recognition but is NOT written into scratch).
    """
    if not tokens:
        return None, "missing_taxi_route"

    # Drop leading 'taxi' / 'via'
    while tokens and tokens[0] in ("taxi", "via"):
        tokens = tokens[1:]

    # Hold short of TWY
    hs = None
    for key in ("holdshort of", "holdshort"):
        joined = " ".join(tokens)
        # find as token sequence
    holdshort_at = None
    for i, tok in enumerate(tokens):
        if tok == "holdshort":
            holdshort_at = i
            break
    holdingpoint_at = None
    for i, tok in enumerate(tokens):
        if tok == "holdingpoint":
            holdingpoint_at = i
            break

    if holdshort_at is not None:
        route_toks = tokens[:holdshort_at]
        rest = tokens[holdshort_at + 1 :]
        if rest and rest[0] == "of":
            rest = rest[1:]
        if not rest:
            
            return None, "missing_holdshort_taxiway"
        hs_twy = _resolve_holdshort_twy(rest)
        if not hs_twy:
            
            return None, f"bad_holdshort_taxiway:{rest[0]}"
        route = _collect_route_taxiways(route_toks)
        if not route:
            
            return None, "missing_taxi_route"
        scratch = " ".join(route) + " #" + hs_twy
        
        return scratch, None

    if holdingpoint_at is not None:
        route_toks = tokens[:holdingpoint_at]
        rest = tokens[holdingpoint_at + 1 :]
        if rest and rest[0] == "runway":
            rest = rest[1:]
        # Runway may be spoken ("zero seven center") so we recognise the phrase,
        # but scratchpad is hold-on-last-taxiway only: "U B1 A1 HP" — never "07C".
        rwy, _ = _parse_runway_token(rest, 0) if rest else (None, 0)
        if rest and not rwy:
            return None, "missing_runway"
        route = _collect_route_taxiways(route_toks)
        if not route:
            return None, "missing_taxi_route"
        scratch = " ".join(route) + " HP"
        
        return scratch, None

    # Arrival / bay: "taxi B7 to N5" / "to bay N5" / "to bay" / "to stand of choice"
    to_at = None
    for i, tok in enumerate(tokens):
        if tok == "to":
            to_at = i
            break
    if to_at is not None:
        route = _collect_route_taxiways(tokens[:to_at])
        if not route:
            return None, "missing_taxi_route"
        rest = tokens[to_at + 1 :]
        if not rest:
            return None, "missing_destination"
        # to bay / to stand of choice (normalised to "bay")
        if rest[0] == "bay" and len(rest) == 1:
            return " ".join(route) + " TO BAY", None
        if rest[0] == "bay" and len(rest) >= 2 and _looks_like_stand(rest[1]):
            return " ".join(route) + " TO " + rest[1].upper(), None
        if rest[0] == "stand":
            # to stand N5  / to stand of choice→bay already corrected
            if len(rest) >= 2 and rest[1] == "of":
                return " ".join(route) + " TO BAY", None
            if len(rest) >= 2 and _looks_like_stand(rest[1]):
                return " ".join(route) + " TO " + rest[1].upper(), None
            return " ".join(route) + " TO BAY", None
        if _looks_like_stand(rest[0]):
            return " ".join(route) + " TO " + rest[0].upper(), None
        return None, "bad_destination"

    
    return None, "unrecognised_taxi_phrase"


def _extract_callsign(
    tokens: list[str],
    telephony_to_icao: dict[str, str],
    icao_codes: set[str],
    aliases: dict[str, str],
    fuzzy_cutoff: float,
    fuzzy_strict: float,
) -> tuple[str | None, list[str], str | None]:
    """Returns (callsign, remaining_tokens_after_cs, note)."""
    if not tokens:
        return None, [], None
    tokens = _expand_glued_callsign_tokens(tokens, icao_codes)
    icao, next_i, note = resolve_callsign_prefix(
        tokens, telephony_to_icao, icao_codes, aliases, fuzzy_cutoff, fuzzy_strict,
    )
    if not icao:
        return None, tokens, note
    flight, after = extract_flight_digits(tokens, next_i)
    if not flight:
        return None, tokens, note
    return f"{icao}{flight}", tokens[after:], note


def _is_letterish_tok(tok: str) -> bool:
    return _resolve_letter_tok(tok) is not None


def _drop_last_taxiway_group(route: list[str]) -> list[str]:
    """Drop one taxiway from the end: 'bravo'+'one'+'two' (B12) or glued 'b7'."""
    if not route:
        return route
    # Prefer group boundaries from a forward scan (handles multi-digit TWYs).
    starts: list[int] = []
    i = 0
    while i < len(route):
        tw, nxt = _consume_letter_number(route, i)
        if tw is not None and nxt > i:
            starts.append(i)
            i = nxt
            continue
        if _taxiway_token(route[i]):
            starts.append(i)
        i += 1
    if starts:
        return route[: starts[-1]]
    return route[:-1]


def _merge_taxi_correction(before_route: list[str], after: list[str]) -> list[str]:
    """
    Merge 'taxi … correction …' amendments.
    Examples:
      before=[b,b7,w] after=[holdshort,w] → [b,b7,holdshort,w]
      before=[b,b7] after=[b8,to,bay] → [b,b8,to,bay]
      before=[whiskey,one] after=[whiskey,two,whiskey,holdshort,hotel]
        → [whiskey,two,whiskey,holdshort,hotel]  (W1→W2, not leftover W)
    """
    after = list(after)
    while after and after[0] in ("via", "taxi"):
        after = after[1:]
    if not after:
        return before_route

    if after[0] == "holdshort":
        # Drop trailing taxiway group if it matches the holdshort target.
        hs = after[1:]
        if hs and hs[0] == "of":
            hs = hs[1:]
        target = _resolve_holdshort_twy(hs) if hs else None
        route = list(before_route)
        if target and route:
            # Resolve last group to compare (W1 → W1, whiskey → W)
            if len(route) >= 2 and _is_letterish_tok(route[-2]) and (
                route[-1] in NUMBER_WORDS or route[-1].isdigit()
            ):
                letter = LETTER_WORDS.get(route[-2], route[-2].upper())
                dig = (
                    NUMBER_WORDS[route[-1]]
                    if route[-1] in NUMBER_WORDS
                    else route[-1]
                )
                last = letter + dig
            else:
                last = _taxiway_token(route[-1]) or route[-1].upper()
            if last == target or last.rstrip("0123456789") == target:
                route = _drop_last_taxiway_group(route)
        merged = route + ["holdshort"] + (after[1:] if after[0] == "holdshort" else after)
        
        return merged

    # Replacement taxiway: drop last TWY *group* (letter+digit), then append after.
    route = _drop_last_taxiway_group(list(before_route))
    merged = route + after
    
    return merged


def parse_taxi(
    filtered: str,
    telephony_to_icao: dict[str, str],
    icao_codes: set[str],
    aliases: dict[str, str],
    fuzzy_cutoff: float,
    fuzzy_strict: float,
    corrections: list[str],
) -> ParseResult:
    # Allow taxi-less "… correction holdshort …" only when taxi present before correction
    has_taxi = bool(re.search(r"\btaxi\b", filtered))
    has_corr = bool(re.search(r"\bcorrect(?:ion|ed)?\b", filtered))
    if not has_taxi and not has_corr:
        return ParseResult(ok=False, filtered=filtered, fail_reason="not_taxi",
                           corrections=corrections)

    tokens = _split_callsign_head(
        filtered, ("taxi", "holdshort", "holdingpoint", "hold ", "correct"),
    )
    if not tokens:
        return ParseResult(ok=False, filtered=filtered, fail_reason="missing_callsign",
                           corrections=corrections)

    callsign, _rest, note = _extract_callsign(
        tokens, telephony_to_icao, icao_codes, aliases, fuzzy_cutoff, fuzzy_strict,
    )
    if note:
        corrections = list(corrections) + [note]
    if not callsign:
        return ParseResult(ok=False, filtered=filtered, fail_reason="unknown_airline",
                           corrections=corrections)

    # Split correction clause
    parts = re.split(r"\bcorrect(?:ion|ed)?\b", filtered, maxsplit=1)
    left = parts[0].strip()
    right = parts[1].strip() if len(parts) > 1 else ""

    m = re.search(r"\btaxi\b(.*)$", left if right else filtered)
    route_tokens = m.group(1).strip().split() if m else []
    if right:
        right_toks = right.split()
        # Callsign-only correction handled in parse_phrase; here taxi amendments
        route_tokens = _merge_taxi_correction(route_tokens, right_toks)
        corrections = list(corrections) + ["correction_merge"]

    if not route_tokens:
        return ParseResult(ok=False, filtered=filtered, callsign=callsign,
                           fail_reason="missing_taxi_route", corrections=corrections)
    scratch, err = parse_taxi_route(route_tokens)
    if err or not scratch:
        return ParseResult(ok=False, filtered=filtered, callsign=callsign,
                           fail_reason=err or "bad_taxi_route", corrections=corrections)

    return ParseResult(
        ok=True, filtered=filtered, callsign=callsign,
        action=f"TAXI {callsign} {scratch}", kind="taxi",
        corrections=corrections, scratch=scratch,
    )


def parse_phrase(
    raw: str,
    fillers: list[str],
    telephony_to_icao: dict[str, str],
    icao_codes: set[str],
    colours: list[str] | None = None,
    phrase_corrections: list[list[str]] | None = None,
    telephony_aliases: dict[str, str] | None = None,
    fuzzy_cutoff: float = 0.58,
    fuzzy_strict: float = 0.78,
    **_kwargs: object,
) -> ParseResult:
    colours = [c.lower() for c in (colours or ["red", "blue"])]
    aliases = dict(telephony_aliases or {})
    corrected, applied = apply_phrase_corrections(raw, phrase_corrections)
    filtered = strip_fillers(corrected, fillers)
    if not filtered:
        return ParseResult(ok=False, filtered="", fail_reason="empty_after_filter",
                           corrections=applied)

    # Typed/spoken "CPA421" → "cpa 421" so ICAO+flight resolve works.
    filtered = " ".join(_expand_glued_callsign_tokens(filtered.split(), icao_codes))

    # Prefer push if startup+approve present; else taxi / correction.
    if has_startup_approve(filtered):
        return parse_pushcolour(
            filtered, telephony_to_icao, icao_codes, colours, aliases,
            fuzzy_cutoff, fuzzy_strict, applied,
        )

    # Callsign-only correction: "CPA421 correction CPA315"
    if re.search(r"\bcorrect(?:ion|ed)?\b", filtered) and not re.search(r"\btaxi\b", filtered):
        parts = re.split(r"\bcorrect(?:ion|ed)?\b", filtered, maxsplit=1)
        if len(parts) == 2:
            left_toks = parts[0].strip().split()
            right_toks = parts[1].strip().split()
            old_cs, _, n1 = _extract_callsign(
                left_toks, telephony_to_icao, icao_codes, aliases, fuzzy_cutoff, fuzzy_strict,
            )
            new_cs, _, n2 = _extract_callsign(
                right_toks, telephony_to_icao, icao_codes, aliases, fuzzy_cutoff, fuzzy_strict,
            )
            corr = list(applied)
            if n1:
                corr.append(n1)
            if n2:
                corr.append(n2)
            if old_cs and new_cs and old_cs != new_cs:
                return ParseResult(
                    ok=True, filtered=filtered, callsign=new_cs,
                    action=f"CORRECTCS {old_cs} {new_cs}", kind="correctcs",
                    corrections=corr + [f"{old_cs}->{new_cs}"],
                )

    if re.search(r"\btaxi\b", filtered) or (
        re.search(r"\bcorrect(?:ion|ed)?\b", filtered) and re.search(r"\btaxi\b", filtered)
    ):
        return parse_taxi(
            filtered, telephony_to_icao, icao_codes, aliases,
            fuzzy_cutoff, fuzzy_strict, applied,
        )
    return ParseResult(ok=False, filtered=filtered, fail_reason="unrecognised_phrase",
                       corrections=applied)
