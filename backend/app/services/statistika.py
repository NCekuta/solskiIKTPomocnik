"""Statistika uporabe opreme in težav za izbrano obdobje (US-12).

Obdobje sta vključujoči začetni in končni datum v lokalnem času. Baza hrani
UTC, zato se obdobje pretvori v polodprt interval UTC [zacetek, konec), kjer je
konec polnoč dneva po končnem datumu. Pretvorba upošteva poletni čas.

Statistika samo bere, zato zaklepanje ni potrebno.
"""

from datetime import date, datetime, time, timedelta

from ..cas import v_utc
from ..db import transakcija
from ..napake import PoslovnaNapaka, Prepovedano
from ..repositories import prijave as repo_prijave
from ..repositories import rezervacije as repo_rezervacije

# Omejitev vnosa: nesmiseln datum (npr. leto 1) bi pri pretvorbi v UTC povzročil napako.
NAJMANJSI_DATUM = date(2000, 1, 1)
NAJVECJI_DATUM = date(2100, 12, 31)


def privzeto_obdobje(danes):
    """Tekoči mesec: od 1. dne v mesecu do danes (oba vključena)."""
    return danes.replace(day=1), danes


def meje_utc(od, do):
    """Lokalna datuma (vključno) pretvori v UTC interval [zacetek, konec)."""
    zacetek = v_utc(datetime.combine(od, time()))
    konec = v_utc(datetime.combine(do + timedelta(days=1), time()))
    return zacetek, konec


def izracunaj(uporabnik, od, do):
    """Statistika za obdobje od–do. Dostopna IKT skrbniku in administratorju."""
    if not uporabnik.je_skrbnik:
        raise Prepovedano()
    if not (NAJMANJSI_DATUM <= od <= NAJVECJI_DATUM and NAJMANJSI_DATUM <= do <= NAJVECJI_DATUM):
        raise PoslovnaNapaka("Datum mora biti med letoma 2000 in 2100.")
    if od > do:
        raise PoslovnaNapaka("Začetni datum ne sme biti po končnem datumu.")

    zacetek, konec = meje_utc(od, do)
    with transakcija() as k:
        uporaba_opreme = repo_rezervacije.stevilo_po_opremi(k, zacetek, konec)
        stevilo_prijav = repo_prijave.stevilo_oddanih(k, zacetek, konec)
        tezave_po_opremi = repo_prijave.stevilo_po_opremi(k, zacetek, konec)
        tezave_po_ucilnicah = repo_prijave.stevilo_po_ucilnicah(k, zacetek, konec)
        resevanje = repo_prijave.cas_resevanja(k, zacetek, konec)

    # AVG vrne Decimal ali NULL (ni rešenih prijav → "Ni podatkov").
    povprecje = resevanje["povprecje"]
    return {
        "od": od,
        "do": do,
        "uporaba_opreme": uporaba_opreme,
        "stevilo_rezervacij": sum(vrstica["stevilo"] for vrstica in uporaba_opreme),
        "stevilo_prijav": stevilo_prijav,
        "tezave_po_opremi": tezave_po_opremi,
        "tezave_po_ucilnicah": tezave_po_ucilnicah,
        "stevilo_resenih": resevanje["stevilo"],
        "povprecje_sekund": None if povprecje is None else round(float(povprecje)),
    }


def oblikuj_trajanje(sekunde):
    """Trajanje v sekundah prikaže kot npr. »1 d 3 h 20 min« (zaokroženo na minute)."""
    minute = (int(sekunde) + 30) // 60
    if minute == 0:
        return "manj kot 1 min"
    dni, ostanek = divmod(minute, 24 * 60)
    ure, minute = divmod(ostanek, 60)
    deli = [f"{dni} d" if dni else "", f"{ure} h" if ure else "", f"{minute} min" if minute else ""]
    return " ".join(d for d in deli if d)
