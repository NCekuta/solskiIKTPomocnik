"""JSON API za MCP strežnik in druge odjemalce brez brskalnika (ADR-0007).

Vsaka zahteva mora imeti glavo ``Authorization: Bearer <API_KLJUC>`` in se izvede
v imenu agentovega računa (``API_UPORABNIK``). Če ključ ni nastavljen, je API
izklopljen. API ne uporablja seje in piškotkov, zato je izvzet iz zaščite CSRF.

Poti so tanke: preverijo obliko vnosa in kličejo iste storitve kot spletne
strani (US-01, US-05, US-06, US-09, US-12), zato veljajo ista pravila in pravice.
"""

import hmac
from datetime import date, datetime
from decimal import Decimal

from flask import Blueprint, current_app, g, jsonify, request
from werkzeug.exceptions import HTTPException

from .auth import Uporabnik
from .cas import danes_lokalno, v_lokalni
from .db import transakcija
from .napake import PoslovnaNapaka, Prepovedano
from .repositories import komentarji as repo_komentarji
from .repositories import oprema as repo_oprema
from .repositories import prijave as repo_prijave
from .repositories import ucilnice as repo_ucilnice
from .repositories import uporabniki as repo_uporabniki
from .services import komentarji as storitev_komentarjev
from .services import prijave as storitev_prijav
from .services import statistika as storitev_statistike
from .services.evidence import STANJA

bp = Blueprint("api", __name__, url_prefix="/api")

NAJDALJSI_NASLOV = 150
NAJDALJSI_OPIS = 5000


# --- Avtentikacija ----------------------------------------------------------------

def _api_uporabnik():
    """Agentov račun, če je ključ v glavi pravilen in je račun aktiven, sicer None."""
    kljuc = current_app.config.get("API_KLJUC") or ""
    email = current_app.config.get("API_UPORABNIK") or ""
    glava = request.headers.get("Authorization", "")
    if not kljuc or not email or not glava.startswith("Bearer "):
        return None
    # Primerjava v konstantnem času: iz trajanja ni mogoče ugibati ključa.
    if not hmac.compare_digest(glava.removeprefix("Bearer ").encode(), kljuc.encode()):
        return None
    with transakcija() as k:
        vrstica = repo_uporabniki.najdi_po_emailu(k, email.strip().lower())
    if vrstica is None or not vrstica["aktiven"]:
        return None
    return Uporabnik(vrstica)


@bp.before_request
def _preveri_kljuc():
    uporabnik = _api_uporabnik()
    if uporabnik is None:
        return _napaka(401, "Manjka ali neveljaven API ključ.")
    g.api_uporabnik = uporabnik
    return None


# --- Napake v obliki JSON -------------------------------------------------------------

def _napaka(koda, sporocilo):
    return jsonify({"napaka": sporocilo}), koda


@bp.errorhandler(PoslovnaNapaka)
def _poslovna_napaka(e):
    return _napaka(400, e.sporocilo)


@bp.errorhandler(Prepovedano)
def _prepovedano(_e):
    return _napaka(403, "Agentov račun za to dejanje nima pravic.")


@bp.errorhandler(HTTPException)
def _http_napaka(e):
    return _napaka(e.code, e.description if e.code != 404 else "Ne obstaja.")


# --- Pretvorba v JSON in branje vnosa ----------------------------------------------

def _v_json(vrednost):
    """Vrstice iz baze pretvori v JSON: časi UTC → lokalni ISO 8601, datumi → ISO."""
    if isinstance(vrednost, dict):
        return {kljuc: _v_json(v) for kljuc, v in vrednost.items()}
    if isinstance(vrednost, (list, tuple)):
        return [_v_json(v) for v in vrednost]
    if isinstance(vrednost, datetime):
        return v_lokalni(vrednost).isoformat()
    if isinstance(vrednost, date):
        return vrednost.isoformat()
    if isinstance(vrednost, Decimal):
        return float(vrednost)
    return vrednost


def _telo():
    telo = request.get_json(silent=True)
    if not isinstance(telo, dict):
        raise PoslovnaNapaka("Telo zahteve mora biti JSON objekt.")
    return telo


def _besedilo(telo, ime, najvec):
    vrednost = telo.get(ime)
    if not isinstance(vrednost, str) or not vrednost.strip():
        raise PoslovnaNapaka(f"Polje »{ime}« je obvezno in mora biti neprazno besedilo.")
    vrednost = vrednost.strip()
    if len(vrednost) > najvec:
        raise PoslovnaNapaka(f"Polje »{ime}« je lahko dolgo največ {najvec} znakov.")
    return vrednost


