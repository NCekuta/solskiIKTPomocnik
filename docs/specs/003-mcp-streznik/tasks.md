# Naloge 003: MCP strežnik za aplikacijo

- **Načrt:** [plan.md](plan.md) · **Specifikacija:** [spec.md](spec.md)
- Naloge se izvajajo po vrsti; vsaka se konča z zelenim lintom.
- Oznaka `[x]` pomeni opravljeno.

## T1 Odločitev in nastavitve (`plan.md` A1, A2)

- [x] T1.1 `docs/adr/0007-api-kljuc-za-agentov-racun.md`.
- [x] T1.2 `backend/app/config.py`: neobvezna `API_KLJUC` in `API_UPORABNIK`; `.env.example` z navodilom.

## T2 API (`plan.md` A3)

- [x] T2.1 `repositories/prijave.py`: neobvezen filter `id_opreme` v `vse`.
- [x] T2.2 `backend/app/api.py`: blueprint `/api`, preverjanje ključa v `before_request`, JSON napake, branje telesa.
- [x] T2.3 Končne točke: oprema, učilnice, prijave (seznam, podrobnosti, oddaja, prevzem, komentar), statistika.
- [x] T2.4 `__init__.py`: registracija blueprinta in izvzetje iz CSRF.

## T3 Testi API (skill `pisanje-testov`)

- [x] T3.1 `backend/tests/test_api.py`: M1 (ključ, izklopljen API, deaktiviran račun, seja brskalnika, CSRF).
- [x] T3.2 M2 (pravice agentovega računa, baza nespremenjena) in M3 (neveljaven vnos → 400).
- [x] T3.3 Uspešni klici vseh končnih točk, 404.

## T4 MCP strežnik (`plan.md` B1)

- [x] T4.1 `mcp-server/requirements.txt`, `.env.example`, `viri/podatkovni-model.md`.
- [x] T4.2 `mcp-server/odjemalec.py`: HTTP odjemalec in pretvorba napak.
- [x] T4.3 `mcp-server/streznik.py`: 7 orodij z validacijo, 2 vira.
- [x] T4.4 `mcp-server/tests/test_streznik.py`: orodja in viri, validacija, napake, glava z ključem.

## T5 Konfiguracija agenta in CI (`plan.md` B2)

- [x] T5.1 `.mcp.json` in `.claude/settings.json` (strežnik, pisalna orodja v `ask`).
- [x] T5.2 `AGENTS.md`: MCP, struktura, ukazi (150 vrstic).
- [x] T5.3 `.github/workflows/ci-cd.yml`: lint in testi `mcp-server`.

## T6 Dokumentacija in demonstracija

- [x] T6.1 `mcp-server/README.md`: zagon, nastavitev, orodja, viri.
- [x] T6.2 `README.md`: razdelek o MCP strežniku, `api.py` v »Zgradba kode«.
- [ ] T6.3 Ročni koraki uporabnika (agentov račun, ključ, zagon) in demonstracija z agentom (M5); primer v README.

## T7 Preverjanje in PR

- [ ] T7.1 `ruff check backend mcp-server`, `djlint`, `pytest -rs`, `pytest mcp-server/tests`.
- [ ] T7.2 PR prek GitHub MCP, CI zelen.
