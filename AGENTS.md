# AGENTS.md

Navodila za kodirne agente na projektu **Šolski IKT pomočnik**. To je spletna aplikacija (Flask + MySQL) za rezervacijo
šolske IKT-opreme ter prijavo in obravnavo tehničnih težav. Vse (koda, komentarji, besedila v vmesniku, dokumentacija,
commiti) je v **slovenščini**.

## Ukazi

Vsi ukazi se izvedejo v korenski mapi projekta. Okolje je Windows (PowerShell), virtualno okolje je v `venv/`.
Če okolje ni aktivirano, namesto `python` uporabi `.\venv\Scripts\python`.

| Namen | Ukaz |
| --- | --- |
| Namestitev | `python -m venv venv`, `.\venv\Scripts\Activate.ps1`, `python -m pip install -r requirements.txt` |
| Nastavitve | `Copy-Item .env.example .env` (vrednosti vpiše uporabnik, ne agent) |
| Zagon | `flask --app backend/app run --debug` → <http://127.0.0.1:5000> |
| Prvi administrator | `flask --app backend/app create-admin` |
| Lint backend | `python -m ruff check backend` |
| Lint frontend | `python -m djlint frontend/templates --lint` |
| Vsi testi | `python -m pytest -rs` |
| En test | `python -m pytest backend/tests/test_prijave.py::test_prijava_samo_na_ucilnico` |
| Pokritost (kot v CI) | `python -m pytest --cov=app --cov-report=term` |
| MCP strežnik | namestitev `python -m pip install -r mcp-server/requirements.txt`, lint `python -m ruff check mcp-server`, testi `python -m pytest mcp-server/tests` |

Frontend nima ločenega builda: to so Jinja predloge in CSS, ki jih izriše Flask. Za frontend je zato edini senzor djLint.

**Testi in baza:** testi z bazo uporabljajo samo testno bazo `solski_ikt_test` (glavne baze nikoli ne spreminjajo).
Če MySQL ni dosegljiv, se ti testi **preskočijo** (`s` v izpisu). Preskočen test ni uspešen test, zato v poročilu
vedno navedi število uspešnih, padlih in preskočenih testov. V CI (job `test`) tečejo na MySQL 8.4.

## Struktura projekta

| Pot | Vsebina |
| --- | --- |
| `backend/app/__init__.py` | `create_app()`, registracija blueprintov, strani z napakami |
| `backend/app/{auth,oprema,rezervacije,prijave,statistika,admin}.py` | Poti (Flask blueprinti): tanke, brez SQL in poslovnih pravil |
| `backend/app/api.py` | JSON API `/api/...` z API ključem za MCP strežnik (ADR-0007); kliče iste storitve kot strani |
| `mcp-server/` | MCP strežnik (Python SDK, stdio): orodja in viri nad API-jem; `README.md` opisuje zagon |
| `backend/app/services/` | Poslovna pravila, preverjanje pravic, transakcije |
| `backend/app/repositories/` | Samo SQL-poizvedbe, ena datoteka na tabelo |
| `backend/app/obrazci.py` | Obrazci Flask-WTF (CSRF) |
| `backend/app/{db,napake,cas,vloge,config,cli}.py` | Baza in `transakcija()`, izjeme, čas UTC↔lokalni, vloge, `.env`, ukaz `create-admin` |
| `backend/sql/001-schema.sql` | Shema baze (edini vir resnice) |
| `backend/tests/` | Testi pytest; `conftest.py` vsebuje fixture in pomočnike za pripravo podatkov |
| `frontend/templates/` | Jinja predloge po modulih; `base.html` in makri v `_makri.html` |
| `frontend/static/css/style.css` | Edina CSS datoteka |
| `docs/` | Dokumentacija, ADR-ji, wireframi, specifikacije (`docs/specs/`) |
| `.github/workflows/ci-cd.yml` | CI/CD: lint → build → test → deploy (Railway, samo ob pushu na `main`) |

## Dokumentacija: kdaj jo prebrati

- **Pred delom na funkcionalnosti:** `docs/05-uporabniske-zgodbe.md` (US-01 do US-15 s sprejemnimi kriteriji) in
  `docs/02-funkcionalnosti-in-obseg.md` (vloge, pravila rezervacij in prijav, kaj je zunaj obsega).
