"""Testi MCP strežnika tečejo brez backenda: mapa mcp-server/ se doda na pot za uvoz modulov."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
