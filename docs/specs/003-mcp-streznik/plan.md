# Tehnični načrt 003: MCP strežnik za aplikacijo

- **Specifikacija:** [spec.md](spec.md) (kriteriji M1–M6)
- **Stanje:** potrjen (pregledal uporabnik, 4. 12. 2026), vključno s spremembami zaščitenih datotek iz A2 in B2
- **Pripravil:** Claude Code (Opus 5.5) po skillih `nova-funkcionalnost` in `pisanje-testov`

Delo ima dva dela: (A) JSON API v obstoječem backendu z API ključem in (B) MCP strežnik v `mcp-server/`, ki ta API
kliče. Baza se ne spremeni.

```text
Claude Code ──stdio──> mcp-server/streznik.py ──HTTP + Bearer ključ──> Flask /api/... ──> storitve ──> MySQL
```

## A1. Odločitev o avtentikaciji: nov ADR-0007

ADR-0004 pravi, da sistem žetonov za API ni potreben, ker ni drugih odjemalcev. MCP strežnik je tak odjemalec, zato
dodam **ADR-0007 »API ključ za agentov račun«** (ADR-0004 ostane veljaven za brskalnik). Obravnavane možnosti:

| Možnost | Zakaj (ne) |
| --- | --- |
| MCP se prijavi prek obrazca `/prijava` z geslom agenta | Mora razčlenjevati HTML in žeton CSRF, sejni piškotek; krhko |
| **API ključ v okolju + ločen agentov račun** (izbrano) | Preprosto, brez spremembe baze; dejanja so zapisana na agentov račun in omejena z njegovo vlogo |
| Ključi v bazi (več ključev, preklic) | Sprememba sheme in migracija; za enega agenta nepotrebno |

## A2. Nastavitve (zaščiteno: potrebna potrditev)

- `backend/app/config.py`: neobvezni `API_KLJUC` in `API_UPORABNIK` (e-naslov agentovega računa). Prazno → API izklopljen.
- `.env.example`: obe spremenljivki z navodilom, kako ustvariti ključ (`python -c "import secrets; print(secrets.token_urlsafe(32))"`).

## A3. API: `backend/app/api.py` (nov blueprint `api`, predpona `/api`)

- **Avtentikacija** (`@zahteva_api_kljuc`): glava `Authorization: Bearer <ključ>`, primerjava s
  `hmac.compare_digest`; uporabnik se naloži iz baze po `API_UPORABNIK` in mora biti aktiven (M1). Brez seje in
  piškotkov, zato je blueprint izvzet iz CSRF (`csrf.exempt`), kar je varno, ker brskalnik ključa ne pošlje sam.
- **Napake** v JSON prek `errorhandler` blueprinta: `PoslovnaNapaka` → 400, `Prepovedano` → 403, 404, 401.
- **Vhod:** telo mora biti JSON objekt; tipi in dolžine se preverijo (400), nato storitev preveri še svoja pravila.
- Časi v odgovorih so v lokalnem času ISO 8601 z zamikom (npr. `2026-12-04T10:15:00+01:00`).

| Metoda in pot | Storitev / repozitorij | Opomba |
| --- | --- | --- |
| `GET /api/oprema?stanje=` | `repo_oprema.vsa` | filter `uporabna`/`nedelujoca` |
| `GET /api/ucilnice` | `repo_ucilnice.vse` | za vir v MCP |
| `GET /api/prijave?status=&oprema_id=` | `repo_prijave.vse` / `za_prijavitelja` | skrbnik vidi vse, učitelj svoje (`lahko_vidi`) |
| `GET /api/prijave/<id>` | `repo_prijave.najdi`, `repo_komentarji.za_prijavo` | 403 po `lahko_vidi`, 404 |
| `POST /api/prijave` | `storitev_prijav.oddaj` | `naslov` ≤150, `opis` ≤5000, `oprema_id`/`ucilnica_id` → 201 `{id}` |
| `POST /api/prijave/<id>/prevzem` | `storitev_prijav.prevzemi` | 403 za učitelja |
| `POST /api/prijave/<id>/komentarji` | `storitev_komentarjev.dodaj` | `besedilo` ≤2000 → 201 `{id}` |
| `GET /api/statistika?od=&do=` | `storitev_statistike.izracunaj` | privzeto tekoči mesec |

Filtriranje seznama prijav po opremi doda neobvezen parameter v `repo_prijave.vse` (obstoječi klici se ne spremenijo).
Blueprint se registrira v `__init__.py`.

## B1. MCP strežnik: `mcp-server/`

