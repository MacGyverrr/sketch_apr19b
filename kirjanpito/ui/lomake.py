"""Kirjauslomake – jaettu komponentti uuden kirjauksen luontiin ja muokkaukseen."""

from __future__ import annotations

from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path
from tkinter import filedialog, messagebox

import customtkinter as ctk

from .. import alv, kuitit
from ..tietokanta import MENO, TULO, Kirjaus, Tietokanta


def _lue_summa(teksti: str) -> Decimal:
    """Lukee käyttäjän syöttämän summan, sallii pilkun desimaalierottimena."""
    teksti = teksti.strip().replace(" ", "").replace("€", "").replace(",", ".")
    if not teksti:
        raise ValueError("Summa puuttuu.")
    arvo = Decimal(teksti)
    if arvo < 0:
        raise ValueError("Summa ei voi olla negatiivinen.")
    return arvo


class KirjausLomake(ctk.CTkFrame):
    """Lomake yhden kirjauksen tietojen syöttämiseen.

    ``onnistui_callback`` kutsutaan kun kirjaus on tallennettu, jotta
    muut näkymät voivat päivittyä.
    """

    def __init__(
        self,
        master,
        tietokanta: Tietokanta,
        onnistui_callback=None,
        muokattava: Kirjaus | None = None,
    ):
        super().__init__(master)
        self.db = tietokanta
        self.onnistui_callback = onnistui_callback
        self.muokattava = muokattava
        self._kuitti_nimi: str | None = muokattava.kuitti if muokattava else None
        self._uusi_kuitti_lahde: str | None = None

        self.grid_columnconfigure(1, weight=1)
        self._rakenna()
        if muokattava:
            self._tayta(muokattava)
        self._paivita_erittely()

    # -- Ulkoasu --------------------------------------------------------
    def _rakenna(self) -> None:
        rivi = 0

        def otsikko(teksti: str):
            nonlocal rivi
            ctk.CTkLabel(self, text=teksti, anchor="w").grid(
                row=rivi, column=0, padx=(16, 8), pady=6, sticky="w"
            )

        # Tyyppi (tulo / meno)
        otsikko("Tyyppi")
        self.tyyppi_valinta = ctk.CTkSegmentedButton(
            self, values=["Tulo", "Meno"], command=lambda _: self._paivita_erittely()
        )
        self.tyyppi_valinta.set("Tulo")
        self.tyyppi_valinta.grid(row=rivi, column=1, padx=8, pady=6, sticky="w")
        rivi += 1

        # Päivämäärä
        otsikko("Päivämäärä")
        self.paiva_kentta = ctk.CTkEntry(self, placeholder_text="VVVV-KK-PP")
        self.paiva_kentta.insert(0, date.today().isoformat())
        self.paiva_kentta.grid(row=rivi, column=1, padx=8, pady=6, sticky="ew")
        rivi += 1

        # Kuvaus
        otsikko("Kuvaus")
        self.kuvaus_kentta = ctk.CTkEntry(self, placeholder_text="Esim. Konsultointi / Toimistotarvikkeet")
        self.kuvaus_kentta.grid(row=rivi, column=1, padx=8, pady=6, sticky="ew")
        rivi += 1

        # Vastapuoli
        otsikko("Asiakas / Toimittaja")
        self.vastapuoli_kentta = ctk.CTkEntry(self)
        self.vastapuoli_kentta.grid(row=rivi, column=1, padx=8, pady=6, sticky="ew")
        rivi += 1

        # Kategoria
        otsikko("Kategoria")
        olemassa = self.db.kategoriat()
        self.kategoria_kentta = ctk.CTkComboBox(self, values=olemassa or [""])
        self.kategoria_kentta.set("")
        self.kategoria_kentta.grid(row=rivi, column=1, padx=8, pady=6, sticky="ew")
        rivi += 1

        # Summa
        otsikko("Summa")
        summa_frame = ctk.CTkFrame(self, fg_color="transparent")
        summa_frame.grid(row=rivi, column=1, padx=8, pady=6, sticky="ew")
        summa_frame.grid_columnconfigure(0, weight=1)
        self.summa_kentta = ctk.CTkEntry(summa_frame, placeholder_text="0,00")
        self.summa_kentta.grid(row=0, column=0, sticky="ew")
        self.summa_kentta.bind("<KeyRelease>", lambda _e: self._paivita_erittely())
        self.sisaltaa_alv = ctk.CTkCheckBox(
            summa_frame,
            text="Summa sisältää ALV:n (brutto)",
            command=self._paivita_erittely,
        )
        self.sisaltaa_alv.select()
        self.sisaltaa_alv.grid(row=0, column=1, padx=(12, 0))
        rivi += 1

        # ALV-kanta
        otsikko("ALV-kanta")
        self.alv_valinta = ctk.CTkOptionMenu(
            self,
            values=[f"{k:g} %" for k in alv.ALV_KANNAT],
            command=lambda _: self._paivita_erittely(),
        )
        self.alv_valinta.set(f"{alv.ALV_KANNAT[0]:g} %")
        self.alv_valinta.grid(row=rivi, column=1, padx=8, pady=6, sticky="w")
        rivi += 1

        # Erittely (netto / alv / brutto)
        otsikko("Erittely")
        self.erittely_label = ctk.CTkLabel(
            self, text="", anchor="w", justify="left", font=ctk.CTkFont(size=13)
        )
        self.erittely_label.grid(row=rivi, column=1, padx=8, pady=6, sticky="w")
        rivi += 1

        # Kuitti
        otsikko("Kuitti")
        kuitti_frame = ctk.CTkFrame(self, fg_color="transparent")
        kuitti_frame.grid(row=rivi, column=1, padx=8, pady=6, sticky="ew")
        kuitti_frame.grid_columnconfigure(2, weight=1)
        ctk.CTkButton(
            kuitti_frame, text="Valitse tiedosto…", width=140, command=self._valitse_kuitti
        ).grid(row=0, column=0)
        ctk.CTkButton(
            kuitti_frame, text="Poista", width=70, command=self._tyhjenna_kuitti
        ).grid(row=0, column=1, padx=(8, 0))
        self.kuitti_label = ctk.CTkLabel(kuitti_frame, text="Ei liitettä", anchor="w")
        self.kuitti_label.grid(row=0, column=2, padx=(12, 0), sticky="w")
        rivi += 1

        # Tallenna
        self.tallenna_nappi = ctk.CTkButton(
            self,
            text="Tallenna kirjaus" if not self.muokattava else "Tallenna muutokset",
            command=self._tallenna,
            height=40,
        )
        self.tallenna_nappi.grid(row=rivi, column=1, padx=8, pady=(14, 16), sticky="w")

        self._paivita_kuitti_label()

    # -- Toiminnot ------------------------------------------------------
    def _valittu_alv(self) -> float:
        return float(self.alv_valinta.get().replace("%", "").strip().replace(",", "."))

    def _laske(self) -> tuple[Decimal, Decimal, Decimal] | None:
        try:
            summa = _lue_summa(self.summa_kentta.get())
        except (ValueError, InvalidOperation):
            return None
        kanta = self._valittu_alv()
        if self.sisaltaa_alv.get():
            return alv.erittele_bruttosta(summa, kanta)
        return alv.erittele_netosta(summa, kanta)

    def _paivita_erittely(self) -> None:
        tulos = self._laske()
        if tulos is None:
            self.erittely_label.configure(text="Syötä kelvollinen summa.")
            return
        netto, alv_maara, brutto = tulos
        self.erittely_label.configure(
            text=(
                f"Veroton (netto):  {alv.muotoile_euro(netto)}\n"
                f"ALV ({self._valittu_alv():g} %):  {alv.muotoile_euro(alv_maara)}\n"
                f"Yhteensä (brutto):  {alv.muotoile_euro(brutto)}"
            )
        )

    def _valitse_kuitti(self) -> None:
        polku = filedialog.askopenfilename(
            title="Valitse kuitti",
            filetypes=[
                ("Kuitit", "*.pdf *.png *.jpg *.jpeg *.gif *.bmp *.tiff *.webp"),
                ("Kaikki tiedostot", "*.*"),
            ],
        )
        if not polku:
            return
        if not kuitit.on_sallittu(polku):
            messagebox.showerror(
                "Virheellinen tiedosto",
                "Vain kuvat ja PDF-tiedostot kelpaavat kuiteiksi.",
            )
            return
        self._uusi_kuitti_lahde = polku
        self.kuitti_label.configure(text=Path(polku).name)

    def _tyhjenna_kuitti(self) -> None:
        self._uusi_kuitti_lahde = None
        self._kuitti_nimi = None
        self._paivita_kuitti_label()

    def _paivita_kuitti_label(self) -> None:
        if self._uusi_kuitti_lahde:
            self.kuitti_label.configure(text=Path(self._uusi_kuitti_lahde).name)
        elif self._kuitti_nimi:
            # Tallennetussa nimessä on satunnainen etuliite – näytetään siisti nimi.
            nimi = self._kuitti_nimi.split("_", 1)[-1]
            self.kuitti_label.configure(text=nimi)
        else:
            self.kuitti_label.configure(text="Ei liitettä")

    def _tayta(self, k: Kirjaus) -> None:
        self.tyyppi_valinta.set("Tulo" if k.on_tulo else "Meno")
        self.paiva_kentta.delete(0, "end")
        self.paiva_kentta.insert(0, k.paivamaara)
        self.kuvaus_kentta.insert(0, k.kuvaus)
        self.vastapuoli_kentta.insert(0, k.vastapuoli)
        self.kategoria_kentta.set(k.kategoria)
        self.summa_kentta.insert(0, f"{k.brutto:.2f}".replace(".", ","))
        self.sisaltaa_alv.select()
        self.alv_valinta.set(f"{k.alv_kanta:g} %")
        self._paivita_kuitti_label()

    def _tallenna(self) -> None:
        # Validointi
        paiva = self.paiva_kentta.get().strip()
        try:
            date.fromisoformat(paiva)
        except ValueError:
            messagebox.showerror("Virhe", "Päivämäärän muoto on VVVV-KK-PP.")
            return
        tulos = self._laske()
        if tulos is None:
            messagebox.showerror("Virhe", "Syötä kelvollinen summa.")
            return
        kuvaus = self.kuvaus_kentta.get().strip()
        if not kuvaus:
            messagebox.showerror("Virhe", "Kuvaus on pakollinen.")
            return

        netto, alv_maara, brutto = tulos

        # Kuitin tallennus tarvittaessa
        kuitti_nimi = self._kuitti_nimi
        if self._uusi_kuitti_lahde:
            try:
                kuitti_nimi = kuitit.tallenna(self._uusi_kuitti_lahde)
            except (OSError, ValueError) as e:
                messagebox.showerror("Kuitin tallennus epäonnistui", str(e))
                return

        kirjaus = Kirjaus(
            id=self.muokattava.id if self.muokattava else None,
            paivamaara=paiva,
            tyyppi=TULO if self.tyyppi_valinta.get() == "Tulo" else MENO,
            kuvaus=kuvaus,
            vastapuoli=self.vastapuoli_kentta.get().strip(),
            kategoria=self.kategoria_kentta.get().strip(),
            netto=netto,
            alv_kanta=self._valittu_alv(),
            alv=alv_maara,
            brutto=brutto,
            kuitti=kuitti_nimi,
        )

        if self.muokattava:
            # Jos kuitti vaihtui, poistetaan vanha tiedosto.
            if self._uusi_kuitti_lahde and self.muokattava.kuitti:
                kuitit.poista(self.muokattava.kuitti)
            self.db.paivita(kirjaus)
        else:
            self.db.lisaa(kirjaus)

        if self.onnistui_callback:
            self.onnistui_callback()

        if not self.muokattava:
            self._tyhjenna()
            messagebox.showinfo("Tallennettu", "Kirjaus tallennettiin.")

    def _tyhjenna(self) -> None:
        self.kuvaus_kentta.delete(0, "end")
        self.vastapuoli_kentta.delete(0, "end")
        self.summa_kentta.delete(0, "end")
        self.kategoria_kentta.set("")
        self._uusi_kuitti_lahde = None
        self._kuitti_nimi = None
        self._paivita_kuitti_label()
        self._paivita_erittely()
        # Päivitetään kategoriavalikko mahdollisilla uusilla arvoilla.
        self.kategoria_kentta.configure(values=self.db.kategoriat() or [""])
