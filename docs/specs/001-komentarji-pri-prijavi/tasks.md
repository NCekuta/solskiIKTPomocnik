# Naloge 001: Komentarji pri prijavi

- **Načrt:** [plan.md](plan.md) · **Specifikacija:** [spec.md](spec.md)
- Naloge se izvajajo po vrsti; vsaka se konča z zelenim lintom (hook ga zažene po vsakem urejanju).
- Po vsaki skupini (T1–T7) en commit `feat: ... (US-09)`, `test: ...` ali `docs: ...`.
- Oznaka `[x]` pomeni opravljeno.

## T1 Baza (`plan.md` §1, potrjeno)

- [x] T1.1 `backend/sql/001-schema.sql`: razdelek »6. Komentar prijave« s tabelo `komentar_prijave`; tabela dodana v seznam v glavi.
- [x] T1.2 `backend/sql/002-komentar-prijave.sql`: migracija `CREATE TABLE IF NOT EXISTS komentar_prijave` z navodilom za zagon v glavi.
- [x] T1.3 `backend/tests/conftest.py`: `"komentar_prijave"` na začetek seznama `TABELE`.

## T2 Repozitorij (`plan.md` §2)

- [x] T2.1 `backend/app/repositories/komentarji.py`: `za_prijavo(k, id_prijave)` z imenom avtorja, urejeno po `ustvarjen_ob, id`.
- [x] T2.2 Isti modul: `ustvari(k, id_prijave, id_avtorja, besedilo, cas)`, vrne `lastrowid`.

## T3 Storitev (`plan.md` §3)

- [x] T3.1 `backend/app/services/komentarji.py`: `NAJVECJA_DOLZINA`, `je_udelezenec`, `lahko_komentira`.
- [x] T3.2 `dodaj(uporabnik, id_prijave, besedilo)`: preverjanje besedila → `zakleni` → obstoj → pravice (`Prepovedano`) → stanje (`PoslovnaNapaka`) → `ustvari`.

## T4 Obrazec (`plan.md` §4)

- [x] T4.1 `backend/app/obrazci.py`: `ObrazecKomentar` (`besedilo`, `potrdi`).

## T5 Poti (`plan.md` §5)

- [x] T5.1 `backend/app/prijave.py` `podrobnosti`: prebere komentarje, poda `komentarji`, `komentar`, `lahko_komentira`.
- [x] T5.2 Nova pot `POST /prijave/<id_prijave>/komentarji` (`komentar`): validacija, storitev, flash, preusmeritev na `#komentarji`.
- [x] T5.3 Docstring modula dopolnjen z `(US-09)`.

## T6 Predloga (`plan.md` §6)

- [x] T6.1 `frontend/templates/prijave/podrobnosti.html`: razdelek `#komentarji` s seznamom ali »Ni komentarjev.«
- [x] T6.2 Obrazec za `lahko_komentira`; obvestilo pri rešeni prijavi.

## T7 Testi (`plan.md` §7, skill `pisanje-testov`)

- [ ] T7.1 `backend/tests/test_komentarji.py`: fixture `podatki` in pomožna funkcija `_komentiraj`.
- [ ] T7.2 K1: dovoljene vloge dodajo komentar (parametrizirano), administrator pri prijavi »nova«; drug učitelj in drug skrbnik → 403, nič shranjeno.
- [ ] T7.3 K2: shranjeni podatki (prijava, avtor, čas, obrezano besedilo); prazno in samo presledki zavrnjeno.
- [ ] T7.4 K3: vrstni red treh komentarjev; drug skrbnik vidi komentarje brez obrazca; drug učitelj → 403.
- [ ] T7.5 K4: rešena prijava – komentarji vidni, obrazca ni, neposreden POST zavrnjen.
- [ ] T7.6 K5: 2000 znakov uspe, 2001 zavrnjeno.
- [ ] T7.7 K6: neobstoječa prijava → 404; neprijavljen → preusmeritev na `/prijava`.
- [ ] T7.8 K7: sočasni zaključek – komentar čaka na zaklep in je nato zavrnjen.
- [ ] T7.9 Zahteva 8: HTML v komentarju je ubežan.

## T8 Dokumentacija (`plan.md` §8)

- [ ] T8.1 `docs/03-podatkovni-model.md`: entiteta `komentar_prijave`, ER diagram, razdelek o razširitvi.
- [ ] T8.2 `README.md`: migracija `002` v »Zgradba kode« in navodilo za obstoječo bazo.

## T9 Preverjanje in PR

- [ ] T9.1 `ruff check backend`, `djlint frontend/templates --lint`, `pytest -rs` lokalno (število preskočenih navedeno).
- [ ] T9.2 Push in PR prek GitHub MCP; opis: orodje in model, uporabljena skilla, število popravkov agenta, kaj je bilo dodano v `AGENTS.md`/skille, navodilo za migracijo na Railwayu.
- [ ] T9.3 CI (`lint`, `build`, `test`) zelen; preverjeno prek GitHub MCP.
