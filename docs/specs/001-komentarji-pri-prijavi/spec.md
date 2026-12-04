# Specifikacija 001: Komentarji pri prijavi

- **Uporabniška zgodba:** [US-09 Komentarji pri prijavi](../../05-uporabniske-zgodbe.md#us-09-komentarji-pri-prijavi)
- **Funkcionalnost:** F09 – Komentarji pri prijavi (nadgradnja, [02 – Funkcionalnosti in obseg](../../02-funkcionalnosti-in-obseg.md))
- **Stanje:** potrjena (pregledal uporabnik, 4. 12. 2026)

## Namen

Prijavitelj in IKT skrbnik si zdaj lahko izmenjata informacije samo zunaj aplikacije: prijavitelj po oddaji ne more
dopolniti opisa, skrbnik pa ga ne more vprašati za podrobnosti. Komentarji omogočijo pogovor, vezan na posamezno prijavo,
ki ostane zapisan skupaj s prijavo.

**Zgodba:** Kot prijavitelj želim pri svoji prijavi odgovoriti skrbniku s komentarjem, da mu lahko posredujem dodatne
informacije o težavi.

## Pojmi

- **Komentar:** besedilo, ki ga uporabnik doda k prijavi. Ima avtorja, čas oddaje in besedilo.
- **Odgovorni skrbnik:** skrbnik, ki je prijavo prevzel (ali mu jo je dodelil administrator) in je zapisan pri prijavi.

## Pravice

| Uporabnik | Vidi komentarje | Doda komentar |
| --- | --- | --- |
| Prijavitelj (lastnik prijave) | da | da |
| Odgovorni skrbnik prijave | da | da |
| Administrator | da | da |
| Drug IKT skrbnik (prijava ni njegova) | da | ne |
| Drug učitelj | ne (prijave ne vidi, 403) | ne |

Komentarje vidi vsak, ki lahko vidi prijavo (pravilo iz US-05 in US-06 ostane nespremenjeno). Dodajanje je dovoljeno
samo udeležencem prijave iz sprejemnega kriterija 1 zgodbe US-09.

## Funkcionalne zahteve

1. Na strani s podrobnostmi prijave je razdelek **Komentarji** s seznamom komentarjev in obrazcem za nov komentar.
2. Pri vsakem komentarju sta prikazana ime in priimek avtorja ter čas oddaje v lokalnem času (Europe/Ljubljana).
3. Komentarji so urejeni po času oddaje od najstarejšega do najnovejšega; pri enakem času po vrstnem redu oddaje.
4. Če prijava nima komentarjev, je prikazano »Ni komentarjev.«
5. Obrazec je prikazan samo uporabniku, ki sme dodati komentar, in samo pri prijavi, ki ni rešena. Pri rešeni prijavi
   je namesto obrazca obvestilo, da je prijava rešena in novih komentarjev ni mogoče dodati.
6. Besedilo komentarja je obvezno, ne sme vsebovati samo presledkov in je dolgo največ 2000 znakov. Presledki na
   začetku in koncu se odstranijo.
7. Po uspešni oddaji uporabnik ostane na strani prijave in vidi sporočilo o uspehu ter nov komentar na koncu seznama.
8. Besedilo se prikaže kot navadno besedilo (HTML se ne izvede), prelomi vrstic se ohranijo.
9. Komentar je mogoče dodati pri prijavi v stanju »nova« in »v obravnavi«.

## Sprejemni kriteriji

Kriteriji K1–K4 so kriteriji zgodbe US-09, K5–K7 jih podrobneje določajo.

| # | Kriterij |
| --- | --- |
| K1 | Komentar lahko dodajo prijavitelj, odgovorni skrbnik in administrator. Drugim uporabnikom (drug učitelj, skrbnik, ki ni odgovoren) se dodajanje zavrne z 403, tudi pri zahtevi, poslani neposredno mimo obrazca. Komentar se ne shrani. |
| K2 | Vsak dodan komentar je povezan s prijavo in ima neprazno besedilo, avtorja in čas oddaje. Prazno besedilo ali besedilo iz samih presledkov se zavrne s sporočilom, komentar se ne shrani. |
| K3 | Dovoljeni uporabniki vidijo komentarje po času oddaje od najstarejšega do najnovejšega. |
| K4 | Pri rešeni prijavi so obstoječi komentarji berljivi, dodajanje novih pa ni dovoljeno (zavrnitev s sporočilom, tudi pri neposredni zahtevi). |
| K5 | Besedilo, daljše od 2000 znakov, se zavrne s sporočilom; komentar se ne shrani. |
| K6 | Komentar k neobstoječi prijavi se ne shrani, uporabnik pa konča na strani 404. Neprijavljen uporabnik je preusmerjen na prijavo v aplikacijo. |
| K7 | Če se prijava zaključi sočasno z oddajo komentarja, komentar ne sme biti shranjen po zaključku: obvelja ena od obeh operacij v pravilnem vrstnem redu. |

## Zunaj obsega

- Urejanje in brisanje komentarjev (komentarji so evidenca, kot prijave).
- Priponke v komentarjih (to je F10 / US-10).
- E-poštna obvestila o novem komentarju (to je F11 / US-11).
- Interni komentarji, ki jih prijavitelj ne vidi.
- Oblikovanje besedila (Markdown, povezave).

## Odločitve ob pregledu

1. Drugi IKT skrbniki komentarje **vidijo** (že zdaj vidijo vse prijave), dodajati pa jih ne smejo.
2. Administrator lahko komentira vsako nerešeno prijavo, tudi v stanju »nova«, ko še nima odgovornega skrbnika.
3. Največja dolžina komentarja je 2000 znakov.

## Vpliv na sistem

- Nova tabela v bazi (shema je zaščitena, sprememba potrebuje potrditev). Produkcijsko bazo na Railwayu je treba po
  združitvi ročno posodobiti, ker se shema ob deployu ne uporabi samodejno.
- Sprememba strani s podrobnostmi prijave (`prijave/podrobnosti.html`) in modula prijav.
