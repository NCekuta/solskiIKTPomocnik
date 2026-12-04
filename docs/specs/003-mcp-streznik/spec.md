# Specifikacija 003: MCP strežnik za aplikacijo

- **Naloga:** Agentno programiranje – nadaljevanje, 2. del (MCP strežnik za vašo aplikacijo)
- **Stanje:** potrjena (pregledal uporabnik, 4. 12. 2026)

## Namen

Kodirni agent zdaj kodo aplikacije lahko piše, ne more pa aplikacije **uporabljati**: ne vidi opreme, prijav in
statistike in ne more oddati prijave. MCP strežnik v mapi `mcp-server/` agentu ponudi orodja in vire, ki kličejo
API backenda. Agent tako dela z istimi pravili in pravicami kot uporabnik v brskalniku.

**Zgodba:** Kot IKT skrbnik želim agentu naročiti delo v aplikaciji (npr. »poišči opremo z največ težavami ta mesec
in prevzemi njene nove prijave«), da mi rutinskih pregledov ni treba delati ročno.

## Pojmi

- **API:** nove končne točke `/api/...` v obstoječem backendu, ki vračajo JSON. Uporabljajo obstoječe storitve, zato
  veljajo ista poslovna pravila in pravice kot pri spletnih straneh.
- **Agentov račun:** ločen uporabniški račun (npr. `agent@sola.si`, vloga IKT skrbnik), v imenu katerega API izvaja
  dejanja. Ustvari ga administrator v aplikaciji.
- **API ključ:** naključen niz, ki ga MCP strežnik pošlje v glavi `Authorization: Bearer ...`. Backend ga primerja
  s ključem iz okoljske spremenljivke in zahtevo izvede kot agentov račun.

## Zahteve za API (backend)

1. API je dostopen samo z veljavnim ključem. Brez ključa ali z napačnim ključem vrne 401; če ključ na strežniku ni
   nastavljen, je API izklopljen (vedno 401). Deaktiviran agentov račun → 401.
2. Pravice so pravice agentovega računa: storitve jih preverijo kot pri spletnih straneh (403 ob kršitvi).
3. Napake so v JSON obliki `{"napaka": "sporočilo"}`: 400 (neveljaven vnos ali poslovno pravilo), 401, 403, 404.
4. Ključ in račun sta v okoljskih spremenljivkah (`API_KLJUC`, `API_UPORABNIK`), ne v repozitoriju.

## Zahteve za MCP strežnik

1. Uradni Python SDK (`mcp`), prenos stdio, strežnik teče lokalno in kliče API (privzeto lokalni backend,
   lahko tudi produkcijski na Railwayu).
2. Orodja: vsaj 3, od tega vsaj eno za branje in eno za pisanje. Vsako ima jasen opis, shemo argumentov in
   validacijo vhodnih podatkov (tipi, dolžine, dovoljene vrednosti) še pred klicem API-ja.
3. Viri: vsaj en vir s koristnim kontekstom (podatkovni model in pravila).
4. Poverilnice (`IKT_API_URL`, `IKT_API_KLJUC`) prebere iz okoljskih spremenljivk ali lokalne `mcp-server/.env`,
   ki ni v Gitu.
5. Napako API-ja vrne agentu kot razumljivo sporočilo (npr. »Prijavo je že prevzel drug skrbnik.«).
6. Strežnik je dodan v `.mcp.json`; `mcp-server/README.md` opiše zagon, orodja, vire in primer uporabe z agentom.

## Sprejemni kriteriji

| # | Kriterij |
| --- | --- |
| M1 | Zahteva brez ključa, z napačnim ključem ali ob izklopljenem API-ju dobi 401; deaktiviran agentov račun dobi 401. |
| M2 | Dejanje, za katero agentov račun nima pravic, se zavrne s 403 in ne spremeni baze. |
| M3 | Neveljaven vnos (npr. prazen naslov, predolg komentar) se zavrne s 400 in sporočilom; baza ostane nespremenjena. |
| M4 | MCP strežnik ima vsaj 3 orodja (branje in pisanje) z validacijo in vsaj en vir. |
| M5 | Agent v Claude Code nalogo, ki zahteva vsaj dva klica orodij, opravi prek MCP strežnika; primer je v README. |
| M6 | Ključ ni zapisan v nobeni datoteki repozitorija. |

## Zunaj obsega

- Javni API za druge odjemalce (dokumentacija OpenAPI, verzioniranje, omejevanje števila zahtev).
- Več API ključev ali ključi v bazi (en ključ za en agentov račun zadošča).
- Namestitev MCP strežnika na Railway (teče lokalno ob agentu).
