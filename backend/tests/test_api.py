"""Testi JSON API-ja za MCP strežnik (ADR-0007, docs/specs/003-mcp-streznik, kriteriji M1–M3)."""

import pytest

from app.db import transakcija
from conftest import (preberi_prijavo, prijavi, spremeni_uporabnika, stevilo_vrstic, ustvari_opremo,
                      ustvari_prevzeto_prijavo, ustvari_prijavo, ustvari_ucilnico, ustvari_uporabnika)

KLJUC = "testni-kljuc-za-api"
AGENT = "agent@sola.si"


@pytest.fixture
def podatki(app):
    """Agentov račun (IKT skrbnik), učitelj s prijavo, učilnica in oprema; API vklopljen."""
    app.config.update(API_KLJUC=KLJUC, API_UPORABNIK=AGENT)
    id_ucitelja = ustvari_uporabnika("ucitelj@sola.si", "ucitelj", ime="Ana")
    id_ucilnice = ustvari_ucilnico("12", "Računalniška učilnica")
    id_opreme = ustvari_opremo("INV-1", "Projektor", ucilnica_id=id_ucilnice)
    return {
        "agent": ustvari_uporabnika(AGENT, "ikt_skrbnik", ime="Agent"),
        "ucitelj": id_ucitelja,
        "skrbnik": ustvari_uporabnika("skrbnik@sola.si", "ikt_skrbnik"),
        "ucilnica": id_ucilnice,
        "oprema": id_opreme,
        "nedelujoca": ustvari_opremo("INV-2", "Prenosnik", "nedelujoca", id_ucilnice),
        "prijava": ustvari_prijavo(id_ucitelja, oprema_id=id_opreme),
    }


def _glava(kljuc=KLJUC):
    return {"Authorization": f"Bearer {kljuc}"}


def _get(odjemalec, pot, **moznosti):
    return odjemalec.get(f"/api{pot}", headers=_glava(), **moznosti)


def _post(odjemalec, pot, telo=None, **moznosti):
    return odjemalec.post(f"/api{pot}", headers=_glava(), json=telo, **moznosti)


def _komentarji():
    with transakcija() as k:
        k.execute("SELECT * FROM komentar_prijave ORDER BY id")
        return k.fetchall()


# --- M1: avtentikacija s ključem ---------------------------------------------------------

@pytest.mark.parametrize("glave", [{}, {"Authorization": "Bearer napacen"}, {"Authorization": KLJUC},
                                   {"Authorization": f"Basic {KLJUC}"}],
                         ids=["brez-glave", "napacen-kljuc", "brez-bearer", "basic"])
def test_zahteva_brez_veljavnega_kljuca_dobi_401(odjemalec, podatki, glave):
    odgovor = odjemalec.get("/api/oprema", headers=glave)
    assert odgovor.status_code == 401
    assert "API ključ" in odgovor.get_json()["napaka"]


def test_izklopljen_api_zavrne_tudi_prazen_kljuc(app, odjemalec, podatki):
    app.config["API_KLJUC"] = ""
    assert odjemalec.get("/api/oprema", headers=_glava("")).status_code == 401
    assert odjemalec.get("/api/oprema", headers=_glava()).status_code == 401


def test_deaktiviran_agentov_racun_dobi_401(odjemalec, podatki):
    spremeni_uporabnika(podatki["agent"], aktiven=False)
    assert _get(odjemalec, "/oprema").status_code == 401


def test_neobstojec_agentov_racun_dobi_401(app, odjemalec, podatki):
    app.config["API_UPORABNIK"] = "ne-obstaja@sola.si"
    assert _get(odjemalec, "/oprema").status_code == 401


def test_seja_v_brskalniku_ne_odpre_api(odjemalec, podatki):
    ustvari_uporabnika("admin@sola.si", "administrator")
    prijavi(odjemalec, "admin@sola.si")
    assert odjemalec.get("/api/oprema").status_code == 401


def test_api_deluje_ob_vklopljeni_zasciti_csrf(app, odjemalec, podatki):
    app.config["WTF_CSRF_ENABLED"] = True
    odgovor = _post(odjemalec, f"/prijave/{podatki['prijava']}/prevzem")
    assert odgovor.status_code == 200
    # Obrazci v brskalniku so še vedno zaščiteni.
    assert odjemalec.post("/prijava", data={"email": AGENT, "geslo": "geslo1234"}).status_code == 400


# --- M2: pravice agentovega računa ------------------------------------------------------

