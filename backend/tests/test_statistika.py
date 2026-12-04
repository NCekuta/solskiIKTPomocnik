"""Testi statistike uporabe in težav (US-12, docs/specs/002-statistika)."""

import re
from datetime import date, datetime, timedelta

import pytest

from app.auth import Uporabnik
from app.cas import danes_lokalno, v_utc, zdaj_utc
from app.db import transakcija
from app.napake import PoslovnaNapaka, Prepovedano
from app.repositories import uporabniki as repo_uporabniki
from app.services import statistika as storitev
from conftest import prijavi, ustvari_opremo, ustvari_rezervacijo, ustvari_ucilnico, ustvari_uporabnika

JULIJ = (date(2026, 7, 1), date(2026, 7, 31))  # poletni čas, UTC+2
JANUAR = (date(2026, 1, 1), date(2026, 1, 31))  # zimski čas, UTC+1


def _utc(leto, mesec, dan, ura=0, minuta=0):
    """Lokalni čas (Europe/Ljubljana) kot naiven UTC, tako kot je zapisan v bazi."""
    return v_utc(datetime(leto, mesec, dan, ura, minuta))


def _uporabnik(id_u):
    with transakcija() as k:
        return Uporabnik(repo_uporabniki.najdi(k, id_u))


@pytest.fixture
def podatki(app):
    """Skrbnik, administrator, učitelj, dve učilnici in dva kosa opreme (po eden v vsaki učilnici)."""
    ucilnica_a = ustvari_ucilnico("12", "Računalniška učilnica")
    ucilnica_b = ustvari_ucilnico("21", "Fizika")
    return {
        "ucitelj": ustvari_uporabnika("ucitelj@sola.si", "ucitelj"),
        "skrbnik": ustvari_uporabnika("skrbnik@sola.si", "ikt_skrbnik"),
        "admin": ustvari_uporabnika("admin@sola.si", "administrator"),
        "ucilnica_a": ucilnica_a,
        "ucilnica_b": ucilnica_b,
        "projektor": ustvari_opremo("INV-1", "Projektor", ucilnica_id=ucilnica_a),
        "prenosnik": ustvari_opremo("INV-2", "Prenosnik", ucilnica_id=ucilnica_b),
    }


def _rezervacija(podatki, oprema, zacetek, preklicana=False):
    """Enourna rezervacija učitelja z začetkom ob podanem času (UTC)."""
    return ustvari_rezervacijo(podatki["ucitelj"], podatki[oprema], zacetek, zacetek + timedelta(hours=1),
                               preklicana=preklicana)


def _prijava(podatki, ustvarjena, oprema=None, ucilnica=None, status="nova", resena=None):
    """Prijava z izbranim časom oddaje; pri stanju 'resena' tudi s časom zaključka (vse v UTC)."""
    oprema_id = podatki[oprema] if oprema else None
    ucilnica_id = podatki[ucilnica] if ucilnica else None
    skrbnik_id = None if status == "nova" else podatki["skrbnik"]
    prevzeta = None if status == "nova" else ustvarjena
    resitev = "Popravljeno." if status == "resena" else None
    with transakcija() as k:
        k.execute(
            "INSERT INTO prijava_tezave (prijavitelj_id, oprema_id, ucilnica_id, naslov, opis, status,"
            " skrbnik_id, ustvarjena_ob, prevzeta_ob, resitev, resena_ob)"
            " VALUES (%s, %s, %s, 'Ne dela', 'Opis', %s, %s, %s, %s, %s, %s)",
            (podatki["ucitelj"], oprema_id, ucilnica_id, status, skrbnik_id, ustvarjena, prevzeta, resitev,
             resena),
        )
        return k.lastrowid


def _statistika(podatki, obdobje=JULIJ, kdo="skrbnik"):
    return storitev.izracunaj(_uporabnik(podatki[kdo]), *obdobje)


def _stran(odjemalec, poizvedba="od=2026-07-01&do=2026-07-31", email="skrbnik@sola.si"):
    prijavi(odjemalec, email)
    return odjemalec.get(f"/statistika?{poizvedba}" if poizvedba else "/statistika")


def _stevec(html, ime):
    """Vrednost števca na strani, npr. _stevec(html, "stevilo-prijav") == "2"."""
    return re.search(rf'id="{ime}">\s*(.*?)\s*<', html).group(1)


def _po_nazivu(vrstice, kljuc="naziv"):
    return {v[kljuc]: v["stevilo"] for v in vrstice}


