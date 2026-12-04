"""Testi komentarjev pri prijavi (US-09, docs/specs/001-komentarji-pri-prijavi)."""

import threading
from datetime import timedelta

import mysql.connector
import pytest

from app.auth import Uporabnik
from app.cas import zdaj_utc
from app.db import transakcija
from app.napake import PoslovnaNapaka, Prepovedano
from app.repositories import uporabniki as repo_uporabniki
from app.services import komentarji as storitev
from app.services import prijave as storitev_prijav
from conftest import (TESTNA_BAZA, prijavi, stevilo_vrstic, ustvari_prevzeto_prijavo, ustvari_prijavo,
                      ustvari_ucilnico, ustvari_uporabnika)


def _uporabnik(id_u):
    with transakcija() as k:
        return Uporabnik(repo_uporabniki.najdi(k, id_u))


@pytest.fixture
def podatki(app):
    """Udeleženci prijave v obravnavi in uporabniki, ki z njo nimajo opravka."""
    id_ucitelja = ustvari_uporabnika("ucitelj@sola.si", "ucitelj", ime="Ana")
    id_skrbnika = ustvari_uporabnika("skrbnik@sola.si", "ikt_skrbnik", ime="Sara")
    return {
        "ucitelj": id_ucitelja,
        "ucitelj2": ustvari_uporabnika("ucitelj2@sola.si", "ucitelj"),
        "skrbnik": id_skrbnika,
        "skrbnik2": ustvari_uporabnika("skrbnik2@sola.si", "ikt_skrbnik"),
        "admin": ustvari_uporabnika("admin@sola.si", "administrator", ime="Ado"),
        "prijava": ustvari_prevzeto_prijavo(id_ucitelja, id_skrbnika, ustvari_ucilnico("12")),
    }


def _komentiraj(odjemalec, id_prijave, besedilo="Še vedno ne dela.", **moznosti):
    return odjemalec.post(f"/prijave/{id_prijave}/komentarji", data={"besedilo": besedilo}, **moznosti)


def _stran(odjemalec, id_prijave, besedilo="Še vedno ne dela."):
    """Odda komentar in vrne stran, na katero je uporabnik preusmerjen."""
    return _komentiraj(odjemalec, id_prijave, besedilo, follow_redirects=True).get_data(as_text=True)


def _komentarji():
    with transakcija() as k:
        k.execute("SELECT * FROM komentar_prijave ORDER BY id")
        return k.fetchall()


def _zakljuci(podatki):
    storitev_prijav.zakljuci(_uporabnik(podatki["skrbnik"]), podatki["prijava"], "Zamenjan kabel.")


# --- K1: kdo sme dodati komentar ---------------------------------------------------

@pytest.mark.parametrize("email, vloga", [
    ("ucitelj@sola.si", "ucitelj"),      # prijavitelj
    ("skrbnik@sola.si", "skrbnik"),      # odgovorni skrbnik
    ("admin@sola.si", "admin"),          # administrator
])
def test_udelezenec_doda_komentar(odjemalec, podatki, email, vloga):
    prijavi(odjemalec, email)
    odgovor = _komentiraj(odjemalec, podatki["prijava"])
    assert odgovor.status_code == 302
    assert odgovor.headers["Location"].endswith(f"/prijave/{podatki['prijava']}#komentarji")
    assert "Komentar je dodan" in odjemalec.get(odgovor.headers["Location"]).get_data(as_text=True)
    komentarji = _komentarji()
    assert len(komentarji) == 1
    assert komentarji[0]["avtor_id"] == podatki[vloga]


def test_administrator_komentira_novo_prijavo_brez_skrbnika(odjemalec, podatki):
    id_nove = ustvari_prijavo(podatki["ucitelj"], ucilnica_id=ustvari_ucilnico("13"))
    prijavi(odjemalec, "admin@sola.si")
    assert "Komentar je dodan" in _stran(odjemalec, id_nove)
    assert stevilo_vrstic("komentar_prijave") == 1


@pytest.mark.parametrize("email", ["ucitelj2@sola.si", "skrbnik2@sola.si"])
def test_neudelezenec_ne_more_komentirati(odjemalec, podatki, email):
    """Drug učitelj in skrbnik, ki prijave ne obravnava: 403 tudi pri neposredni zahtevi."""
    prijavi(odjemalec, email)
    assert _komentiraj(odjemalec, podatki["prijava"]).status_code == 403
    assert stevilo_vrstic("komentar_prijave") == 0


def test_prejsnji_skrbnik_po_prerazporeditvi_ne_more_komentirati(odjemalec, podatki):
    storitev_prijav.prerazporedi(_uporabnik(podatki["admin"]), podatki["prijava"], podatki["skrbnik2"])
    prijavi(odjemalec, "skrbnik@sola.si")
    assert _komentiraj(odjemalec, podatki["prijava"]).status_code == 403
    odjemalec.post("/odjava")
    prijavi(odjemalec, "skrbnik2@sola.si")
    assert "Komentar je dodan" in _stran(odjemalec, podatki["prijava"])


