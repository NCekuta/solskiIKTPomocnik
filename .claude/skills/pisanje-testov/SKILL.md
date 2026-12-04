---
name: pisanje-testov
description: Uporabi, ko pišeš ali dopolnjuješ teste (pytest) v backend/tests/ projekta Šolski IKT pomočnik, npr. za novo funkcionalnost, sprejemne kriterije uporabniške zgodbe ali popravek napake. Opisuje fixture in pomočnike iz conftest.py, poimenovanje, kaj mora biti testirano (dovoljeno, zavrnjeno, nespremenjena baza) in kako teste pognati. Vsebuje predlogo testnega modula.
---

# Pisanje testov

Testi so v `backend/tests/`, ena datoteka na področje (`test_prijave.py`, `test_obravnava.py`, ...).
Za novo datoteko začni iz predloge [predloga_testa.py](predloga_testa.py).

## Dve vrsti testov

| Vrsta | Kdaj | Fixture | Vzorec |
| --- | --- | --- | --- |
| **Brez baze** | Čiste funkcije (pretvorba časa, validacija) | brez | `test_cas.py` |
| **Z bazo** | Poti, storitve, pravice, SQL | `app`, `odjemalec` | `test_prijave.py`, `test_obravnava.py` |

Testi z bazo tečejo na **`solski_ikt_test`**. Fixture `app` pred vsakim testom izprazni vse tabele iz seznama
`TABELE` v `conftest.py`. Če dodaš novo tabelo, jo dodaj v ta seznam: otroške tabele naštej **pred** starševskimi
(npr. `"komentar"` pred `"prijava_tezave"`). Ta sprememba potrebuje potrditev uporabnika, ker gre skupaj s shemo.

## Fixture in pomočniki iz `conftest.py`

Uvoz: `from conftest import prijavi, ustvari_uporabnika, ...`

| Ime | Namen |
| --- | --- |
| `app` | Aplikacija s testno bazo in izklopljenim CSRF; test teče v njenem kontekstu |
| `odjemalec` | Testni odjemalec (`get`, `post`); vsaka zahteva ima svoj kontekst kot v pravi aplikaciji |
| `ustvari_uporabnika(email, vloga="ucitelj", aktiven=True, ime="Test")` | Vrne id. Geslo za vse je `geslo1234` |
| `prijavi(odjemalec, email)` | Prijava v aplikacijo; odjava je `odjemalec.post("/odjava")` |
| `spremeni_uporabnika(id, **stolpci)` | Npr. `aktiven=False` |
| `ustvari_ucilnico(oznaka, naziv)`, `ustvari_opremo(inventarna, naziv, stanje, ucilnica_id)` | Vrneta id |
| `ustvari_rezervacijo(uporabnik_id, oprema_id, zacetek, konec, preklicana=False)` | Časi v UTC |
| `jutri_ob(ura, minuta=0)` | Jutrišnji UTC čas za termine rezervacij |
| `ustvari_prijavo(prijavitelj_id, oprema_id=None, ucilnica_id=None)` | Prijava v stanju `nova` |
| `ustvari_prevzeto_prijavo(prijavitelj_id, skrbnik_id, ucilnica_id)` | Prijava `v_obravnavi` |
| `preberi_prijavo(id)`, `stevilo_vrstic(tabela)` | Branje stanja baze za preverjanje |

Novega pomočnika dodaj v `conftest.py` samo, če ga potrebuje več testnih datotek. Sicer naj bo lokalna funkcija
s podčrtajem (`_oddaj`, `_edina_prijava`) v testni datoteki.

## Poimenovanje in zgradba

- Modul ima docstring z oznako zgodbe: `"""Testi komentarjev pri prijavi (US-09)."""`
- Ime testa opisuje vedenje: `test_<kdo/kaj>_<pricakovan_izid>`, npr. `test_ucitelj_ne_more_komentirati_tuje_prijave`.
- Skupne podatke testov v datoteki pripravi fixture `podatki`, ki vrne slovar id-jev (vzorec `test_obravnava.py`).
- Sorodne teste loči s komentarjem `# --- Naslov sklopa ----`.
- Več podobnih vhodov preveri s `@pytest.mark.parametrize`, ne s kopiranimi testi.

## Kaj mora biti testirano

Za **vsak sprejemni kriterij** zgodbe vsaj en test. Pri vsakem dejanju preveri:

1. **Uspeh:** odgovor vsebuje sporočilo o uspehu, sprememba pa je res v bazi (preberi zapis, ne zanašaj se samo na HTML).
2. **Pravice:** prepovedana vloga dobi `403`, neprijavljen uporabnik preusmeritev (`302`) na prijavo.
   Preveri **tudi neposredno zahtevo** (POST mimo gumba), ne samo, da gumb ni prikazan.
3. **Zavrnjen vnos:** prazno besedilo, samo presledki, predolg vnos, neobstoječ id (`404`). Prikaže se sporočilo
   napake, baza pa ostane **nespremenjena** (`stevilo_vrstic(...)` pred in po).
4. **Stanja:** dejanje v nedovoljenem stanju (npr. pri rešeni prijavi) je zavrnjeno.
5. **Sočasnost** (samo pri dejanjih, odvisnih od stanja): dve niti s `threading.Barrier(2)`, uspe lahko samo
   ena (vzorec `test_socasni_prevzem_uspe_samo_enemu` v `test_obravnava.py`).

Storitev lahko kličeš tudi neposredno (`from app.services import prijave as storitev`) in preveriš
`pytest.raises(PoslovnaNapaka)` oziroma `pytest.raises(Prepovedano)`.

## Pravila

- Test ne sme biti odvisen od drugega testa ali vrstnega reda. Vsak si pripravi svoje podatke.
- Ne uporabljaj glavne baze in ne izklapljaj preverjanj (npr. pravic) samo zaradi testa.
- Obstoječih testov ne spreminjaj, da bi uspeli. Če je obstoječi test napačen, to izrecno povej uporabniku.
- Besedila v `assert` naj bodo kratka in stabilna (ključni del sporočila), da sprememba ločila testa ne podre.

## Zagon

```powershell
python -m pytest backend/tests/test_<podrocje>.py -rs     # ena datoteka
python -m pytest -k komentar -rs                          # po imenu
python -m pytest -rs                                      # vsi (obvezno pred oddajo)
```

Če so testi z bazo preskočeni (`Testna baza ni dosegljiva`), MySQL ne teče. To povej uporabniku in testov ne
predstavljaj kot uspešnih. V CI se poženejo na MySQL 8.4.