# --- K1: dostop in obdobje ---------------------------------------------------------

@pytest.mark.parametrize("email", ["skrbnik@sola.si", "admin@sola.si"])
def test_skrbnik_in_administrator_vidita_statistiko(odjemalec, podatki, email):
    odgovor = _stran(odjemalec, email=email)
    html = odgovor.get_data(as_text=True)
    assert odgovor.status_code == 200
    assert "Obdobje 01. 07. 2026 – 31. 07. 2026" in html
    assert _stevec(html, "stevilo-rezervacij") == "0"


def test_ucitelj_ne_more_odpreti_statistike(odjemalec, podatki):
    assert _stran(odjemalec, email="ucitelj@sola.si").status_code == 403


def test_neprijavljen_je_preusmerjen_na_prijavo(odjemalec, podatki):
    odgovor = odjemalec.get("/statistika?od=2026-07-01&do=2026-07-31")
    assert odgovor.status_code == 302
    assert "/prijava" in odgovor.headers["Location"]


@pytest.mark.parametrize("email, vidi", [("skrbnik@sola.si", True), ("admin@sola.si", True),
                                         ("ucitelj@sola.si", False)])
def test_povezava_v_meniju_samo_za_skrbnika(odjemalec, podatki, email, vidi):
    prijavi(odjemalec, email)
    html = odjemalec.get("/").get_data(as_text=True)
    assert ('href="/statistika"' in html) is vidi


def test_obrnjen_interval_je_zavrnjen(odjemalec, podatki):
    html = _stran(odjemalec, "od=2026-07-31&do=2026-07-01").get_data(as_text=True)
    assert "Začetni datum ne sme biti po končnem datumu." in html
    assert 'id="stevilo-rezervacij"' not in html


def test_storitev_zavrne_obrnjen_interval(podatki):
    with pytest.raises(PoslovnaNapaka):
        _statistika(podatki, (date(2026, 7, 31), date(2026, 7, 1)))


def test_storitev_zavrne_ucitelja(podatki):
    with pytest.raises(Prepovedano):
        _statistika(podatki, kdo="ucitelj")


def test_enodnevno_obdobje_zajame_cel_dan(podatki):
    _rezervacija(podatki, "projektor", _utc(2026, 7, 10, 0, 0))
    _rezervacija(podatki, "projektor", _utc(2026, 7, 10, 23, 30))
    _rezervacija(podatki, "projektor", _utc(2026, 7, 11, 0, 0))
    assert _statistika(podatki, (date(2026, 7, 10), date(2026, 7, 10)))["stevilo_rezervacij"] == 2


# --- K2: uporaba opreme ---------------------------------------------------------

def test_steje_samo_aktivne_rezervacije_z_zacetkom_v_obdobju(podatki):
    _rezervacija(podatki, "projektor", _utc(2026, 7, 10, 9))
    _rezervacija(podatki, "projektor", _utc(2026, 7, 11, 9), preklicana=True)
    # Začne se pred obdobjem in konča v njem: ne šteje.
    _rezervacija(podatki, "projektor", _utc(2026, 6, 30, 23, 30))
    _rezervacija(podatki, "projektor", _utc(2026, 8, 1, 9))

    s = _statistika(podatki)
    assert _po_nazivu(s["uporaba_opreme"])["Projektor"] == 1
    assert s["stevilo_rezervacij"] == 1


def test_oprema_brez_rezervacij_je_prikazana_z_nic_in_na_koncu(podatki):
    _rezervacija(podatki, "prenosnik", _utc(2026, 7, 10, 9))
    _rezervacija(podatki, "prenosnik", _utc(2026, 7, 11, 9))

    vrstice = _statistika(podatki)["uporaba_opreme"]
    assert [(v["naziv"], v["stevilo"]) for v in vrstice] == [("Prenosnik", 2), ("Projektor", 0)]


def test_stran_prikaze_uporabo_opreme(odjemalec, podatki):
    _rezervacija(podatki, "projektor", _utc(2026, 7, 10, 9))
    html = _stran(odjemalec).get_data(as_text=True)
    assert _stevec(html, "stevilo-rezervacij") == "1"
    assert "INV-1" in html and "INV-2" in html


# --- K3: težave po opremi in učilnicah ---------------------------------------------

