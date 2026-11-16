"""Parser smoke tests (no Whisper)."""
from __future__ import annotations

import json
from pathlib import Path

from airlines import load_airline_maps
from parser import parse_phrase, score_telephony

ROOT = Path(__file__).resolve().parent
telephony, icao = load_airline_maps(ROOT / "../../ICAO/ICAO_Airlines.txt")
phrase = json.loads((ROOT / "phraseology.json").read_text(encoding="utf-8"))


def run(raw: str):
    return parse_phrase(
        raw,
        list(phrase.get("fillers") or []),
        telephony,
        icao,
        phrase_corrections=list(phrase.get("phrase_corrections") or []),
        telephony_aliases=dict(phrase.get("telephony_aliases") or {}),
        fuzzy_cutoff=float(phrase.get("fuzzy_telephony_cutoff") or 0.58),
        fuzzy_strict=float(phrase.get("fuzzy_telephony_strict") or 0.78),
    )


assert score_telephony("cafe", "CATHAY") >= 0.58

cases = [
    ("Cathay 421 startup approved, pushback colour red", True, "pushcolour", "CPA421", "RED", None),
    ("Cafe 1012 Hong Kong Grand startup of proof pushback color blue.", True, "pushcolour", "CPA1012", "BLUE", None),
    # Spaced digits must join (was CPA0)
    ("Cafe 1 0 2 0 taxi via bravo 8 bravo 7 bravo hold short whisky.", True, "taxi", "CPA1020", None, "B8 B7 B #W"),
    ("Cafe one zero zero seven taxi bravo seven hold short bravo", True, "taxi", "CPA1007", None, "B7 #B"),
    ("Cafe 105 Nana. Ground taxi via whisky hold short hotel.", True, "taxi", "CPA105", None, "W #H"),
    ("Café one zero seven seven taxi whisky hold short hotel.", True, "taxi", "CPA1077", None, "W #H"),
    ("Café one zero eight three taxi uniform hold short vector.", True, "taxi", "CPA1083", None, "U #V"),
    # Pic1: STT "was key" → #W (not #WAS)
    ("Cafe one zero five one taxi bravo seven bravo hold short was key.", True, "taxi", "CPA1051", None, "B7 B #W"),
    # Pic2: STT "tool"→two → W2 W #H
    ("Café one zero zero four taxi whiskey tool whiskey hold short hotel.", True, "taxi", "CPA1004", None, "W2 W #H"),
    ("Cafe 1004 taxi whisky two whisky hold short hotel.", True, "taxi", "CPA1004", None, "W2 W #H"),
    # Pic4: STT "treat"→3, "vector"→V
    ("Cafe 1093 taxi uniform uniform treat hold short vector.", True, "taxi", "CPA1093", None, "U U3 #V"),
    # STT factor→victor
    ("Cafe 1085 taxi uniform uniform two hold short factor.", True, "taxi", "CPA1085", None, "U U2 #V"),
    # CPA1216 Taxi E B12 #B9 — STT braffle/brothel/nineer
    ("Cafe one two one six taxi echo braffle one two hold short braffle nineer.", True, "taxi", "CPA1216", None, "E B12 #B9"),
    ("Cafe one two one six taxi echo brothel one two hold short brothel nine.", True, "taxi", "CPA1216", None, "E B12 #B9"),
    # STT: hold short "broth for nine" → #B9
    ("Cafe one two one six taxi echo brothel one two hold short broth for nine.", True, "taxi", "CPA1216", None, "E B12 #B9"),
    ("CPA1216 taxi E B12 hold short B9", True, "taxi", "CPA1216", None, "E B12 #B9"),
    # Holding point: runway spoken but NOT written into scratch
    ("Cathay 421 taxi A A1 holding point runway 07R", True, "taxi", "CPA421", None, "A A1 HP"),
    ("Café 1087 taxi uniform bravo one alpha one holding point zero seven center.", True, "taxi", "CPA1087", None, "U B1 A1 HP"),
    ("Café 1087 taxi uniform, bravo. Alpha one holding point zero seven center.", True, "taxi", "CPA1087", None, "U B A1 HP"),
    # Correction phraseology
    ("CPA421 correction CPA315", True, "correctcs", "CPA315", None, None),
    ("CPA421 taxi B B7 W correction Holdshot W", True, "taxi", "CPA421", None, "B B7 #W"),
    ("CPA421 taxi B B7 Correction B8 to stand of choice", True, "taxi", "CPA421", None, "B B8 TO BAY"),
    # W1 correction W2 W #H — must drop whole W1 group, not leave stray W
    ("Cafe one zero three eight taxi whiskey one correction whiskey two whiskey hold short hotel.", True, "taxi", "CPA1038", None, "W2 W #H"),
    ("CPA1038 taxi W1 correction W2 W hold short H", True, "taxi", "CPA1038", None, "W2 W #H"),
    # Arrival to stand / bay
    ("CPA421 taxi B7 to N5", True, "taxi", "CPA421", None, "B7 TO N5"),
    ("CPA421 taxi B7 to bay N5", True, "taxi", "CPA421", None, "B7 TO N5"),
    ("CPA421 taxi B7 to stand of choice", True, "taxi", "CPA421", None, "B7 TO BAY"),
    ("Cathay 421 taxi via A", False, None, None, None, None),
]

failed = 0
for raw, expect_ok, kind, cs, colour, scratch in cases:
    r = run(raw)
    ok = r.ok == expect_ok
    if expect_ok:
        ok = ok and r.kind == kind and r.callsign == cs
        if colour is not None:
            ok = ok and r.colour == colour
        if scratch is not None:
            ok = ok and r.scratch == scratch
    status = "OK " if ok else "FAIL"
    print(status, repr(raw)[:70], "->", r.callsign, r.scratch, r.fail_reason)
    if not ok:
        print("   full", r)
        failed += 1

raise SystemExit(failed)
