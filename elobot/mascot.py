"""Le robot d'EloBot en mouvement : ses yeux suivent la souris, une lumière passe sur les lettres, un clic le fait sourire.

`Mascot` calcule une image (des lignes de couples caractère, couleur) à partir de l'heure et de la souris ; il ne dépend pas du
toolkit d'affichage. `Banner` et `Face` sont les deux dessins posés dans l'interface.
"""
from __future__ import annotations

import math
import random
import time

from rich.segment import Segment
from rich.style import Style
from textual.strip import Strip
from textual.widget import Widget

from elobot import logo

# un caractère par combinaison de quarts de case : haut-gauche 1, haut-droite 2, bas-gauche 4, bas-droite 8
QUADS = " ▘▝▀▖▌▞▛▗▚▐▜▄▙▟█"
ROBOT_W, GAP, WORD_W, HEIGHT = len(logo.ROBOT[0]), 2, len(logo.WORD[0]), len(logo.WORD)
FACE_X, FACE_Y, FACE_W, FACE_H = 3, 2, 7, 2              # l'intérieur de la tête, en cases
CYAN, LINE, WHITE, AMBER = (0x8F, 0xF0, 0xFF), (0xA9, 0xCC, 0xFF), (0xFF, 0xFF, 0xFF), (0xFB, 0xBF, 0x24)
SLEEPY = 50.0                                         # secondes sans rien avant qu'il s'endorme


def mix(a: tuple, b: tuple, f: float) -> tuple:
    f = max(0.0, min(1.0, f))
    return tuple(round(x + (y - x) * f) for x, y in zip(a, b))


def rgb(text: str) -> tuple:
    return tuple(int(text[i:i + 2], 16) for i in (1, 3, 5))


BASE = [[rgb(logo.shade((i / WORD_W + n / 12) / 1.5)) for i in range(WORD_W)] for n in range(HEIGHT)]