def test_prijava_z_opremo_in_ucilnico_steje_v_obeh_razclenitvah_in_skupaj_enkrat(podatki):
    _prijava(podatki, _utc(2026, 7, 5, 10), oprema="projektor", ucilnica="ucilnica_a")

    s = _statistika(podatki)
    assert _po_nazivu(s["tezave_po_opremi"]) == {"Projektor": 1}
    assert _po_nazivu(s["tezave_po_ucilnicah"], "oznaka") == {"12": 1}
    assert s["stevilo_prijav"] == 1


def test_steje_ucilnica_iz_prijave_ne_ucilnica_opreme(podatki):
    # Projektor je v učilnici 12, prijava pa je zapisana na učilnico 21.
    _prijava(podatki, _utc(2026, 7, 5, 10), oprema="projektor", ucilnica="ucilnica_b")
    # Prijava samo na opremo ne šteje pri nobeni učilnici.
    _prijava(podatki, _utc(2026, 7, 6, 10), oprema="projektor")
    # Prijava samo na učilnico ne šteje pri opremi.
    _prijava(podatki, _utc(2026, 7, 7, 10), ucilnica="ucilnica_b")

    s = _statistika(podatki)
    assert _po_nazivu(s["tezave_po_opremi"]) == {"Projektor": 2}
    assert _po_nazivu(s["tezave_po_ucilnicah"], "oznaka") == {"21": 2}
    assert s["stevilo_prijav"] == 3


def test_razclenitev_je_urejena_po_stevilu(podatki):
    _prijava(podatki, _utc(2026, 7, 5, 10), oprema="projektor")
    _prijava(podatki, _utc(2026, 7, 6, 10), oprema="prenosnik")
    _prijava(podatki, _utc(2026, 7, 7, 10), oprema="prenosnik")

    vrstice = _statistika(podatki)["tezave_po_opremi"]
    assert [(v["naziv"], v["stevilo"]) for v in vrstice] == [("Prenosnik", 2), ("Projektor", 1)]


def test_prijava_oddana_zunaj_obdobja_ne_steje(podatki):
    _prijava(podatki, _utc(2026, 6, 30, 12), oprema="projektor", ucilnica="ucilnica_a")
    _prijava(podatki, _utc(2026, 8, 1, 12), oprema="projektor", ucilnica="ucilnica_a")

    s = _statistika(podatki)
    assert s["stevilo_prijav"] == 0
    assert s["tezave_po_opremi"] == [] and s["tezave_po_ucilnicah"] == []


# --- K4: povprečni čas reševanja ---------------------------------------------------

def test_povprecni_cas_resevanja_iz_resenih_prijav(odjemalec, podatki):
    _prijava(podatki, _utc(2026, 7, 5, 10), ucilnica="ucilnica_a", status="resena", resena=_utc(2026, 7, 5, 11))
    _prijava(podatki, _utc(2026, 7, 6, 10), ucilnica="ucilnica_a", status="resena", resena=_utc(2026, 7, 6, 13))

    s = _statistika(podatki)
    assert s["stevilo_resenih"] == 2
    assert s["povprecje_sekund"] == 2 * 3600

    html = _stran(odjemalec).get_data(as_text=True)
    assert _stevec(html, "povprecni-cas") == "2 h"
    assert "iz 2 rešenih prijav" in html


def test_prijava_oddana_pred_obdobjem_in_resena_v_njem_steje(podatki):
    _prijava(podatki, _utc(2026, 6, 30, 12), ucilnica="ucilnica_a", status="resena", resena=_utc(2026, 7, 1, 12))

    s = _statistika(podatki)
    assert s["stevilo_resenih"] == 1
    assert s["povprecje_sekund"] == 24 * 3600
    # Oddana je bila pred obdobjem, zato ni med prijavami obdobja.
    assert s["stevilo_prijav"] == 0


def test_odprte_in_kasneje_resene_prijave_niso_v_povprecju(podatki):
    _prijava(podatki, _utc(2026, 7, 5, 10), ucilnica="ucilnica_a", status="nova")
    _prijava(podatki, _utc(2026, 7, 6, 10), ucilnica="ucilnica_a", status="v_obravnavi")
    _prijava(podatki, _utc(2026, 7, 7, 10), ucilnica="ucilnica_a", status="resena", resena=_utc(2026, 8, 1, 10))

    s = _statistika(podatki)
    assert s["stevilo_resenih"] == 0
    assert s["povprecje_sekund"] is None
    assert s["stevilo_prijav"] == 3


# --- K5: ni podatkov -------------------------------------------------------------

