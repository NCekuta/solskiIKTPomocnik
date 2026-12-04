# Šolski IKT pomočnik: podatkovni model in pravila

Aplikacija za rezervacijo šolske IKT-opreme ter prijavo in obravnavo tehničnih težav. Vsi časi v odgovorih API-ja so
v lokalnem času Europe/Ljubljana (ISO 8601 z zamikom), datumi v obliki `LLLL-MM-DD`.

## Entitete

| Entiteta | Ključna polja | Opomba |
| --- | --- | --- |
| `uporabnik` | `id`, `ime`, `priimek`, `email`, `vloga`, `aktiven` | Vloge: `ucitelj` < `ikt_skrbnik` < `administrator` (višja ima pravice nižjih) |
| `ucilnica` | `id`, `oznaka` (npr. »12«), `naziv` | |
| `oprema` | `id`, `naziv`, `inventarna_stevilka`, `vrsta`, `stanje`, `ucilnica_id` | `stanje`: `uporabna` ali `nedelujoca` (nedelujoče ni mogoče rezervirati) |
| `rezervacija` | `oprema_id`, `uporabnik_id`, `zacetek`, `konec`, `status` | `status`: `aktivna` ali `preklicana`; aktivni termini iste opreme se ne prekrivajo |
| `prijava_tezave` | `id`, `naslov`, `opis`, `status`, `oprema_id`, `ucilnica_id`, `prijavitelj_id`, `skrbnik_id`, `ustvarjena_ob`, `resena_ob` | Povezana z opremo, učilnico ali obema |
| `komentar_prijave` | `prijava_id`, `avtor_id`, `besedilo`, `ustvarjen_ob` | Največ 2000 znakov |

## Stanja prijave

`nova` → `v_obravnavi` (skrbnik jo prevzame in postane odgovorni skrbnik) → `resena` (odgovorni skrbnik zapiše
rešitev). Drugih prehodov ni. Prijavo lahko prevzame samo en skrbnik; drugi prevzem se zavrne.

## Pravila, pomembna za orodja

- **Agentov račun** ima vlogo IKT skrbnik: vidi vse prijave, lahko prevzame novo prijavo in vidi statistiko.
- **Komentar** dodajo prijavitelj, odgovorni skrbnik in administrator; pri rešeni prijavi komentarjev ni mogoče
  dodati. Agent lahko torej komentira samo prijave, ki jih je oddal ali prevzel.
- **Oddaja prijave:** naslov (do 150 znakov) in opis (do 5000) sta obvezna, potrebna je oprema ali učilnica.
- **Statistika:** obdobje sta vključujoča datuma v lokalnem času (privzeto tekoči mesec). Rezervacije se štejejo po
  začetku (samo aktivne), prijave po času oddaje, povprečni čas reševanja pa za prijave, rešene v obdobju.
- Stanje opreme se ob prijavi ali zaključku prijave **ne** spremeni samodejno.
