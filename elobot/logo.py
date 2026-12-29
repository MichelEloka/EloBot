"""Le logo d'EloBot dans le terminal : le robot et le nom, en dégradé de bleus."""
from __future__ import annotations

import os
import sys

STOPS = ((0x5D, 0xB2, 0xFF), (0x2F, 0x6B, 0xFF), (0x1F, 0x46, 0xE0))      # le dégradé du logo
WORD = ("███████╗██╗      ██████╗ ██████╗  ██████╗ ████████╗",
        "██╔════╝██║     ██╔═══██╗██╔══██╗██╔═══██╗╚══██╔══╝",
        "█████╗  ██║     ██║   ██║██████╔╝██║   ██║   ██║   ",
        "██╔══╝  ██║     ██║   ██║██╔══██╗██║   ██║   ██║   ",
        "███████╗███████╗╚██████╔╝██████╔╝╚██████╔╝   ██║   ",
        "╚══════╝╚══════╝ ╚═════╝ ╚═════╝  ╚═════╝    ╚═╝   ")
ROBOT = ("      ●      ",
         "  ╭───┴───╮  ",
         " ╢  ▌   ◠  ╟ ",
         "  │       │  ",
         "  ╰─╮ ╭───╯  ",
         "    ╰─╯      ")


def shade(f: float) -> str:
    """La couleur du dégradé à la fraction f (0 à 1), en #rrggbb."""
    f = max(0.0, min(1.0, f)) * (len(STOPS) - 1)
    i = min(int(f), len(STOPS) - 2)
    return "#%02x%02x%02x" % tuple(round(a + (b - a) * (f - i)) for a, b in zip(STOPS[i], STOPS[i + 1]))


def banner(width: int = 80):
    """Le logo en texte `rich`, adapté à la largeur : robot et nom, nom seul, ou une ligne."""
    from rich.text import Text
    out = Text(no_wrap=True)
    if width < 56:
        out.append("● ", "#8ff0ff").append("Elo", f"bold {shade(0.2)}").append("Bot", "bold #e8eefc")
        return out
    robot = width >= 70
    span = len(WORD[0])
    for n, line in enumerate(WORD):
        if robot:
            for ch in ROBOT[n]:
                out.append(ch, "#8ff0ff" if ch == "●" else "bold #ffffff" if ch in "▌◠" else "#a9ccff")
            out.append("  ")
        for i, ch in enumerate(line):
            out.append(ch, shade((i / span + n / 12) / 1.5))
        if n < len(WORD) - 1:
            out.append("\n")
    return out


def print_banner(line: str = "") -> None:
    from rich.console import Console
    c = Console(highlight=False)
    c.print()
    c.print(banner(c.width))
    if line:
        c.print(f"\n[#a9b8d8]{line}[/]\n")


def set_title(text: str) -> None:
    """Le titre de la fenêtre du terminal."""
    if sys.stdout.isatty():
        if os.name == "nt":
            import ctypes
            ctypes.windll.kernel32.SetConsoleTitleW(text)
        else:
            sys.stdout.write(f"\x1b]0;{text}\x07")
            sys.stdout.flush()