def test_brez_podatkov_so_stevci_nic_in_ni_podatkov(odjemalec, podatki):
    html = _stran(odjemalec).get_data(as_text=True)
    assert _stevec(html, "stevilo-rezervacij") == "0"
    assert _stevec(html, "stevilo-prijav") == "0"
    assert _stevec(html, "stevilo-resenih") == "0"
    assert _stevec(html, "povprecni-cas") == "Ni podatkov"
    assert html.count("Ni prijav v izbranem obdobju.") == 2


# --- K6: meje obdobja in vnos datuma --------------------------------------------------

@pytest.mark.parametrize("obdobje", [JULIJ, JANUAR], ids=["poletni-cas", "zimski-cas"])
def test_meje_obdobja_upostevajo_lokalni_cas(podatki, obdobje):
    od, do = obdobje
    pred = datetime.combine(od, datetime.min.time()) - timedelta(minutes=1)
    prvi = datetime.combine(od, datetime.min.time())
    zadnji = datetime.combine(do, datetime.min.time()).replace(hour=23, minute=59)
    po = datetime.combine(do + timedelta(days=1), datetime.min.time())
    for lokalni in (pred, prvi, zadnji, po):
        _rezervacija(podatki, "projektor", v_utc(lokalni))
        _prijava(podatki, v_utc(lokalni), oprema="projektor")

    s = _statistika(podatki, obdobje)
    assert s["stevilo_rezervacij"] == 2
    assert s["stevilo_prijav"] == 2


def test_meje_utc_ob_prehodu_na_poletni_cas():
    # 29. 3. 2026 se ura premakne naprej: dan se začne v UTC+1 in konča v UTC+2.
    zacetek, konec = storitev.meje_utc(date(2026, 3, 29), date(2026, 3, 29))
    assert zacetek == datetime(2026, 3, 28, 23, 0)
    assert konec == datetime(2026, 3, 29, 22, 0)


@pytest.mark.parametrize("poizvedba, sporocilo", [
    ("od=abc&do=2026-07-31", "Neveljaven datum."),
    ("od=2026-07-01&do=2026-02-30", "Neveljaven datum."),
    ("od=&do=2026-07-31", "Vnesi začetni datum."),
    ("od=2026-07-01", "Vnesi končni datum."),
    ("od=0001-01-01&do=2026-07-31", "Datum mora biti med letoma 2000 in 2100."),
    ("od=2026-07-01&do=2101-01-01", "Datum mora biti med letoma 2000 in 2100."),
])
def test_neveljaven_datum_je_zavrnjen(odjemalec, podatki, poizvedba, sporocilo):
    odgovor = _stran(odjemalec, poizvedba)
    html = odgovor.get_data(as_text=True)
    assert odgovor.status_code == 200
    assert sporocilo in html
    assert 'id="stevilo-rezervacij"' not in html


def test_prazen_datum_nima_podvojenega_sporocila(odjemalec, podatki):
    html = _stran(odjemalec, "od=&do=2026-07-31").get_data(as_text=True)
    assert "Neveljaven datum." not in html
    assert "Not a valid" not in html


def test_brez_parametrov_je_privzeto_tekoci_mesec(odjemalec, podatki):
    _rezervacija(podatki, "projektor", zdaj_utc().replace(microsecond=0))
    danes = danes_lokalno()

    html = _stran(odjemalec, poizvedba=None).get_data(as_text=True)
    assert f"Obdobje {danes.replace(day=1):%d. %m. %Y} – {danes:%d. %m. %Y}" in html
    assert _stevec(html, "stevilo-rezervacij") == "1"


# --- Prikaz trajanja (brez baze) ----------------------------------------------------

@pytest.mark.parametrize("sekunde, besedilo", [
    (0, "manj kot 1 min"),
    (29, "manj kot 1 min"),
    (30, "1 min"),
    (45 * 60, "45 min"),
    (3600, "1 h"),
    (2 * 3600 + 20 * 60, "2 h 20 min"),
    (86400, "1 d"),
    (86400 + 3 * 3600 + 20 * 60, "1 d 3 h 20 min"),
])
def test_oblikuj_trajanje(sekunde, besedilo):
    assert storitev.oblikuj_trajanje(sekunde) == besedilo


def test_privzeto_obdobje_je_tekoci_mesec():
    assert storitev.privzeto_obdobje(date(2026, 12, 4)) == (date(2026, 12, 1), date(2026, 12, 4))