class Mascot:
    def __init__(self, clock=time.monotonic) -> None:
        self.clock = clock
        now = clock()
        self.look = [0.0, 0.0]                        # où il regarde, de -1 à 1 ; rejoint `goal` en douceur
        self.goal = [0.0, 0.0]
        self.pointer: tuple[float, float] | None = None      # la souris, en cases, par rapport au coin du dessin
        self.last_seen = self.last_frame = now
        self.wander = now + 5
        self.blink = now + 2.5
        self.happy = now + 1.4                        # il arrive en clin d'œil, comme sur le logo
        self.both = False
        self.waves: list[tuple[float, float, float]] = []
        self.loading = False
        self.typing = False

    # -------------------------------------------------------------- ce qui lui arrive
    def point(self, x: float, y: float) -> None:
        """La souris a bougé : (x, y) en cases, depuis le coin du dessin."""
        self.pointer, self.typing = (x, y), False
        dx, dy = x - (FACE_X + FACE_W / 2), (y - (FACE_Y + 1)) * 2      # une case est deux fois plus haute que large
        far = math.hypot(dx, dy)
        near = min(1.0, far / 9)                      # tout près, il regarde droit devant
        self.goal = [dx / far * near, dy / far * near] if far > 0.5 else [0.0, 0.0]
        self.wake()

    def type(self) -> None:
        """La personne écrit : il baisse les yeux vers la zone de saisie."""
        self.typing, self.goal = True, [0.55, 1.0]
        self.wake()

    def wake(self) -> None:
        now = self.clock()
        if now - self.last_seen > SLEEPY:
            self.blink = now
        self.last_seen, self.wander = now, now + 5

    def click(self, x: float, y: float) -> bool:
        """Un clic : une onde part de là. Sur la tête, il sourit des deux yeux. Vrai si c'était sur le dessin."""
        if not (0 <= x < ROBOT_W + GAP + WORD_W and 0 <= y < HEIGHT):
            return False
        now = self.clock()
        self.waves = [*self.waves[-3:], (x, y, now)]
        self.happy, self.both = now + 1.3, x < ROBOT_W
        self.wake()
        return True

    def cheer(self) -> None:
        """Le modèle est prêt."""
        self.happy, self.both = self.clock() + 1.6, True
        self.waves = [*self.waves[-3:], (FACE_X + 3.0, 0.0, self.clock())]

    @property
    def asleep(self) -> bool:
        return not self.loading and self.clock() - self.last_seen > SLEEPY

    @property
    def lively(self) -> bool:
        """Faut-il des images rapprochées ?"""
        now = self.clock()
        return bool(self.waves) or now < self.happy or now - self.last_seen < 2 or self.loading or math.dist(self.look, self.goal) > 0.03 or abs(now - self.blink) < 0.3

    # -------------------------------------------------------------- une image
    def step(self) -> float:
        now = self.clock()
        dt, self.last_frame = min(0.25, now - self.last_frame), now
        if self.loading:
            self.goal = [math.sin(now * 2.4), 0.1]    # il cherche, de gauche à droite
        elif now > self.wander and not self.asleep:
            self.goal, self.wander = [random.uniform(-0.9, 0.9), random.uniform(-0.6, 0.8)], now + random.uniform(1.8, 4)
        ease = 1 - math.exp(-dt * 14)
        self.look = [a + (b - a) * ease for a, b in zip(self.look, self.goal)]
        if now > self.blink + 0.13:
            self.blink = now + random.uniform(2.2, 5.5)
        self.waves = [w for w in self.waves if now - w[2] < 1.6]
        return now

    def eyes(self, now: float) -> list[str]:
        """L'intérieur de la tête : FACE_H lignes de FACE_W caractères."""
        rows = [[" "] * FACE_W for _ in range(FACE_H)]
        if self.asleep:
            rows[1][1] = rows[1][5] = "‿"
            return ["".join(r) for r in rows]
        dots, blink = {}, self.blink <= now <= self.blink + 0.13
        ox, oy = round(self.look[0] * 2), round(self.look[1] + 1)      # en demi-cases : 2 de chaque côté, 0 à 2 vers le bas
        for eye, x in ((0, 3), (1, 10)):
            if now < self.happy and not self.loading and (self.both or eye == 1):
                rows[min(1, oy // 2)][1 + 4 * eye] = "◠"
                continue
            for y in ((oy + 1,) if blink else (oy, oy + 1)):
                cx, cy = divmod(x + ox, 2), divmod(min(3, y), 2)
                key = (cy[0], cx[0])
                dots[key] = dots.get(key, 0) | 1 << (cx[1] + 2 * cy[1])
        for (r, c), bits in dots.items():
            rows[r][c] = QUADS[bits]
        return ["".join(r) for r in rows]

    def light(self, x: float, y: float, now: float) -> float:
        """L'éclairage d'une case, de 0 à 1 : la souris, la lueur qui passe toutes les sept secondes, et les ondes des clics."""
        f = 0.0
        if self.pointer:
            d2 = (x - self.pointer[0]) ** 2 + 4 * (y - self.pointer[1]) ** 2
            if d2 < 400:
                f += 0.85 * math.exp(-d2 / 50) * max(0.0, 1 - (now - self.last_seen) / 6)
        sweep = (now % 7) * 45 - 20                   # en biais, comme un reflet
        f += 0.45 * math.exp(-((x + y * 1.5 - sweep) ** 2) / 18)
        for wx, wy, t in self.waves:
            age = now - t
            f += 0.9 * math.exp(-((math.hypot(x - wx, 2 * (y - wy)) - age * 48) ** 2) / 14) * (1 - age / 1.6)
        return min(1.0, f)

    def frame(self) -> list[list[tuple[str, tuple]]]:
        now, out = self.step(), []
        eyes, pulse = self.eyes(now), 0.5 + 0.5 * math.sin(now * (9 if self.loading else 2.2))
        for n in range(HEIGHT):
            row: list[tuple[str, tuple]] = []
            for i, ch in enumerate(logo.ROBOT[n]):
                inside = FACE_Y <= n < FACE_Y + FACE_H and FACE_X <= i < FACE_X + FACE_W
                if ch == "●":
                    row.append((ch, mix((0x2B, 0x4E, 0x7E) if not self.loading else (0x5A, 0x45, 0x12), AMBER if self.loading else CYAN, 0.35 + 0.65 * pulse if not self.asleep else 0.25)))
                elif inside:
                    row.append((eyes[n - FACE_Y][i - FACE_X], WHITE))
                else:
                    row.append((ch, mix(LINE, WHITE, self.light(i, n, now))))
            if self.asleep and n == 0:                # il dort
                row[8 + int(now % 3)] = ("z", LINE)
            row += [(" ", LINE)] * GAP
            for i, ch in enumerate(logo.WORD[n]):
                x = ROBOT_W + GAP + i
                row.append((ch, mix(BASE[n][i], (0xE6, 0xF6, 0xFF), self.light(x, n, now) * (1 if ch == "█" else 0.7)) if ch != " " else LINE))
            out.append(row)
        return out


def to_strip(row: list[tuple[str, tuple]], bg: str | None = None) -> Strip:
    segments, text, last = [], "", None
    for ch, colour in [*row, ("", None)]:
        if colour != last or not ch:
            if text:
                segments.append(Segment(text, Style(color="#%02x%02x%02x" % last, bgcolor=bg)))
            text, last = "", colour
        text += ch
    return Strip(segments)


class _Moving(Widget):
    """Ce que les deux dessins partagent : se redessiner à un rythme qui dépend de ce qui se passe, et rien du tout s'ils sont cachés."""
    ALLOW_SELECT = False

    def __init__(self, mascot: Mascot, moving: bool = True, **kw) -> None:
        super().__init__(**kw)
        self.mascot, self.moving, self._skip = mascot, moving, 0

    def on_mount(self) -> None:
        self.set_interval(1 / 20, self._beat)

    def _beat(self) -> None:
        if not self.moving or not self.is_on_screen or self.app.screen is not self.screen:
            return
        self._skip = (self._skip + 1) % 4             # au repos, une image sur quatre
        if self.mascot.lively or self._skip == 0:
            self.refresh()


class Banner(_Moving):
    """Le grand logo de l'accueil."""
    DEFAULT_CSS = "Banner { width: auto; height: auto; }"
    _rows: list = []

    @property
    def form(self) -> str:
        w = self.app.size.width - 8
        return "full" if w >= ROBOT_W + GAP + WORD_W + 2 else "word" if w >= WORD_W + 2 else "line"

    def get_content_width(self, container, viewport) -> int:
        return {"full": ROBOT_W + GAP + WORD_W, "word": WORD_W, "line": 13}[self.form]

    def get_content_height(self, container, viewport, width) -> int:
        return 1 if self.form == "line" else HEIGHT

    def render_line(self, y: int) -> Strip:
        if y == 0 or not self._rows:
            if self.form == "line":
                self._rows = [[*((c, WHITE) for c in ("▌◠" if self.mascot.clock() < self.mascot.happy else "▌▐")), (" ", WHITE), *((c, (0x5D, 0xB2, 0xFF)) for c in "Elo"), *((c, WHITE) for c in "Bot")]]
            else:
                rows = self.mascot.frame()
                self._rows = rows if self.form == "full" else [r[ROBOT_W + GAP:] for r in rows]
        back = self.background_colors[1].hex6
        if y >= len(self._rows):
            return Strip.blank(self.size.width, Style(bgcolor=back))
        return to_strip(self._rows[y], back).adjust_cell_length(self.size.width, Style(bgcolor=back))

    def on_click(self, event) -> None:
        shift = 0 if self.form == "full" else ROBOT_W + GAP
        self.mascot.click(event.x + shift, event.y)
        self.refresh()
        self.app.query_one("#prompt").focus()         # un clic sur le robot ne fait pas perdre la zone de saisie


class Face(_Moving):
    """La petite tête en haut à gauche, sur toutes les pages : cinq cases bleues et deux yeux."""
    DEFAULT_CSS = "Face { width: 5; height: 1; }"

    def render_line(self, y: int) -> Strip:
        m, now = self.mascot, self.mascot.clock()
        if self.app.query_one(Banner).is_on_screen is False:      # le grand logo, quand il est là, fait déjà avancer le temps
            m.step()
        cells = [0] * 5
        if m.asleep:
            text = " ‿ ‿ "
        elif now < m.happy and not m.loading:
            text = " ◠ ◠ " if m.both else " ▌ ◠ "
        else:
            ox, oy = round(m.look[0] * 1.4), 0 if m.look[1] < 0.35 else 1
            blink = m.blink <= now <= m.blink + 0.13
            for x in (3, 7):
                c, side = divmod(x + ox, 2)
                cells[c] |= (4 << side) if blink else (1 << side) | (4 << side) if abs(m.look[1]) < 0.35 else 1 << (side + 2 * oy)
            text = "".join(QUADS[b] for b in cells)
        return Strip([Segment(text, Style(color="#ffffff", bgcolor="#2f6bff"))])

    def on_click(self) -> None:
        self.mascot.happy, self.mascot.both = self.mascot.clock() + 1.3, True
        self.mascot.wake()
        self.refresh()
