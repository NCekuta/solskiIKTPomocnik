# MCP strežnik za Šolski IKT pomočnik

MCP strežnik, prek katerega kodirni agent (npr. Claude Code) **uporablja** aplikacijo: pregleda opremo, prijave in
statistiko ter odda ali prevzame prijavo in doda komentar. Zgrajen je z uradnim Python SDK
([`mcp`](https://pypi.org/project/mcp/) 2.x, razred `MCPServer`), teče lokalno prek stdio in kliče JSON API backenda.

```text
Claude Code ──stdio──> mcp-server/streznik.py ──HTTP + Bearer ključ──> Flask /api/... ──> storitve ──> MySQL
```

Dejanja se izvedejo v imenu ločenega **agentovega računa** (vloga IKT skrbnik), zato veljajo ista pravila in pravice
kot v spletni aplikaciji. Odločitev je opisana v [ADR-0007](../docs/adr/0007-api-kljuc-za-agentov-racun.md),
specifikacija in načrt pa v [docs/specs/003-mcp-streznik](../docs/specs/003-mcp-streznik/).

| Datoteka | Vsebina |
| --- | --- |
| `streznik.py` | Orodja in viri, zagon `stdio` |
| `odjemalec.py` | HTTP odjemalec za API; prebere `IKT_API_URL` in `IKT_API_KLJUC`, napake pretvori v sporočila |
| `viri/podatkovni-model.md` | Vsebina vira `ikt://podatkovni-model` |
| `tests/test_streznik.py` | Testi brez backenda (lažni HTTP) |

## Zagon

Vsi ukazi se izvedejo v korenski mapi projekta (PowerShell, okolje `venv` iz glavnega README).

1. **Odvisnosti:** `python -m pip install -r mcp-server/requirements.txt`
2. **Agentov račun:** v aplikaciji se prijavi kot administrator in pod *Uporabniki* ustvari račun, npr.
   `agent@sola.si`, z vlogo **IKT skrbnik**. Geslo tega računa MCP strežnik ne potrebuje.
3. **API ključ:** ustvari ga z `python -c "import secrets; print(secrets.token_urlsafe(32))"` in ga vpiši:
   - v `.env` backenda: `API_KLJUC=<ključ>` in `API_UPORABNIK=agent@sola.si`,
   - v `mcp-server/.env` (kopija `mcp-server/.env.example`): `IKT_API_KLJUC=<ključ>`.

   Obe datoteki `.env` sta v `.gitignore`; ključ ne sme v repozitorij.
4. **Backend:** `flask --app backend/app run` (API je na <http://127.0.0.1:5000/api>).
5. **Agent:** strežnik je že v [`.mcp.json`](../.mcp.json) kot `ikt-pomocnik` in omogočen v `.claude/settings.json`.
   Znova zaženi Claude Code in z ukazom `/mcp` preveri, da je `ikt-pomocnik` povezan.

Ročni zagon (npr. za preizkus z MCP Inspectorjem): `python mcp-server/streznik.py`. Na Linuxu ali macOS je v
`.mcp.json` namesto `venv/Scripts/python.exe` pot `venv/bin/python`.

**Produkcija:** na Railwayu pri storitvi aplikacije nastavi spremenljivki `API_KLJUC` in `API_UPORABNIK` (agentov
račun mora obstajati v produkcijski bazi), v `mcp-server/.env` pa `IKT_API_URL` na javni naslov aplikacije.

## Orodja

Vsako orodje ima opis in shemo argumentov. SDK argumente preveri (tipi, dolžine, dovoljene vrednosti) **pred**
klicem API-ja, backend pa jih preveri še enkrat. Napaka API-ja pride do agenta kot sporočilo, npr.
`API je zavrnil zahtevo (400): Prijavo je že prevzel drug skrbnik.`

| Orodje | Vrsta | Argumenti | API |
| --- | --- | --- | --- |
| `seznam_opreme` | branje | `stanje`: `uporabna` / `nedelujoca` (neobvezno) | `GET /api/oprema` |
| `seznam_prijav` | branje | `status`: `nova` / `v_obravnavi` / `resena`, `oprema_id` ≥ 1 (oba neobvezna) | `GET /api/prijave` |
| `podrobnosti_prijave` | branje | `id_prijave` ≥ 1 | `GET /api/prijave/<id>` |
| `statistika` | branje | `od`, `do`: `LLLL-MM-DD`, oba ali nobeden (privzeto tekoči mesec), `od ≤ do` | `GET /api/statistika` |
| `oddaj_prijavo` | pisanje | `naslov` 1–150, `opis` 1–5000 znakov, `oprema_id` in/ali `ucilnica_id` | `POST /api/prijave` |
| `prevzemi_prijavo` | pisanje | `id_prijave` ≥ 1 | `POST /api/prijave/<id>/prevzem` |
| `dodaj_komentar` | pisanje | `id_prijave` ≥ 1, `besedilo` 1–2000 znakov | `POST /api/prijave/<id>/komentarji` |

Bralna orodja imajo oznako `readOnlyHint`. Pisalna orodja so v `.claude/settings.json` pod `ask`, zato Claude Code
pred vsako spremembo podatkov vpraša za potrditev.

## Viri

| URI | Vsebina |
| --- | --- |
| `ikt://podatkovni-model` | Entitete, stanja prijav, vloge in pravila (kdo sme komentirati, kako se šteje statistika) |
| `ikt://ucilnice` | Učilnice z id-ji (JSON, sproti iz `GET /api/ucilnice`), za `oddaj_prijavo` |

## Varnost

- Ključ je samo v okolju oziroma v datotekah `.env`, ki niso v Gitu; agent jih ne sme brati (`deny` v nastavitvah).
- Backend ključ primerja v konstantnem času; prazen `API_KLJUC` ali deaktiviran agentov račun izklopi API (401).
- Agentov račun ima vlogo IKT skrbnik, ne administrator: ne more upravljati uporabnikov ali opreme.

## Testi

```powershell
python -m ruff check mcp-server
python -m pytest mcp-server/tests      # brez backenda in baze
python -m pytest backend/tests/test_api.py -rs   # API z bazo
```

## Primer uporabe z agentom

Izvedeno v Claude Code (Opus 5.5) na lokalni bazi, 4. 12. 2026. Naloga agentu:

> Projektor v učilnici LAB12 ne prikazuje slike. Prijavi težavo, jo prevzemi, zapiši prvi korak obravnave in
> preveri, da se pozna v statistiki.

Agent je nalogo opravil z 8 klici orodij in branjem enega vira:

| # | Klic | Rezultat |
| --- | --- | --- |
| 1 | vir `ikt://podatkovni-model` | Pravila: agent lahko komentira samo prijave, ki jih je oddal ali prevzel |
| 2 | `statistika()` | Tekoči mesec (1.–4. 12. 2026): 0 prijav, 3 kosi opreme brez rezervacij |
| 3 | `seznam_prijav()` | Ni prijav |
| 4 | `seznam_opreme()` | Projektor (id 1) ni v LAB12, ampak v **F103** (učilnica id 2); agent je navedbo popravil, namesto da bi ugibal id |
| 5 | `oddaj_prijavo(naslov="Projektor ne prikazuje slike", opis="…HDMI…", oprema_id=1, ucilnica_id=2)` | `{"id": 1, "sporocilo": "Prijava je oddana."}` |
| 6 | `prevzemi_prijavo(id_prijave=1)` | `{"status": "v_obravnavi", "sporocilo": "Prijava je prevzeta."}` |
| 7 | `dodaj_komentar(id_prijave=1, besedilo="Prvi korak: preverim HDMI kabel …")` | `{"id": 1, "sporocilo": "Komentar je dodan."}` |
| 8 | `podrobnosti_prijave(id_prijave=1)` | Stanje `v_obravnavi`, odgovorni skrbnik agent, en komentar, časi v lokalnem času (`+01:00`) |
| 9 | `statistika()` | 1 prijava; težave po opremi: Projektor 1; po učilnicah: F103 1 |

Pri klicih 5–7 (pisalna orodja) je Claude Code vprašal za potrditev. Za preverjanje pravil je agent prijavo poskusil
prevzeti še enkrat; API je zahtevo zavrnil in agent je dobil sporočilo:

```text
Error executing tool prevzemi_prijavo: API je zavrnil zahtevo (400): Prijavo je že prevzel drug skrbnik.
```

Prijava in komentar sta po tem vidna tudi v spletni aplikaciji (stran prijave #1), avtor je agentov račun.

Primeri drugih nalog: »Kateri kos opreme je imel ta mesec največ težav in ali so njegove prijave še odprte?«
(`statistika` → `seznam_prijav`), »Prevzemi vse nove prijave za projektor in jim dodaj komentar, da pridem jutri.«
(`seznam_opreme` → `seznam_prijav(status="nova", oprema_id=…)` → `prevzemi_prijavo` → `dodaj_komentar`).