- **Pred spremembo baze ali poizvedb:** `docs/03-podatkovni-model.md` in `backend/sql/001-schema.sql`.
- **Pred arhitekturno odločitvijo** (nova knjižnica, nov vzorec, sprememba prijave ali baze): `docs/04-arhitektura-in-tehnoloski-sklad.md`
  in `docs/adr/`. Sprejetim ADR-jem ne nasprotuj; če je odločitev treba spremeniti, predlagaj nov ADR.
- **Pred novo stranjo:** `docs/06-wireframes.md` in `docs/wireframes/`.
- **Nova funkcionalnost** se razvija po specifikacijskem toku v `docs/specs/NNN-<ime>/`: `spec.md` → `plan.md` →
  `tasks.md` → implementacija. Pred implementacijo naj uporabnik potrdi `plan.md`.

## Arhitektura in konvencije kodiranja

- **Sloji:** pot → storitev → repozitorij. Pot prebere obrazec, pokliče storitev in izriše predlogo.
  Repozitorij ne preverja pravic, pot ne vsebuje SQL.
- **SQL** je samo v `repositories/`, vedno s parametri `%s`. Nikoli ne vstavljaj vrednosti v SQL z f-stringom.
  Funkcije repozitorija kot prvi argument prejmejo kazalec `k`.
- **Transakcije:** vsak dostop do baze poteka v `with transakcija() as k:` (`db.py`). Operacije, pri katerih je
  pomembna sočasnost, uporabljajo zaklepanje ali pogojni `UPDATE ... WHERE status = ...` (ADR-0006).
- **Pravice:** pot zaščiti `@login_required` ali `@zahteva_vlogo("ikt_skrbnik")` (vloge so v `vloge.py`, višja
  vloga ima pravice nižjih). Storitev pravice preveri še sama in sproži `Prepovedano` (→ 403).
- **Napake:** kršitev poslovnega pravila sproži `PoslovnaNapaka("sporočilo za uporabnika")`. Pot jo ujame in prikaže
  s `flash(e.sporocilo, "napaka")`, uspeh pa s `flash(..., "uspeh")`.
- **Čas:** v Pythonu so vsi časi naivni `datetime` v UTC (`cas.zdaj_utc()`). Lokalni čas (Europe/Ljubljana) se
  uporablja samo na robu: pri branju obrazca (`cas.v_utc`) in pri prikazu (filter `|cas`).
- **Poimenovanje:** slovenska imena v `snake_case` brez šumnikov v identifikatorjih (`ustvari_prijavo`, `id_prijave`,
  `repo_prijave`, `storitev`), konstante z velikimi črkami (`STATUSI`). Šumniki so dovoljeni v nizih in komentarjih.
  Vsak modul ima docstring, ki navede povezano uporabniško zgodbo (npr. `(US-05)`).
- **Slog:** Ruff (pravila E, F, W), največ 120 znakov v vrstici.
- **Predloge:** začnejo se z `{% extends "base.html" %}` in `{% import "_makri.html" as m with context %}`.
  Vsak POST obrazec vsebuje `{{ obrazec.hidden_tag() }}`. Povezavo na stran, ki morda ne obstaja, zaščiti z `ima_pot()`.
- **Testi:** datoteka `test_<podrocje>.py` in funkcija `test_<kaj>_<pricakovan_izid>`. Podatke pripravi s pomočniki
  iz `conftest.py` (`ustvari_uporabnika`, `prijavi`, `ustvari_opremo`, ...). Za vsak sprejemni kriterij napiši vsaj en
  test, tudi za zavrnitev (403 ali sporočilo napake in nespremenjena baza, npr. `stevilo_vrstic`).
- **Nova tabela:** dodaj jo v `001-schema.sql` in v seznam `TABELE` v `conftest.py` (glej zaščitene datoteke). Za obstoječe
  baze (lokalna, Railway) dodaj še idempotentno migracijo `backend/sql/NNN-<ime>.sql`.
