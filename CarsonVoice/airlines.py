"""Load ICAO_Airlines.txt → telephony / ICAO lookup."""
from __future__ import annotations

from pathlib import Path


def load_airline_maps(path: Path) -> tuple[dict[str, str], set[str]]:
    """
    Returns:
      telephony_to_icao: CATHAY -> CPA
      icao_codes: {CPA, HDA, ...}
    """
    telephony_to_icao: dict[str, str] = {}
    icao_codes: set[str] = set()
    if not path.is_file():
        return telephony_to_icao, icao_codes

    for raw in path.read_text(encoding="utf-8", errors="ignore").splitlines():
        line = raw.strip()
        if not line or line.startswith(";") or line.startswith("#"):
            continue
        parts = line.split("\t")
        if len(parts) < 3:
            parts = [p for p in line.split() if p]
        if len(parts) < 3:
            continue
        icao = parts[0].strip().upper()
        telephony = parts[2].strip().upper()
        if len(icao) < 2 or len(icao) > 3:
            continue
        icao_codes.add(icao)
        if telephony:
            # Prefer first seen; multi-word telephony kept as single token (CATHAY).
            key = " ".join(telephony.split())
            if key and key not in telephony_to_icao:
                telephony_to_icao[key] = icao
    return telephony_to_icao, icao_codes
