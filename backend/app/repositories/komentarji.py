"""SQL-poizvedbe za tabelo komentar_prijave (US-09)."""


def za_prijavo(k, id_prijave):
    """Komentarji prijave z imenom avtorja, od najstarejšega do najnovejšega.

    Čas ima natančnost ene sekunde, zato je pri enakem času odločilen id
    (vrstni red oddaje).
    """
    k.execute(
        "SELECT kp.id, kp.avtor_id, kp.besedilo, kp.ustvarjen_ob,"
        " u.ime AS avtor_ime, u.priimek AS avtor_priimek"
        " FROM komentar_prijave kp"
        " JOIN uporabnik u ON u.id = kp.avtor_id"
        " WHERE kp.prijava_id = %s"
        " ORDER BY kp.ustvarjen_ob, kp.id",
        (id_prijave,),
    )
    return k.fetchall()


def ustvari(k, id_prijave, id_avtorja, besedilo, cas):
    k.execute(
        "INSERT INTO komentar_prijave (prijava_id, avtor_id, besedilo, ustvarjen_ob)"
        " VALUES (%s, %s, %s, %s)",
        (id_prijave, id_avtorja, besedilo, cas),
    )
    return k.lastrowid
