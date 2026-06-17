"""Kirjauslista-välilehti: selaus, suodatus, muokkaus ja poisto."""

from __future__ import annotations

from tkinter import messagebox, ttk

import customtkinter as ctk

from .. import alv, kuitit
from ..tietokanta import MENO, TULO, Tietokanta
from .lomake import KirjausLomake


class ListaValilehti(ctk.CTkFrame):
    """Näyttää kirjaukset taulukkona ja sallii niiden hallinnan."""

    def __init__(self, master, tietokanta: Tietokanta, muutos_callback=None):
        super().__init__(master, fg_color="transparent")
        self.db = tietokanta
        self.muutos_callback = muutos_callback
        self._rivien_idt: dict[str, int] = {}

        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)
        self._rakenna_suodattimet()
        self._rakenna_taulukko()
        self.paivita()

    # -- Suodattimet ----------------------------------------------------
    def _rakenna_suodattimet(self) -> None:
        palkki = ctk.CTkFrame(self)
        palkki.grid(row=0, column=0, sticky="ew", padx=10, pady=(10, 6))

        ctk.CTkLabel(palkki, text="Tyyppi:").pack(side="left", padx=(10, 4))
        self.tyyppi_suodatin = ctk.CTkOptionMenu(
            palkki,
            values=["Kaikki", "Tulot", "Menot"],
            width=110,
            command=lambda _: self.paivita(),
        )
        self.tyyppi_suodatin.set("Kaikki")
        self.tyyppi_suodatin.pack(side="left", padx=(0, 12))

        ctk.CTkLabel(palkki, text="Vuosi:").pack(side="left", padx=(0, 4))
        self.vuosi_suodatin = ctk.CTkOptionMenu(
            palkki, values=["Kaikki"], width=100, command=lambda _: self.paivita()
        )
        self.vuosi_suodatin.set("Kaikki")
        self.vuosi_suodatin.pack(side="left", padx=(0, 12))

        ctk.CTkLabel(palkki, text="Haku:").pack(side="left", padx=(0, 4))
        self.haku_kentta = ctk.CTkEntry(palkki, width=180, placeholder_text="kuvaus, toimittaja…")
        self.haku_kentta.pack(side="left", padx=(0, 8))
        self.haku_kentta.bind("<KeyRelease>", lambda _e: self.paivita())

        ctk.CTkButton(palkki, text="Avaa kuitti", width=100, command=self._avaa_kuitti).pack(
            side="right", padx=(6, 10)
        )
        ctk.CTkButton(palkki, text="Poista", width=80, fg_color="#a23", hover_color="#812",
                      command=self._poista).pack(side="right", padx=6)
        ctk.CTkButton(palkki, text="Muokkaa", width=90, command=self._muokkaa).pack(
            side="right", padx=6
        )

    # -- Taulukko -------------------------------------------------------
    def _rakenna_taulukko(self) -> None:
        kehys = ctk.CTkFrame(self)
        kehys.grid(row=1, column=0, sticky="nsew", padx=10, pady=(0, 6))
        kehys.grid_columnconfigure(0, weight=1)
        kehys.grid_rowconfigure(0, weight=1)

        sarakkeet = (
            "paiva", "tyyppi", "kuvaus", "vastapuoli", "kategoria",
            "netto", "alvkanta", "alv", "brutto", "kuitti",
        )
        otsikot = {
            "paiva": "Päivä", "tyyppi": "Tyyppi", "kuvaus": "Kuvaus",
            "vastapuoli": "Asiakas/Toimittaja", "kategoria": "Kategoria",
            "netto": "Netto", "alvkanta": "ALV %", "alv": "ALV",
            "brutto": "Brutto", "kuitti": "Kuitti",
        }
        leveydet = {
            "paiva": 90, "tyyppi": 60, "kuvaus": 200, "vastapuoli": 150,
            "kategoria": 120, "netto": 100, "alvkanta": 60, "alv": 90,
            "brutto": 100, "kuitti": 50,
        }

        self.taulu = ttk.Treeview(kehys, columns=sarakkeet, show="headings", selectmode="browse")
        for s in sarakkeet:
            self.taulu.heading(s, text=otsikot[s])
            anchor = "e" if s in ("netto", "alv", "brutto") else "center" if s in ("alvkanta", "kuitti", "tyyppi", "paiva") else "w"
            self.taulu.column(s, width=leveydet[s], anchor=anchor)
        self.taulu.grid(row=0, column=0, sticky="nsew")
        self.taulu.bind("<Double-1>", lambda _e: self._muokkaa())

        vieritin = ttk.Scrollbar(kehys, orient="vertical", command=self.taulu.yview)
        self.taulu.configure(yscrollcommand=vieritin.set)
        vieritin.grid(row=0, column=1, sticky="ns")

        self.taulu.tag_configure("tulo", foreground="#1a7f37")
        self.taulu.tag_configure("meno", foreground="#b3261e")
        self._tyylita_treeview()

        # Yhteenvetorivi taulukon alle.
        self.summa_label = ctk.CTkLabel(self, text="", anchor="w")
        self.summa_label.grid(row=2, column=0, sticky="w", padx=16, pady=(0, 10))

    def _tyylita_treeview(self) -> None:
        """Sovittaa ttk.Treeview:n tumman/vaalean teeman mukaiseksi."""
        tumma = ctk.get_appearance_mode() == "Dark"
        tausta = "#2b2b2b" if tumma else "#ffffff"
        teksti = "#dddddd" if tumma else "#1a1a1a"
        valittu = "#1f6aa5"
        tyyli = ttk.Style()
        try:
            tyyli.theme_use("clam")
        except Exception:
            pass
        tyyli.configure(
            "Treeview",
            background=tausta,
            fieldbackground=tausta,
            foreground=teksti,
            rowheight=26,
            borderwidth=0,
        )
        tyyli.configure("Treeview.Heading", font=("", 10, "bold"))
        tyyli.map("Treeview", background=[("selected", valittu)], foreground=[("selected", "#ffffff")])

    # -- Datan päivitys -------------------------------------------------
    def paivita(self) -> None:
        # Päivitä vuosivalikko
        vuodet = ["Kaikki"] + self.db.vuodet()
        nykyinen = self.vuosi_suodatin.get()
        self.vuosi_suodatin.configure(values=vuodet)
        if nykyinen not in vuodet:
            self.vuosi_suodatin.set("Kaikki")

        tyyppi = {"Tulot": TULO, "Menot": MENO}.get(self.tyyppi_suodatin.get())
        vuosi = self.vuosi_suodatin.get()
        alku = loppu = None
        if vuosi != "Kaikki":
            alku, loppu = f"{vuosi}-01-01", f"{vuosi}-12-31"
        hakusana = self.haku_kentta.get().strip() or None

        for rivi in self.taulu.get_children():
            self.taulu.delete(rivi)
        self._rivien_idt.clear()

        kirjaukset = self.db.listaa(tyyppi=tyyppi, alku=alku, loppu=loppu, hakusana=hakusana)
        tulot = menot = 0
        for k in kirjaukset:
            on_kuitti = "📎" if k.kuitti else ""
            arvot = (
                k.paivamaara,
                "Tulo" if k.on_tulo else "Meno",
                k.kuvaus,
                k.vastapuoli,
                k.kategoria,
                alv.muotoile_euro(k.netto),
                f"{k.alv_kanta:g} %",
                alv.muotoile_euro(k.alv),
                alv.muotoile_euro(k.brutto),
                on_kuitti,
            )
            rivi_id = self.taulu.insert("", "end", values=arvot, tags=(k.tyyppi,))
            self._rivien_idt[rivi_id] = k.id
            if k.on_tulo:
                tulot += k.netto
            else:
                menot += k.netto

        self.summa_label.configure(
            text=(
                f"Kirjauksia: {len(kirjaukset)}    "
                f"Tulot (netto): {alv.muotoile_euro(tulot)}    "
                f"Menot (netto): {alv.muotoile_euro(menot)}    "
                f"Tulos: {alv.muotoile_euro(tulot - menot)}"
            )
        )

    # -- Toiminnot ------------------------------------------------------
    def _valittu_id(self) -> int | None:
        valinta = self.taulu.selection()
        if not valinta:
            return None
        return self._rivien_idt.get(valinta[0])

    def _muokkaa(self) -> None:
        kirjaus_id = self._valittu_id()
        if kirjaus_id is None:
            messagebox.showinfo("Muokkaa", "Valitse ensin kirjaus listasta.")
            return
        kirjaus = self.db.hae(kirjaus_id)
        if not kirjaus:
            return
        MuokkausIkkuna(self, self.db, kirjaus, self._muokkaus_valmis)

    def _muokkaus_valmis(self) -> None:
        self.paivita()
        if self.muutos_callback:
            self.muutos_callback()

    def _poista(self) -> None:
        kirjaus_id = self._valittu_id()
        if kirjaus_id is None:
            messagebox.showinfo("Poista", "Valitse ensin kirjaus listasta.")
            return
        if not messagebox.askyesno("Poista kirjaus", "Poistetaanko valittu kirjaus pysyvästi?"):
            return
        kirjaus = self.db.hae(kirjaus_id)
        if kirjaus and kirjaus.kuitti:
            kuitit.poista(kirjaus.kuitti)
        self.db.poista(kirjaus_id)
        self.paivita()
        if self.muutos_callback:
            self.muutos_callback()

    def _avaa_kuitti(self) -> None:
        kirjaus_id = self._valittu_id()
        if kirjaus_id is None:
            messagebox.showinfo("Kuitti", "Valitse ensin kirjaus listasta.")
            return
        kirjaus = self.db.hae(kirjaus_id)
        if not kirjaus or not kirjaus.kuitti:
            messagebox.showinfo("Kuitti", "Tähän kirjaukseen ei ole liitetty kuittia.")
            return
        if not kuitit.avaa(kirjaus.kuitti):
            messagebox.showerror("Kuitti", "Kuitin avaaminen ei onnistunut.")


class MuokkausIkkuna(ctk.CTkToplevel):
    """Erillinen ikkuna kirjauksen muokkaamiseen."""

    def __init__(self, master, tietokanta, kirjaus, valmis_callback):
        super().__init__(master)
        self.title(f"Muokkaa kirjausta #{kirjaus.id}")
        self.geometry("560x640")
        self.valmis_callback = valmis_callback

        def tallennettu():
            valmis_callback()
            self.destroy()

        lomake = KirjausLomake(self, tietokanta, onnistui_callback=tallennettu, muokattava=kirjaus)
        lomake.pack(fill="both", expand=True, padx=10, pady=10)

        # Nosta ikkuna eteen ja kohdista.
        self.after(100, self.lift)
        self.grab_set()
