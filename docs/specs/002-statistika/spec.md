# Specifikacija 002: Statistika uporabe in težav

- **Uporabniška zgodba:** [US-12 Statistika uporabe in težav](../../05-uporabniske-zgodbe.md#us-12-statistika-uporabe-in-težav)
- **Funkcionalnost:** F12 – Statistika uporabe in težav (nadgradnja, [02 – Funkcionalnosti in obseg](../../02-funkcionalnosti-in-obseg.md))
- **Stanje:** potrjena (pregledal uporabnik, 4. 12. 2026)

## Namen

IKT skrbnik zdaj vidi samo posamezne rezervacije in prijave. Ne more hitro ugotoviti, katera oprema je najbolj
obremenjena, kje se težave ponavljajo in koliko časa traja reševanje. Statistika te podatke za izbrano obdobje
izračuna iz obstoječih rezervacij in prijav. Nova tabela ni potrebna.

**Zgodba:** Kot IKT skrbnik želim pregledati uporabo opreme in pogostost težav v izbranem obdobju, da prepoznam
najbolj obremenjeno opremo in ponavljajoče se težave.

## Pojmi

- **Obdobje:** začetni in končni datum v lokalnem času (Europe/Ljubljana), oba vključena. Obdobje 1. 12.–31. 12.
  zajema vse od 1. 12. ob 00.00 do vključno 31. 12. ob 23.59.59 lokalnega časa.
- **Čas reševanja:** čas od oddaje prijave (`ustvarjena_ob`) do zaključka (`resena_ob`).

## Pravice

| Uporabnik | Dostop do statistike |
| --- | --- |
| IKT skrbnik | da |
| Administrator | da |
| Učitelj | ne (403, tudi pri neposrednem naslovu) |
| Neprijavljen | preusmeritev na prijavo |

## Funkcionalne zahteve

1. Stran **Statistika** je v meniju vidna samo IKT skrbniku in administratorju.
2. Na vrhu strani je obrazec z začetnim in končnim datumom ter gumbom »Prikaži«. Brez izbranega obdobja je
   privzeto obdobje **tekoči mesec**: od 1. dne v mesecu do današnjega dne.
3. Povzetek s števci: število rezervacij, število prijav, število rešenih prijav in povprečni čas reševanja.
4. **Uporaba opreme:** tabela vse opreme s številom nepreklicanih rezervacij, katerih začetek je v obdobju.
   Prikazana je tudi oprema z 0 rezervacijami, ker tudi to pove nekaj o uporabi. Urejeno od največ rezervacij navzdol.
5. **Težave po opremi** in **težave po učilnicah:** ločeni tabeli s številom prijav, oddanih v obdobju. Prikazana je
   samo oprema oziroma učilnica z vsaj eno prijavo, urejeno od največ navzdol. Brez prijav je prikazano »Ni prijav
   v izbranem obdobju.«
6. Prijava, povezana z opremo in učilnico, se šteje v obeh razčlenitvah, v skupnem številu prijav pa enkrat.
   Prijava se šteje pri učilnici, ki je zapisana v prijavi, ne pri učilnici, kjer je oprema.
7. Povprečni čas reševanja je prikazan v dnevih, urah in minutah (npr. »1 d 3 h 20 min«), poleg pa je število
   prijav, iz katerih je izračunan.
8. Neveljaven ali manjkajoč datum se zavrne s sporočilom pri polju. Datum mora biti med letoma 2000 in 2100.
   Ob zavrnitvi statistika ni prikazana.

## Sprejemni kriteriji

Kriteriji K1–K5 so kriteriji zgodbe US-12, K6 jih podrobneje določa.

| # | Kriterij |
| --- | --- |
| K1 | Statistika je dostopna IKT skrbniku in administratorju. Učitelj dobi 403 tudi pri neposrednem naslovu, neprijavljen uporabnik je preusmerjen na prijavo. Obdobje določata vključujoči začetni in končni datum v lokalnem času. Obrnjen interval (začetek po koncu) se zavrne s sporočilom. |
| K2 | Uporaba opreme šteje nepreklicane rezervacije, katerih začetek je v obdobju. Preklicane rezervacije in rezervacije z začetkom zunaj obdobja se ne štejejo, tudi če se v obdobju končajo. |
| K3 | Težave po opremi in po učilnicah štejejo prijave, oddane v obdobju. Prijava z obema povezavama se šteje v obeh razčlenitvah, v skupnem številu prijav pa samo enkrat. |
| K4 | Povprečni čas reševanja se izračuna od oddaje do zaključka za prijave, **zaključene** v obdobju (tudi če so bile oddane pred njim). Odprte prijave (»nova«, »v obravnavi«) niso vključene. |
| K5 | Če v obdobju ni podatkov, so števci 0, povprečni čas reševanja pa je prikazan kot »Ni podatkov«. |
| K6 | Meje obdobja upoštevajo lokalni čas in poletni čas: dogodek ob 00.00 lokalnega časa na začetni dan in ob 23.59 na končni dan se šteje, dogodek ob 00.00 dan po končnem datumu pa ne. Neveljaven datum se zavrne s sporočilom. |

## Zunaj obsega

- Izvoz v CSV ali PDF in grafi.
- Statistika po uporabnikih (kdo največ rezervira ali prijavlja).
- Dejanski čas izposoje (to je F08 / US-08, ki še ni narejena).
- Shranjevanje izračunane statistike: vedno se izračuna sproti iz rezervacij in prijav.

## Odločitve ob pregledu

1. Privzeto obdobje je **tekoči mesec** (zavrnjena alternativa: zadnjih 30 dni).
2. Pri uporabi opreme je prikazana **vsa oprema, tudi z 0 rezervacijami**, pri težavah pa samo oprema in učilnice
   z vsaj eno prijavo.
3. Datumi so omejeni na leta **2000–2100**, da nesmiseln vnos (npr. leto 1) ne povzroči napake strežnika.

## Vpliv na sistem

- Brez spremembe baze in brez migracije na Railwayu.
- Nova stran in nov modul poti, povezava v meniju (`base.html`).
- Podatke bo kasneje uporabil tudi MCP strežnik (2. del naloge), zato je izračun v storitvi, ne v poti.
