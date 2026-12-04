# Tehnični načrt 002: Statistika uporabe in težav

- **Specifikacija:** [spec.md](spec.md) (US-12, kriteriji K1–K6)
- **Stanje:** potrjen (pregledal uporabnik, 4. 12. 2026), vključno s spremembama `AGENTS.md`
- **Pripravil:** Claude Code (Opus 5.5) po skillu `nova-funkcionalnost`

Načrt sledi slojem pot → storitev → repozitorij. Statistika samo bere, zato ni zaklepanja in sprememb baze.
Nove knjižnice niso potrebne; sprememba ne nasprotuje nobenemu ADR-ju.

## 1. Baza

Brez sprememb. Vse se izračuna iz tabel `oprema`, `ucilnica`, `rezervacija` in `prijava_tezave`. Obstoječi indeks
`ix_rezervacija_oprema_status_zacetek` pokrije štetje rezervacij. Migracija na Railwayu ni potrebna.

## 2. Čas in meje obdobja

Obdobje je v lokalnih datumih, baza pa hrani UTC. Storitev pretvori datuma v polodprt interval UTC:

```text
zacetek_utc = v_utc(od ob 00:00)          # vključno
konec_utc   = v_utc((do + 1 dan) ob 00:00) # izključno
pogoj:        zacetek_utc <= cas < konec_utc
```

`v_utc` upošteva poletni čas, zato meje držijo tudi ob prehodu (K6). V `cas.py` dodam `danes_lokalno()` (današnji
datum v Europe/Ljubljana) za privzeto obdobje.

## 3. Repozitorij (obstoječi datoteki, ena na tabelo)

`backend/app/repositories/rezervacije.py`:

```python
def stevilo_po_opremi(k, od, do):
    """Vsa oprema s številom aktivnih rezervacij, ki se začnejo v [od, do) (K2)."""
    # SELECT o.id, o.naziv, o.inventarna_stevilka, COUNT(r.id) AS stevilo
    # FROM oprema o LEFT JOIN rezervacija r
    #   ON r.oprema_id = o.id AND r.status = 'aktivna' AND r.zacetek >= %s AND r.zacetek < %s
    # GROUP BY o.id, o.naziv, o.inventarna_stevilka ORDER BY stevilo DESC, o.naziv, o.id
```

`backend/app/repositories/prijave.py`:

```python
def stevilo_oddanih(k, od, do):          # COUNT(*) prijav z ustvarjena_ob v [od, do) (K3, skupno enkrat)
def stevilo_po_opremi(k, od, do):        # JOIN oprema, GROUP BY, samo oprema z vsaj eno prijavo (K3)
def stevilo_po_ucilnicah(k, od, do):     # JOIN ucilnica po p.ucilnica_id, GROUP BY (K3)
def cas_resevanja(k, od, do):            # COUNT(*), AVG(TIMESTAMPDIFF(SECOND, ustvarjena_ob, resena_ob))
                                         # WHERE status = 'resena' AND resena_ob v [od, do) (K4)
```

Vse vrednosti gredo v SQL s parametri `%s`.

## 4. Storitev: `backend/app/services/statistika.py` (nova datoteka)

```python
NAJMANJSI_DATUM = date(2000, 1, 1)
NAJVECJI_DATUM = date(2100, 12, 31)

def privzeto_obdobje(danes) -> tuple[date, date]:   # (1. dan meseca, danes)
def meje_utc(od, do) -> tuple[datetime, datetime]:  # §2
def izracunaj(uporabnik, od, do) -> dict:
def oblikuj_trajanje(sekunde) -> str:               # "1 d 3 h 20 min", "45 min", "manj kot 1 min"
```

Potek `izracunaj`:

1. `not uporabnik.je_skrbnik` → `Prepovedano()` (K1). Velja tudi za klic mimo poti (npr. kasnejši MCP/API).
2. Datum zunaj 2000–2100 → `PoslovnaNapaka("Datum mora biti med letoma 2000 in 2100.")`;
   `od > do` → `PoslovnaNapaka("Začetni datum ne sme biti po končnem datumu.")` (K1).
3. `with transakcija() as k:` vse štiri poizvedbe iz §3.
4. Vrne slovar: `od`, `do`, `uporaba_opreme`, `stevilo_rezervacij` (vsota), `stevilo_prijav`, `tezave_po_opremi`,
   `tezave_po_ucilnicah`, `stevilo_resenih`, `povprecje_sekund` (`None`, če ni rešenih prijav: K5).

`AVG` vrne `Decimal` ali `NULL`; storitev ga pretvori v `int` sekund ali `None`. Izračun je v storitvi, da ga lahko
v 2. delu naloge brez podvajanja uporabi API za MCP strežnik.

## 5. Obrazec: `backend/app/obrazci.py`

```python
class ObrazecObdobje(FlaskForm):
    class Meta:
        csrf = False          # GET obrazec samo bere podatke, CSRF ni potreben
    od = PoljeDatum("Od", validators=[DataRequired("Vnesi začetni datum.")])
    do = PoljeDatum("Do", validators=[DataRequired("Vnesi končni datum.")])
    potrdi = SubmitField("Prikaži")
```

