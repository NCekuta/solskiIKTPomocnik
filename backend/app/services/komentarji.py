"""Poslovna pravila komentarjev pri prijavi (US-09).

Komentar dodajo prijavitelj, odgovorni skrbnik in administrator, dokler
prijava ni rešena. Komentarje vidi vsak, ki vidi prijavo (prijave.lahko_vidi).

Dodajanje zaklene vrstico prijave (SELECT ... FOR UPDATE, ADR-0006). Zaključek
in prerazporeditev prijave zakleneta isto vrstico, zato komentar, oddan med
zaključkom, počaka nanj in nato vidi stanje "resena".
"""

from ..cas import zdaj_utc
from ..db import transakcija
from ..napake import PoslovnaNapaka, Prepovedano
from ..repositories import komentarji as repo_komentarji
from ..repositories import prijave as repo_prijave

NAJVECJA_DOLZINA = 2000


def je_udelezenec(uporabnik, prijava):
    """Prijavitelj, odgovorni skrbnik ali administrator."""
    return (prijava["prijavitelj_id"] == uporabnik.id
            or prijava["skrbnik_id"] == uporabnik.id
            or uporabnik.je_administrator)


def lahko_komentira(uporabnik, prijava):
    """Ali uporabnik zdaj lahko doda komentar (za prikaz obrazca)."""
    return je_udelezenec(uporabnik, prijava) and prijava["status"] != "resena"


def dodaj(uporabnik, id_prijave, besedilo):
    """Doda komentar k prijavi in vrne njegov id."""
    besedilo = (besedilo or "").strip()
    if not besedilo:
        raise PoslovnaNapaka("Vnesi besedilo komentarja.")
    if len(besedilo) > NAJVECJA_DOLZINA:
        raise PoslovnaNapaka(f"Komentar je lahko dolg največ {NAJVECJA_DOLZINA} znakov.")

    with transakcija() as k:
        prijava = repo_prijave.zakleni(k, id_prijave)
        if prijava is None:
            raise PoslovnaNapaka("Prijava ne obstaja.")
        # Pravice pred stanjem: tuj uporabnik ne izve ničesar o stanju prijave.
        if not je_udelezenec(uporabnik, prijava):
            raise Prepovedano()
        if prijava["status"] == "resena":
            raise PoslovnaNapaka("Prijava je rešena, novih komentarjev ni mogoče dodati.")

        return repo_komentarji.ustvari(k, id_prijave, uporabnik.id, besedilo, zdaj_utc())