def test_agent_kot_ucitelj_ne_more_prevzeti_prijave(odjemalec, podatki):
    spremeni_uporabnika(podatki["agent"], vloga="ucitelj")
    odgovor = _post(odjemalec, f"/prijave/{podatki['prijava']}/prevzem")
    assert odgovor.status_code == 403
    assert preberi_prijavo(podatki["prijava"])["status"] == "nova"


def test_agent_kot_ucitelj_ne_vidi_tuje_prijave_in_statistike(odjemalec, podatki):
    spremeni_uporabnika(podatki["agent"], vloga="ucitelj")
    assert _get(odjemalec, f"/prijave/{podatki['prijava']}").status_code == 403
    assert _get(odjemalec, "/statistika").status_code == 403
    assert _get(odjemalec, "/prijave").get_json() == []


def test_agent_ne_more_komentirati_prijave_drugega_skrbnika(odjemalec, podatki):
    tuja = ustvari_prevzeto_prijavo(podatki["ucitelj"], podatki["skrbnik"], podatki["ucilnica"])
    odgovor = _post(odjemalec, f"/prijave/{tuja}/komentarji", {"besedilo": "Pozdravljeni"})
    assert odgovor.status_code == 403
    assert _komentarji() == []


# --- M3: neveljaven vnos ------------------------------------------------------------------

@pytest.mark.parametrize("telo, sporocilo", [
    ({"opis": "Ne prižge se.", "oprema_id": 1}, "naslov"),
    ({"naslov": "   ", "opis": "Ne prižge se.", "oprema_id": 1}, "naslov"),
    ({"naslov": "x" * 151, "opis": "Ne prižge se.", "oprema_id": 1}, "največ 150"),
    ({"naslov": "Projektor", "opis": 5, "oprema_id": 1}, "opis"),
    ({"naslov": "Projektor", "opis": "Ne prižge se.", "oprema_id": "abc"}, "oprema_id"),
    ({"naslov": "Projektor", "opis": "Ne prižge se.", "oprema_id": 0}, "oprema_id"),
    ({"naslov": "Projektor", "opis": "Ne prižge se.", "oprema_id": True}, "oprema_id"),
    ({"naslov": "Projektor", "opis": "Ne prižge se."}, "Izberi opremo"),
    ({"naslov": "Projektor", "opis": "Ne prižge se.", "oprema_id": 999}, "ne obstaja"),
])
def test_neveljavna_prijava_je_zavrnjena_s_400(odjemalec, podatki, telo, sporocilo):
    odgovor = _post(odjemalec, "/prijave", telo)
    assert odgovor.status_code == 400
    assert sporocilo in odgovor.get_json()["napaka"]
    assert stevilo_vrstic("prijava_tezave") == 1


def test_telo_ki_ni_json_objekt_je_zavrnjeno(odjemalec, podatki):
    odgovor = odjemalec.post("/api/prijave", headers=_glava(), data="naslov=x")
    assert odgovor.status_code == 400
    assert _post(odjemalec, "/prijave", ["seznam"]).status_code == 400
    assert stevilo_vrstic("prijava_tezave") == 1


@pytest.mark.parametrize("besedilo", ["", "   ", "x" * 2001, 42])
def test_neveljaven_komentar_je_zavrnjen(odjemalec, podatki, besedilo):
    _post(odjemalec, f"/prijave/{podatki['prijava']}/prevzem")
    odgovor = _post(odjemalec, f"/prijave/{podatki['prijava']}/komentarji", {"besedilo": besedilo})
    assert odgovor.status_code == 400
    assert _komentarji() == []


@pytest.mark.parametrize("pot", ["/oprema?stanje=pokvarjena", "/prijave?status=zaprta", "/prijave?oprema_id=x",
                                 "/statistika?od=abc&do=2026-07-31", "/statistika?od=2026-07-01",
                                 "/statistika?od=2026-07-31&do=2026-07-01"])
def test_neveljaven_parameter_je_zavrnjen(odjemalec, podatki, pot):
    odgovor = _get(odjemalec, pot)
    assert odgovor.status_code == 400
    assert odgovor.get_json()["napaka"]


# --- Branje -----------------------------------------------------------------------------

