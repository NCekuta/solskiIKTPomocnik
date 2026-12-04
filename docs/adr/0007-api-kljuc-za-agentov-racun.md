---
status: sprejeta
date: 2026-12-04
---

# API ključ za agentov račun

## Kontekst in opis problema

[ADR-0004](0004-sejna-prijava-s-flask-login.md) uvaja sejno prijavo za brskalnik in ugotavlja, da sistem žetonov za
API ni potreben, ker drugih odjemalcev ni. Zdaj dobimo odjemalca, ki ni brskalnik: MCP strežnik (`mcp-server/`), prek
katerega kodirni agent uporablja aplikacijo. Strežnik potrebuje JSON API in svoje poverilnice, ki ne smejo biti v
repozitoriju. Dejanja agenta morajo biti omejena in sledljiva kot dejanja uporabnika.

## Obravnavane možnosti

* MCP strežnik se prijavi prek obstoječega obrazca `/prijava` z geslom agentovega računa (sejni piškotek)
* En API ključ v okoljski spremenljivki, vezan na ločen agentov uporabniški račun
* API ključi v bazi (več ključev, preklic posameznega ključa)

## Izid odločitve

Izbrana možnost: »En API ključ v okoljski spremenljivki, vezan na ločen agentov uporabniški račun«, ker ne zahteva
spremembe baze in strežniku ni treba razčlenjevati HTML ter žetonov CSRF. Ključ (`API_KLJUC`) in e-naslov
agentovega računa (`API_UPORABNIK`) sta v okolju backenda. Odjemalec ključ pošlje v glavi
`Authorization: Bearer ...`, backend ga primerja v konstantnem času in zahtevo izvede kot agentov račun, ki ga ob
vsaki zahtevi naloži iz baze. API kliče iste storitve kot spletne strani, zato veljajo ista pravila in pravice.
Ključi v bazi bi bili smiselni šele pri več odjemalcih.

ADR-0004 ostaja veljaven za brskalnik; ta odločitev ga dopolnjuje za API pod `/api`.

### Posledice

* Dobro, ker so dejanja agenta zapisana na njegov račun in omejena z njegovo vlogo (IKT skrbnik, ne administrator).
* Dobro, ker deaktivacija agentovega računa ali prazen `API_KLJUC` takoj izklopi API.
* Dobro, ker API ne uporablja piškotkov, zato ni izpostavljen napadu CSRF in je lahko izvzet iz zaščite CSRF.
* Slabo, ker je en sam ključ: zamenjava pomeni spremembo okolja na backendu in pri MCP strežniku.
* Slabo, ker je ključ enakovreden geslu agentovega računa in ga je treba hraniti zunaj repozitorija.
