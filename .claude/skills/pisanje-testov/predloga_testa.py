"""Testi <opis področja> (US-XX).

Predloga za nov testni modul. Kopiraj v backend/tests/test_<podrocje>.py
in zamenjaj oznake <...> v nizih ter VELIKE_CRKE v imenih testov.
"""

import pytest

from conftest import prijavi, stevilo_vrstic, ustvari_prijavo, ustvari_ucilnico, ustvari_uporabnika


@pytest.fixture
def podatki(app):
    """Uporabniki vseh vlog in en objekt, nad katerim se izvaja dejanje."""
    id_ucitelja = ustvari_uporabnika("ucitelj@sola.si", "ucitelj")
    return {
        "ucitelj": id_ucitelja,
        "ucitelj2": ustvari_uporabnika("ucitelj2@sola.si", "ucitelj"),
        "skrbnik": ustvari_uporabnika("skrbnik@sola.si", "ikt_skrbnik"),
        "admin": ustvari_uporabnika("admin@sola.si", "administrator"),
        "prijava": ustvari_prijavo(id_ucitelja, ucilnica_id=ustvari_ucilnico("12")),
    }


def _izvedi(odjemalec, id_objekta, **vnos):
    """Pošlje obrazec dejanja in vrne besedilo strani po preusmeritvi."""
    vrednosti = {"<polje>": "<veljavna vrednost>"}
    vrednosti.update(vnos)
    return odjemalec.post(f"/<pot>/{id_objekta}/<dejanje>", data=vrednosti,
                          follow_redirects=True).get_data(as_text=True)


# --- Uspeh (sprejemni kriterij 1) -------------------------------------------------

def test_VLOGA_DEJANJE_uspe(odjemalec, podatki):
    prijavi(odjemalec, "ucitelj@sola.si")
    stran = _izvedi(odjemalec, podatki["prijava"])
    assert "<sporočilo o uspehu>" in stran
    assert stevilo_vrstic("<tabela>") == 1


# --- Pravice (sprejemni kriterij 2) -----------------------------------------------

def test_TUJA_VLOGA_ne_more_DEJANJE(odjemalec, podatki):
    prijavi(odjemalec, "ucitelj2@sola.si")
    odgovor = odjemalec.post(f"/<pot>/{podatki['prijava']}/<dejanje>", data={"<polje>": "x"})
    assert odgovor.status_code == 403
    assert stevilo_vrstic("<tabela>") == 0


def test_neprijavljen_je_preusmerjen_na_prijavo(odjemalec, podatki):
    odgovor = odjemalec.post(f"/<pot>/{podatki['prijava']}/<dejanje>", data={"<polje>": "x"})
    assert odgovor.status_code == 302
    assert "/prijava" in odgovor.headers["Location"]


# --- Zavrnjen vnos ------------------------------------------------------------------

@pytest.mark.parametrize("vrednost", ["", "   "])
def test_prazen_vnos_je_zavrnjen(odjemalec, podatki, vrednost):
    prijavi(odjemalec, "ucitelj@sola.si")
    stran = _izvedi(odjemalec, podatki["prijava"], **{"<polje>": vrednost})
    assert "<sporočilo napake>" in stran
    assert stevilo_vrstic("<tabela>") == 0


def test_neobstojec_objekt_vrne_404(odjemalec, podatki):
    prijavi(odjemalec, "admin@sola.si")
    odgovor = odjemalec.post("/<pot>/999999/<dejanje>", data={"<polje>": "x"})
    assert odgovor.status_code == 404
