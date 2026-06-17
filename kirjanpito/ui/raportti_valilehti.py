"""Raporttivälilehti: tulos- ja ALV-yhteenveto valitulta ajalta."""

from __future__ import annotations

from datetime import date

import customtkinter as ctk

from .. import alv
from ..tietokanta import Tietokanta


class RaporttiValilehti(ctk.CTkFrame):
    """Näyttää tuloksen ja ALV-erittelyn valitulta kaudelta."""

    def __init__(self, master, tietokanta: Tietokanta):
        super().__init__(master, fg_color="transparent")
        self.db = tietokanta

        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(2, weight=1)
        self._rakenna_ohjaimet()
        self._rakenna_kortit()
        self._rakenna_erittely()
        self.paivita()

    # -- Ohjaimet -------------------------------------------------------
    def _rakenna_ohjaimet(self) -> None:
        palkki = ctk.CTkFrame(self)
        palkki.grid(row=0, column=0, sticky="ew", padx=10, pady=10)

        ctk.CTkLabel(palkki, text="Kausi:", font=ctk.CTkFont(weight="bold")).pack(
            side="left", padx=(10, 8)
        )
        self.kausi_valinta = ctk.CTkOptionMenu(
            palkki,
            values=["Koko historia"],
            width=160,
            command=lambda _: self.paivita(),
        )
        self.kausi_valinta.set("Koko historia")
        self.kausi_valinta.pack(side="left", padx=(0, 12))

        ctk.CTkButton(palkki, text="Päivitä", width=90, command=self.paivita).pack(
            side="right", padx=10
        )

    def _rakenna_kortit(self) -> None:
        kortit = ctk.CTkFrame(self, fg_color="transparent")
        kortit.grid(row=1, column=0, sticky="ew", padx=10, pady=(0, 6))
        for i in range(3):
            kortit.grid_columnconfigure(i, weight=1)

        self.kortti_arvot: dict[str, ctk.CTkLabel] = {}
        maaritykset = [
            ("Tulot (netto)", "tulot", "#1a7f37"),
            ("Menot (netto)", "menot", "#b3261e"),
            ("Tulos", "tulos", "#1f6aa5"),
            ("Myynnin ALV", "myynti_alv", "#555"),
            ("Ostojen ALV", "osto_alv", "#555"),
            ("Tilitettävä ALV", "tilitettava", "#7a3"),
        ]
        for idx, (otsikko, avain, vari) in enumerate(maaritykset):
            kortti = ctk.CTkFrame(kortit)
            kortti.grid(row=idx // 3, column=idx % 3, padx=6, pady=6, sticky="ew")
            ctk.CTkLabel(kortti, text=otsikko, anchor="w").pack(
                fill="x", padx=14, pady=(10, 0)
            )
            arvo = ctk.CTkLabel(
                kortti, text="–", font=ctk.CTkFont(size=22, weight="bold"),
                text_color=vari, anchor="w",
            )
            arvo.pack(fill="x", padx=14, pady=(0, 12))
            self.kortti_arvot[avain] = arvo

    def _rakenna_erittely(self) -> None:
        kehys = ctk.CTkFrame(self)
        kehys.grid(row=2, column=0, sticky="nsew", padx=10, pady=(6, 10))
        kehys.grid_columnconfigure(0, weight=1)
        kehys.grid_rowconfigure(1, weight=1)

        ctk.CTkLabel(
            kehys, text="ALV-erittely kannoittain",
            font=ctk.CTkFont(size=15, weight="bold"), anchor="w",
        ).grid(row=0, column=0, sticky="w", padx=14, pady=(12, 4))

        self.erittely_kehys = ctk.CTkScrollableFrame(kehys, fg_color="transparent")
        self.erittely_kehys.grid(row=1, column=0, sticky="nsew", padx=8, pady=(0, 10))
        for i in range(5):
            self.erittely_kehys.grid_columnconfigure(i, weight=1)

    # -- Päivitys -------------------------------------------------------
    def _kausivaihtoehdot(self) -> list[str]:
        return ["Koko historia"] + self.db.vuodet()

    def paivita(self) -> None:
        vaihtoehdot = self._kausivaihtoehdot()
        nykyinen = self.kausi_valinta.get()
        self.kausi_valinta.configure(values=vaihtoehdot)
        if nykyinen not in vaihtoehdot:
            self.kausi_valinta.set("Koko historia")
            nykyinen = "Koko historia"

        alku = loppu = None
        if nykyinen != "Koko historia":
            alku, loppu = f"{nykyinen}-01-01", f"{nykyinen}-12-31"

        y = self.db.yhteenveto(alku=alku, loppu=loppu)
        self.kortti_arvot["tulot"].configure(text=alv.muotoile_euro(y["tulot_netto"]))
        self.kortti_arvot["menot"].configure(text=alv.muotoile_euro(y["menot_netto"]))
        self.kortti_arvot["tulos"].configure(text=alv.muotoile_euro(y["tulos"]))
        self.kortti_arvot["myynti_alv"].configure(text=alv.muotoile_euro(y["myynnin_alv"]))
        self.kortti_arvot["osto_alv"].configure(text=alv.muotoile_euro(y["ostojen_alv"]))
        self.kortti_arvot["tilitettava"].configure(
            text=alv.muotoile_euro(y["tilitettava_alv"])
        )

        self._piirra_erittely(y["erittely"])

    def _piirra_erittely(self, erittely: dict) -> None:
        for lapsi in self.erittely_kehys.winfo_children():
            lapsi.destroy()

        otsikot = ["ALV-kanta", "Myynti (netto)", "Myynnin ALV", "Ostot (netto)", "Ostojen ALV"]
        for sar, teksti in enumerate(otsikot):
            ctk.CTkLabel(
                self.erittely_kehys, text=teksti,
                font=ctk.CTkFont(weight="bold"), anchor="w" if sar == 0 else "e",
            ).grid(row=0, column=sar, sticky="ew", padx=10, pady=(4, 8))

        rivi = 1
        # Näytetään kannat suuruusjärjestyksessä, vain ne joilla on dataa.
        for kanta in sorted(erittely.keys(), reverse=True):
            solu = erittely[kanta]
            if all(v == 0 for v in solu.values()):
                continue
            arvot = [
                f"{kanta:g} %",
                alv.muotoile_euro(solu["myynti_netto"]),
                alv.muotoile_euro(solu["myynti_alv"]),
                alv.muotoile_euro(solu["osto_netto"]),
                alv.muotoile_euro(solu["osto_alv"]),
            ]
            for sar, teksti in enumerate(arvot):
                ctk.CTkLabel(
                    self.erittely_kehys, text=teksti, anchor="w" if sar == 0 else "e"
                ).grid(row=rivi, column=sar, sticky="ew", padx=10, pady=2)
            rivi += 1

        if rivi == 1:
            ctk.CTkLabel(
                self.erittely_kehys, text="Ei kirjauksia valitulla kaudella.", anchor="w"
            ).grid(row=1, column=0, columnspan=5, sticky="w", padx=10, pady=8)
