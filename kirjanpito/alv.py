"""ALV-laskennan apufunktiot.

Suomessa käytössä olevat arvonlisäverokannat (tilanne 2024 alkaen):

* 25.5 % - yleinen verokanta
* 14 %   - mm. elintarvikkeet ja ravintolapalvelut
* 10 %   - mm. kirjat, lääkkeet, henkilökuljetukset, majoitus
* 0 %    - veroton myynti

Rahasummat lasketaan ``Decimal``-tyypillä ja pyöristetään kahteen
desimaaliin (sentin tarkkuus).
"""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal

# Sallitut ALV-kannat prosentteina. Järjestys on sama kuin valikoissa.
ALV_KANNAT: tuple[float, ...] = (25.5, 14.0, 10.0, 0.0)

_SENTTI = Decimal("0.01")


def _desimaaliksi(arvo) -> Decimal:
    """Muuntaa luvun tai merkkijonon Decimal-tyypiksi."""
    if isinstance(arvo, Decimal):
        return arvo
    # str() välttää liukulukujen epätarkkuudet (esim. 0.1 + 0.2).
    return Decimal(str(arvo))


def pyorista(arvo) -> Decimal:
    """Pyöristää summan sentin tarkkuuteen (pankkipyöristys ylöspäin)."""
    return _desimaaliksi(arvo).quantize(_SENTTI, rounding=ROUND_HALF_UP)


def erittele_bruttosta(brutto, alv_kanta) -> tuple[Decimal, Decimal, Decimal]:
    """Erittelee bruttosumman (sis. ALV) nettoon ja ALV-osuuteen.

    Palauttaa kolmikon ``(netto, alv, brutto)`` pyöristettyinä.
    """
    brutto_d = _desimaaliksi(brutto)
    kerroin = Decimal(1) + _desimaaliksi(alv_kanta) / Decimal(100)
    netto = brutto_d / kerroin
    netto_p = pyorista(netto)
    brutto_p = pyorista(brutto_d)
    # ALV lasketaan jäännöksenä, jotta netto + alv == brutto aina täsmälleen.
    alv = brutto_p - netto_p
    return netto_p, alv, brutto_p


def erittele_netosta(netto, alv_kanta) -> tuple[Decimal, Decimal, Decimal]:
    """Erittelee nettosumman (veroton) ALV:ksi ja bruttoksi.

    Palauttaa kolmikon ``(netto, alv, brutto)`` pyöristettyinä.
    """
    netto_d = _desimaaliksi(netto)
    netto_p = pyorista(netto_d)
    alv = pyorista(netto_d * _desimaaliksi(alv_kanta) / Decimal(100))
    brutto = netto_p + alv
    return netto_p, alv, brutto


def muotoile_euro(arvo) -> str:
    """Muotoilee summan suomalaiseen euromuotoon, esim. ``1 234,56 €``."""
    d = pyorista(arvo)
    kokonais, _, desimaalit = f"{abs(d):.2f}".partition(".")
    # Tuhaterottimena sitova välilyönti (U+00A0), kuten suomalaisessa
    # rahamuotoilussa, jottei luku katkea rivinvaihdossa.
    nbsp = "\u00a0"
    ryhmitelty = ""
    while len(kokonais) > 3:
        ryhmitelty = nbsp + kokonais[-3:] + ryhmitelty
        kokonais = kokonais[:-3]
    ryhmitelty = kokonais + ryhmitelty
    merkki = "-" if d < 0 else ""
    return f"{merkki}{ryhmitelty},{desimaalit}{nbsp}€"
