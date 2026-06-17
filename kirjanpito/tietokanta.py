"""SQLite-tietokannan käsittely.

Yksi taulu ``kirjaukset`` sisältää sekä tulot että menot. Summat
tallennetaan sentteinä kokonaislukuina, jotta liukulukujen pyöristys-
virheitä ei pääse syntymään.
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from pathlib import Path

from . import alv

# Oletustietokanta sijaitsee käyttäjän kotihakemistossa olevassa
# kirjanpito-kansiossa, jotta data säilyy ohjelman päivitysten yli.
OLETUS_KANSIO = Path.home() / ".kirjanpito"
OLETUS_TIETOKANTA = OLETUS_KANSIO / "kirjanpito.db"

TULO = "tulo"
MENO = "meno"


def _sentteina(arvo) -> int:
    """Muuntaa euromäärän kokonaisluvuksi sentteinä."""
    return int(alv.pyorista(arvo) * 100)


def _euroina(sentit: int) -> Decimal:
    """Muuntaa sentit takaisin Decimal-euroiksi."""
    return (Decimal(sentit) / Decimal(100)).quantize(Decimal("0.01"))


@dataclass
class Kirjaus:
    """Yksittäinen kirjaus (tulo tai meno)."""

    id: int | None
    paivamaara: str          # ISO-muoto YYYY-MM-DD
    tyyppi: str              # TULO tai MENO
    kuvaus: str
    vastapuoli: str          # asiakas tai toimittaja
    kategoria: str
    netto: Decimal
    alv_kanta: float
    alv: Decimal
    brutto: Decimal
    kuitti: str | None       # polku liitetiedostoon
    luotu: str | None = None

    @property
    def on_tulo(self) -> bool:
        return self.tyyppi == TULO


class Tietokanta:
    """Kapseloi kaiken SQLite-yhteyden käsittelyn."""

    def __init__(self, polku: Path | str = OLETUS_TIETOKANTA):
        self.polku = Path(polku)
        self.polku.parent.mkdir(parents=True, exist_ok=True)
        self.yhteys = sqlite3.connect(str(self.polku))
        self.yhteys.row_factory = sqlite3.Row
        self.yhteys.execute("PRAGMA foreign_keys = ON")
        self._luo_taulut()

    # -- Skeema ---------------------------------------------------------
    def _luo_taulut(self) -> None:
        self.yhteys.execute(
            """
            CREATE TABLE IF NOT EXISTS kirjaukset (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                paivamaara  TEXT    NOT NULL,
                tyyppi      TEXT    NOT NULL CHECK (tyyppi IN ('tulo','meno')),
                kuvaus      TEXT    NOT NULL DEFAULT '',
                vastapuoli  TEXT    NOT NULL DEFAULT '',
                kategoria   TEXT    NOT NULL DEFAULT '',
                netto_sentit INTEGER NOT NULL,
                alv_kanta   REAL    NOT NULL,
                alv_sentit  INTEGER NOT NULL,
                brutto_sentit INTEGER NOT NULL,
                kuitti      TEXT,
                luotu       TEXT    NOT NULL DEFAULT (datetime('now','localtime'))
            )
            """
        )
        self.yhteys.commit()

    # -- Apumuunnokset --------------------------------------------------
    @staticmethod
    def _riviksi(rivi: sqlite3.Row) -> Kirjaus:
        return Kirjaus(
            id=rivi["id"],
            paivamaara=rivi["paivamaara"],
            tyyppi=rivi["tyyppi"],
            kuvaus=rivi["kuvaus"],
            vastapuoli=rivi["vastapuoli"],
            kategoria=rivi["kategoria"],
            netto=_euroina(rivi["netto_sentit"]),
            alv_kanta=rivi["alv_kanta"],
            alv=_euroina(rivi["alv_sentit"]),
            brutto=_euroina(rivi["brutto_sentit"]),
            kuitti=rivi["kuitti"],
            luotu=rivi["luotu"],
        )

    # -- CRUD -----------------------------------------------------------
    def lisaa(self, kirjaus: Kirjaus) -> int:
        kursori = self.yhteys.execute(
            """
            INSERT INTO kirjaukset
                (paivamaara, tyyppi, kuvaus, vastapuoli, kategoria,
                 netto_sentit, alv_kanta, alv_sentit, brutto_sentit, kuitti)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                kirjaus.paivamaara,
                kirjaus.tyyppi,
                kirjaus.kuvaus,
                kirjaus.vastapuoli,
                kirjaus.kategoria,
                _sentteina(kirjaus.netto),
                float(kirjaus.alv_kanta),
                _sentteina(kirjaus.alv),
                _sentteina(kirjaus.brutto),
                kirjaus.kuitti,
            ),
        )
        self.yhteys.commit()
        return int(kursori.lastrowid)

    def paivita(self, kirjaus: Kirjaus) -> None:
        if kirjaus.id is None:
            raise ValueError("Kirjauksella ei ole id:tä, ei voi päivittää.")
        self.yhteys.execute(
            """
            UPDATE kirjaukset SET
                paivamaara=?, tyyppi=?, kuvaus=?, vastapuoli=?, kategoria=?,
                netto_sentit=?, alv_kanta=?, alv_sentit=?, brutto_sentit=?, kuitti=?
            WHERE id=?
            """,
            (
                kirjaus.paivamaara,
                kirjaus.tyyppi,
                kirjaus.kuvaus,
                kirjaus.vastapuoli,
                kirjaus.kategoria,
                _sentteina(kirjaus.netto),
                float(kirjaus.alv_kanta),
                _sentteina(kirjaus.alv),
                _sentteina(kirjaus.brutto),
                kirjaus.kuitti,
                kirjaus.id,
            ),
        )
        self.yhteys.commit()

    def poista(self, kirjaus_id: int) -> None:
        self.yhteys.execute("DELETE FROM kirjaukset WHERE id=?", (kirjaus_id,))
        self.yhteys.commit()

    def hae(self, kirjaus_id: int) -> Kirjaus | None:
        rivi = self.yhteys.execute(
            "SELECT * FROM kirjaukset WHERE id=?", (kirjaus_id,)
        ).fetchone()
        return self._riviksi(rivi) if rivi else None

    def listaa(
        self,
        tyyppi: str | None = None,
        alku: str | None = None,
        loppu: str | None = None,
        hakusana: str | None = None,
    ) -> list[Kirjaus]:
        """Listaa kirjaukset suodattimien mukaan, uusin ensin."""
        ehdot: list[str] = []
        parametrit: list = []
        if tyyppi in (TULO, MENO):
            ehdot.append("tyyppi = ?")
            parametrit.append(tyyppi)
        if alku:
            ehdot.append("paivamaara >= ?")
            parametrit.append(alku)
        if loppu:
            ehdot.append("paivamaara <= ?")
            parametrit.append(loppu)
        if hakusana:
            ehdot.append("(kuvaus LIKE ? OR vastapuoli LIKE ? OR kategoria LIKE ?)")
            kuvio = f"%{hakusana}%"
            parametrit.extend([kuvio, kuvio, kuvio])

        kysely = "SELECT * FROM kirjaukset"
        if ehdot:
            kysely += " WHERE " + " AND ".join(ehdot)
        kysely += " ORDER BY paivamaara DESC, id DESC"
        rivit = self.yhteys.execute(kysely, parametrit).fetchall()
        return [self._riviksi(r) for r in rivit]

    def kategoriat(self) -> list[str]:
        """Palauttaa aiemmin käytetyt kategoriat ehdotuksia varten."""
        rivit = self.yhteys.execute(
            "SELECT DISTINCT kategoria FROM kirjaukset "
            "WHERE kategoria <> '' ORDER BY kategoria"
        ).fetchall()
        return [r["kategoria"] for r in rivit]

    def vuodet(self) -> list[str]:
        """Palauttaa vuodet, joille on kirjauksia, uusin ensin."""
        rivit = self.yhteys.execute(
            "SELECT DISTINCT substr(paivamaara,1,4) AS v FROM kirjaukset "
            "ORDER BY v DESC"
        ).fetchall()
        return [r["v"] for r in rivit if r["v"]]

    # -- Raportointi ----------------------------------------------------
    def yhteenveto(self, alku: str | None = None, loppu: str | None = None) -> dict:
        """Laskee yhteenvedon ja ALV-erittelyn aikavälille.

        Palauttaa sanakirjan, jossa kokonaissummat sekä erittely
        ALV-kannoittain (myynti ja ostot erikseen).
        """
        kirjaukset = self.listaa(alku=alku, loppu=loppu)

        tulot = sum((k.netto for k in kirjaukset if k.on_tulo), Decimal(0))
        menot = sum((k.netto for k in kirjaukset if not k.on_tulo), Decimal(0))
        myynnin_alv = sum((k.alv for k in kirjaukset if k.on_tulo), Decimal(0))
        ostojen_alv = sum((k.alv for k in kirjaukset if not k.on_tulo), Decimal(0))

        # ALV-erittely kannoittain.
        erittely: dict[float, dict[str, Decimal]] = {}
        for kanta in alv.ALV_KANNAT:
            erittely[kanta] = {
                "myynti_netto": Decimal(0),
                "myynti_alv": Decimal(0),
                "osto_netto": Decimal(0),
                "osto_alv": Decimal(0),
            }
        for k in kirjaukset:
            solu = erittely.setdefault(
                k.alv_kanta,
                {
                    "myynti_netto": Decimal(0),
                    "myynti_alv": Decimal(0),
                    "osto_netto": Decimal(0),
                    "osto_alv": Decimal(0),
                },
            )
            if k.on_tulo:
                solu["myynti_netto"] += k.netto
                solu["myynti_alv"] += k.alv
            else:
                solu["osto_netto"] += k.netto
                solu["osto_alv"] += k.alv

        return {
            "tulot_netto": tulot,
            "menot_netto": menot,
            "tulos": tulot - menot,
            "myynnin_alv": myynnin_alv,
            "ostojen_alv": ostojen_alv,
            "tilitettava_alv": myynnin_alv - ostojen_alv,
            "lkm": len(kirjaukset),
            "erittely": erittely,
        }

    def sulje(self) -> None:
        self.yhteys.close()
