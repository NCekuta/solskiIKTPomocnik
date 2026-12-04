"""Prijave težav: oddaja in pregled (US-05), obravnava (US-06) in komentarji (US-09)."""

from flask import Blueprint, abort, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from .auth import zahteva_vlogo
from .db import transakcija
from .napake import PoslovnaNapaka
from .obrazci import (ObrazecKomentar, ObrazecPrazen, ObrazecPrerazporeditev, ObrazecPrijavaTezave,
                      ObrazecResitev)
from .repositories import komentarji as repo_komentarji
from .repositories import oprema as repo_oprema
from .repositories import prijave as repo_prijave
from .repositories import ucilnice as repo_ucilnice
from .repositories import uporabniki as repo_uporabniki
from .services import komentarji as storitev_komentarjev
from .services import prijave as storitev

bp = Blueprint("prijave", __name__, url_prefix="/prijave")


@bp.route("/nova", methods=["GET", "POST"])
@login_required
def nova():
    obrazec = ObrazecPrijavaTezave()
    with transakcija() as k:
        oprema = repo_oprema.vsa(k)
        ucilnice = repo_ucilnice.vse(k)
    obrazec.oprema_id.choices = [(0, "— brez opreme —")] + [
        (o["id"], f"{o['naziv']} ({o['inventarna_stevilka']})") for o in oprema
    ]
    obrazec.ucilnica_id.choices = [(0, "— brez učilnice —")] + [
        (u["id"], f"{u['oznaka']} – {u['naziv']}") for u in ucilnice
    ]

    if request.method == "GET":
        # Predizpolnitev, ko uporabnik pride s seznama opreme (»Prijavi težavo«).
        obrazec.oprema_id.data = request.args.get("oprema_id", 0, type=int)

    if obrazec.validate_on_submit():
        try:
            id_prijave = storitev.oddaj(current_user, obrazec.oprema_id.data, obrazec.ucilnica_id.data,
                           obrazec.naslov.data, obrazec.opis.data)
        except PoslovnaNapaka as e:
            flash(e.sporocilo, "napaka")
        else:
            flash("Prijava je oddana. IKT skrbnik jo bo prevzel v obravnavo.", "uspeh")
            return redirect(url_for("prijave.podrobnosti", id_prijave=id_prijave))

    return render_template("prijave/nova.html", obrazec=obrazec)


def _najdi_ali_404(k, id_prijave):
    prijava = repo_prijave.najdi(k, id_prijave)
    if prijava is None:
        abort(404)
    if not storitev.lahko_vidi(current_user, prijava):
        # Učitelj ne sme brati tuje prijave (US-05).
        abort(403)
    return prijava


@bp.get("/moje")
@login_required
def moje():
    with transakcija() as k:
        prijave = repo_prijave.za_prijavitelja(k, current_user.id)
    return render_template("prijave/seznam.html", prijave=prijave, naslov="Moje prijave",
                           vse=False, filter_status=None)


@bp.get("/vse")
@zahteva_vlogo("ikt_skrbnik")
def vse():
    """Vse prijave za IKT skrbnika in administratorja, s filtrom po stanju."""
    status = request.args.get("status")
    if status not in storitev.STATUSI:
        status = None
    with transakcija() as k:
        prijave = repo_prijave.vse(k, status)
    return render_template("prijave/seznam.html", prijave=prijave, naslov="Vse prijave",
                           vse=True, filter_status=status)


@bp.get("/<int:id_prijave>")
@login_required
def podrobnosti(id_prijave):
    with transakcija() as k:
        prijava = _najdi_ali_404(k, id_prijave)
        skrbniki = repo_uporabniki.aktivni_skrbniki(k) if current_user.je_administrator else []
        komentarji = repo_komentarji.za_prijavo(k, id_prijave)

    prerazporeditev = ObrazecPrerazporeditev()
    prerazporeditev.skrbnik_id.choices = [(s["id"], f"{s['ime']} {s['priimek']}") for s in skrbniki]
    prerazporeditev.skrbnik_id.data = prijava["skrbnik_id"]

    return render_template("prijave/podrobnosti.html", prijava=prijava, prazen=ObrazecPrazen(),
                           resitev=ObrazecResitev(), prerazporeditev=prerazporeditev,
                           lahko_zakljuci=storitev.lahko_zakljuci(current_user, prijava),
                           komentarji=komentarji, komentar=ObrazecKomentar(),
                           lahko_komentira=storitev_komentarjev.lahko_komentira(current_user, prijava))


@bp.post("/<int:id_prijave>/komentarji")
@login_required
def komentar(id_prijave):
    """Doda komentar (US-09). Kdo sme komentirati, določa vloga v prijavi, zato to preveri storitev."""
    obrazec = ObrazecKomentar()
    if not obrazec.validate_on_submit():
        for napake in obrazec.errors.values():
            for napaka in napake:
                flash(napaka, "napaka")
    else:
        try:
            storitev_komentarjev.dodaj(current_user, id_prijave, obrazec.besedilo.data)
            flash("Komentar je dodan.", "uspeh")
        except PoslovnaNapaka as e:
            flash(e.sporocilo, "napaka")
    return redirect(url_for("prijave.podrobnosti", id_prijave=id_prijave, _anchor="komentarji"))


@bp.post("/<int:id_prijave>/prevzem")
@zahteva_vlogo("ikt_skrbnik")
def prevzem(id_prijave):
    if not ObrazecPrazen().validate_on_submit():
        abort(400)
    try:
        storitev.prevzemi(current_user, id_prijave)
        flash("Prijavo si prevzel. Zdaj si zanjo odgovoren.", "uspeh")
    except PoslovnaNapaka as e:
        flash(e.sporocilo, "napaka")
    return redirect(url_for("prijave.podrobnosti", id_prijave=id_prijave))



@bp.post("/<int:id_prijave>/zakljucek")
@zahteva_vlogo("ikt_skrbnik")
def zakljucek(id_prijave):
    obrazec = ObrazecResitev()
    if not obrazec.validate_on_submit():
        for napake in obrazec.errors.values():
            for napaka in napake:
                flash(napaka, "napaka")
    else:
        try:
            storitev.zakljuci(current_user, id_prijave, obrazec.resitev.data)
            flash("Prijava je zaključena kot rešena.", "uspeh")
        except PoslovnaNapaka as e:
            flash(e.sporocilo, "napaka")
    return redirect(url_for("prijave.podrobnosti", id_prijave=id_prijave))


@bp.post("/<int:id_prijave>/prerazporeditev")
@zahteva_vlogo("administrator")
def prerazporeditev(id_prijave):
    # Ali je izbrani uporabnik ustrezen (aktiven skrbnik), preveri storitev,
    # zato tu preverimo samo CSRF in preberemo izbrani id.
    if not ObrazecPrazen().validate_on_submit():
        abort(400)
    try:
        storitev.prerazporedi(current_user, id_prijave, request.form.get("skrbnik_id", type=int))
        flash("Prijava je prerazporejena.", "uspeh")
    except PoslovnaNapaka as e:
        flash(e.sporocilo, "napaka")
    return redirect(url_for("prijave.podrobnosti", id_prijave=id_prijave))
