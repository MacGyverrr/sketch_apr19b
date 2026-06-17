# Kirjanpito-ohjelma toiminimelle

Yksinkertainen työpöytäsovellus toiminimen (yksityisen elinkeinonharjoittajan)
tulojen ja menojen kirjanpitoon. Tehty Pythonilla, käyttää SQLite-tietokantaa
ja CustomTkinter-käyttöliittymää. Kaikki tekstit ovat suomeksi.

## Ominaisuudet

- **Tulojen ja menojen kirjaus** – jokaiselle kirjaukselle päivämäärä, kuvaus,
  asiakas/toimittaja, kategoria ja summa.
- **Kuittiliite** – liitä jokaiseen kirjaukseen kuitti kuvana (PNG, JPG, …) tai
  PDF:nä. Kuitit kopioidaan ohjelman omaan kansioon ja ne voi avata yhdellä
  napsautuksella käyttöjärjestelmän oletussovelluksessa.
- **ALV-erittely** – tuetut arvonlisäverokannat **25,5 % / 14 % / 10 % / 0 %**.
  Summan voi syöttää joko verollisena (brutto) tai verottomana (netto), ja
  ohjelma laskee netto-, ALV- ja bruttosummat automaattisesti.
- **Kirjauslista** – selaa, suodata (tyyppi, vuosi, vapaa haku), muokkaa ja
  poista kirjauksia.
- **Raporttinäkymä** – kauden tulos sekä myynnin ja ostojen ALV ja
  tilitettävä ALV, lisäksi ALV-erittely kannoittain.

## Asennus

Vaatii Python 3.10 tai uudemman.

```bash
pip install -r requirements.txt
```

> **Huom.** CustomTkinter vaatii Tkinterin, joka tulee useimpien
> Python-asennusten mukana. Linuxissa se voi pitää asentaa erikseen, esim.
> Debian/Ubuntu: `sudo apt install python3-tk`.

## Käyttö

```bash
python main.py
```

Ohjelma luo tietokannan ja kuittikansion automaattisesti kotihakemistoon
polkuun `~/.kirjanpito/`.

## Rakenne

```
main.py                       Käynnistystiedosto
requirements.txt              Riippuvuudet
testit.py                     Logiikan yksikkötestit (ei vaadi näyttöä)
kirjanpito/
    alv.py                    ALV-laskenta ja euromuotoilu (Decimal)
    tietokanta.py             SQLite-kerros ja raporttilaskenta
    kuitit.py                 Kuittiliitteiden tallennus ja avaus
    ui/
        sovellus.py           Pääikkuna ja välilehdet
        lomake.py             Kirjauslomake (luonti ja muokkaus)
        lista_valilehti.py    Kirjauslista
        raportti_valilehti.py Raporttinäkymä
```

## Testit

Ydinlogiikka (ALV-laskenta ja tietokanta) on testattu ja testit ajetaan ilman
graafista näyttöä:

```bash
python testit.py
```

## Tekniset huomiot

- Rahasummat lasketaan `Decimal`-tyypillä ja tallennetaan tietokantaan
  kokonaislukuina sentteinä, jotta liukulukujen pyöristysvirheitä ei synny.
  ALV lasketaan jäännöksenä niin, että netto + ALV vastaa aina täsmälleen
  bruttoa.
- Kuittitiedostot säilytetään erillään tietokannasta; tietokantaan tallennetaan
  vain tiedoston nimi.
