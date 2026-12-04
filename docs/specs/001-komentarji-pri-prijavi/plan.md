# Tehnični načrt 001: Komentarji pri prijavi

- **Specifikacija:** [spec.md](spec.md) (US-09, kriteriji K1–K7)
- **Stanje:** potrjen (pregledal uporabnik, 4. 12. 2026), vključno s spremembo sheme
- **Pripravil:** Claude Code (Opus 5.5) po skillu `nova-funkcionalnost`

Načrt sledi obstoječim slojem (pot → storitev → repozitorij) in vzorcem modula prijav (`prijave.py`,
`services/prijave.py`, `repositories/prijave.py`). Nove knjižnice niso potrebne; sprememba ne nasprotuje nobenemu ADR-ju.

## 1. Baza (zaščiteno: potrebna potrditev)

Nova tabela `komentar_prijave` (ime predvideva že [03 – Podatkovni model](../../03-podatkovni-model.md#možnost-kasnejše-razširitve)):

```sql
CREATE TABLE komentar_prijave (
    id            INT           NOT NULL AUTO_INCREMENT,
    prijava_id    INT           NOT NULL,
    avtor_id      INT           NOT NULL,
    besedilo      VARCHAR(2000) NOT NULL,
    ustvarjen_ob  DATETIME      NOT NULL DEFAULT (UTC_TIMESTAMP()),

    CONSTRAINT pk_komentar_prijave PRIMARY KEY (id),
    CONSTRAINT fk_komentar_prijava FOREIGN KEY (prijava_id) REFERENCES prijava_tezave (id),
    CONSTRAINT fk_komentar_avtor FOREIGN KEY (avtor_id) REFERENCES uporabnik (id),
    CONSTRAINT chk_komentar_besedilo CHECK (TRIM(besedilo) <> ''),

    -- Komentarji prijave po času oddaje (K3).
    INDEX ix_komentar_prijava_ustvarjen (prijava_id, ustvarjen_ob, id)
) ENGINE = InnoDB DEFAULT CHARSET = utf8mb4 COLLATE = utf8mb4_0900_ai_ci;
```

- `VARCHAR(2000)` meji dolžino tudi v bazi (K5), `CHECK` zavrne prazno besedilo (K2), tuja ključa zagotovita povezavo
  s prijavo in avtorjem. Brisanja ni (RESTRICT, kot pri ostalih tabelah).
- Čas je v UTC, kot drugod. Ker `DATETIME` nima delov sekunde, je pri enakem času drugi ključ razvrščanja `id`.

Datoteke:

| Datoteka | Sprememba |
| --- | --- |
| `backend/sql/001-schema.sql` | Tabela kot razdelek »6. Komentar prijave« na koncu; v glavi seznam tabel. Za nove namestitve in teste. |
| `backend/sql/002-komentar-prijave.sql` | Nova migracija za **obstoječe** baze (lokalna in produkcijska na Railwayu): `CREATE TABLE IF NOT EXISTS komentar_prijave (...)`. |
| `backend/tests/conftest.py` | `"komentar_prijave"` na začetek seznama `TABELE` (otroška tabela pred `prijava_tezave`). |

**Produkcija:** po združitvi PR-ja moraš `002-komentar-prijave.sql` ročno izvesti na bazi na Railwayu, sicer stran
prijave v produkciji pade. Navodilo bo v opisu PR-ja.

## 2. Repozitorij: `backend/app/repositories/komentarji.py` (nova datoteka)

```python
def za_prijavo(k, id_prijave):
    """Komentarji prijave z imenom avtorja, od najstarejšega (K3)."""
    # SELECT kp.id, kp.besedilo, kp.ustvarjen_ob, u.ime AS avtor_ime, u.priimek AS avtor_priimek
    # FROM komentar_prijave kp JOIN uporabnik u ON u.id = kp.avtor_id
    # WHERE kp.prijava_id = %s ORDER BY kp.ustvarjen_ob, kp.id

def ustvari(k, id_prijave, id_avtorja, besedilo, cas):
    # INSERT INTO komentar_prijave (prijava_id, avtor_id, besedilo, ustvarjen_ob) VALUES (%s, %s, %s, %s)
```

Za zaklepanje prijave se uporabi obstoječi `repositories/prijave.zakleni(k, id_prijave)` (`SELECT ... FOR UPDATE`).

## 3. Storitev: `backend/app/services/komentarji.py` (nova datoteka)

```python
NAJVECJA_DOLZINA = 2000

def je_udelezenec(uporabnik, prijava) -> bool:
    """Prijavitelj, odgovorni skrbnik ali administrator (K1)."""

def lahko_komentira(uporabnik, prijava) -> bool:
    """Udeleženec in prijava ni rešena: za prikaz obrazca v predlogi."""

def dodaj(uporabnik, id_prijave, besedilo) -> int:
```

Potek `dodaj` (vrstni red po skillu):

1. Besedilo `.strip()`; prazno → `PoslovnaNapaka("Vnesi besedilo komentarja.")`; daljše od 2000 →
   `PoslovnaNapaka("Komentar je lahko dolg največ 2000 znakov.")` (K2, K5).
2. `with transakcija() as k:`
   - `prijava = repo_prijave.zakleni(k, id_prijave)`; `None` → `PoslovnaNapaka("Prijava ne obstaja.")` (K6).
   - ni udeleženec → `Prepovedano()` → 403 (K1). Pravice se preverijo pred stanjem, zato tuj uporabnik pri rešeni
     prijavi dobi 403 in ne izve ničesar o stanju.
   - `status == "resena"` → `PoslovnaNapaka("Prijava je rešena, novih komentarjev ni mogoče dodati.")` (K4).
   - `repo_komentarji.ustvari(k, ..., zdaj_utc())`, vrne id.

**Sočasnost (K7, ADR-0006):** `zakleni` zaklene vrstico prijave do konca transakcije. Zaključek prijave
(`UPDATE ... WHERE status = 'v_obravnavi'`) zaklene isto vrstico, zato se operaciji izvedeta zaporedno: komentar,
oddan med zaključkom, počaka in nato prebere stanje `resena` ter je zavrnjen. Enako velja za prerazporeditev
(komentar prejšnjega skrbnika po prerazporeditvi je zavrnjen z 403).

## 4. Obrazec: `backend/app/obrazci.py`

```python
class ObrazecKomentar(FlaskForm):
    besedilo = TextAreaField("Nov komentar", filters=[_ocisti],
                             validators=[DataRequired(OBVEZNO), Length(max=2000, message="...")])
    potrdi = SubmitField("Dodaj komentar")
```

Validacija obrazca je prva ovira, storitev pa pravila preveri še enkrat (velja tudi za zahteve mimo obrazca).

## 5. Poti: `backend/app/prijave.py` (obstoječ modul, brez novega blueprinta)

- **`podrobnosti` (GET, sprememba):** v istem bloku `transakcija()` prebere še `repo_komentarji.za_prijavo(...)`;
  predlogi poda `komentarji`, `komentar=ObrazecKomentar()` in `lahko_komentira=storitev_komentarjev.lahko_komentira(...)`.
- **`komentar` (nova): `POST /prijave/<id_prijave>/komentarji`**, `@login_required` (vloga ni dovolj, pravico
  določa vloga v prijavi, zato jo preveri storitev).
  - Neveljaven obrazec → napake s `flash(..., "napaka")`, kot pri `zakljucek`.
  - Klic `storitev_komentarjev.dodaj`; `PoslovnaNapaka` → `flash(e.sporocilo, "napaka")`; `Prepovedano` obravnava
    obstoječi `errorhandler` (403).
  - Uspeh → `flash("Komentar je dodan.", "uspeh")`.
  - Vedno preusmeritev na `prijave.podrobnosti` s sidrom `#komentarji` (PRG). Pri neobstoječi prijavi ta stran vrne 404 (K6).
- Docstring modula dopolnim z `(US-09)`.

Znana omejitev: ob neveljavnem vnosu se po preusmeritvi vneseno besedilo izgubi (enako kot pri obstoječem zaključku).

## 6. Predloga: `frontend/templates/prijave/podrobnosti.html`

Nov razdelek pod mrežo `mreza-2`, viden vsem, ki vidijo prijavo:

```jinja
<section class="kartica" id="komentarji">
  <h2>Komentarji</h2>
  {% if komentarji %}
    <ul class="komentarji">
      {% for kom in komentarji %}
        <li>
          <div class="komentar-glava">{{ kom.avtor_ime }} {{ kom.avtor_priimek }} · {{ kom.ustvarjen_ob | cas }}</div>
          <p class="besedilo">{{ kom.besedilo }}</p>
        </li>
      {% endfor %}
    </ul>
  {% else %}<p class="prazno">Ni komentarjev.</p>{% endif %}

  {% if lahko_komentira %}  … obrazec (hidden_tag, m.polje(komentar.besedilo, rows=3, maxlength=2000), gumb)
  {% elif prijava.status == "resena" %}<p class="namig">Prijava je rešena, novih komentarjev ni mogoče dodati.</p>{% endif %}
</section>
```

- Uporabljeni so obstoječi CSS razredi (`komentarji`, `komentar-glava`, `besedilo` s `pre-wrap` za prelome vrstic,
  `prazno`, `namig`); CSS se ne spremeni.
- Jinja samodejno ubeži HTML, zato se besedilo prikaže kot navadno besedilo (zahteva 8).

## 7. Testi: `backend/tests/test_komentarji.py` (nova datoteka, skill `pisanje-testov`)

Fixture `podatki`: učitelj (prijavitelj), drug učitelj, odgovorni skrbnik, drug skrbnik, administrator, prijava v
obravnavi (`ustvari_prevzeto_prijavo`).

| Kriterij | Testi |
| --- | --- |
| K1 | prijavitelj / odgovorni skrbnik / administrator dodajo komentar (parametrizirano); administrator pri prijavi »nova«; drug učitelj → 403; drug skrbnik → 403; v vseh zavrnitvah `stevilo_vrstic("komentar_prijave") == 0` |
| K2 | komentar je shranjen s `prijava_id`, `avtor_id`, `ustvarjen_ob`, besedilo brez presledkov na robu; prazno in samo presledki → sporočilo, nič shranjeno |
| K3 | trije komentarji različnih avtorjev se prikažejo po vrsti; drug skrbnik vidi komentarje, a nima obrazca; drug učitelj ne vidi strani (403) |
| K4 | rešena prijava: komentarji prikazani, obrazca ni, neposreden POST zavrnjen s sporočilom, nič shranjeno |
| K5 | 2000 znakov uspe, 2001 zavrnjeno |
| K6 | neobstoječa prijava → 404 po preusmeritvi; neprijavljen → 302 na `/prijava` |
| K7 | ločena povezava zaklene prijavo in jo zaključi brez potrditve; `storitev.dodaj` v drugi niti čaka; po potrditvi zaključka je komentar zavrnjen (`PoslovnaNapaka`), nič shranjeno. Brez `FOR UPDATE` bi test padel. |
| zahteva 8 | besedilo `<script>` se prikaže ubežano (`&lt;script&gt;`) |

Obstoječi testi se ne spreminjajo (razen seznama `TABELE` v `conftest.py`).

## 8. Dokumentacija

- `docs/03-podatkovni-model.md`: tabela `komentar_prijave` v opisu entitet in ER diagramu; razdelek o kasnejši razširitvi posodobljen.
- `README.md`: v »Zgradba kode« nova datoteka migracije; navodilo za `002-komentar-prijave.sql` pri obstoječi bazi.
- `tasks.md`: naloge označene z `[x]`.

## 9. Preverjanje

`ruff check backend`, `djlint frontend/templates --lint`, `pytest -rs`. Lokalno MySQL ne teče, zato bodo testi z
bazo pognani v CI (job `test`, MySQL 8.4); v PR bo navedeno, koliko testov je lokalno preskočenih.

## Tveganja

| Tveganje | Ukrep |
| --- | --- |
| Produkcijska baza nima tabele → stran prijave vrne 500 | Migracija `002` in navodilo v PR; izvesti takoj po združitvi |
| Sočasen komentar in zaključek | Zaklepanje vrstice prijave (K7) in test |
| Komentar z HTML/JS | Samodejno ubežanje v Jinji in test |