| Datoteka | Vsebina |
| --- | --- |
| `streznik.py` | `MCPServer("solski-ikt-pomocnik")` (SDK 2.x, prej `FastMCP`), orodja in viri, zagon `stdio` |
| `odjemalec.py` | HTTP odjemalec (`httpx2`): URL in ključ iz okolja, napake API-ja → `ToolError` s sporočilom |
| `viri/podatkovni-model.md` | Kratek opis entitet, stanj, vlog in pravil za vir |
| `requirements.txt` | `mcp==2.3.0` (z njim pride HTTP odjemalec `httpx2`); ločeno od korenskega, ker se ne namesti na Railway |
| `.env.example` | `IKT_API_URL`, `IKT_API_KLJUC` (prazno) |
| `README.md` | zagon, nastavitev, orodja, viri, primer uporabe z agentom |
| `tests/test_streznik.py` | testi validacije in pretvorbe napak z lažnim HTTP (`httpx2.MockTransport`), brez backenda |

**Orodja** (argumenti z `Annotated[..., Field(...)]`, SDK iz njih zgradi JSON shemo in vnos preveri):

| Orodje | Vrsta | Argumenti in validacija |
| --- | --- | --- |
| `seznam_opreme` | branje | `stanje`: `Literal["uporabna", "nedelujoca"]` ali brez |
| `seznam_prijav` | branje | `status`: `Literal["nova", "v_obravnavi", "resena"]` ali brez; `oprema_id` ≥ 1 |
| `podrobnosti_prijave` | branje | `id_prijave` ≥ 1; vrne tudi komentarje |
| `statistika` | branje | `od`, `do`: datum `YYYY-MM-DD` (oba ali nobeden), `od ≤ do` |
| `oddaj_prijavo` | pisanje | `naslov` 1–150, `opis` 1–5000 znakov, `oprema_id` in/ali `ucilnica_id` (vsaj eden) |
| `prevzemi_prijavo` | pisanje | `id_prijave` ≥ 1 |
| `dodaj_komentar` | pisanje | `id_prijave` ≥ 1, `besedilo` 1–2000 znakov |

**Viri:** `ikt://podatkovni-model` (statičen Markdown: entitete, stanja prijav, vloge, pravila komentarjev in
statistike) in `ikt://ucilnice` (sproti iz `GET /api/ucilnice`).

## B2. Konfiguracija agenta (zaščiteno: potrebna potrditev)

- `.mcp.json`: strežnik `ikt-pomocnik` (`type: stdio`, ukaz Python iz `venv`, argument `mcp-server/streznik.py`);
  ključ se **ne** zapiše, strežnik ga prebere iz okolja ali `mcp-server/.env`.
- `.claude/settings.json`: `ikt-pomocnik` v `enabledMcpjsonServers`; pisalna orodja (`oddaj_prijavo`,
  `prevzemi_prijavo`, `dodaj_komentar`) v `ask`, da agent pred spremembo podatkov vpraša.
- `AGENTS.md`: v »MCP« opis strežnika `ikt-pomocnik`, v »Struktura« mapa `mcp-server/`, v »Ukazi« lint in testi MCP.
- `.github/workflows/ci-cd.yml`: v job `lint` še `ruff check mcp-server`; v job `test` namestitev
  `mcp-server/requirements.txt` in `pytest mcp-server/tests`, da cevovod preverja tudi MCP strežnik.

## Testi

- `backend/tests/test_api.py` (z bazo, skill `pisanje-testov`): M1 (brez ključa, napačen ključ, API izklopljen,
  deaktiviran račun), M2 (agent kot učitelj ne more prevzeti, ne vidi tuje prijave, nima statistike → 403, baza
  nespremenjena), M3 (prazen naslov, predolg komentar, telo ni JSON → 400), uspešni klici vseh končnih točk in 404.
- `mcp-server/tests/test_streznik.py` (brez baze): seznam orodij in virov, shema zavrne neveljaven vnos, napaka API-ja
  postane sporočilo, glava `Authorization` je poslana.

## Ročni koraki uporabnika (agent ne bere `.env`)

1. V aplikaciji (administrator) ustvari račun `agent@...` z vlogo **IKT skrbnik**.
2. Ustvari ključ in ga vpiši v `.env` (`API_KLJUC`, `API_UPORABNIK`) ter v `mcp-server/.env` (`IKT_API_KLJUC`).
3. Zaženi backend (`flask --app backend/app run`) in znova zaženi Claude Code, da naloži nov MCP strežnik.

Nato agent opravi demonstracijsko nalogo (M5), npr. »Poglej statistiko za ta mesec, poišči opremo z največ
prijavami, prevzemi njene nove prijave in pri vsaki dodaj komentar.« Potek gre v `mcp-server/README.md` in v PR.

## Tveganja

| Tveganje | Ukrep |
| --- | --- |
| Uhajanje ključa | Samo v `.env` (v `.gitignore`, deny za branje v `settings.json`); primerjava v konstantnem času |
| Agent naredi preveč | Agentov račun ima vlogo IKT skrbnik (ne administrator); pisalna orodja zahtevajo potrditev |
| CSRF na API | API ne uporablja piškotkov, samo glavo z ključem |
| API in strani se razideta v pravilih | API kliče iste storitve kot strani; pravil ne podvaja |
