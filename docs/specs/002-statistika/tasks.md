# Naloge 002: Statistika uporabe in težav

- **Načrt:** [plan.md](plan.md) · **Specifikacija:** [spec.md](spec.md)
- Naloge se izvajajo po vrsti; vsaka se konča z zelenim lintom (hook ga zažene po vsakem urejanju).
- Po vsaki skupini en commit `feat: ... (US-12)`, `test: ...` ali `docs: ...`.
- Oznaka `[x]` pomeni opravljeno.

## T1 Čas (`plan.md` §2)

- [x] T1.1 `backend/app/cas.py`: `danes_lokalno()` vrne današnji datum v Europe/Ljubljana.

## T2 Repozitorij (`plan.md` §3)

- [x] T2.1 `repositories/rezervacije.py`: `stevilo_po_opremi(k, od, do)` (vsa oprema, `LEFT JOIN`, samo aktivne, začetek v `[od, do)`).
- [x] T2.2 `repositories/prijave.py`: `stevilo_oddanih`, `stevilo_po_opremi`, `stevilo_po_ucilnicah`, `cas_resevanja`.

## T3 Storitev (`plan.md` §4)

- [x] T3.1 `services/statistika.py`: `NAJMANJSI_DATUM`, `NAJVECJI_DATUM`, `privzeto_obdobje`, `meje_utc`, `oblikuj_trajanje`.
- [x] T3.2 `izracunaj(uporabnik, od, do)`: pravice (`Prepovedano`) → obseg datumov in obrnjen interval (`PoslovnaNapaka`) → poizvedbe v `transakcija()` → slovar.

## T4 Obrazec (`plan.md` §5)

- [x] T4.1 `obrazci.py`: `PoljeDatum` (slovensko sporočilo, prazno brez podvojene napake) in `ObrazecObdobje` brez CSRF.

## T5 Pot (`plan.md` §6)

- [x] T5.1 `backend/app/statistika.py`: blueprint `statistika`, `GET /statistika` z `@zahteva_vlogo("ikt_skrbnik")`, privzeto obdobje, validacija, `flash` ob `PoslovnaNapaka`.
- [x] T5.2 `backend/app/__init__.py`: blueprint v zanki registracije.

## T6 Predloga (`plan.md` §7)

- [x] T6.1 `frontend/templates/statistika/pregled.html`: obrazec GET, števci, tri tabele, prazna stanja.
- [x] T6.2 `base.html`: povezava »Statistika« v skrbniškem delu menija (`ima_pot`).

## T7 Testi (`plan.md` §8, skill `pisanje-testov`)

- [x] T7.1 `backend/tests/test_statistika.py`: pomočniki `_utc`, `_rezervacija`, `_prijava`, `_statistika`, `_stran`, `_stevec`.
- [x] T7.2 K1: dostop skrbnika in administratorja, učitelj 403, neprijavljen 302, meni, obrnjen interval, `Prepovedano` v storitvi.
- [x] T7.3 K2: štetje rezervacij (aktivne, preklicane, začetek pred obdobjem), oprema z 0, vrstni red.
- [x] T7.4 K3: razčlenitev prijav po opremi in učilnicah, skupno enkrat, učilnica prijave.
- [x] T7.5 K4: povprečni čas reševanja (rešene v obdobju, odprte in kasneje rešene izključene).
- [x] T7.6 K5: prazno obdobje → števci 0 in »Ni podatkov«.
- [x] T7.7 K6: meje obdobja v poletnem in zimskem času, neveljaven datum, leto 1, privzeto obdobje.
- [x] T7.8 `oblikuj_trajanje` (brez baze).

## T8 Dokumentacija in nastavitve agenta (`plan.md` §9, `AGENTS.md` potrjen)

- [x] T8.1 `README.md`: `statistika.py` v »Zgradba kode«.
- [x] T8.2 `AGENTS.md`: modul `statistika` v strukturi; pravilo za push po mergeu v razdelku Git.
- [x] T8.3 Skill `nova-funkcionalnost`: `InputRequired` za polja z obliko, obrazec GET brez CSRF, vmesne napake hooka pri uvozih (ugotovljeno med delom).

## T9 Preverjanje in PR

- [x] T9.1 `ruff check backend`, `djlint frontend/templates --lint`, `pytest -rs` lokalno (število preskočenih navedeno).
- [ ] T9.2 Push in PR prek GitHub MCP; opis: orodje in model, uporabljena skilla, število popravkov agenta, kaj je bilo dodano v `AGENTS.md`/skille.
- [ ] T9.3 CI (`lint`, `build`, `test`) zelen; preverjeno prek GitHub MCP.
