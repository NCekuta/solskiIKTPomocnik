"""Testi MCP strežnika (docs/specs/003-mcp-streznik, kriterij M4): orodja, viri, validacija, napake.

Backend nadomesti lažni HTTP transport (httpx2.MockTransport), ki zapiše prejete zahteve.
"""

import asyncio
import json

import httpx2
import pytest
from mcp.server.mcpserver.exceptions import ToolError
from odjemalec import OdjemalecApi
from streznik import ustvari_streznik

KLJUC = "testni-kljuc"
BRALNA = {"seznam_opreme", "seznam_prijav", "podrobnosti_prijave", "statistika"}
PISALNA = {"oddaj_prijavo", "prevzemi_prijavo", "dodaj_komentar"}


class LazniBackend:
    """Odgovori na zahteve po vnaprej podanem slovarju {(metoda, pot): (koda, json)}."""

    def __init__(self, odgovori=None):
        self.odgovori = odgovori or {}
        self.zahteve = []

    def __call__(self, zahteva):
        self.zahteve.append(zahteva)
        koda, telo = self.odgovori.get((zahteva.method, zahteva.url.path), (200, {"ok": True}))
        return httpx2.Response(koda, json=telo)


def _streznik(backend, kljuc=KLJUC):
    return ustvari_streznik(OdjemalecApi("http://backend.test", kljuc, transport=httpx2.MockTransport(backend)))


def _poklici(streznik, orodje, argumenti=None):
    return asyncio.run(streznik.call_tool(orodje, argumenti or {}))


def _vsebina(rezultat):
    return json.loads(rezultat.content[0].text)


# --- Orodja in viri -----------------------------------------------------------------

def test_streznik_ima_bralna_in_pisalna_orodja_z_opisi():
    orodja = asyncio.run(_streznik(LazniBackend()).list_tools())
    po_imenu = {o.name: o for o in orodja}
    assert set(po_imenu) == BRALNA | PISALNA
    for orodje in orodja:
        assert orodje.description
        assert orodje.annotations.read_only_hint is (orodje.name in BRALNA)


def test_shema_argumentov_vsebuje_omejitve():
    orodja = {o.name: o for o in asyncio.run(_streznik(LazniBackend()).list_tools())}
    lastnosti = orodja["oddaj_prijavo"].input_schema["properties"]
    assert lastnosti["naslov"]["maxLength"] == 150
    assert orodja["oddaj_prijavo"].input_schema["required"] == ["naslov", "opis"]
    assert orodja["dodaj_komentar"].input_schema["properties"]["besedilo"]["maxLength"] == 2000
    assert orodja["prevzemi_prijavo"].input_schema["properties"]["id_prijave"]["minimum"] == 1


def test_viri_podatkovni_model_in_ucilnice():
    backend = LazniBackend({("GET", "/api/ucilnice"): (200, [{"id": 1, "oznaka": "12"}])})
    streznik = _streznik(backend)
    viri = {str(v.uri) for v in asyncio.run(streznik.list_resources())}
    assert viri == {"ikt://podatkovni-model", "ikt://ucilnice"}

    [model] = asyncio.run(streznik.read_resource("ikt://podatkovni-model"))
    assert "Stanja prijave" in model.content
    [ucilnice] = asyncio.run(streznik.read_resource("ikt://ucilnice"))
    assert json.loads(ucilnice.content) == [{"id": 1, "oznaka": "12"}]


# --- Klici API-ja ---------------------------------------------------------------------

def test_orodje_poslje_kljuc_in_parametre():
    backend = LazniBackend({("GET", "/api/prijave"): (200, [{"id": 7}])})
    rezultat = _poklici(_streznik(backend), "seznam_prijav", {"status": "nova", "oprema_id": 3})

    assert rezultat.structured_content == {"result": [{"id": 7}]}
    [zahteva] = backend.zahteve
    assert zahteva.headers["Authorization"] == f"Bearer {KLJUC}"
    assert dict(zahteva.url.params) == {"status": "nova", "oprema_id": "3"}


def test_oddaj_prijavo_poslje_ocisceno_telo():
    backend = LazniBackend({("POST", "/api/prijave"): (201, {"id": 5})})
    rezultat = _poklici(_streznik(backend), "oddaj_prijavo",
                        {"naslov": "  Projektor ", "opis": "Ne prižge se.", "oprema_id": 2})
    assert _vsebina(rezultat) == {"id": 5}
    assert json.loads(backend.zahteve[0].content) == {"naslov": "Projektor", "opis": "Ne prižge se.",
                                                      "oprema_id": 2, "ucilnica_id": None}


def test_statistika_poslje_datuma_v_obliki_iso():
    backend = LazniBackend()
    _poklici(_streznik(backend), "statistika", {"od": "2026-11-01", "do": "2026-11-30"})
    assert dict(backend.zahteve[0].url.params) == {"od": "2026-11-01", "do": "2026-11-30"}


# --- Validacija vhodnih podatkov (pred klicem API-ja) ----------------------------------------

@pytest.mark.parametrize("orodje, argumenti", [
    ("seznam_opreme", {"stanje": "pokvarjena"}),
    ("seznam_prijav", {"status": "zaprta"}),
    ("podrobnosti_prijave", {"id_prijave": 0}),
    ("podrobnosti_prijave", {}),
    ("statistika", {"od": "1. 11. 2026", "do": "2026-11-30"}),
    ("statistika", {"od": "2026-11-01"}),
    ("statistika", {"od": "2026-11-30", "do": "2026-11-01"}),
    ("oddaj_prijavo", {"naslov": "x" * 151, "opis": "Opis", "oprema_id": 1}),
    ("oddaj_prijavo", {"naslov": "   ", "opis": "Opis", "oprema_id": 1}),
    ("oddaj_prijavo", {"naslov": "Naslov", "opis": "Opis"}),
    ("oddaj_prijavo", {"naslov": "Naslov", "opis": "Opis", "ucilnica_id": -1}),
    ("prevzemi_prijavo", {"id_prijave": "abc"}),
    ("dodaj_komentar", {"id_prijave": 1, "besedilo": ""}),
    ("dodaj_komentar", {"id_prijave": 1, "besedilo": "x" * 2001}),
])
def test_neveljaven_vnos_je_zavrnjen_brez_klica_api(orodje, argumenti):
    backend = LazniBackend()
    with pytest.raises(ToolError):
        _poklici(_streznik(backend), orodje, argumenti)
    assert backend.zahteve == []


# --- Napake ---------------------------------------------------------------------------------

def test_napaka_api_postane_razumljivo_sporocilo():
    napaka = {"napaka": "Prijavo je že prevzel drug skrbnik."}
    backend = LazniBackend({("POST", "/api/prijave/4/prevzem"): (400, napaka)})
    with pytest.raises(ToolError, match="400.*že prevzel drug skrbnik"):
        _poklici(_streznik(backend), "prevzemi_prijavo", {"id_prijave": 4})


def test_brez_kljuca_se_api_ne_klice():
    backend = LazniBackend()
    with pytest.raises(ToolError, match="IKT_API_KLJUC"):
        _poklici(_streznik(backend, kljuc=""), "seznam_opreme")
    assert backend.zahteve == []


def test_nedosegljiv_backend():
    def ne_odgovori(zahteva):
        raise httpx2.ConnectError("povezava zavrnjena", request=zahteva)

    streznik = ustvari_streznik(OdjemalecApi("http://backend.test", KLJUC, transport=httpx2.MockTransport(ne_odgovori)))
    with pytest.raises(ToolError, match="ni dosegljiv"):
        _poklici(streznik, "seznam_opreme")
