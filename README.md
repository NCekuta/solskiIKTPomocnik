# Šolski IKT pomočnik

[![CI/CD](https://github.com/NCekuta/solskiIKTPomocnik/actions/workflows/ci-cd.yml/badge.svg)](https://github.com/NCekuta/solskiIKTPomocnik/actions/workflows/ci-cd.yml)

**Nameščena aplikacija:** <https://aplikacija-production-0bc00fea.up.railway.app>

Spletna aplikacija za **rezervacijo skupne šolske IKT-opreme** (prenosniki, projektorji, kompleti tablic) ter **prijavo in obravnavo tehničnih težav** znotraj ene šole.

Narejen je celoten obseg MVP: prijava in vloge (učitelj, IKT skrbnik, administrator), upravljanje uporabnikov, učilnic in opreme, preverjanje razpoložljivosti, rezervacija brez prekrivanja terminov, pregled in preklic rezervacij, prijava težav, njihova obravnava (prevzem, zaključek, prerazporeditev) ter označevanje nedelujoče opreme. Od nadgradenj so narejeni komentarji pri prijavi (F09, US-09) in statistika uporabe in težav (F12, US-12).

Uporabljene tehnologije: Python 3 s Flaskom, MySQL 8.4, Jinja predloge, Flask-Login in Flask-WTF.

## CI/CD cevovod

Cevovod (`.github/workflows/ci-cd.yml`) se zažene ob vsakem pull requestu in pushu na `main`:

| Faza | Kaj naredi |
| --- | --- |
| `lint` | Preveri kodo backenda (Ruff) in Jinja predloge frontenda (djLint). |
| `build` | Namesti odvisnosti (s predpomnjenjem pip), preveri, da se aplikacija ustvari, in jo shrani kot artefakt `aplikacija`. |
| `test` | Zažene teste na MySQL bazi in shrani poročilo o pokritosti kode kot artefakt `pokritost-kode`. |
| `deploy` | Samo ob pushu na `main` in po uspešnih `lint`, `build` in `test`: artefakt iz joba `build` namesti na Railway (okolje `production`). |

Pull requesta v `main` ni mogoče združiti, dokler `lint`, `build` in `test` niso uspešni.

## Namestitev in zagon (Windows PowerShell)

Vsi ukazi se izvedejo v korenski mapi projekta.

### 1. Virtualno okolje in knjižnice

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

### 2. Nastavitve (.env)

```powershell
Copy-Item .env.example .env
python -c "import secrets; print(secrets.token_hex(32))"
```

V datoteko `.env` vpiši izpisano vrednost kot `SECRET_KEY` in izberi geslo za bazo (`DB_PASSWORD`). Datoteka `.env` se ne shrani v Git. Če katera obvezna nastavitev manjka, aplikacija ob zagonu izpiše, katera.

### 3. Baza

Kopiraj pripravljalno skripto in vanjo namesto `GESLO_APLIKACIJE` vpiši isto geslo kot `DB_PASSWORD` v `.env`:

```powershell
Copy-Item backend\sql\000-priprava.example.sql backend\sql\local-priprava.sql
```

Nato skripto izvedi kot uporabnik `root`:

```powershell
& "C:\Program Files\MySQL\MySQL Server 8.4\bin\mysql.exe" -u root -p --default-character-set=utf8mb4 -e "source backend/sql/local-priprava.sql"
```

Skripta izbriše in na novo ustvari bazi `solski_ikt` (glavna) in `solski_ikt_test` (za teste), ustvari uporabnika `solski_ikt_app` in naloži shemo iz `backend/sql/001-schema.sql`. Datoteke `local-*.sql` so v `.gitignore`, ker vsebujejo geslo.

**Obstoječa baza:** če je bila baza ustvarjena pred dodajanjem komentarjev, nanjo izvedi še migracijo
(enako velja za produkcijsko bazo na Railwayu):

```powershell
& "C:\Program Files\MySQL\MySQL Server 8.4\bin\mysql.exe" -u root -p solski_ikt -e "source backend/sql/002-komentar-prijave.sql"
```

### 4. Prvi administrator

```powershell
flask --app backend/app create-admin
```

Ukaz vpraša za ime, priimek, e-poštni naslov in geslo (vsaj 8 znakov). Javne registracije ni: nadaljnje račune ustvari administrator v aplikaciji (meni **Uporabniki**).

### 5. Zagon

```powershell
flask --app backend/app run --debug
```

Aplikacija je dostopna na <http://127.0.0.1:5000>.

## Testi

```powershell
python -m pytest
```

Testi z bazo uporabljajo ločeno bazo `solski_ikt_test` in jo pred vsakim testom izpraznijo, glavne baze ne spreminjajo. Če baza ni dosegljiva, se ti testi preskočijo (razlog izpiše `python -m pytest -rs`).

## Zgradba kode

| Pot | Vsebina |
| --- | --- |
| `backend/app/__init__.py` | `create_app`: nastavitve, registracija modulov, strani z napakami |
| `backend/app/config.py` | Branje nastavitev iz `.env` |
| `backend/app/db.py` | Povezava z bazo na zahtevo, pomočnik `transakcija()` |
| `backend/app/auth.py` | Prijava, odjava, nalaganje uporabnika, dekorator `zahteva_vlogo` |
| `backend/app/vloge.py` | Seznam vlog in njihovi nazivi |
| `backend/app/admin.py` | Strani za administratorja (uporabniki) |
| `backend/app/statistika.py` | Statistika uporabe opreme in težav za izbrano obdobje (US-12) |
| `backend/app/api.py` | JSON API `/api/...` z API ključem za MCP strežnik ([ADR-0007](docs/adr/0007-api-kljuc-za-agentov-racun.md)) |
| `mcp-server/` | MCP strežnik za uporabo aplikacije prek agenta ([navodila](mcp-server/README.md)) |
| `backend/app/services/` | Poslovna pravila (npr. preverjanje podatkov novega računa) |
| `backend/app/repositories/` | SQL-poizvedbe s parametri `%s` |
| `backend/app/obrazci.py` | Obrazci Flask-WTF z zaščito CSRF |
| `backend/app/cli.py` | Ukaz `create-admin` |
| `backend/sql/` | Shema baze (`001-schema.sql`), migracije za obstoječe baze (`002-...`) in pripravljalna skripta |
| `backend/tests/` | Testi (pytest) |
| `frontend/templates/`, `frontend/static/` | Jinja predloge in CSS |
| `docs/` | Projektna dokumentacija |

## Dokumentacija

| Dokument | Vsebina |
| --- | --- |
| [01 – Zasnova rešitve](docs/01-zasnova-resitve.md) | Ideja, problem, ciljni uporabniki in primer uporabe |
| [02 – Funkcionalnosti in obseg](docs/02-funkcionalnosti-in-obseg.md) | Vloge, funkcionalnosti, obseg MVP in nadgradnje |
| [03 – Podatkovni model](docs/03-podatkovni-model.md) | Entitete, povezave, omejitve in indeksi |
| [04 – Arhitektura in tehnološki sklad](docs/04-arhitektura-in-tehnoloski-sklad.md) | Zgradba sistema, tehnologije in lokalni zagon |
| [05 – Uporabniške zgodbe](docs/05-uporabniske-zgodbe.md) | Uporabniške zgodbe s sprejemnimi kriteriji |
| [06 – Wireframes](docs/06-wireframes.md) | Žični prikazi ključnih zaslonov |
| [Arhitekturne odločitve (ADR)](docs/adr/) | Zapisi arhitekturnih odločitev po predlogi MADR |

## Agentno programiranje

Projekt je pripravljen za delo s kodirnim agentom **Claude Code** (model Claude Opus 5.5). Agent v repozitoriju najde
navodila in konvencije, ponovljive postopke (skills), povratne informacije (lint, testi, hook) in dostop do GitHuba (MCP).

### Zagon agenta na projektu

1. Namesti Claude Code: razširitev **Claude Code** za VS Code ali CLI (PowerShell: `irm https://claude.ai/install.ps1 | iex`).
2. Pripravi okolje projekta po razdelku [Namestitev in zagon](#namestitev-in-zagon-windows-powershell) (venv, `.env`, baza), da
   agent lahko poganja lint in teste.
3. Za GitHub MCP ustvari *fine-grained personal access token* samo za ta repozitorij (Contents, Pull requests, Issues:
   read and write; Actions: read-only) in ga shrani v okoljsko spremenljivko, nato ponovno zaženi VS Code oz. terminal:

   ```powershell
   [Environment]::SetEnvironmentVariable("GITHUB_PERSONAL_ACCESS_TOKEN", "<žeton>", "User")
   ```

4. V korenski mapi projekta zaženi `claude` (ali odpri panel Claude Code v VS Code) in potrdi zaupanje mapi.
5. Preveri nastavitev: `/mcp` mora prikazati strežnik `github` kot povezan, `/hooks` pa hook `PostToolUse`.
6. Neobvezno, za uporabo aplikacije prek agenta: nastavi lasten MCP strežnik `ikt-pomocnik` po navodilih v
   [mcp-server/README.md](mcp-server/README.md) (agentov račun, API ključ, zagnan backend).

Agent ob zagonu sam prebere `CLAUDE.md` → `AGENTS.md`. Skill uporabi sam, ko opis ustreza nalogi, lahko pa ga pokličeš
tudi ročno (`/nova-funkcionalnost`, `/pisanje-testov`). Nova funkcionalnost se razvija po specifikacijskem toku
`spec.md` → `plan.md` → `tasks.md` → implementacija → pull request.

### Datoteke za agenta

| Pot | Vsebina |
| --- | --- |
| `AGENTS.md` | Glavna navodila: ukazi, struktura, dokumentacija, konvencije, zaščitene datoteke, varnost |
| `CLAUDE.md` | Samo `@AGENTS.md` (Claude Code prebere `CLAUDE.md`, ta pa vključi `AGENTS.md`) |
| `.claude/settings.json` | Dovoljenja agenta (`allow`, `ask`, `deny`), hook in odobritev MCP strežnika |
| `.claude/hooks/lint_po_urejanju.py` | Hook: po vsakem urejanju zažene Ruff (`.py`) oz. djLint (predloge) za spremenjeno datoteko |
| `.claude/skills/nova-funkcionalnost/` | Skill: nova stran ali končna točka skozi vse sloje (repozitorij → storitev → pot → predloga) |
| `.claude/skills/pisanje-testov/` | Skill: testi po konvencijah projekta in predloga testnega modula `predloga_testa.py` |
| `.mcp.json` | MCP strežnika: `github` (PR-ji, issueji, GitHub Actions; žeton iz okoljske spremenljivke) in `ikt-pomocnik` |
| `mcp-server/` | Lasten MCP strežnik `ikt-pomocnik`: 7 orodij in 2 vira nad JSON API-jem aplikacije ([README](mcp-server/README.md)) |
| `docs/` | Dokumentacija projekta: uporabniške zgodbe, podatkovni model, arhitektura, ADR-ji, wireframi |
| `docs/specs/NNN-<ime>/` | Specifikacija, načrt in naloge posamezne funkcionalnosti (`spec.md`, `plan.md`, `tasks.md`) |
| `.claude/settings.local.json` | Osebne nastavitve posameznika (ni v Gitu) |

## Način dela (GitHub Flow)

Vse spremembe nastanejo na ločeni veji (npr. `razvoj2`) in se v `main` združijo prek pull requesta.

## Avtor

Hušidić Merih