`PoljeDatum` je `DateField` s slovenskim sporočilom »Neveljaven datum.« (WTForms ima privzeto angleško) in brez
podvojenega sporočila pri praznem polju.

## 6. Pot: `backend/app/statistika.py` (nov blueprint)

- `GET /statistika`, `@zahteva_vlogo("ikt_skrbnik")`: učitelj 403, neprijavljen preusmeritev (K1).
- Brez parametrov URL: obrazec predizpolnjen s `privzeto_obdobje(danes_lokalno())`.
- S parametri: `ObrazecObdobje(formdata=request.args)`, `validate()`; ob napaki so sporočila pri poljih.
- Veljaven obrazec → `storitev.izracunaj(...)`; `PoslovnaNapaka` → `flash(e.sporocilo, "napaka")`, statistika se
  ne prikaže. GET brez spremembe stanja, zato ni preusmeritve (PRG ni potreben).
- Predlogi poda še `oblikuj_trajanje`.
- Blueprint dodan v zanko v `backend/app/__init__.py`; docstring `(US-12)`.

## 7. Predloga: `frontend/templates/statistika/pregled.html` in meni

- Obrazec `method="get"` v `vrstica-polj`: `m.polje(obrazec.od, type="date")`, `m.polje(obrazec.do, ...)`, gumb.
- Podnaslov z obdobjem (npr. »1. 12. 2026 – 31. 12. 2026«).
- `mreza` s štirimi karticami `stevec` (`stevilka` + oznaka): rezervacije, prijave, rešene prijave, povprečni čas
  reševanja (»Ni podatkov«, sicer `oblikuj_trajanje` in »iz N prijav«).
- Tabele `tabela` (številke v stolpcu `desno`): »Uporaba opreme«, »Težave po opremi«, »Težave po učilnicah«;
  prazni razčlenitvi prikažeta `p.prazno` »Ni prijav v izbranem obdobju.«
- `base.html`: povezava »Statistika« v skrbniškem delu menija, zaščitena z `ima_pot('statistika.pregled')`.
- Obstoječi CSS razredi (`stevec`, `stevilka`, `vrstica-polj`, `polje-gumb`, `tabela .desno`); CSS se ne spremeni.

## 8. Testi: `backend/tests/test_statistika.py` (nova datoteka, skill `pisanje-testov`)

Lokalni pomočniki: `_lokalno(leto, mesec, dan, ura, minuta)` → UTC, `_rezervacija(...)`, `_prijava(...)` z
izbranimi časi `ustvarjena_ob` in `resena_ob` (vstavljeno neposredno v bazo). Obdobja so v preteklosti (poletje in
zima 2026), da testi niso odvisni od današnjega datuma.

| Kriterij | Testi |
| --- | --- |
| K1 | skrbnik in administrator 200 (parametrizirano); učitelj 403; neprijavljen 302 na `/prijava`; povezava v meniju samo za skrbnika; obrnjen interval → sporočilo, brez statistike; `izracunaj` za učitelja → `Prepovedano` |
| K2 | aktivna rezervacija v obdobju šteje; preklicana ne; začetek pred obdobjem in konec v njem ne; oprema z 0 prikazana; vrstni red po številu |
| K3 | prijava z opremo in učilnico: 1 pri opremi, 1 pri učilnici, skupno 1; prijava samo z učilnico samo pri učilnici; šteje učilnica prijave, ne opreme; oddana zunaj obdobja ne šteje |
| K4 | povprečje 1 h in 3 h = 2 h; prijava, oddana pred obdobjem in rešena v njem, šteje; odprte prijave in rešene po obdobju ne |
| K5 | prazna baza: vsi števci 0, »Ni podatkov« |
| K6 | poletni čas (UTC+2) in zimski (UTC+1): 00.00 prvi dan in 23.59 zadnji dan šteje, 00.00 naslednji dan ne; neveljaven datum in leto 1 → sporočilo; brez parametrov privzeto tekoči mesec |
| zahteva 7 | `oblikuj_trajanje` (test brez baze, parametrizirano) |

## 9. Dokumentacija in nastavitve agenta

- `README.md`: `statistika.py` v »Zgradba kode«.
- `AGENTS.md` (zaščiteno, potrebna potrditev):
  - v »Struktura projekta« dodam `statistika` med module poti;
  - v »Git« dodam pravilo iz prejšnje naloge: *»Pred pushem na obstoječo vejo prek GitHub MCP preveri, ali je PR še
    odprt; po mergeu ustvari novo vejo iz `main`.«*
- `tasks.md`: naloge označene z `[x]`.

## 10. Preverjanje

`ruff check backend`, `djlint frontend/templates --lint`, `pytest -rs` lokalno na MySQL in v CI.

## Tveganja

| Tveganje | Ukrep |
| --- | --- |
| Napačne meje obdobja zaradi UTC in poletnega časa | Pretvorba v eni funkciji (`meje_utc`), testi K6 za poletje in zimo |
| Nesmiseln datum (leto 1) povzroči napako pri pretvorbi časa | Omejitev 2000–2100 v storitvi |
| Prijava z obema povezavama šteta dvakrat v skupnem številu | Skupno število je ločena poizvedba `COUNT(*)` (K3) |
