---
name: nova-funkcionalnost
description: Uporabi, ko v aplikacijo Šolski IKT pomočnik dodajaš novo stran, končno točko (Flask pot) ali dejanje, npr. pri implementaciji uporabniške zgodbe US-xx ali naloge iz docs/specs/NNN-*/tasks.md. Vodi skozi vse sloje po vrstnem redu repozitorij → storitev → obrazec → pot → predloga → testi, da koda sledi obstoječim vzorcem projekta.
---

# Nova funkcionalnost (stran ali končna točka)

Sledi korakom po vrsti. Vsak korak ima vzorec iz obstoječe kode. Preden pišeš novo kodo, si oglej omenjeno datoteko.

## 0. Razumevanje zahtev

1. Preberi uporabniško zgodbo v `docs/05-uporabniske-zgodbe.md` ali `docs/specs/NNN-*/spec.md`, če obstaja.
   Če obstajata `plan.md` in `tasks.md`, se drži njiju.
2. Zapiši si: **katere vloge** smejo dejanje izvesti (`ucitelj`, `ikt_skrbnik`, `administrator`), **sprejemne
   kriterije** (vsak postane vsaj en test) in **katere tabele** potrebuješ (`docs/03-podatkovni-model.md`).
3. Če funkcionalnost potrebuje novo tabelo ali stolpec, se **ustavi**. Mapa `backend/sql/` je zaščitena
   (AGENTS.md), zato uporabniku predlagaj SQL in počakaj na potrditev.
4. Za videz strani poglej `docs/06-wireframes.md`.

## 1. Repozitorij: `backend/app/repositories/<tabela>.py`

Vzorec: `repositories/prijave.py`.

- Samo SQL, brez preverjanja pravic in brez `commit()`. Kot prvi argument prejme kazalec `k`.
- Vrednosti vedno podaj s parametri `%s`, nikoli z f-stringom.
- Ponavljajoč `SELECT` z `JOIN`-i shrani v konstanto (npr. `OSNOVNA_POIZVEDBA`) in jo dopolni z `WHERE`.

```python
def za_prijavo(k, id_prijave):
    k.execute("SELECT ... FROM ... WHERE prijava_id = %s ORDER BY ustvarjen_ob, id", (id_prijave,))
    return k.fetchall()


def ustvari(k, id_prijave, id_avtorja, besedilo):
    k.execute("INSERT INTO ... (prijava_id, avtor_id, besedilo) VALUES (%s, %s, %s)",
              (id_prijave, id_avtorja, besedilo))
    return k.lastrowid
```

## 2. Storitev: `backend/app/services/<podrocje>.py`

Vzorec: `services/prijave.py` (`oddaj`, `prevzemi`, `lahko_zakljuci`).

Vrstni red v funkciji storitve:

1. **Pravice:** če uporabnik operacije ne sme izvesti, sproži `Prepovedano()` (→ 403). Storitev pravice preveri
   sama, tudi če jih pot že preverja z dekoratorjem.
2. **Vhodni podatki:** `.strip()` besedila, prazne vrednosti v `None`. Ob kršitvi pravila sproži
   `PoslovnaNapaka("Razumljivo sporočilo za uporabnika.")`.
3. **Baza:** vse v enem bloku `with transakcija() as k:`. Pri dejanjih, ki so odvisna od stanja, uporabi pogojni
   `UPDATE ... WHERE status = %s` ali `SELECT ... FOR UPDATE` (ADR-0006), da sočasni zahtevi ne uspeta obe.
4. Vrni id novega zapisa ali `None`.

Za prikaz gumbov v predlogi dodaj funkcijo `lahko_<dejanje>(uporabnik, objekt) -> bool` in jo uporabi tudi v sami
storitvi. Tako pravilo obstaja samo enkrat. Vloge preverjaj z `uporabnik.je_skrbnik` in `uporabnik.je_administrator`.
Časi so naivni UTC: `from ..cas import zdaj_utc`.

## 3. Obrazec: `backend/app/obrazci.py`

- Razred `Obrazec<Ime>(FlaskForm)`. Za besedilna polja uporabi `filters=[_ocisti]` in `DataRequired(OBVEZNO)`,
  dodaj še `Length(max=...)`, ki ustreza stolpcu v shemi.
- Gumb brez polj (npr. »Prevzemi«) uporabi obstoječi `ObrazecPrazen` (samo zaščita CSRF).
- Za polja z obliko (datum, število) uporabi `InputRequired`, ne `DataRequired`: `DataRequired` ob neveljavnem
  vnosu izbriše napako oblike (npr. »Neveljaven datum.«) in prikaže samo »polje je obvezno«. Vzorec: `ObrazecObdobje`.
