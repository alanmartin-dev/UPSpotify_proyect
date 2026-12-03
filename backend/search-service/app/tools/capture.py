"""Renderiza salida de consola (con colores ANSI) a PNG para las bitácoras de fase."""

import io
from pathlib import Path

import cairosvg
from rich.console import Console
from rich.text import Text


def render_png(output: str, out: Path, title: str = "", width: int = 110) -> Path:
    console = Console(record=True, width=width, force_terminal=True, file=io.StringIO())
    console.print(Text.from_ansi(output))
    svg = console.export_svg(title=title)
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    cairosvg.svg2png(bytestring=svg.encode(), write_to=str(out), scale=1.5)
    return out
