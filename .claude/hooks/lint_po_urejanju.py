"""Hook PostToolUse: po vsakem urejanju datoteke zažene linter samo za to datoteko.

Claude Code skripti na standardni vhod pošlje JSON z opisom orodja
(tool_input.file_path). Glede na vrsto datoteke se zažene:

- *.py                     -> ruff check --fix (popravi varne napake, npr. presledke)
- frontend/templates/*.html -> djlint --lint

Če ostanejo napake, jih skripta izpiše na stderr in konča s kodo 2:
Claude Code takrat izpis vrne agentu, ki napako takoj popravi.
Druge datoteke in datoteke zunaj projekta se preskočijo (koda 0). Skripta uporablja samo standardno knjižnico,
orodja pa zažene s Pythonom iz venv/ projekta, kjer sta nameščena ruff in djlint.
"""

import json
import os
import subprocess
import sys
from pathlib import Path

KOREN = Path(os.environ.get("CLAUDE_PROJECT_DIR") or Path(__file__).resolve().parents[2])


def python_projekta():
    """Python iz venv/ (Windows ali Linux), sicer trenutni interpreter."""
    for kandidat in (KOREN / "venv" / "Scripts" / "python.exe", KOREN / "venv" / "bin" / "python"):
        if kandidat.exists():
            return str(kandidat)
    return sys.executable


def ukaz_za(datoteka):
    if datoteka.suffix == ".py":
        # F401 (neuporabljen uvoz) ne popravljamo samodejno: agent uvoz pogosto doda
        # v enem urejanju in ga uporabi šele v naslednjem.
        return ["-m", "ruff", "check", "--fix", "--unfixable", "F401", "--quiet", str(datoteka)]
    if datoteka.suffix == ".html" and "templates" in datoteka.parts:
        return ["-m", "djlint", str(datoteka), "--lint", "--quiet"]
    return None


def main():
    # Windows konzola privzeto ne uporablja UTF-8, Claude Code pa izpis bere kot UTF-8.
    sys.stderr.reconfigure(encoding="utf-8")
    try:
        podatki = json.load(sys.stdin)
    except json.JSONDecodeError:
        return 0
    pot = (podatki.get("tool_input") or {}).get("file_path")
    if not pot:
        return 0

    datoteka = Path(pot)
    if not datoteka.is_absolute():
        datoteka = KOREN / datoteka
    # Datoteke zunaj projekta (npr. začasne skripte) niso del kode projekta.
    if not datoteka.resolve().is_relative_to(KOREN.resolve()):
        return 0
    argumenti = ukaz_za(datoteka)
    if argumenti is None or not datoteka.exists():
        return 0

    rezultat = subprocess.run([python_projekta(), *argumenti], cwd=KOREN, capture_output=True,
                              text=True, encoding="utf-8", errors="replace")
    if rezultat.returncode != 0:
        izpis = (rezultat.stdout + rezultat.stderr).strip()
        print(f"Linter je našel napake v {datoteka.name}. Popravi jih:\n{izpis}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