- Obrazec za filtriranje (GET, samo branje) ima `class Meta: csrf = False` in se ustvari z `formdata=request.args`.

## 4. Pot: `backend/app/<modul>.py`

Vzorec: `prijave.py` (`nova`, `prevzem`, `zakljucek`).

- Dekorator: `@login_required` ali `@zahteva_vlogo("ikt_skrbnik")` (najnižja vloga, ki ima dostop).
- GET: podatke preberi v `with transakcija() as k:`, manjkajoč objekt → `abort(404)`, tuj objekt → `abort(403)`.
- POST: `obrazec.validate_on_submit()`, pokliči storitev, ujemi `PoslovnaNapaka` → `flash(e.sporocilo, "napaka")`,
  uspeh → `flash("...", "uspeh")` in **preusmeritev** (`redirect(url_for(...))`, vzorec PRG).
- Gumb z `ObrazecPrazen` ob neveljavnem CSRF vrne `abort(400)`.
- Nov modul (blueprint) dodaj v zanko `for modul in (...)` v `backend/app/__init__.py`.
- Modul ima docstring z oznako zgodbe, npr. `"""Komentarji pri prijavi (US-09)."""`.

## 5. Predloga: `frontend/templates/<modul>/<stran>.html`

Vzorec: `prijave/nova.html`, `prijave/podrobnosti.html`.

```jinja
{% extends "base.html" %}
{% import "_makri.html" as m with context %}
{% block naslov %}Naslov strani{% endblock %}
{% block vsebina %}
  <section class="kartica srednja">
    <h1>Naslov</h1>
    <form method="post" novalidate>
      {{ obrazec.hidden_tag() }}
      {{ m.polje(obrazec.besedilo, rows=4) }}
      {{ obrazec.potrdi(class="gumb") }}
    </form>
  </section>
{% endblock %}
```

- Polja izriši z makrom `m.polje(...)`, čase pa s filtrom `{{ x.ustvarjen_ob | cas }}` (UTC → lokalni čas).
- Uporabi obstoječe CSS razrede iz `frontend/static/css/style.css` (`kartica`, `gumb`, `gumb-drugotni`, `tabela`,
  `namig`, `prazno`, `znacka-*`, `komentarji`, ...). Nov razred dodaj samo, če obstoječi ne zadošča.
- Povezavo v meniju (`base.html`) prikaži samo vlogam, ki imajo dostop (`current_user.je_skrbnik`). Če pot morda
  še ne obstaja, jo zaščiti z `ima_pot('modul.pot')`.
- Uporabniška besedila so v slovenščini. Gumbi so glagoli (»Dodaj komentar«), sporočila so cele povedi.

## 6. Testi

Uporabi skill **`pisanje-testov`**. Vsak sprejemni kriterij mora imeti vsaj en test, vključno z zavrnitvijo.

## 7. Dokumentacija

- Če delaš po `docs/specs/NNN-*/tasks.md`, opravljene naloge označi z `[x]`.
- Nov modul dodaj v tabelo »Zgradba kode« v `README.md`.

## Hook in uvozi

Hook za lint se zažene po **vsakem** urejanju. Če uvoz in njegovo prvo uporabo dodaš v dveh ločenih urejanjih, hook
za vmesno stanje javi `F401` (uvoz brez uporabe) ali `F821` (uporaba brez uvoza). To ni napaka v kodi: dokončaj drugo
urejanje in nato poženi `python -m ruff check backend`, ki mora biti čist. Če je mogoče, uvoz in uporabo spremeni
v istem urejanju.

## 8. Preverjanje (obvezno)

```powershell
python -m ruff check backend
python -m djlint frontend/templates --lint
python -m pytest -rs
```

Poročaj število uspešnih, padlih in preskočenih testov. Preskočeni testi (ni baze) ne štejejo kot uspešni.

## Kontrolni seznam

- [ ] SQL je samo v repozitoriju, s parametri `%s`
- [ ] Storitev sama preveri pravice (`Prepovedano`) in pravila (`PoslovnaNapaka`)
- [ ] Vse spremembe baze so v enem bloku `transakcija()`
- [ ] POST ima CSRF (`hidden_tag()` oz. `ObrazecPrazen`) in se konča s preusmeritvijo
- [ ] Predloga razširja `base.html`, besedila so v slovenščini
- [ ] Testi za vsak sprejemni kriterij, lint in testi uspešni
