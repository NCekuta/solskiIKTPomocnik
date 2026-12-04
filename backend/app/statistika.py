"""Statistika uporabe opreme in težav za IKT skrbnika in administratorja (US-12)."""

from flask import Blueprint, flash, render_template, request
from flask_login import current_user

from .auth import zahteva_vlogo
from .cas import danes_lokalno
from .napake import PoslovnaNapaka
from .obrazci import ObrazecObdobje
from .services import statistika as storitev

bp = Blueprint("statistika", __name__)


@bp.get("/statistika")
@zahteva_vlogo("ikt_skrbnik")
def pregled():
    """Obdobje se izbere z obrazcem GET; brez parametrov je privzeto tekoči mesec."""
    if request.args:
        obrazec = ObrazecObdobje(formdata=request.args)
        veljaven = obrazec.validate()
    else:
        od, do = storitev.privzeto_obdobje(danes_lokalno())
        obrazec = ObrazecObdobje(formdata=None, data={"od": od, "do": do})
        veljaven = True

    statistika = None
    if veljaven:
        try:
            statistika = storitev.izracunaj(current_user, obrazec.od.data, obrazec.do.data)
        except PoslovnaNapaka as e:
            flash(e.sporocilo, "napaka")

    return render_template("statistika/pregled.html", obrazec=obrazec, statistika=statistika,
                           oblikuj_trajanje=storitev.oblikuj_trajanje)
