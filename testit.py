#!/usr/bin/env python3
"""Yksikkötestit logiikalle (ALV-laskenta ja tietokanta).

Nämä testit eivät vaadi näyttöä eivätkä CustomTkinteriä. Aja::

    python testit.py
"""

import tempfile
import unittest
from decimal import Decimal
from pathlib import Path

from kirjanpito import alv
from kirjanpito.tietokanta import MENO, TULO, Kirjaus, Tietokanta


class AlvTestit(unittest.TestCase):
    def test_erittely_bruttosta_yleinen(self):
        netto, vero, brutto = alv.erittele_bruttosta("125.50", 25.5)
        self.assertEqual(brutto, Decimal("125.50"))
        self.assertEqual(netto, Decimal("100.00"))
        self.assertEqual(vero, Decimal("25.50"))
        # Netto + ALV vastaa aina bruttoa
        self.assertEqual(netto + vero, brutto)

    def test_erittely_netosta(self):
        netto, vero, brutto = alv.erittele_netosta("100", 14)
        self.assertEqual(netto, Decimal("100.00"))
        self.assertEqual(vero, Decimal("14.00"))
        self.assertEqual(brutto, Decimal("114.00"))

    def test_nolla_alv(self):
        netto, vero, brutto = alv.erittele_bruttosta("50", 0)
        self.assertEqual(netto, Decimal("50.00"))
        self.assertEqual(vero, Decimal("0.00"))
        self.assertEqual(brutto, Decimal("50.00"))

    def test_summan_taysmays_aina(self):
        # Hankalia pyöristystapauksia: netto + alv == brutto
        for summa in ["33.33", "0.01", "999.99", "1234.56", "7.77"]:
            for kanta in alv.ALV_KANNAT:
                n, v, b = alv.erittele_bruttosta(summa, kanta)
                self.assertEqual(n + v, b, f"{summa} @ {kanta}%")

    def test_muotoile_euro(self):
        nbsp = " "
        self.assertEqual(alv.muotoile_euro("1234.56"), f"1{nbsp}234,56{nbsp}€")
        self.assertEqual(alv.muotoile_euro("0"), f"0,00{nbsp}€")
        self.assertEqual(alv.muotoile_euro("-50.5"), f"-50,50{nbsp}€")
        self.assertEqual(alv.muotoile_euro("1000000"), f"1{nbsp}000{nbsp}000,00{nbsp}€")


class TietokantaTestit(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db = Tietokanta(Path(self.tmp.name) / "testi.db")

    def tearDown(self):
        self.db.sulje()
        self.tmp.cleanup()

    def _kirjaus(self, tyyppi=TULO, brutto="125.50", kanta=25.5, paiva="2026-03-01"):
        netto, vero, brutto_d = alv.erittele_bruttosta(brutto, kanta)
        return Kirjaus(
            id=None, paivamaara=paiva, tyyppi=tyyppi, kuvaus="Testi",
            vastapuoli="Asiakas", kategoria="Myynti", netto=netto,
            alv_kanta=kanta, alv=vero, brutto=brutto_d, kuitti=None,
        )

    def test_lisaa_ja_hae(self):
        uusi_id = self.db.lisaa(self._kirjaus())
        haettu = self.db.hae(uusi_id)
        self.assertIsNotNone(haettu)
        self.assertEqual(haettu.netto, Decimal("100.00"))
        self.assertEqual(haettu.alv, Decimal("25.50"))
        self.assertEqual(haettu.tyyppi, TULO)

    def test_paivita(self):
        uusi_id = self.db.lisaa(self._kirjaus())
        k = self.db.hae(uusi_id)
        k.kuvaus = "Muokattu"
        self.db.paivita(k)
        self.assertEqual(self.db.hae(uusi_id).kuvaus, "Muokattu")

    def test_poista(self):
        uusi_id = self.db.lisaa(self._kirjaus())
        self.db.poista(uusi_id)
        self.assertIsNone(self.db.hae(uusi_id))

    def test_suodatus(self):
        self.db.lisaa(self._kirjaus(tyyppi=TULO, paiva="2025-05-05"))
        self.db.lisaa(self._kirjaus(tyyppi=MENO, paiva="2026-05-05"))
        self.assertEqual(len(self.db.listaa(tyyppi=TULO)), 1)
        self.assertEqual(len(self.db.listaa(alku="2026-01-01", loppu="2026-12-31")), 1)
        self.assertEqual(self.db.vuodet(), ["2026", "2025"])

    def test_yhteenveto(self):
        self.db.lisaa(self._kirjaus(tyyppi=TULO, brutto="125.50", kanta=25.5))
        self.db.lisaa(self._kirjaus(tyyppi=MENO, brutto="114.00", kanta=14))
        y = self.db.yhteenveto()
        self.assertEqual(y["tulot_netto"], Decimal("100.00"))
        self.assertEqual(y["menot_netto"], Decimal("100.00"))
        self.assertEqual(y["tulos"], Decimal("0.00"))
        self.assertEqual(y["myynnin_alv"], Decimal("25.50"))
        self.assertEqual(y["ostojen_alv"], Decimal("14.00"))
        self.assertEqual(y["tilitettava_alv"], Decimal("11.50"))
        self.assertEqual(y["erittely"][25.5]["myynti_netto"], Decimal("100.00"))
        self.assertEqual(y["erittely"][14.0]["osto_netto"], Decimal("100.00"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