def _id(vrednost, ime):
    """Neobvezen id: None ali pozitivno celo število (iz JSON ali parametra URL)."""
    if vrednost is None or vrednost == "":
        return None
    if isinstance(vrednost, str) and vrednost.isdigit():
        vrednost = int(vrednost)
    if isinstance(vrednost, bool) or not isinstance(vrednost, int) or vrednost < 1:
        raise PoslovnaNapaka(f"Polje »{ime}« mora biti pozitivno celo število.")
    return vrednost


def _izbira(ime, dovoljene):
    vrednost = request.args.get(ime) or None
    if vrednost is not None and vrednost not in dovoljene:
        raise PoslovnaNapaka(f"Parameter »{ime}« mora biti ena od vrednosti: {', '.join(dovoljene)}.")
    return vrednost


def _datum(ime):
    vrednost = request.args.get(ime)
    try:
        return date.fromisoformat(vrednost)
    except (TypeError, ValueError):
        raise PoslovnaNapaka(f"Parameter »{ime}« mora biti datum v obliki LLLL-MM-DD.") from None


# --- Oprema in učilnice (US-01) ------------------------------------------------------

@bp.get("/oprema")
def oprema():
    stanje = _izbira("stanje", STANJA)
    with transakcija() as k:
        vsa = repo_oprema.vsa(k)
    return jsonify(_v_json([o for o in vsa if stanje is None or o["stanje"] == stanje]))


@bp.get("/ucilnice")
def ucilnice():
    with transakcija() as k:
        return jsonify(_v_json(repo_ucilnice.vse(k)))


# --- Prijave (US-05, US-06) in komentarji (US-09) ----------------------------------

@bp.get("/prijave")
def prijave():
    """Skrbnik vidi vse prijave, učitelj samo svoje (enako kot na spletnih straneh)."""
    status = _izbira("status", storitev_prijav.STATUSI)
    id_opreme = _id(request.args.get("oprema_id"), "oprema_id")
    uporabnik = g.api_uporabnik
    with transakcija() as k:
        if uporabnik.je_skrbnik:
            seznam = repo_prijave.vse(k, status, id_opreme)
        else:
            seznam = [p for p in repo_prijave.za_prijavitelja(k, uporabnik.id)
                      if (status is None or p["status"] == status)
                      and (id_opreme is None or p["oprema_id"] == id_opreme)]
    return jsonify(_v_json(seznam))


@bp.get("/prijave/<int:id_prijave>")
def prijava(id_prijave):
    with transakcija() as k:
        vrstica = repo_prijave.najdi(k, id_prijave)
        if vrstica is None:
            return _napaka(404, "Prijava ne obstaja.")
        if not storitev_prijav.lahko_vidi(g.api_uporabnik, vrstica):
            raise Prepovedano()
        komentarji = repo_komentarji.za_prijavo(k, id_prijave)
    return jsonify(_v_json({**vrstica, "komentarji": komentarji}))


@bp.post("/prijave")
def oddaj_prijavo():
    telo = _telo()
    naslov = _besedilo(telo, "naslov", NAJDALJSI_NASLOV)
    opis = _besedilo(telo, "opis", NAJDALJSI_OPIS)
    id_opreme = _id(telo.get("oprema_id"), "oprema_id")
    id_ucilnice = _id(telo.get("ucilnica_id"), "ucilnica_id")
    id_prijave = storitev_prijav.oddaj(g.api_uporabnik, id_opreme, id_ucilnice, naslov, opis)
    return jsonify({"id": id_prijave, "sporocilo": "Prijava je oddana."}), 201


@bp.post("/prijave/<int:id_prijave>/prevzem")
def prevzemi_prijavo(id_prijave):
    storitev_prijav.prevzemi(g.api_uporabnik, id_prijave)
    return jsonify({"id": id_prijave, "status": "v_obravnavi", "sporocilo": "Prijava je prevzeta."})


@bp.post("/prijave/<int:id_prijave>/komentarji")
def dodaj_komentar(id_prijave):
    besedilo = _besedilo(_telo(), "besedilo", storitev_komentarjev.NAJVECJA_DOLZINA)
    id_komentarja = storitev_komentarjev.dodaj(g.api_uporabnik, id_prijave, besedilo)
    return jsonify({"id": id_komentarja, "sporocilo": "Komentar je dodan."}), 201


# --- Statistika (US-12) ------------------------------------------------------------

@bp.get("/statistika")
def statistika():
    """Brez parametrov tekoči mesec; sicer morata biti podana oba datuma."""
    if "od" in request.args or "do" in request.args:
        od, do = _datum("od"), _datum("do")
    else:
        od, do = storitev_statistike.privzeto_obdobje(danes_lokalno())
    rezultat = storitev_statistike.izracunaj(g.api_uporabnik, od, do)
    sekunde = rezultat["povprecje_sekund"]
    rezultat["povprecni_cas_resevanja"] = None if sekunde is None else storitev_statistike.oblikuj_trajanje(sekunde)
    return jsonify(_v_json(rezultat))