def test_storitev_zavrne_neudelezenca(podatki):
    with pytest.raises(Prepovedano):
        storitev.dodaj(_uporabnik(podatki["ucitelj2"]), podatki["prijava"], "Mimo poti")
    assert stevilo_vrstic("komentar_prijave") == 0


# --- K2: shranjeni podatki in prazno besedilo ---------------------------------------

def test_komentar_je_shranjen_z_avtorjem_casom_in_obrezanim_besedilom(odjemalec, podatki):
    prijavi(odjemalec, "ucitelj@sola.si")
    pred = zdaj_utc().replace(microsecond=0)
    _komentiraj(odjemalec, podatki["prijava"], "  Lučka utripa rdeče.  ")
    k = _komentarji()[0]
    assert k["prijava_id"] == podatki["prijava"]
    assert k["avtor_id"] == podatki["ucitelj"]
    assert k["besedilo"] == "Lučka utripa rdeče."
    assert pred <= k["ustvarjen_ob"] <= zdaj_utc() + timedelta(seconds=1)


@pytest.mark.parametrize("besedilo", ["", "   ", "\n\t "])
def test_prazen_komentar_je_zavrnjen(odjemalec, podatki, besedilo):
    prijavi(odjemalec, "ucitelj@sola.si")
    assert "Vnesi besedilo komentarja" in _stran(odjemalec, podatki["prijava"], besedilo)
    assert stevilo_vrstic("komentar_prijave") == 0


def test_storitev_zavrne_prazno_besedilo(podatki):
    with pytest.raises(PoslovnaNapaka):
        storitev.dodaj(_uporabnik(podatki["ucitelj"]), podatki["prijava"], "   ")
    assert stevilo_vrstic("komentar_prijave") == 0


# --- K3: prikaz in vrstni red ----------------------------------------------------------

def test_komentarji_so_prikazani_od_najstarejsega(odjemalec, podatki):
    for avtor, besedilo in [("ucitelj", "Prvi komentar"), ("skrbnik", "Drugi komentar"), ("admin", "Tretji komentar")]:
        storitev.dodaj(_uporabnik(podatki[avtor]), podatki["prijava"], besedilo)
    prijavi(odjemalec, "ucitelj@sola.si")
    stran = odjemalec.get(f"/prijave/{podatki['prijava']}").get_data(as_text=True)
    polozaji = [stran.index(b) for b in ("Prvi komentar", "Drugi komentar", "Tretji komentar")]
    assert polozaji == sorted(polozaji)
    assert "Ana Testni" in stran and "Sara Testni" in stran


def test_brez_komentarjev_je_prikazano_obvestilo(odjemalec, podatki):
    prijavi(odjemalec, "ucitelj@sola.si")
    stran = odjemalec.get(f"/prijave/{podatki['prijava']}").get_data(as_text=True)
    assert "Ni komentarjev." in stran
    assert "Dodaj komentar" in stran


def test_drug_skrbnik_vidi_komentarje_brez_obrazca(odjemalec, podatki):
    storitev.dodaj(_uporabnik(podatki["ucitelj"]), podatki["prijava"], "Viden komentar")
    prijavi(odjemalec, "skrbnik2@sola.si")
    stran = odjemalec.get(f"/prijave/{podatki['prijava']}").get_data(as_text=True)
    assert "Viden komentar" in stran
    assert "Dodaj komentar" not in stran


def test_drug_ucitelj_ne_vidi_komentarjev(odjemalec, podatki):
    storitev.dodaj(_uporabnik(podatki["ucitelj"]), podatki["prijava"], "Skrit komentar")
    prijavi(odjemalec, "ucitelj2@sola.si")
    odgovor = odjemalec.get(f"/prijave/{podatki['prijava']}")
    assert odgovor.status_code == 403
    assert "Skrit komentar" not in odgovor.get_data(as_text=True)


# --- K4: rešena prijava -------------------------------------------------------------------

def test_resena_prijava_komentarji_berljivi_brez_obrazca(odjemalec, podatki):
    storitev.dodaj(_uporabnik(podatki["ucitelj"]), podatki["prijava"], "Pred zaključkom")
    _zakljuci(podatki)
    prijavi(odjemalec, "ucitelj@sola.si")
    stran = odjemalec.get(f"/prijave/{podatki['prijava']}").get_data(as_text=True)
    assert "Pred zaključkom" in stran
    assert "Dodaj komentar" not in stran
    assert "novih komentarjev ni mogoče dodati" in stran


