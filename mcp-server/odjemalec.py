"""HTTP odjemalec za JSON API Šolskega IKT pomočnika (ADR-0007).

Naslov API-ja in ključ se prebereta iz okoljskih spremenljivk IKT_API_URL in
IKT_API_KLJUC. Za lokalno delo ju lahko zapišeš v mcp-server/.env, ki ni v Gitu
(vrednosti iz okolja imajo prednost). Napako API-ja pretvori v ToolError s
sporočilom backenda, da ga agent razume (npr. »Prijavo je že prevzel drug skrbnik.«).
"""

import os
from pathlib import Path

import httpx2
from dotenv import load_dotenv
from mcp.server.mcpserver.exceptions import ToolError

MAPA = Path(__file__).resolve().parent
PRIVZETI_URL = "http://127.0.0.1:5000"
CAS_CAKANJA = 15  # sekunde


def nalozi_nastavitve():
    """Vrne (url, kljuc). Ključ se nikoli ne izpiše in ni zapisan v repozitoriju."""
    load_dotenv(MAPA / ".env", override=False)
    url = (os.environ.get("IKT_API_URL") or PRIVZETI_URL).rstrip("/")
    return url, os.environ.get("IKT_API_KLJUC", "")


class OdjemalecApi:
    """Tanek ovoj okoli httpx2.AsyncClient; transport se v testih zamenja z lažnim."""

    def __init__(self, url, kljuc, transport=None):
        self.url = url
        self._kljuc = kljuc
        self._http = httpx2.AsyncClient(
            base_url=f"{url}/api",
            headers={"Authorization": f"Bearer {kljuc}", "Accept": "application/json"},
            timeout=CAS_CAKANJA,
            transport=transport,
        )

    async def get(self, pot, **parametri):
        """GET; parametri z vrednostjo None se ne pošljejo."""
        return await self._zahteva("GET", pot, params={k: v for k, v in parametri.items() if v is not None})

    async def post(self, pot, telo=None):
        return await self._zahteva("POST", pot, json=telo or {})

    async def _zahteva(self, metoda, pot, **moznosti):
        if not self._kljuc:
            raise ToolError("Manjka IKT_API_KLJUC: nastavi ga v okolju ali v mcp-server/.env (glej README).")
        try:
            odgovor = await self._http.request(metoda, pot, **moznosti)
        except httpx2.RequestError as napaka:
            raise ToolError(f"Backend na {self.url} ni dosegljiv ({type(napaka).__name__}). Ali aplikacija teče?") \
                from napaka

        if odgovor.is_success:
            return odgovor.json()
        try:
            sporocilo = odgovor.json().get("napaka")
        except (ValueError, AttributeError):
            sporocilo = None
        raise ToolError(f"API je zavrnil zahtevo ({odgovor.status_code}): {sporocilo or odgovor.reason_phrase}")
