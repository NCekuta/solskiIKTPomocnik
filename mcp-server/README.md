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

_Dopolnjeno po demonstraciji._