@pytest.mark.parametrize("email", ["ucitelj@sola.si", "skrbnik@sola.si", "admin@sola.si"])
def test_resena_prijava_neposreden_komentar_zavrnjen(odjemalec, podatki, email):
    _zakljuci(podatki)
    prijavi(odjemalec, email)
    assert "novih komentarjev ni mogoče dodati" in _stran(odjemalec, podatki["prijava"])
    assert stevilo_vrstic("komentar_prijave") == 0


def test_resena_prijava_neudelezenec_dobi_403(odjemalec, podatki):
    """Pravice se preverijo pred stanjem: tuj uporabnik ne izve, da je prijava rešena."""
    _zakljuci(podatki)
    prijavi(odjemalec, "ucitelj2@sola.si")
    assert _komentiraj(odjemalec, podatki["prijava"]).status_code == 403


# --- K5: dolžina -------------------------------------------------------------------------

def test_komentar_z_2000_znaki_je_sprejet(odjemalec, podatki):
    prijavi(odjemalec, "ucitelj@sola.si")
    assert "Komentar je dodan" in _stran(odjemalec, podatki["prijava"], "a" * 2000)
    assert len(_komentarji()[0]["besedilo"]) == 2000


def test_komentar_z_2001_znaki_je_zavrnjen(odjemalec, podatki):
    prijavi(odjemalec, "ucitelj@sola.si")
    assert "največ 2000 znakov" in _stran(odjemalec, podatki["prijava"], "a" * 2001)
    assert stevilo_vrstic("komentar_prijave") == 0


def test_storitev_zavrne_predolg_komentar(podatki):
    """Pravilo velja tudi mimo obrazca."""
    with pytest.raises(PoslovnaNapaka):
        storitev.dodaj(_uporabnik(podatki["ucitelj"]), podatki["prijava"], "a" * 2001)
    assert stevilo_vrstic("komentar_prijave") == 0


# --- K6: neobstoječa prijava in neprijavljen uporabnik --------------------------------------

def test_komentar_k_neobstojeci_prijavi_vrne_404(odjemalec, podatki):
    prijavi(odjemalec, "admin@sola.si")
    assert _komentiraj(odjemalec, 999999, follow_redirects=True).status_code == 404
    assert stevilo_vrstic("komentar_prijave") == 0


def test_neprijavljen_je_preusmerjen_na_prijavo(odjemalec, podatki):
    odgovor = _komentiraj(odjemalec, podatki["prijava"])
    assert odgovor.status_code == 302
    assert "/prijava" in odgovor.headers["Location"]
    assert stevilo_vrstic("komentar_prijave") == 0


# --- K7: sočasen zaključek --------------------------------------------------------------------

def test_komentar_med_zakljuckom_pocaka_in_je_zavrnjen(app, nastavitve_baze, podatki):
    """Ločena povezava zaključi prijavo, a transakcije še ne potrdi. Komentar mora počakati na zaklep
    vrstice prijave (FOR UPDATE) in po potrditvi zaključka videti stanje 'resena'. Brez zaklepanja bi
    prebral staro stanje 'v_obravnavi' in komentar shranil."""
    druga = mysql.connector.connect(
        host=nastavitve_baze["DB_HOST"], port=nastavitve_baze["DB_PORT"], user=nastavitve_baze["DB_USER"],
        password=nastavitve_baze["DB_PASSWORD"], database=TESTNA_BAZA, autocommit=False,
    )
    rezultat = []
    prijavitelj = _uporabnik(podatki["ucitelj"])

    def komentiraj():
        with app.app_context():
            try:
                storitev.dodaj(prijavitelj, podatki["prijava"], "Sočasni komentar")
                rezultat.append("shranjen")
            except PoslovnaNapaka as e:
                rezultat.append(e.sporocilo)

    try:
        kazalec = druga.cursor()
        kazalec.execute(
            "UPDATE prijava_tezave SET status = 'resena', resitev = 'Rešeno', resena_ob = UTC_TIMESTAMP()"
            " WHERE id = %s AND status = 'v_obravnavi'",
            (podatki["prijava"],),
        )
        nit = threading.Thread(target=komentiraj)
        nit.start()
        nit.join(timeout=1)
        assert nit.is_alive(), "komentar bi moral čakati na zaklep prijave"
        druga.commit()
        nit.join(timeout=30)
    finally:
        druga.close()

    assert len(rezultat) == 1 and "rešena" in rezultat[0]
    assert stevilo_vrstic("komentar_prijave") == 0


# --- Zahteva 8: varen prikaz besedila ---------------------------------------------------------

def test_html_v_komentarju_je_prikazan_kot_besedilo(odjemalec, podatki):
    prijavi(odjemalec, "ucitelj@sola.si")
    stran = _stran(odjemalec, podatki["prijava"], "<script>alert(1)</script>\nDruga vrstica")
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in stran
    assert "<script>alert(1)" not in stran
    assert "\nDruga vrstica" in stran
