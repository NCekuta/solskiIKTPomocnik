"""SQL-poizvedbe za tabelo rezervacija."""

# Rezervacija s podatki o opremi, lastniku in tem, ki jo je preklical.
OSNOVNA_POIZVEDBA = """
    SELECT r.id, r.uporabnik_id, r.oprema_id, r.zacetek, r.konec, r.status,
           r.ustvarjena_ob, r.preklicana_ob, r.preklical_id, r.razlog_preklica,
           o.naziv AS oprema_naziv, o.inventarna_stevilka, o.stanje AS oprema_stanje,
           u.ime AS uporabnik_ime, u.priimek AS uporabnik_priimek,
           p.ime AS preklical_ime, p.priimek AS preklical_priimek
    FROM rezervacija r
    JOIN oprema o ON o.id = r.oprema_id
    JOIN uporabnik u ON u.id = r.uporabnik_id
    LEFT JOIN uporabnik p ON p.id = r.preklical_id
"""


def najdi(k, id_rezervacije):
    k.execute(OSNOVNA_POIZVEDBA + " WHERE r.id = %s", (id_rezervacije,))
    return k.fetchone()


def zakleni(k, id_rezervacije):
    """Prebere rezervacijo in zaklene njen zapis do konca transakcije."""
    k.execute(
        "SELECT id, uporabnik_id, oprema_id, zacetek, konec, status"
        " FROM rezervacija WHERE id = %s FOR UPDATE",
        (id_rezervacije,),
    )
    return k.fetchone()


def prekrivajoce(k, id_opreme, zacetek, konec, zakleni=True):
    """Aktivne rezervacije opreme, ki se prekrivajo s terminom [zacetek, konec).

    Prekrivanje: obstojeca.zacetek < nova.konec IN obstojeca.konec > nova.zacetek.
    Zato se 9.00–10.00 in 10.00–11.00 ne prekrivata, 9.00–10.00 in 9.30–10.30 pa
    se. Preklicane rezervacije ne zasedajo termina.

    Pri shranjevanju (zakleni=True) FOR UPDATE poskrbi, da beremo zadnje
    potrjeno stanje. Pri informativnem preverjanju zaklepanje ni potrebno.
    """
    sql = (
        "SELECT id, zacetek, konec FROM rezervacija"
        " WHERE oprema_id = %s AND status = 'aktivna'"
        " AND zacetek < %s AND konec > %s"
    )
    if zakleni:
        sql += " FOR UPDATE"
    k.execute(sql, (id_opreme, konec, zacetek))
    return k.fetchall()


def zasedeni_termini(k, id_opreme, od):
    """Aktivne rezervacije opreme, ki se končajo po času 'od' (prikaz zasedenosti)."""
    k.execute(
        OSNOVNA_POIZVEDBA
        + " WHERE r.oprema_id = %s AND r.status = 'aktivna' AND r.konec > %s"
        " ORDER BY r.zacetek",
        (id_opreme, od),
    )
    return k.fetchall()


def ustvari(k, id_uporabnika, id_opreme, zacetek, konec):
    k.execute(
        "INSERT INTO rezervacija (uporabnik_id, oprema_id, zacetek, konec)"
        " VALUES (%s, %s, %s, %s)",
        (id_uporabnika, id_opreme, zacetek, konec),
    )
    return k.lastrowid


def za_uporabnika(k, id_uporabnika):
    """Vse rezervacije uporabnika, najnovejše najprej."""
    k.execute(
        OSNOVNA_POIZVEDBA + " WHERE r.uporabnik_id = %s ORDER BY r.zacetek DESC",
        (id_uporabnika,),
    )
    return k.fetchall()


def preklici(k, id_rezervacije, id_preklicatelja, razlog, cas):
    """Označi aktivno rezervacijo kot preklicano. Zapis ostane v bazi (zgodovina)."""
    k.execute(
        "UPDATE rezervacija SET status = 'preklicana', preklicana_ob = %s,"
        " preklical_id = %s, razlog_preklica = %s"
        " WHERE id = %s AND status = 'aktivna'",
        (cas, id_preklicatelja, razlog, id_rezervacije),
    )
    return k.rowcount


def stevilo_po_opremi(k, od, do):
    """Vsa oprema s številom aktivnih rezervacij, ki se začnejo v [od, do) (US-12).

    LEFT JOIN obdrži tudi opremo brez rezervacij (stevilo = 0). Pogoji za
    rezervacijo so v ON, ne v WHERE, sicer bi taka oprema izpadla.
    """
    k.execute(
        "SELECT o.id, o.naziv, o.inventarna_stevilka, COUNT(r.id) AS stevilo"
        " FROM oprema o"
        " LEFT JOIN rezervacija r ON r.oprema_id = o.id AND r.status = 'aktivna'"
        "   AND r.zacetek >= %s AND r.zacetek < %s"
        " GROUP BY o.id, o.naziv, o.inventarna_stevilka"
        " ORDER BY stevilo DESC, o.naziv, o.id",
        (od, do),
    )
    return k.fetchall()


def vse(k, samo_prihodnje_od=None):
    """Vse rezervacije; če je podan čas, samo tiste, ki se končajo po njem."""
    if samo_prihodnje_od is None:
        k.execute(OSNOVNA_POIZVEDBA + " ORDER BY r.zacetek DESC")
    else:
        k.execute(OSNOVNA_POIZVEDBA + " WHERE r.konec > %s ORDER BY r.zacetek",
                  (samo_prihodnje_od,))
    return k.fetchall()