def test_seznam_opreme_in_filter_po_stanju(odjemalec, podatki):
    vsa = _get(odjemalec, "/oprema").get_json()
    assert {o["inventarna_stevilka"] for o in vsa} == {"INV-1", "INV-2"}
    assert vsa[0]["ucilnica_oznaka"] == "12"
    nedelujoca = _get(odjemalec, "/oprema?stanje=nedelujoca").get_json()
    assert [o["inventarna_stevilka"] for o in nedelujoca] == ["INV-2"]


def test_seznam_ucilnic(odjemalec, podatki):
    assert [u["oznaka"] for u in _get(odjemalec, "/ucilnice").get_json()] == ["12"]


def test_seznam_prijav_s_filtri(odjemalec, podatki):
    druga = ustvari_prevzeto_prijavo(podatki["ucitelj"], podatki["skrbnik"], podatki["ucilnica"])
    assert {p["id"] for p in _get(odjemalec, "/prijave").get_json()} == {podatki["prijava"], druga}
    assert [p["id"] for p in _get(odjemalec, "/prijave?status=v_obravnavi").get_json()] == [druga]
    po_opremi = _get(odjemalec, f"/prijave?oprema_id={podatki['oprema']}&status=nova").get_json()
    assert [p["id"] for p in po_opremi] == [podatki["prijava"]]


def test_podrobnosti_prijave_s_komentarji_in_lokalnim_casom(odjemalec, podatki):
    _post(odjemalec, f"/prijave/{podatki['prijava']}/prevzem")
    _post(odjemalec, f"/prijave/{podatki['prijava']}/komentarji", {"besedilo": "Pridem ob 10h."})

    prijava = _get(odjemalec, f"/prijave/{podatki['prijava']}").get_json()
    assert prijava["status"] == "v_obravnavi"
    assert [k["besedilo"] for k in prijava["komentarji"]] == ["Pridem ob 10h."]
    assert prijava["komentarji"][0]["avtor_ime"] == "Agent"
    # Lokalni čas z zamikom, npr. 2026-12-04T10:15:00+01:00.
    assert prijava["ustvarjena_ob"][-6:] in ("+01:00", "+02:00")


def test_neobstojeca_prijava_vrne_404(odjemalec, podatki):
    odgovor = _get(odjemalec, "/prijave/999")
    assert odgovor.status_code == 404
    assert odgovor.get_json()["napaka"]


def test_statistika_za_obdobje_in_privzeto(odjemalec, podatki):
    s = _get(odjemalec, "/statistika?od=2026-07-01&do=2026-07-31").get_json()
    assert (s["od"], s["do"]) == ("2026-07-01", "2026-07-31")
    assert s["stevilo_prijav"] == 0
    assert s["povprecni_cas_resevanja"] is None

    privzeto = _get(odjemalec, "/statistika").get_json()
    assert privzeto["stevilo_prijav"] == 1
    assert privzeto["od"].endswith("-01")


# --- Pisanje ------------------------------------------------------------------------------

def test_agent_odda_prijavo(odjemalec, podatki):
    odgovor = _post(odjemalec, "/prijave", {"naslov": "  Projektor utripa ", "opis": "Slika utripa.",
                                            "oprema_id": podatki["oprema"], "ucilnica_id": podatki["ucilnica"]})
    assert odgovor.status_code == 201
    prijava = preberi_prijavo(odgovor.get_json()["id"])
    assert prijava["prijavitelj_id"] == podatki["agent"]
    assert prijava["naslov"] == "Projektor utripa"
    assert prijava["status"] == "nova"


def test_agent_prevzame_prijavo_samo_enkrat(odjemalec, podatki):
    odgovor = _post(odjemalec, f"/prijave/{podatki['prijava']}/prevzem")
    assert odgovor.status_code == 200
    prijava = preberi_prijavo(podatki["prijava"])
    assert (prijava["status"], prijava["skrbnik_id"]) == ("v_obravnavi", podatki["agent"])

    ponovno = _post(odjemalec, f"/prijave/{podatki['prijava']}/prevzem")
    assert ponovno.status_code == 400
    assert "že prevzel" in ponovno.get_json()["napaka"]


def test_odgovorni_agent_doda_komentar(odjemalec, podatki):
    _post(odjemalec, f"/prijave/{podatki['prijava']}/prevzem")
    odgovor = _post(odjemalec, f"/prijave/{podatki['prijava']}/komentarji", {"besedilo": " Pridem ob 10h. "})
    assert odgovor.status_code == 201
    [komentar] = _komentarji()
    assert (komentar["avtor_id"], komentar["besedilo"]) == (podatki["agent"], "Pridem ob 10h.")
