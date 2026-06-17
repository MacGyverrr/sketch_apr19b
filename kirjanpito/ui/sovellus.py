"""Sovelluksen pääikkuna ja välilehtien yhdistäminen."""

from __future__ import annotations

import customtkinter as ctk

from ..tietokanta import Tietokanta
from .lista_valilehti import ListaValilehti
from .lomake import KirjausLomake
from .raportti_valilehti import RaporttiValilehti


class Sovellus(ctk.CTk):
    """Kirjanpito-ohjelman pääikkuna."""

    def __init__(self, tietokanta: Tietokanta | None = None):
        super().__init__()
        self.db = tietokanta or Tietokanta()

        self.title("Kirjanpito – toiminimi")
        self.geometry("980x720")
        self.minsize(820, 600)

        ctk.set_appearance_mode("system")
        ctk.set_default_color_theme("blue")

        self._rakenna()

    def _rakenna(self) -> None:
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)

        # Yläpalkki
        ylapalkki = ctk.CTkFrame(self, height=50, corner_radius=0)
        ylapalkki.grid(row=0, column=0, sticky="ew")
        ctk.CTkLabel(
            ylapalkki, text="📒  Kirjanpito",
            font=ctk.CTkFont(size=20, weight="bold"),
        ).pack(side="left", padx=16, pady=10)
        ctk.CTkLabel(
            ylapalkki, text=f"Tietokanta: {self.db.polku}",
            font=ctk.CTkFont(size=11), text_color="gray",
        ).pack(side="left", padx=8)
        ctk.CTkOptionMenu(
            ylapalkki, values=["System", "Light", "Dark"], width=110,
            command=self._vaihda_teema,
        ).pack(side="right", padx=16)
        ctk.CTkLabel(ylapalkki, text="Ulkoasu:").pack(side="right")

        # Välilehdet
        self.valilehdet = ctk.CTkTabview(self)
        self.valilehdet.grid(row=1, column=0, sticky="nsew", padx=10, pady=10)
        kirjaus_tab = self.valilehdet.add("Uusi kirjaus")
        lista_tab = self.valilehdet.add("Kirjauslista")
        raportti_tab = self.valilehdet.add("Raportti")

        for tab in (kirjaus_tab, lista_tab, raportti_tab):
            tab.grid_columnconfigure(0, weight=1)
            tab.grid_rowconfigure(0, weight=1)

        # Välilehtien sisältö – callbackit pitävät näkymät synkassa.
        self.lista = ListaValilehti(lista_tab, self.db, muutos_callback=self._datamuutos)
        self.lista.grid(row=0, column=0, sticky="nsew")

        self.raportti = RaporttiValilehti(raportti_tab, self.db)
        self.raportti.grid(row=0, column=0, sticky="nsew")

        kirjaus_vieritin = ctk.CTkScrollableFrame(kirjaus_tab, fg_color="transparent")
        kirjaus_vieritin.grid(row=0, column=0, sticky="nsew")
        kirjaus_vieritin.grid_columnconfigure(0, weight=1)
        self.lomake = KirjausLomake(
            kirjaus_vieritin, self.db, onnistui_callback=self._datamuutos
        )
        self.lomake.grid(row=0, column=0, sticky="nsew", padx=4, pady=4)

        self.protocol("WM_DELETE_WINDOW", self._sulje)

    def _datamuutos(self) -> None:
        """Päivittää lista- ja raporttinäkymät, kun data muuttuu."""
        self.lista.paivita()
        self.raportti.paivita()

    def _vaihda_teema(self, arvo: str) -> None:
        ctk.set_appearance_mode(arvo.lower())
        self.lista._tyylita_treeview()

    def _sulje(self) -> None:
        self.db.sulje()
        self.destroy()


def kaynnista() -> None:
    """Käynnistää sovelluksen."""
    sovellus = Sovellus()
    sovellus.mainloop()
