"""Kuittiliitteiden käsittely.

Liitetiedostot (kuvat ja PDF:t) kopioidaan ohjelman omaan
``kuitit``-kansioon, jotta ne säilyvät vaikka alkuperäinen tiedosto
siirrettäisiin. Tietokantaan tallennetaan vain tiedoston nimi.
"""

from __future__ import annotations

import shutil
import subprocess
import sys
import uuid
from pathlib import Path

from .tietokanta import OLETUS_KANSIO

KUITTI_KANSIO = OLETUS_KANSIO / "kuitit"

# Tuetut tiedostopäätteet kuiteille.
SALLITUT_PAATTEET = {".pdf", ".png", ".jpg", ".jpeg", ".gif", ".bmp", ".tiff", ".webp"}


def kansio() -> Path:
    KUITTI_KANSIO.mkdir(parents=True, exist_ok=True)
    return KUITTI_KANSIO


def on_sallittu(polku: str | Path) -> bool:
    return Path(polku).suffix.lower() in SALLITUT_PAATTEET


def tallenna(lahde: str | Path) -> str:
    """Kopioi tiedoston kuittikansioon ja palauttaa uuden tiedostonimen.

    Tiedostonimeen lisätään satunnainen etuliite, jotta samannimiset
    kuitit eivät korvaa toisiaan.
    """
    lahde = Path(lahde)
    if not lahde.is_file():
        raise FileNotFoundError(f"Tiedostoa ei löydy: {lahde}")
    if not on_sallittu(lahde):
        raise ValueError(
            f"Tiedostotyyppiä ei tueta: {lahde.suffix}. "
            f"Sallitut: {', '.join(sorted(SALLITUT_PAATTEET))}"
        )
    kohde_nimi = f"{uuid.uuid4().hex[:8]}_{lahde.name}"
    kohde = kansio() / kohde_nimi
    shutil.copy2(lahde, kohde)
    return kohde_nimi


def taysi_polku(tiedostonimi: str | None) -> Path | None:
    """Palauttaa kuittitiedoston täyden polun tai None."""
    if not tiedostonimi:
        return None
    polku = kansio() / tiedostonimi
    return polku if polku.exists() else None


def poista(tiedostonimi: str | None) -> None:
    """Poistaa kuittitiedoston, jos se on olemassa."""
    polku = taysi_polku(tiedostonimi)
    if polku:
        polku.unlink(missing_ok=True)


def avaa(tiedostonimi: str | None) -> bool:
    """Avaa kuitin käyttöjärjestelmän oletussovelluksessa.

    Palauttaa True jos avaaminen onnistui.
    """
    polku = taysi_polku(tiedostonimi)
    if polku is None:
        return False
    try:
        if sys.platform.startswith("darwin"):
            subprocess.run(["open", str(polku)], check=False)
        elif sys.platform.startswith("win"):
            import os

            os.startfile(str(polku))  # type: ignore[attr-defined]
        else:
            subprocess.run(["xdg-open", str(polku)], check=False)
        return True
    except Exception:
        return False