- **Urejanje datotek:** uporabljaj orodji Edit/Write, ne Python ali `sed` skript. Poti Windows vsebujejo `\`, ki ga skripte
  razumejo kot ubežni znak (npr. `\b` v `8.4\bin`). Po urejanju preveri `git diff`.

## Skills (`.claude/skills/`)

- `nova-funkcionalnost`: nova stran ali končna točka skozi vse sloje (repozitorij → storitev → obrazec → pot → predloga).
- `pisanje-testov`: testi po konvencijah projekta (fixture, kaj testirati) in predloga testnega modula.

## MCP (`.mcp.json`)

- `github`: GitHub MCP strežnik za PR-je, issueje in stanje CI. PR-je odpiraj vedno v `NCekuta/solskiIKTPomocnik`
  (fork od `hmerih22/solskiIKTPomocnik`), veja `main`.
- Žeton se prebere iz okoljske spremenljivke `GITHUB_PERSONAL_ACCESS_TOKEN` in ni zapisan v repozitoriju.
- `ikt-pomocnik`: lasten strežnik (`mcp-server/`) za **uporabo** aplikacije (oprema, prijave, statistika). Deluje kot
  agentov račun (IKT skrbnik) in potrebuje zagnan backend; ključ je v `mcp-server/.env`. Pisalna orodja so v `ask`.
- Združevanje PR-ja prek MCP je prepovedano (deny), spreminjanje datotek neposredno na GitHubu pa zahteva potrditev.

## Git

- Nikoli ne delaj neposredno na `main`. Ime veje je `<tip>/<kratek-opis>`, tip pa je `feat`, `fix`, `docs`, `test` ali `ci`.
- Sporočilo commita: `<tip>: kratek opis v slovenščini (#številka-issuea)`, npr. `fix: ukaz za zagon v railpack.json (#13)`.
- Spremembe pridejo v `main` samo prek pull requesta, ko so `lint`, `build` in `test` zeleni. Agent PR-ja ne združi sam.
- Pred pushem na obstoječo vejo prek GitHub MCP preveri, ali je njen PR še odprt. Po mergeu ustvari novo vejo iz `main`.

## Pred oddajo spremembe (obvezno)

Preden spremembo predstaviš kot končano ali jo commitaš, sam poženi:

1. `python -m ruff check backend`
2. `python -m djlint frontend/templates --lint`
3. `python -m pytest -rs`

Vsi trije morajo biti brez napak. Če kaj pade, popravi kodo. Testa ne spreminjaj ali briši samo zato, da bi uspel.
Če je test dokazano napačen, to izrecno povej. Če napake ne znaš odpraviti, se ustavi in poročaj.

## Brez izrecne potrditve uporabnika NE spreminjaj

- `backend/sql/` (shema in migracije). Produkcijska baza na Railwayu se ob deployu **ne** posodobi samodejno.
- `.github/workflows/` (CI/CD in deploy).
- Konfiguracije okolja: `.env`, `.env.example`, `backend/app/config.py`, `railpack.json`.
- `requirements.txt` (nove odvisnosti ali spremembe različic).
- Sprejeti ADR-ji v `docs/adr/` (namesto spremembe napiši nov ADR) in sprejemni kriteriji v `docs/05-uporabniske-zgodbe.md`.
- Nastavitve agenta: `AGENTS.md`, `CLAUDE.md`, `.claude/settings.json`, `.mcp.json`.

Ko je sprememba katere od teh datotek potrebna, najprej povej, kaj in zakaj želiš spremeniti, in počakaj na potrditev.

## Varnost

- Ne beri, ne izpisuj in ne commitaj skrivnosti: `.env`, `backend/sql/local-*.sql` (vsebujejo geslo baze), zasebni
  ključi (`*.pem`, `*.key`). Gesla in žetoni nikoli ne sodijo v kodo ali konfiguracijo, samo v okoljske spremenljivke.
- Ne izvajaj destruktivnih ukazov: `rm -rf`, `git push --force`, `git reset --hard`, `DROP DATABASE` ipd. Testi
  smejo spreminjati samo bazo `solski_ikt_test`.

Omejitve so tehnično nastavljene v `.claude/settings.json` (`permissions`):

- **deny:** branje `.env`, `backend/sql/local-*.sql`, `*.pem`, `*.key` in SSH ključev; `rm -rf`/`rm -r`,
  `Remove-Item -Recurse`, `git push --force`/`-f`, `git reset --hard`, `git clean`.
- **ask** (Claude Code vpraša za potrditev): urejanje zaščitenih datotek iz zgornjega seznama in `git push`.
- **allow:** lint, testi ter `git status`/`diff`/`log` tečejo brez vprašanja.

Pravila v `settings.json` niso popolna zaščita (npr. ukaz lahko skrivnost prebere na drug način), zato zgornja
pravila veljajo tudi, kadar jih nastavitve ne ujamejo. Osebne izjeme sodijo v `.claude/settings.local.json` (ni v Gitu).

**Hook:** po vsakem `Edit`/`Write` se zažene `.claude/hooks/lint_po_urejanju.py`, ki na spremenjeni `.py` datoteki
požene `ruff check --fix`, na predlogi pa `djlint --lint`. Če hook javi napake, jih popravi takoj.
