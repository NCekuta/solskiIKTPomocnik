"""MCP strežnik za Šolski IKT pomočnik (docs/specs/003-mcp-streznik).

Kodirnemu agentu omogoči, da aplikacijo uporablja prek njenega JSON API-ja:
bere opremo, prijave in statistiko ter oddaja in prevzema prijave in komentira.
Vsa dejanja se izvedejo v imenu agentovega računa (ADR-0007), zato veljajo
ista pravila in pravice kot v spletni aplikaciji.

Zagon (stdio, iz korenske mape projekta):

    python mcp-server/streznik.py
"""

from datetime import date
from pathlib import Path
from typing import Annotated, Literal

from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import ToolAnnotations
from odjemalec import MAPA, OdjemalecApi, nalozi_nastavitve
from pydantic import Field

NAVODILA = """Strežnik za Šolski IKT pomočnik (rezervacije IKT-opreme ter prijave in obravnava tehničnih težav).
Dejanja se izvedejo kot agentov račun z vlogo IKT skrbnik. Pred delom preberi vir ikt://podatkovni-model.
Za id-je opreme in učilnic najprej uporabi seznam_opreme ali vir ikt://ucilnice; id-jev ne ugibaj.
Komentirati je mogoče samo prijave, ki jih je agent oddal ali prevzel in niso rešene."""

POT_PODATKOVNEGA_MODELA = MAPA / "viri" / "podatkovni-model.md"

BRANJE = ToolAnnotations(read_only_hint=True, open_world_hint=False)
PISANJE = ToolAnnotations(read_only_hint=False, destructive_hint=False, open_world_hint=False)

IdPrijave = Annotated[int, Field(ge=1, description="Id prijave (npr. iz seznam_prijav).")]
IdOpreme = Annotated[int | None, Field(ge=1, description="Id opreme (iz seznam_opreme).")]
IdUcilnice = Annotated[int | None, Field(ge=1, description="Id učilnice (iz vira ikt://ucilnice).")]


def _neprazno(vrednost, ime):
    """Pydantic preveri dolžino; tu še zavrnemo besedilo iz samih presledkov."""
    if not vrednost.strip():
        raise ToolError(f"Argument »{ime}« ne sme biti prazen.")
    return vrednost.strip()


def ustvari_streznik(api: OdjemalecApi) -> MCPServer:
    """Sestavi strežnik z orodji in viri. Odjemalec API-ja se poda od zunaj (v testih lažni)."""
    streznik = MCPServer("solski-ikt-pomocnik", title="Šolski IKT pomočnik", instructions=NAVODILA)

    # --- Orodja za branje -----------------------------------------------------------------

    @streznik.tool(annotations=BRANJE)
    async def seznam_opreme(
        stanje: Annotated[Literal["uporabna", "nedelujoca"] | None,
                          Field(description="Samo oprema v tem stanju; brez vrednosti vsa oprema.")] = None,
    ) -> list[dict]:
        """Seznam IKT-opreme z inventarno številko, vrsto, stanjem in učilnico, v kateri je."""
        return await api.get("/oprema", stanje=stanje)

    @streznik.tool(annotations=BRANJE)
    async def seznam_prijav(
        status: Annotated[Literal["nova", "v_obravnavi", "resena"] | None,
                          Field(description="Samo prijave v tem stanju.")] = None,
        oprema_id: IdOpreme = None,
    ) -> list[dict]:
        """Prijave tehničnih težav (najnovejše najprej), po želji filtrirane po stanju in opremi."""
        return await api.get("/prijave", status=status, oprema_id=oprema_id)

    @streznik.tool(annotations=BRANJE)
    async def podrobnosti_prijave(id_prijave: IdPrijave) -> dict:
        """Ena prijava z opisom, odgovornim skrbnikom, rešitvijo in vsemi komentarji."""
        return await api.get(f"/prijave/{id_prijave}")

    @streznik.tool(annotations=BRANJE)
    async def statistika(
        od: Annotated[date | None, Field(description="Začetni datum LLLL-MM-DD (vključno).")] = None,
        do: Annotated[date | None, Field(description="Končni datum LLLL-MM-DD (vključno).")] = None,
    ) -> dict:
        """Statistika za obdobje: rezervacije po opremi, prijave po opremi in učilnicah, povprečni čas reševanja.

        Brez datumov vrne tekoči mesec. Podana morata biti oba datuma ali nobeden.
        """
        if (od is None) != (do is None):
            raise ToolError("Podaj oba datuma (od in do) ali nobenega za tekoči mesec.")
        if od is not None and od > do:
            raise ToolError("Začetni datum ne sme biti po končnem datumu.")
        return await api.get("/statistika", od=od and od.isoformat(), do=do and do.isoformat())

    # --- Orodja za pisanje ---------------------------------------------------------------

    @streznik.tool(annotations=PISANJE)
    async def oddaj_prijavo(
        naslov: Annotated[str, Field(min_length=1, max_length=150, description="Kratek naslov težave.")],
        opis: Annotated[str, Field(min_length=1, max_length=5000, description="Opis težave.")],
        oprema_id: IdOpreme = None,
        ucilnica_id: IdUcilnice = None,
    ) -> dict:
        """Odda novo prijavo težave v imenu agentovega računa. Potrebna je oprema, učilnica ali oboje."""
        if oprema_id is None and ucilnica_id is None:
            raise ToolError("Podaj oprema_id, ucilnica_id ali oboje.")
        telo = {"naslov": _neprazno(naslov, "naslov"), "opis": _neprazno(opis, "opis"),
                "oprema_id": oprema_id, "ucilnica_id": ucilnica_id}
        return await api.post("/prijave", telo)

    @streznik.tool(annotations=PISANJE)
    async def prevzemi_prijavo(id_prijave: IdPrijave) -> dict:
        """Prevzame prijavo v stanju »nova«: agentov račun postane odgovorni skrbnik, stanje »v_obravnavi«."""
        return await api.post(f"/prijave/{id_prijave}/prevzem")

    @streznik.tool(annotations=PISANJE)
    async def dodaj_komentar(
        id_prijave: IdPrijave,
        besedilo: Annotated[str, Field(min_length=1, max_length=2000, description="Besedilo komentarja.")],
    ) -> dict:
        """Doda komentar k prijavi, ki jo je agent oddal ali prevzel in še ni rešena."""
        return await api.post(f"/prijave/{id_prijave}/komentarji", {"besedilo": _neprazno(besedilo, "besedilo")})

    # --- Viri ------------------------------------------------------------------------------

    @streznik.resource("ikt://podatkovni-model", name="podatkovni-model", mime_type="text/markdown",
                       description="Entitete, stanja prijav, vloge in pravila aplikacije.")
    def podatkovni_model() -> str:
        return Path(POT_PODATKOVNEGA_MODELA).read_text(encoding="utf-8")

    @streznik.resource("ikt://ucilnice", name="ucilnice", mime_type="application/json",
                       description="Seznam učilnic z id-ji (za oddaj_prijavo).")
    async def ucilnice() -> list[dict]:
        return await api.get("/ucilnice")

    return streznik


if __name__ == "__main__":
    ustvari_streznik(OdjemalecApi(*nalozi_nastavitve())).run("stdio")
