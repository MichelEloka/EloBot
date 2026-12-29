"""L'interface d'EloBot dans le terminal : discuter, changer ou installer un modèle, suivre le PC, brancher un harness."""
from __future__ import annotations

import asyncio
import base64
import json
import os
import threading
import time
import webbrowser
from pathlib import Path

from rich.markup import escape
from rich.table import Table
from rich.text import Text
from textual import events, on, work
from textual.app import App, ComposeResult, SuspendNotSupported
from textual.binding import Binding
from textual.containers import Center, Grid, Horizontal, Vertical, VerticalScroll
from textual.message import Message
from textual.screen import ModalScreen
from textual.theme import Theme
from textual.widgets import (Button, Collapsible, ContentSwitcher, DataTable, Input, Label, Markdown, OptionList, ProgressBar, Sparkline, Static,
                             TextArea)
from textual.widgets.option_list import Option

from elobot import catalog, checks, core, harness, logo, mascot
from elobot.core import EloError

THEME = Theme(name="elobot", dark=True, primary="#4f8dff", secondary="#5db2ff", accent="#8ff0ff", foreground="#e8eefc", background="#0a1020",
              surface="#0e162b", panel="#131d36", success="#34d399", warning="#fbbf24", error="#fb7185",
              variables={"block-cursor-background": "#2f6bff", "block-cursor-foreground": "#ffffff", "border": "#2f6bff", "border-blurred": "#22304f",
                         "footer-key-foreground": "#7db4ff", "input-selection-background": "#2f6bff 50%", "scrollbar": "#22304f",
                         "scrollbar-hover": "#2f4170", "scrollbar-active": "#2f6bff", "scrollbar-background": "#0a1020", "link-color": "#7db4ff"})
PAGES = (("discuter", "Discuter"), ("modeles", "Modèles"), ("moniteur", "Moniteur"), ("harness", "Harness"))
MUTED, SOFT, BLUE = "#7f90b5", "#a9b8d8", "#7db4ff"
FEATURES = json.loads((core.WEB / "features.json").read_text(encoding="utf-8"))      # la même liste que le menu de la page web
ENGINE = json.loads((core.WEB / "engine.json").read_text(encoding="utf-8"))
CONTEXTS = [("0", f"Conseillé  [{MUTED}]le réglage du modèle[/]"), ("32768", f"32K  [{MUTED}]le plus léger[/]"), ("65536", "64K"),
            ("131072", f"128K  [{MUTED}]bien pour un assistant de code[/]"), ("262144", f"256K  [{MUTED}]le plus long[/]")]
HELP = f"""[b {BLUE}]Toutes les fonctions[/]
  Ctrl+K            le menu : tape un mot, puis Entrée

[b {BLUE}]Pages[/]
  F1 Discuter   F2 Modèles   F3 Moniteur   F4 Harness   F5 Coder

[b {BLUE}]Dans la discussion[/]
  Entrée            envoyer
  Ctrl+J            aller à la ligne
  Échap             arrêter la réponse
  Ctrl+E            réflexion : Rapide, Léger, Profond, Maximal
  Ctrl+N            nouvelle discussion
  Ctrl+O            anciennes discussions
  Ctrl+Y            copier la dernière réponse
  Ctrl+Q            quitter

[b {BLUE}]Commandes à taper[/]
  /                 le menu des fonctions
  /image FICHIER    joindre une image
  /fichier FICHIER  joindre un fichier texte
  /modele NOM       changer de modèle
  /web              ouvrir EloBot dans le navigateur
  /refaire          refaire la dernière réponse
  /aide             cette page

[{MUTED}]Tes discussions sont les mêmes ici et sur la page web.[/]"""


class Prompt(TextArea):
    """La zone de saisie : Entrée envoie, Ctrl+J va à la ligne."""
    BINDINGS = [Binding("ctrl+j,shift+enter", "newline", show=False, priority=True)]

    class Sent(Message):
        def __init__(self, text: str) -> None:
            self.text = text
            super().__init__()

    def action_newline(self) -> None:
        self.insert("\n")

    async def _on_key(self, event) -> None:
        if event.key == "enter":
            event.prevent_default()
            event.stop()
            if self.text.strip():
                self.post_message(self.Sent(self.text.strip()))
            return
        await super()._on_key(event)


class Ask(ModalScreen):
    """Une question avec des boutons : rend le nom du bouton, ou None avec Échap."""
    BINDINGS = [Binding("escape", "dismiss(None)", show=False), Binding("left", "app.focus_previous", show=False), Binding("right", "app.focus_next", show=False)]

    def __init__(self, title: str, text: str, buttons: list[tuple[str, str, str]], field: str | None = None) -> None:
        super().__init__()
        self.ask_title, self.text, self.buttons, self.field = title, text, buttons, field

    def compose(self) -> ComposeResult:
        with Vertical(classes="box"):
            yield Label(self.ask_title, classes="box-title", markup=False)
            yield Static(self.text, markup=False)
            if self.field is not None:
                yield Input(self.field, id="field")
            with Horizontal(classes="box-buttons"):
                for name, label, variant in self.buttons:
                    yield Button(label, id=name, variant=variant)

    def on_mount(self) -> None:
        self.query_one("#field" if self.field is not None else Button).focus()

    @on(Button.Pressed)
    def _pressed(self, event: Button.Pressed) -> None:
        self._end(event.button.id)

    @on(Input.Submitted)
    def _entered(self) -> None:
        self._end(self.buttons[0][0])

    def _end(self, name: str) -> None:
        self.dismiss((name, self.query_one("#field", Input).value) if self.field is not None else name)


class Pick(ModalScreen):
    """Une liste où choisir : rend l'identifiant choisi."""
    BINDINGS = [Binding("escape", "dismiss(None)", show=False)]

    def __init__(self, title: str, rows: list[tuple[str, str]], hint: str = "Entrée choisir   Échap fermer") -> None:
        super().__init__()
        self.pick_title, self.rows, self.hint = title, rows, hint

    def compose(self) -> ComposeResult:
        with Vertical(classes="box wide"):
            yield Label(self.pick_title, classes="box-title", markup=False)
            yield OptionList(*(Option(Text.from_markup(t), id=i) for i, t in self.rows))
            yield Static(self.hint, classes="muted")

    def on_mount(self) -> None:
        self.query_one(OptionList).focus()

    @on(OptionList.OptionSelected)
    def _chosen(self, event: OptionList.OptionSelected) -> None:
        self.dismiss(event.option.id)


class Menu(ModalScreen):
    """Tout ce qu'EloBot sait faire. Taper filtre la liste, qui montre aussi les discussions et les modèles trouvés."""
    BINDINGS = [Binding("escape,ctrl+k", "dismiss(None)", show=False, priority=True), Binding("down", "move(1)", show=False, priority=True),
                Binding("up", "move(-1)", show=False, priority=True), Binding("pagedown", "move(8)", show=False, priority=True), Binding("pageup", "move(-8)", show=False, priority=True)]

    def __init__(self, models: list[dict]) -> None:
        super().__init__()
        self.models = models

    def compose(self) -> ComposeResult:
        with Vertical(classes="box wide", id="menu-box"):
            yield Input(placeholder="Que veux-tu faire ?", id="menu-find")
            yield OptionList(id="menu-list")
            yield Static("↑↓ choisir   Entrée ouvrir   Échap fermer", classes="muted", id="menu-hint")

    def on_mount(self) -> None:
        self.query_one("#menu-find").focus()
        self.call_after_refresh(self.fill, "")

    @on(Input.Changed)
    def _typed(self, event: Input.Changed) -> None:
        self.fill(event.value)

    def fill(self, text: str) -> None:
        import unicodedata
        plain = lambda s: "".join(c for c in unicodedata.normalize("NFD", s.lower()) if not unicodedata.combining(c))      # noqa: E731
        words, box = plain(text).split(), self.query_one("#menu-list", OptionList)
        width = max(40, box.size.width - 4)
        roomy = width >= 84                            # fenêtre étroite : l'explication passe sous la liste
        title_w = 39 if roomy else width - 12
        self.notes = {}
        rows: list = []

        def add(head: str, items: list) -> None:
            if items:
                rows.append(Option(Text(head, f"bold {BLUE}"), disabled=True))
                for i, title, note, key in items:
                    t = Text.assemble("  ", (title, "bold"))
                    t.truncate(title_w + 2, pad=True, overflow="ellipsis")
                    self.notes[i] = note
                    if not roomy:
                        rows.append(Option(Text.assemble(t, " ", (key, SOFT), no_wrap=True), id=i))
                        continue
                    note_t = Text(note, SOFT)
                    note_t.truncate(max(8, width - title_w - 4 - len(key) - 2), overflow="ellipsis", pad=True)
                    rows.append(Option(Text.assemble(t, " ", note_t, "  ", (key, SOFT), no_wrap=True), id=i))
        for g in FEATURES:
            add(g["group"], [("f:" + f["id"], f["title"], f["text"], f.get("tkey", "")) for f in g["items"]
                             if not f.get("webonly") and all(w in plain(f"{f['title']} {f['text']} {g['group']}") for w in words)])
        if len(text.strip()) > 1:
            add("Modèles installés", [("m:" + m["id"], core.short_title(m["id"]), m["quant"] or "", "") for m in self.models if m["ok"] and all(w in plain(m["title"] + m["id"]) for w in words)])
            add("Discussions", [("c:" + c["id"], c["title"], c["hit"] or time.strftime("%d/%m", time.localtime(c["updated"])), "") for c in core.search_chats(text, 8)])
        box.clear_options()
        box.add_options(rows or [Option(Text("Rien ne correspond.", MUTED), disabled=True)])
        box.highlighted = 1 if rows else None
        box.scroll_home(animate=False)

    @on(OptionList.OptionHighlighted)
    def _note(self, event: OptionList.OptionHighlighted) -> None:
        narrow = self.query_one("#menu-list", OptionList).size.width < 88
        note = self.notes.get(event.option.id or "") if narrow else None
        self.query_one("#menu-hint", Static).update(Text(note, SOFT) if note else "↑↓ choisir   Entrée ouvrir   Échap fermer")

    def action_move(self, step: int) -> None:
        box = self.query_one("#menu-list", OptionList)
        for _ in range(abs(step)):
            (box.action_cursor_down if step > 0 else box.action_cursor_up)()

    @on(Input.Submitted)
    def _entered(self) -> None:
        self.query_one("#menu-list", OptionList).action_select()

    @on(OptionList.OptionSelected)
    def _chosen(self, event: OptionList.OptionSelected) -> None:
        self.dismiss(event.option.id)


class History(ModalScreen):
    """Les discussions gardées : chercher un mot, ouvrir, renommer, épingler, supprimer."""
    BINDINGS = [Binding("escape", "dismiss(None)", show=False), Binding("down", "go(1)", show=False, priority=True), Binding("up", "go(-1)", show=False, priority=True),
                Binding("f2", "ask('nom')", show=False, priority=True), Binding("f3", "ask('epingle')", show=False, priority=True), Binding("delete", "ask('supprime')", show=False, priority=True)]

    def compose(self) -> ComposeResult:
        with Vertical(classes="box wide"):
            yield Label("Mes discussions", classes="box-title")
            yield Input(placeholder="Chercher un mot dans les discussions", id="hist-find")
            yield OptionList(id="hist-list")
            yield Static("Entrée ouvrir   F2 renommer   F3 épingler   Suppr supprimer   Échap fermer", classes="muted")

    def on_mount(self) -> None:
        self.query_one("#hist-find").focus()
        self.fill()

    @on(Input.Changed)
    def fill(self) -> None:
        q, box = self.query_one("#hist-find", Input).value, self.query_one("#hist-list", OptionList)
        rows = core.search_chats(q) if len(q.strip()) > 1 else [{**c, "hit": ""} for c in core.list_chats()[:200]]
        box.clear_options()
        for c in rows:
            t = Text.assemble(("◆ " if c["pinned"] else "  ", BLUE), (c["title"], "bold"), "  ", (time.strftime("%d/%m %H:%M", time.localtime(c["updated"])), MUTED), no_wrap=True, overflow="ellipsis")
            box.add_option(Option(Text.assemble(t, "\n    ", (c["hit"], SOFT), no_wrap=True, overflow="ellipsis") if c["hit"] else t, id=c["id"]))
        if rows:
            box.highlighted = 0
        else:
            box.add_option(Option(Text("Aucune discussion n'en parle." if q else "Aucune discussion gardée pour l'instant.", MUTED), disabled=True))

    def action_go(self, step: int) -> None:
        box = self.query_one("#hist-list", OptionList)
        (box.action_cursor_down if step > 0 else box.action_cursor_up)()

    def action_ask(self, what: str) -> None:
        box = self.query_one("#hist-list", OptionList)
        if box.highlighted is not None and box.highlighted_option and box.highlighted_option.id:
            self.dismiss((what, box.highlighted_option.id))

    @on(Input.Submitted)
    def _entered(self) -> None:
        self.query_one("#hist-list", OptionList).action_select()

    @on(OptionList.OptionSelected)
    def _chosen(self, event: OptionList.OptionSelected) -> None:
        self.dismiss(("ouvre", event.option.id))


class Help(ModalScreen):
    BINDINGS = [Binding("escape,q,enter,question_mark", "dismiss(None)", show=False)]

    def compose(self) -> ComposeResult:
        with VerticalScroll(classes="box wide"):
            yield Label("Aide", classes="box-title")
            yield Static(HELP)


class Bot(Vertical):
    """Une réponse du modèle : réflexion repliée, texte, puis les mesures."""

    def __init__(self, message: dict) -> None:
        super().__init__(classes="bot")
        self.data = message

    def compose(self) -> ComposeResult:
        yield Static(f"[b {BLUE}]EloBot[/]", classes="who")
        yield Collapsible(Static("", classes="thought", markup=False), title="Réflexion", collapsed=True, classes="think")
        yield Static("", classes="tool-lines")
        yield Static("", classes="waiting")
        yield Markdown("", open_links=False, classes="answer")
        yield Static("", classes="stats", markup=False)

    async def on_mount(self) -> None:
        m = self.data
        self.query_one(".think").display = bool(m.get("reasoning"))
        self.query_one(".waiting").display = False
        if m.get("reasoning"):
            self.query_one(".thought", Static).update(m["reasoning"])
        if m.get("content"):
            await self.query_one(Markdown).update(m["content"])
        self.finish()

    def tools(self) -> None:
        box, rows = self.query_one(".tool-lines", Static), self.data.get("tools") or []
        box.display = bool(rows)
        marks = {"ok": ("✓", "#34d399"), "err": ("✗", "#fb7185"), "skip": ("–", MUTED)}
        t = Text()
        for i, x in enumerate(rows):
            mark, colour = marks.get(x.get("state"), ("…", "#fbbf24"))
            args = x.get("args")
            t.append("\n" if i else "").append(f"{mark} ", colour).append(x.get("tool") or x.get("name") or "outil", "bold").append(f"  {args if isinstance(args, str) else json.dumps(args, ensure_ascii=False) if args else ''}"[:90], MUTED)
        box.update(t)

    def finish(self) -> None:
        self.tools()
        m, s = self.data, self.query_one(".stats", Static)
        self.query_one(".waiting").display = False
        s.set_class(bool(m.get("error")), "error")
        s.update(m.get("error") or core.speed_line(m.get("stats") or {}))
        s.display = bool(m.get("error") or m.get("stats"))


class Tile(Vertical):
    """Une mesure : son nom, sa valeur, une précision et la dernière minute."""

    def __init__(self, name: str, tid: str) -> None:
        super().__init__(classes="tile", id=f"t-{tid}")
        self.label = name

    def compose(self) -> ComposeResult:
        yield Static(self.label, classes="tile-name")
        yield Static("–", classes="tile-value")
        yield Static("", classes="tile-note")
        yield Sparkline([0], summary_function=max)

    def put(self, value: str, unit: str, note: str = "", series=(), warn: bool = False) -> None:
        self.query_one(".tile-value", Static).update(Text.assemble((value, "bold #ffffff"), " ", (unit, MUTED)))
        n = self.query_one(".tile-note", Static)
        n.update(Text(("▲ " if warn else "") + note, "#fbbf24" if warn else MUTED))
        line, points = self.query_one(Sparkline), [float(x or 0) for x in list(series)[-60:]]
        line.visible = len(points) > 1 and max(points) > 0
        line.data = points or [0]


class EloApp(App):
    TITLE = "EloBot"
    ENABLE_COMMAND_PALETTE = False
    CSS = """
    Screen { background: $background; color: $foreground; }
    #top { height: 3; padding: 1 2 0 2; background: $surface; }
    #face { margin: 0 1 0 0; } #brand { width: 10; } #tabs { width: 1fr; link-color: #a9b8d8; link-style: none; link-color-hover: #ffffff; link-background-hover: #22304f; link-style-hover: none; } #status { width: auto; max-width: 44; text-align: right; }
    #rule { height: 1; background: $surface; color: #22304f; }
    ContentSwitcher { height: 1fr; }
    #keys { height: 1; padding: 0 2; background: $surface; color: #7f90b5; }
    #log { height: 1fr; padding: 1 3 0 3; scrollbar-size-vertical: 1; }
    #hello { width: 100%; height: auto; align-horizontal: center; padding: 1 0; }
    #hello Center { height: auto; } #banner { width: auto; margin: 1 0; } .center { width: 100% !important; text-align: center; color: #a9b8d8; }
    .user { width: 100%; height: auto; align-horizontal: right; margin: 0 0 1 0; }
    .user > Static { width: auto; max-width: 80%; background: #1b3a86; color: #f2f6ff; padding: 1 2; }
    .bot { height: auto; margin: 0 0 1 0; padding: 0 0 0 2; border-left: thick #2f6bff; }
    .who { height: 1; } .answer { margin: 0; padding: 0; background: transparent; } .stats { color: #7f90b5; height: auto; } .stats.error { color: $error; } .tool-lines { height: auto; margin: 0 0 1 0; }
    .waiting { color: #a9b8d8; height: 1; } .think { background: transparent; border: none; padding: 0; margin: 0; } .think CollapsibleTitle { color: #a9b8d8; padding: 0; background: transparent; } .thought { color: #a9b8d8; }
    MarkdownFence { background: #0e162b; margin: 1 0; } MarkdownH1, MarkdownH2, MarkdownH3 { color: #7db4ff; background: transparent; border: none; content-align: left middle; margin: 1 0 0 0; text-style: bold; }
    #dock { height: auto; padding: 0 3; } #composer { height: auto; border: round #2f4170; background: $surface; padding: 0 1; } #composer:focus-within { border: round #2f6bff; }
    #prompt { height: auto; max-height: 10; min-height: 1; border: none; background: $surface; padding: 0; } #prompt:focus { border: none; }
    #attached { height: auto; color: #7db4ff; } #under { height: 1; color: #7f90b5; padding: 0 1; }
    .pane { padding: 1 3; } .h1 { text-style: bold; height: 1; } .muted { color: #7f90b5; height: auto; }
    DataTable { height: 1fr; background: $background; scrollbar-size-vertical: 1; } DataTable > .datatable--header { background: $surface; color: #a9b8d8; text-style: none; } #filter { border: round #22304f; background: $surface; height: 3; margin: 1 0; } #filter:focus { border: round #2f6bff; }
    #job { height: auto; display: none; border: round #2f6bff; padding: 0 1; margin: 1 0 0 0; } #job ProgressBar { width: 100%; } #job Bar { width: 1fr; } Bar > .bar--bar { color: #4f8dff; background: #1d2a4b; } Bar > .bar--complete { color: #34d399; }
    #tiles { grid-size: 4; grid-gutter: 1 2; height: auto; grid-rows: 7; margin: 1 0; } .narrow #tiles { grid-size: 2; }
    .tile { border: round #22304f; padding: 0 1; height: 7; } .tile-name { color: #a9b8d8; } .tile Sparkline { height: 2; visibility: hidden; } Sparkline > .sparkline--max-color { color: #5db2ff; } Sparkline > .sparkline--min-color { color: #2f6bff; }
    #reqs { height: auto; } #apps { height: auto; max-height: 24; background: $background; border: none; margin: 1 0; } OptionList { scrollbar-size-vertical: 1; } OptionList > .option-list--option-highlighted, OptionList:focus > .option-list--option-highlighted { background: #1b2f63; color: $foreground; text-style: none; }
    #menu-box { width: 112; height: 90%; max-height: 42; } #menu-list, #hist-list { height: 1fr; max-height: 100% !important; margin: 1 0 !important; } #hist-list { height: auto !important; max-height: 22 !important; } .box #menu-find, .box #hist-find { margin: 0; border: round #2f4170; background: $surface; height: 3; } #menu-list > .option-list--option-disabled { color: #7db4ff; }
    #menu-list > .option-list--option-highlighted, #hist-list > .option-list--option-highlighted { background: #2f6bff; color: #ffffff; }
    Ask, Pick, Help, Menu, History { align: center middle; background: #040918 60%; }
    .box { width: 72; max-width: 94%; height: auto; max-height: 90%; background: $panel; border: round #2f6bff; padding: 1 2; } .box.wide { width: 96; } .box-title { text-style: bold; color: #7db4ff; margin: 0 0 1 0; }
    .box Input { margin: 1 0 0 0; } .box-buttons { height: auto; margin: 1 0 0 0; align-horizontal: right; } .box-buttons Button { margin: 0 0 0 2; } .box OptionList { height: auto; max-height: 24; background: $panel; border: none; margin: 0 0 1 0; }
    Button { border: none; height: 3; min-width: 14; background: #22304f; } Button.-primary { background: #2f6bff; color: #ffffff; } Button.-error { background: #8f2740; color: #ffffff; } Button:focus { text-style: bold reverse; }
    """
    BINDINGS = [*(Binding(f"f{i}", f"page('{p}')", show=False, priority=True) for i, (p, _t) in enumerate(PAGES, 1)),
                Binding("f5", "code", show=False, priority=True),
                Binding("ctrl+q,ctrl+c", "leave", show=False, priority=True), Binding("ctrl+n", "new_chat", show=False, priority=True),
                Binding("ctrl+k,ctrl+p", "menu", show=False, priority=True), Binding("ctrl+o", "history", show=False, priority=True), Binding("ctrl+e", "effort", show=False, priority=True),
                Binding("ctrl+y", "copy_last", show=False, priority=True), Binding("escape", "stop", show=False), Binding("question_mark", "help", show=False),
                Binding("slash", "filter", show=False), Binding("t", "show_all", show=False), Binding("delete,s", "remove", show=False), Binding("x", "cancel_job", show=False)]

    def __init__(self, page: str = "discuter", model: dict | None = None, autostart: bool = True) -> None:
        super().__init__()
        self.first_page, self.wanted, self.autostart = page, model, autostart
        self.chat = self._blank()
        self.effort = core.settings()["effort"]
        self.images: list[tuple[str, str]] = []
        self.files: list[dict] = []
        self.busy = self.ready = self.started_here = self.all_rows = False
        self.cancel = threading.Event()
        self.catalog_data: dict | None = None
        self.job_state = None
        self.row_data: dict = {}
        self.mascot, self.moving = mascot.Mascot(), core.settings()["animate"]

    # ---------------------------------------------------------------- écran
    def compose(self) -> ComposeResult:
        with Horizontal(id="top"):
            yield mascot.Face(self.mascot, self.moving, id="face")
            yield Static(Text.assemble(("Elo", f"bold {BLUE}"), ("Bot", "bold #ffffff")), id="brand")
            yield Static(id="tabs")
            yield Static("", id="status")
        yield Static("─" * 400, id="rule")
        with ContentSwitcher(initial=self.first_page, id="pages"):
            with Vertical(id="discuter"):
                with VerticalScroll(id="log"):
                    with Vertical(id="hello"):
                        with Center():
                            yield mascot.Banner(self.mascot, self.moving, id="banner")
                        yield Static("Ton modèle, sur ton PC. Écris ta question ci-dessous.", classes="center")
                        yield Static(f"[b {BLUE}]Ctrl+K[/] [{SOFT}]toutes les fonctions[/]   [{MUTED}]F2 modèles   F5 coder   Ctrl+O discussions[/]", classes="center")
                with Vertical(id="dock"):
                    with Vertical(id="composer"):
                        yield Static("", id="attached")
                        yield Prompt(id="prompt", placeholder="Écris ton message…", show_line_numbers=False, soft_wrap=True, highlight_cursor_line=False)
                    yield Static("", id="under")
            with Vertical(id="modeles", classes="pane"):
                yield Static("Modèles", classes="h1")
                yield Static("Lecture du catalogue…", id="cat-info", classes="muted")
                yield Input(placeholder="Chercher un modèle", id="filter")
                yield DataTable(id="table", cursor_type="row", zebra_stripes=False)
                with Vertical(id="job"):
                    yield Static("", id="job-text")
                    yield ProgressBar(total=100, show_eta=False, id="job-bar")
            with VerticalScroll(id="moniteur", classes="pane"):
                yield Static("Moniteur", classes="h1")
                yield Static("", id="mon-info", classes="muted")
                with Grid(id="tiles"):
                    for tid, name in (("speed", "Vitesse d'écriture"), ("gpu", "Carte graphique"), ("vram", "Mémoire de la carte"), ("temp", "Température"),
                                      ("power", "Consommation"), ("ram", "Mémoire vive"), ("cpu", "Processeur"), ("disk", "Lecture du SSD")):
                        yield Tile(name, tid)
                yield Static("", id="reqs")
            with Vertical(id="harness", classes="pane"):
                yield Static("Harness", classes="h1")
                yield Static("EloBot Code est le harness d'EloBot ; les autres se servent aussi de ton modèle. Entrée l'ouvre ici, dans le dossier de ton choix ; tes réglages habituels ne changent pas.", classes="muted")
                yield OptionList(id="apps")
                yield Static("", id="generic", classes="muted")
        yield Static("", id="keys")

    def on_mount(self) -> None:
        self.register_theme(THEME)
        self.theme = "elobot"
        logo.set_title("EloBot")
        table = self.query_one("#table", DataTable)
        for label, key, width in (("Modèle", "name", 27), ("Version", "size", 13), ("Sur ce PC", "fit", 16), ("Taille", "dl", 7), ("Mémoire", "mem", 8), ("État", "state", 12)):
            table.add_column(label, key=key, width=width)
        self.show_page(self.first_page)
        self.under()
        self.set_interval(1.0, self.tick)
        if self.autostart:
            self.boot()
        else:
            self.status("ok", "prêt")
            self.ready = True

    def on_resize(self, event) -> None:
        self.set_class(event.size.width < 100, "narrow")
        self.query_one("#banner").refresh(layout=True)

    async def on_event(self, event) -> None:
        """Le robot regarde la souris où qu'elle soit, même au-dessus d'un autre élément ou d'une fenêtre."""
        if isinstance(event, events.MouseMove) and self.moving and self.is_mounted:
            banner = self.query_one("#banner")
            at = banner.region if banner.is_on_screen else self.query_one("#face").region
            self.mascot.point(event.screen_x - at.x, event.screen_y - at.y)
        await super().on_event(event)

    def status(self, kind: str, text: str) -> None:
        colour = {"ok": "#34d399", "wait": "#fbbf24", "bad": "#fb7185"}[kind]
        if self.mascot.loading and kind == "ok":
            self.mascot.cheer()
        self.mascot.loading = kind == "wait"
        self.query_one("#status", Static).update(Text.assemble(("● ", colour), (text, SOFT), no_wrap=True, overflow="ellipsis"))

    def show_page(self, name: str) -> None:
        self.query_one("#pages", ContentSwitcher).current = name
        tabs = " ".join(f"[b #ffffff on #2f6bff] F{i} {t} [/]" if p == name else f"[@click=app.page('{p}')] F{i} {t} [/]"
                          for i, (p, t) in enumerate(PAGES, 1))
        self.query_one("#tabs", Static).update(tabs + " [@click=app.code] F5 Coder [/]")
        keys = {"discuter": "Ctrl+K menu   Entrée envoyer   Ctrl+J à la ligne   Ctrl+E réflexion   Ctrl+N nouvelle   Ctrl+Q quitter",
                "modeles": "Entrée utiliser ou installer   / chercher   T tout montrer   S supprimer   X arrêter l'installation   Ctrl+K menu",
                "moniteur": "F1 discuter   Ctrl+K menu   Ctrl+Q quitter", "harness": "↑↓ choisir   Entrée ouvrir   Ctrl+K menu   Ctrl+Q quitter"}
        self.query_one("#keys", Static).update(keys[name])
        if name == "discuter":
            self.query_one("#prompt").focus()
        elif name == "modeles":
            self.query_one("#table").focus()
            self.load_catalog()
        elif name == "harness":
            self.draw_harness()
            self.query_one("#apps").focus()
        else:
            self.query_one("#moniteur").focus()
        self.tick()

    def action_page(self, name: str) -> None:
        if len(self.screen_stack) == 1:
            self.show_page(name)

    def action_help(self) -> None:
        self.push_screen(Help())

    # ---------------------------------------------------------------- serveur
    @work(thread=True, group="server", exclusive=True)
    def boot(self) -> None:
        ui = self.call_from_thread
        try:
            h = core.health()
            model = self.wanted
            if h is None and not core.starting():
                model = model or core.default_model()
                self.started_here = True
            name = core.short_title((model or h or {}).get("id") or "")
            ui(self.status, "wait", f"Chargement de {name}…")
            h = core.ensure_model(model, tick=lambda s: ui(self.status, "wait", f"Chargement de {name}… {int(s)} s"))
            self.ready = True
            ui(self.status, "ok", f"{core.short_title(h['id'])} · prêt")
        except EloError as e:
            ui(self.status, "bad", "arrêté")
            ui(self.notify, str(e), title="Le modèle n'a pas démarré", severity="error", timeout=20)

    @work(thread=True, group="server", exclusive=True)
    def use_model(self, model: dict) -> None:
        ui, name = self.call_from_thread, core.short_title(model["id"])
        self.ready = False
        try:
            if core.health() is None:
                self.started_here = True
            h = core.ensure_model(model, tick=lambda s: ui(self.status, "wait", f"Chargement de {name}… {int(s)} s"))
            ui(self.status, "ok", f"{core.short_title(h['id'])} · prêt")
            ui(self.notify, f"{name} est prêt.")
        except EloError as e:
            h = core.health()
            ui(self.status, "ok" if h else "bad", f"{core.short_title(h['id'])} · prêt" if h else "arrêté")
            ui(self.notify, str(e), severity="error", timeout=15)
        self.ready = core.health() is not None
        ui(self.fill_table)

    # ---------------------------------------------------------------- discussion
    @staticmethod
    def _blank() -> dict:
        return {"id": None, "title": "", "created": 0, "updated": 0, "pinned": False, "messages": []}

    def under(self, live: str = "") -> None:
        used = next((m["stats"]["usage"] for m in reversed(self.chat["messages"]) if (m.get("stats") or {}).get("usage")), None)
        n = (used or {}).get("prompt_tokens", 0) + (used or {}).get("completion_tokens", 0)
        self.query_one("#under", Static).update(Text.assemble(("Réflexion : ", MUTED), (core.EFFORTS.get(self.effort, self.effort), BLUE),
                                                              (f"   ·   {n:,} tokens dans la discussion".replace(",", " ") if n else "", MUTED),
                                                              (f"   ·   {live}" if live else "", SOFT)))
        names = [f"image {n}" for n, _ in self.images] + [f["name"] for f in self.files]
        a = self.query_one("#attached", Static)
        a.display = bool(names)
        a.update(Text("+ " + ", ".join(names)))

    async def draw_chat(self) -> None:
        log = self.query_one("#log", VerticalScroll)
        await log.remove_children(".user, .bot")
        self.query_one("#hello").display = not self.chat["messages"]
        for m in self.chat["messages"]:
            await log.mount(self.user_box(m) if m["role"] == "user" else Bot(m))
        self.under()
        log.anchor()

    def user_box(self, m: dict) -> Horizontal:
        extra = [f"+ {len(m['images'])} image" + ("s" if len(m["images"]) > 1 else "")] if m.get("images") else []
        extra += [f"+ {f.get('name')}" for f in m.get("files") or []]
        return Horizontal(Static("\n".join([m.get("content") or "", *extra]).strip(), markup=False), classes="user")

    @on(TextArea.Changed, "#prompt")
    def _typing(self) -> None:
        self.mascot.type()

    @on(Prompt.Sent)
    async def sent(self, event: Prompt.Sent) -> None:
        text, prompt = event.text, self.query_one("#prompt", Prompt)
        if text == "/":
            prompt.clear()
            self.action_menu()
            return
        if text.startswith("/") and (len(text) < 2 or text[1].isalpha()) and "\n" not in text:
            word, _, rest = text[1:].partition(" ")
            if await self.command(word.lower(), rest.strip().strip('"')):
                prompt.clear()
            return
        if self.busy:
            self.notify("La réponse en cours doit finir d'abord (Échap pour l'arrêter).")
            return
        if not self.ready:
            self.notify("Le modèle charge encore : ton message reste ici, envoie-le dans un instant.")
            return
        prompt.clear()
        m = {"role": "user", "content": text}
        if self.images:
            m["images"] = [u for _, u in self.images]
        if self.files:
            m["files"] = self.files
        self.images, self.files = [], []
        c = self.chat
        if not c["id"]:
            c.update(id=core.new_chat_id(), created=time.time(), title=core.title_from([m]))
        c["messages"] += [m, {"role": "assistant", "content": ""}]
        self.query_one("#hello").display = False
        log = self.query_one("#log", VerticalScroll)
        await log.mount(self.user_box(m))
        await self.answer(c["messages"][-1])

    async def answer(self, m: dict) -> None:
        box = Bot(m)
        log = self.query_one("#log", VerticalScroll)
        await log.mount(box)
        log.anchor()
        self.busy = True
        self.cancel.clear()
        self.run_worker(self.stream(self.chat, m, box), group="answer")

    async def stream(self, chat: dict, m: dict, box: Bot) -> None:
        """Lit la réponse dans un fil à part et l'affiche au fur et à mesure."""
        loop, q = asyncio.get_running_loop(), asyncio.Queue()
        messages = core.api_messages({**chat, "messages": chat["messages"][:-1]})
        push = lambda e: loop.call_soon_threadsafe(q.put_nowait, e)      # noqa: E731

        def read():
            try:
                for e in core.stream_chat(messages, effort=self.effort, stop=self.cancel.is_set, **core.sampling()):
                    push(e)
            except EloError as e:
                push(("erreur", str(e)))
            except Exception as e:                     # noqa: BLE001 - une réponse coupée doit se voir
                push(("erreur", f"La réponse a été coupée ({e})."))
            push(None)
        threading.Thread(target=read, daemon=True).start()
        wait, md = box.query_one(".waiting", Static), Markdown.get_stream(box.query_one(Markdown))
        thought, think = box.query_one(".thought", Static), box.query_one(".think", Collapsible)
        wait.display = True
        wait.update("Je prépare la réponse…")
        m.update(content="", reasoning="", error="", stats=None, tools=None)
        n, t_first, t_think, shown = 0, 0.0, 0.0, 0.0
        while (e := await q.get()) is not None:
            now = time.time()
            if e[0] == "lecture" and e[2] > 1500:
                wait.update(f"Je lis la discussion : {100 * e[1] // e[2]} %")
            elif e[0] == "pensee":
                t_think, n, t_first = t_think or now, n + 1, t_first or now
                m["reasoning"] += e[1]
                think.display = True
                wait.update(f"Je réfléchis… {int(now - t_think)} s")
                if now - shown > 0.15:
                    thought.update(m["reasoning"])
            elif e[0] == "outil":
                self.tool_event(m, e[1], box)
                if e[1].get("event") == "start" and m["content"].strip() and not m["content"].endswith("\n\n"):
                    m["content"] += "\n\n"             # le texte d'avant l'outil et celui d'après sont deux paragraphes
                    await md.write("\n\n")
            elif e[0] == "texte":
                if not m["content"]:
                    wait.display = False
                    if t_think:
                        m["think_s"] = now - t_think
                        think.title = f"A réfléchi {max(1, int(now - t_think))} s"
                n, t_first = n + 1, t_first or now
                m["content"] += e[1]
                await md.write(e[1])
            elif e[0] == "fin":
                m["stats"] = e[1]
            elif e[0] == "erreur":
                m["error"] = e[1]
            if now - shown > 0.15 and n > 4 and chat is self.chat:
                shown = now
                self.under(f"{(n - 1) / max(0.05, now - t_first):.0f} tokens/s")
        await md.stop()
        if m.get("tools") and "<tool_call>" in m["content"]:      # une demande d'outil de trop, que le moteur a rendue en texte
            m["content"] = m["content"].split("<tool_call>")[0].rstrip()
            await box.query_one(Markdown).update(m["content"])
        thought.update(m["reasoning"])
        if self.cancel.is_set() and n > 8:
            m["stats"] = {"finish": "stop", "timings": {"predicted_n": n, "predicted_per_second": (n - 1) / max(0.05, time.time() - t_first)}}
        if not m["content"] and not m["error"]:
            m["error"] = "Réponse arrêtée." if self.cancel.is_set() else "Le modèle n'a pas donné de réponse. Tape /refaire pour réessayer."
        self.busy = False
        chat.update(updated=time.time(), model=(await asyncio.to_thread(core.health) or {}).get("model") or chat.get("model"))
        if box.is_mounted:
            box.finish()
        try:
            await asyncio.to_thread(core.save_chat, chat)
        except (EloError, OSError) as e:
            self.notify(f"La discussion n'a pas pu être gardée : {e}", severity="error")
        if chat is self.chat:
            self.under()

    async def command(self, word: str, rest: str) -> bool:
        """Une commande tapée dans la discussion ; False laisse le texte dans la zone de saisie."""
        if word in ("aide", "help"):
            self.action_help()
        elif word in ("quitter", "quit", "exit"):
            self.action_leave()
        elif word in ("nouveau", "nouvelle", "new", "reset"):
            await self.action_new_chat()
        elif word in ("historique", "anciennes", "history"):
            self.action_history()
        elif word == "web":
            webbrowser.open(core.base_url())
        elif word in ("reflexion", "réflexion", "think"):
            want = {"rapide": "none", "none": "none", "leger": "low", "léger": "low", "low": "low", "profond": "high", "high": "high"}.get(rest.lower())
            if not want:
                self.notify("Choix : /reflexion rapide, léger ou profond.")
                return False
            self.set_effort(want)
        elif word in ("modele", "modèle", "model"):
            if not rest:
                self.show_page("modeles")
                return True
            try:
                self.use_model(core.find_model(rest, launch=True))
            except EloError as e:
                self.notify(str(e), severity="warning", timeout=10)
                return False
        elif word in ("image", "fichier", "file"):
            return self.attach(word, rest)
        elif word in ("refaire", "redo"):
            ms = self.chat["messages"]
            if self.busy or not ms:
                return False
            ms[-1] = {"role": "assistant", "content": ""}
            await self.query(Bot).last().remove()
            await self.answer(ms[-1])
        else:
            self.notify(f"Commande inconnue : /{word}. Tape /aide pour la liste.", severity="warning")
            return False
        return True

    def attach(self, word: str, rest: str) -> bool:
        path = Path(rest).expanduser()
        if not rest or not path.is_file():
            self.notify(f"Fichier introuvable : {rest or '(aucun)'}", severity="warning")
            return False
        try:
            if word == "image":
                from io import BytesIO
                from PIL import Image, ImageOps
                im = ImageOps.exif_transpose(Image.open(path)).convert("RGB")
                im.thumbnail((1568, 1568))
                out = BytesIO()
                im.save(out, "JPEG", quality=90)
                self.images.append((path.name, "data:image/jpeg;base64," + base64.b64encode(out.getvalue()).decode()))
            else:
                data = path.read_bytes()
                if len(data) > 1_500_000 or b"\0" in data:
                    raise ValueError("ce n'est pas un fichier texte de moins de 1,5 Mo")
                self.files.append({"name": path.name, "text": data.decode("utf-8", errors="replace")})
        except (OSError, ValueError) as e:
            self.notify(f"{path.name} n'a pas été ajouté : {e}", severity="warning")
            return False
        self.under()
        return True

    def tool_event(self, m: dict, x: dict, box: Bot) -> None:
        """Un outil que le modèle utilise : demandé, lancé, puis son résultat (gardés comme sur la page web)."""
        if x.get("event") == "limit":
            return
        rows = m["tools"] = m.get("tools") or []
        t = next((r for r in reversed(rows) if r["id"] == x.get("id") and r["state"] != "ok"), None)
        if t is None:
            t = {"id": x.get("id"), "name": x.get("name"), "state": "write"}
            rows.append(t)
        if x["event"] == "call":
            t.update(name=x.get("name"), server=x.get("server"), tool=x.get("tool"), args=x.get("arguments"), state="run")
        elif x["event"] == "result":
            t.update(state="skip" if x.get("skipped") else "ok" if x.get("ok") else "err", text=x.get("text") or "", ms=x.get("ms"))
        box.tools()

    # ---------------------------------------------------------------- menu des fonctions
    @work
    async def action_menu(self) -> None:
        if len(self.screen_stack) > 1:
            return
        got = await self.push_screen_wait(Menu(await asyncio.to_thread(core.installed)))
        if not got:
            return
        kind, _, name = got.partition(":")
        if kind == "m":
            self.use_model(core.find_model(name, launch=True))
        elif kind == "c":
            await self.open_chat(name)
        else:
            await self.feature(name)

    async def feature(self, name: str) -> None:
        """Ce que fait chaque ligne du menu."""
        try:
            simple = {"redo": lambda: self.command("refaire", ""), "new": self.action_new_chat}
            if name == "code":
                self.action_code()
                return
            if name == "codeweb":
                webbrowser.open(await asyncio.to_thread(harness.page))
                return
            if name in simple:
                self.show_page("discuter")
                await simple[name]()
            elif name in ("install", "monitor", "harness"):
                self.show_page({"install": "modeles", "monitor": "moniteur"}.get(name, name))
            elif name in ("chats", "keys", "leave"):
                {"chats": self.action_history, "keys": self.action_help, "leave": self.action_leave}[name]()
            elif name in ("web", "deep"):
                webbrowser.open(core.base_url() + ("/moteur" if name == "deep" else ""))
            elif name in ("tune", "update"):
                self.notify(await asyncio.to_thread(harness.open_command, name))
            else:
                await getattr(self, "do_" + name)()
        except (EloError, OSError, ValueError) as e:
            self.notify(str(e), severity="warning", timeout=10)

    async def field(self, title: str, text: str, ok: str = "OK", value: str = "") -> str | None:
        got = await self.push_screen_wait(Ask(title, text, [("ok", ok, "primary"), ("non", "Annuler", "default")], field=value))
        return got[1].strip().strip('"') if got and got[0] == "ok" else None

    async def do_attach(self) -> None:
        path = await self.field("Joindre un fichier", "Une image, ou un fichier de texte ou de code. Colle son chemin, ou glisse le fichier dans la fenêtre.", "Joindre")
        if path:
            self.show_page("discuter")
            self.attach("image" if Path(path).suffix.lower() in (".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp", ".tif", ".tiff", ".avif") else "fichier", path)

    async def do_think(self) -> None:
        notes = {"none": "répond tout de suite", "low": "réfléchit un peu", "medium": "réfléchit longuement : plus juste, plus lent", "max": "prend tout le temps qu'il lui faut"}
        got = await self.push_screen_wait(Pick("Réflexion avant de répondre", [(k, f"{v}  [{MUTED}]{notes[k]}[/]") for k, v in core.EFFORTS.items()]))
        if got:
            self.set_effort(got)

    async def do_picture(self) -> None:
        state = (await asyncio.to_thread(core.call, "/elobot/api/state"))[1]
        if not state.get("image_model"):
            if await self.push_screen_wait(Ask("Créer des images", "Il faut ajouter Qwen-Image au modèle en marche : environ 10 Go à télécharger. Ensuite, décris une image et ton PC la dessine.",
                                               [("oui", "Installer", "primary"), ("non", "Plus tard", "default")])) == "oui":
                model = core.find_model(state.get("id") or "")
                await asyncio.to_thread(catalog.configure, model, model["context"], model["images"], True)
                self.show_page("modeles")
            return
        text = await self.field("Créer une image", "Décris ce que tu veux voir.", "Dessiner")
        if text:
            self.draw_picture(text)

    @work(thread=True, group="picture", exclusive=True)
    def draw_picture(self, text: str) -> None:
        self.call_from_thread(self.notify, "Je dessine. Compte une minute ou deux.", timeout=20)
        code, r = core.call("/v1/images/generations", {"prompt": text, "size": "1024x1024", "response_format": "b64_json"}, timeout=1800)
        if code != 200:
            self.call_from_thread(self.notify, core.error_text(code, r), severity="error", timeout=15)
            return
        f = core.DATA / "images" / f"{time.strftime('%Y%m%d-%H%M%S')}.png"
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_bytes(base64.b64decode(r["data"][0]["b64_json"]))
        webbrowser.open(f.as_uri())
        self.call_from_thread(self.notify, f"Image enregistrée : {f}", timeout=15)

    async def do_tools(self) -> None:
        while True:
            rows = [(n, f"[b]{escape(n)}[/]  [{MUTED}]{escape(e.get('url') or ' '.join([e.get('command') or '', *(e.get('args') or [])]))}[/]") for n, e in core.tools().items()]
            got = await self.push_screen_wait(Pick("Outils du modèle", [("+", f"[{BLUE}]Ajouter un outil[/]"), *rows], hint="Un serveur MCP donne au modèle de nouvelles capacités. Il s'en sert sans demander :\n"
                                                   "n'ajoute que des outils en qui tu as confiance.\n\nEntrée ajouter, ou retirer l'outil choisi   Échap fermer"))
            if got is None:
                return
            if got == "+":
                name = await self.field("Ajouter un outil", "Son nom, en un mot.", "Suivant")
                line = name and await self.field(name, "Son adresse https://… ou la commande qui le lance.", "Ajouter")
                if not line:
                    continue
                core.save_tool(name, line)
            elif await self.push_screen_wait(Ask(f"Retirer {got} ?", "Le modèle ne pourra plus s'en servir.", [("oui", "Retirer", "error"), ("non", "Garder", "default")])) == "oui":
                core.delete_tool(got)
            else:
                continue
            await self.offer_restart()

    async def offer_restart(self) -> None:
        if await asyncio.to_thread(core.health) and await self.push_screen_wait(Ask("Appliquer maintenant ?", "Le modèle doit redémarrer pour en tenir compte. Compte une vingtaine de secondes.",
                                                                                    [("oui", "Redémarrer", "primary"), ("non", "Plus tard", "default")])) == "oui":
            self.restart_model()

    @work(thread=True, group="server", exclusive=True)
    def restart_model(self) -> None:
        ui, self.ready = self.call_from_thread, False
        try:
            h = core.restart(tick=lambda s: ui(self.status, "wait", f"Redémarrage… {int(s)} s"))
            ui(self.status, "ok", f"{core.short_title(h['id'])} · prêt")
            self.ready = True
        except EloError as e:
            ui(self.status, "bad", "arrêté")
            ui(self.notify, str(e), severity="error", timeout=15)

    async def do_export(self) -> None:
        if not self.chat["messages"]:
            raise EloError("Ouvre d'abord une discussion.")
        import re
        folder = Path.home() / "Downloads"
        f = (folder if folder.is_dir() else core.DATA) / (re.sub(r'[\\/:*?"<>|]+', " ", self.chat["title"]).strip()[:60] + ".md")
        f.write_text(core.export_markdown(self.chat), encoding="utf-8")
        self.notify(f"Discussion enregistrée : {f}", timeout=12)

    async def do_import(self) -> None:
        path = await self.field("Importer une discussion", "Le chemin d'un fichier Markdown enregistré par EloBot ou par Strata.", "Importer")
        if path:
            await self.open_chat(core.import_markdown(Path(path).expanduser().read_text(encoding="utf-8-sig"))["id"])

    async def pick_model(self, title: str) -> dict | None:
        rows, now = await asyncio.to_thread(core.installed), (await asyncio.to_thread(core.health) or {}).get("id")
        got = await self.push_screen_wait(Pick(title, [(m["id"], f"[b]{escape(core.short_title(m['id']))}[/] {escape(m['quant'] or '')}  [{MUTED}]{(m['context'] or 0) // 1024}K{'  en marche' if m['id'] == now else ''}[/]") for m in rows if m["ok"]]))
        return core.find_model(got) if got else None

    async def do_switch(self) -> None:
        model = await self.pick_model("Changer de modèle")
        if model:
            self.use_model(model)

    async def do_own(self) -> None:
        path = await self.field("Utiliser mon fichier GGUF", "Le chemin du fichier .gguf, ou du dossier qui contient ses morceaux. Il est utilisé là où il est.", "Suivant")
        ctx = path and await self.push_screen_wait(Pick("Contexte", CONTEXTS))
        if ctx:
            await asyncio.to_thread(catalog.start_own, path, int(ctx) or None, False)
            self.show_page("modeles")

    async def do_context(self) -> None:
        model = await self.pick_model("Quel modèle régler ?")
        ctx = model and await self.push_screen_wait(Pick(f"Contexte de {core.short_title(model['id'])}", CONTEXTS, hint="Rien n'est retéléchargé : une minute ou deux de préparation.\n\nEntrée appliquer   Échap annuler"))
        if ctx:
            await asyncio.to_thread(catalog.configure, model, int(ctx) or None, model["images"])
            self.show_page("modeles")

    async def do_unload(self) -> None:
        code, r = await asyncio.to_thread(core.call, "/unload", {}, 60)
        self.notify("La carte graphique est libre. Le modèle revient à ta prochaine question." if code == 200 else "Une réponse est en cours : réessaie après." if code == 409 else core.error_text(code, r))

    async def do_bench(self) -> None:
        if self.busy or not self.ready:
            raise EloError("Attends que le modèle ait fini.")
        self.notify("Je mesure : deux questions, moins d'une minute.", timeout=15)
        rows = await asyncio.to_thread(lambda: list(core.benchmark()))
        await self.push_screen_wait(Ask("Test de vitesse", "\n".join(f"{n:<8}{v:>5.0f} tokens/s" for n, v in rows) + "\n\nUn token fait environ trois quarts de mot.", [("ok", "Fermer", "primary")]))

    async def do_check(self) -> None:
        rows = await asyncio.to_thread(checks.run)
        marks = {"ok": "✓", "warn": "▲", "bad": "✗"}
        await self.push_screen_wait(Ask("Tout va bien" if all(r["state"] == "ok" for r in rows) else "À regarder", "\n".join(f"{marks[r['state']]} {r['name']} : {r['text']}" for r in rows), [("ok", "Fermer", "primary")]))

    async def do_api(self) -> None:
        g = await asyncio.to_thread(harness.generic)
        self.copy_to_clipboard(g["openai"])
        self.show_page("harness")
        self.notify(f"Adresse copiée : {g['openai']}")

    async def do_lan(self) -> None:
        a = core.access()
        text = (f"Ouvre ce lien une fois sur ton téléphone, sur le même Wi-Fi :\n\n{a['link']}\n\nNe le partage pas : la clé est dedans." if a["lan"] else
                "Pour l'instant, EloBot ne répond qu'à ce PC. Tu peux l'ouvrir aux appareils de ton Wi-Fi, avec une clé. Si Windows demande d'autoriser Python, accepte pour les réseaux privés.")
        got = await self.push_screen_wait(Ask("Sur mon téléphone", text, [("non", "Fermer", "default"), ("oui", "Refermer l'accès" if a["lan"] else "Ouvrir à mon Wi-Fi", "primary")]))
        if got == "oui":
            core.set_access(not a["lan"])
            await self.offer_restart()
            if not a["lan"]:
                await self.do_lan()

    async def do_system(self) -> None:
        names = {"system": ("Consignes permanentes", "Le modèle les lit au début de chaque discussion."), "temperature": ("Créativité (température)", "0 : toujours la même réponse. 1 et plus : plus varié."),
                 "top_p": ("Top-p", "Ne garde que les mots les plus probables, jusqu'à cette part (0,01 à 1)."), "top_k": ("Top-k", "Nombre de mots candidats, de 1 à 64."),
                 "max_tokens": ("Longueur maximale", "En tokens, réflexion comprise."), "seed": ("Graine", "Le même nombre redonne la même réponse.")}
        while True:
            st = core.settings()
            got = await self.push_screen_wait(Pick("Consignes et créativité", [(k, f"{t:<28}[{BLUE}]{escape(str(st[k])[:44]) if st.get(k) not in (None, '') else '–'}[/]") for k, (t, _h) in names.items()]))
            if got is None:
                return
            v = await self.field(names[got][0], names[got][1] + " Vide : le réglage du modèle.", "Enregistrer", "" if st.get(got) is None else str(st[got]))
            if v is None:
                continue
            if got == "system":
                core.save_settings(system=v)
            else:
                low, high, kind = core.SAMPLING[got]
                try:
                    core.save_settings(**{got: max(low, min(high, kind(float(v.replace(",", "."))))) if v else None})
                except ValueError:
                    self.notify("Donne un nombre.", severity="warning")

    async def do_engine(self) -> None:
        changed = False
        while True:
            code, c = await asyncio.to_thread(core.call, "/config")
            if code != 200:
                raise EloError(core.error_text(code, c))
            now = {k["key"]: k["value"] for k in c["keys"]}
            shown = {k: "" if now[k] is None or (k == "mtp" and now[k] is True) or now[k] == 0 else str(now[k]).lower() for k, *_ in ENGINE if k in now}
            got = await self.push_screen_wait(Pick("Réglages du moteur", [(k, f"[b]{escape(t)}[/]\n  [{BLUE}]{escape(dict(ch).get(shown[k], shown[k]))}[/]") for k, t, _h, ch in ENGINE if k in now]))
            if got is None:
                break
            _k, title, note, choices = next(e for e in ENGINE if e[0] == got)
            v = await self.push_screen_wait(Pick(title, [("v" + x, t) for x, t in choices], hint=note + "\n\nEntrée choisir   Échap annuler"))
            if v is None:
                continue
            x = v[1:]
            code, r = await asyncio.to_thread(core.call, "/config", {"set": {got: None if x == "" else x == "true" if x in ("true", "false") else int(x)}})
            if code != 200:
                raise EloError(core.error_text(code, r))
            changed = changed or bool(r.get("changed"))
        if changed:
            await self.offer_restart()

    async def do_animate(self) -> None:
        self.moving = not self.moving
        core.save_settings(animate=self.moving)
        for w in self.query("#banner, #face"):
            w.moving = self.moving
            w.refresh()
        self.notify("Le robot suit la souris." if self.moving else "Le logo ne bouge plus.")

    def set_effort(self, value: str) -> None:
        self.effort = value
        core.save_settings(effort=value)
        self.under()

    def action_effort(self) -> None:
        order = list(core.EFFORTS)
        self.set_effort(order[(order.index(self.effort) + 1) % len(order)] if self.effort in order else order[0])

    def action_stop(self) -> None:
        if self.busy:
            self.cancel.set()

    async def action_new_chat(self) -> None:
        if self.busy:
            self.notify("La réponse en cours doit finir d'abord (Échap pour l'arrêter).")
            return
        self.chat = self._blank()
        self.show_page("discuter")
        await self.draw_chat()

    @work
    async def action_history(self) -> None:
        if self.busy:
            self.notify("La réponse en cours doit finir d'abord (Échap pour l'arrêter).")
            return
        while got := await self.push_screen_wait(History()):
            what, cid = got
            try:
                if what == "ouvre":
                    await self.open_chat(cid)
                    return
                c = await asyncio.to_thread(core.load_chat, cid)
                if what == "nom":
                    name = await self.field("Renommer la discussion", "Son nouveau nom.", "Renommer", c["title"])
                    if name:
                        core.save_chat({**c, "title": name})
                elif what == "epingle":
                    core.save_chat({**c, "pinned": not c.get("pinned")})
                elif await self.push_screen_wait(Ask("Supprimer cette discussion ?", c["title"], [("non", "Garder", "default"), ("oui", "Supprimer", "error")])) == "oui":
                    core.delete_chat(cid)
                    if self.chat["id"] == cid:
                        self.chat = self._blank()
                        await self.draw_chat()
            except EloError as e:
                self.notify(str(e), severity="error")

    async def open_chat(self, cid: str) -> None:
        if self.busy:
            raise EloError("La réponse en cours doit finir d'abord (Échap pour l'arrêter).")
        self.chat = await asyncio.to_thread(core.load_chat, cid)
        self.show_page("discuter")
        await self.draw_chat()

    def action_copy_last(self) -> None:
        last = next((m["content"] for m in reversed(self.chat["messages"]) if m["role"] == "assistant" and m.get("content")), None)
        if last:
            self.copy_to_clipboard(last)
            self.notify("Réponse copiée.")

    # ---------------------------------------------------------------- modèles
    @work(thread=True, group="catalog", exclusive=True)
    def load_catalog(self, fresh: bool = False) -> None:
        try:
            self.catalog_data = {**catalog.catalog(fresh), "mine": core.installed(), "now": (core.health() or {}).get("id")}
            self.call_from_thread(self.fill_table)
        except (EloError, OSError) as e:
            self.call_from_thread(self.query_one("#cat-info", Static).update, Text(str(e)))

    @on(Input.Changed, "#filter")
    def fill_table(self) -> None:
        c = self.catalog_data
        if not c:
            return
        table, q = self.query_one("#table", DataTable), self.query_one("#filter", Input).value.strip().lower()
        keep = table.cursor_row
        table.clear()
        self.row_data = {}
        now = (core.health(timeout=0.5) or {}).get("id")
        for m in c["mine"]:
            if q and q not in (m["title"] + m["id"]).lower():
                continue
            state = Text("● en marche", "#34d399") if m["id"] == now else Text("installé" if m["ok"] else "incomplet", BLUE if m["ok"] else "#fb7185")
            self.row_data["i:" + m["id"]] = ("mine", m)
            table.add_row(Text(core.short_title(m["id"]), "bold"), m["quant"] or "", f"contexte {(m['context'] or 0) // 1024}K", "", "", state, key="i:" + m["id"])
        fits = {"ok": ("à l'aise", "#34d399"), "tight": ("▲ tient juste", "#fbbf24"), "slow": ("▲ lent (SSD)", "#fbbf24"), "linux": ("pas sous Windows", MUTED)}
        shown = total = 0
        for f in c["families"]:
            for z in f["sizes"]:
                total += 1
                if z["installed"] or (q and q not in (f["title"] + z["model"] + f["family"] + f["about"]).lower()) or \
                        (not self.all_rows and not q and z["fit"] not in ("ok", "tight")):
                    continue
                shown += 1
                k = f"{f['family']}/{z['model']}"
                self.row_data[k] = ("new", f, z)
                table.add_row(f["title"], z["model"] + (" ★" if z["model"] in f["rec"] else ""), Text(*fits[z["fit"]]), f"{z['download_gb']:.0f} Go", f"{z['need_gb']:.0f} Go", "", key=k)
        pc = c["pc"]
        self.query_one("#cat-info", Static).update(f"{len(c['families'])} familles, {total} versions, {shown} affichées" + ("" if self.all_rows or q else " (celles qui tiennent sur ce PC)") +
                                                   f".  ★ conseillé.  {pc['gpu']} {pc['vram_gb']:.0f} Go, {pc['ram_gb']:.0f} Go de RAM, {pc['disk_free_gb']:.0f} Go libres.")
        if table.row_count:
            table.move_cursor(row=min(keep, table.row_count - 1))

    def on_modeles(self) -> bool:
        return self.query_one("#pages", ContentSwitcher).current == "modeles" and len(self.screen_stack) == 1

    def action_filter(self) -> None:
        if self.on_modeles():
            self.query_one("#filter").focus()

    @on(Input.Submitted, "#filter")
    def _filtered(self) -> None:
        self.query_one("#table").focus()

    def action_show_all(self) -> None:
        if self.on_modeles():
            self.all_rows = not self.all_rows
            self.fill_table()

    @on(DataTable.RowSelected)
    @work
    async def chosen(self, event: DataTable.RowSelected) -> None:
        row = self.row_data.get(str(event.row_key.value))
        if not row:
            return
        if row[0] == "mine":
            if self.busy:
                self.notify("La réponse en cours doit finir d'abord.")
            elif (core.health(timeout=0.5) or {}).get("id") == row[1]["id"]:
                self.show_page("discuter")
            else:
                self.use_model(row[1])
            return
        _new, f, z = row
        if z["fit"] == "linux":
            self.notify(f"{f['title']} ne peut pas être installé sous Windows : son moteur n'existe pas pour ce système.", severity="warning")
            return
        note = {"slow": "\nIl dépasse la mémoire de ton PC : il marchera, mais lentement.", "tight": "\nIl tient juste en mémoire : attends-toi à moins de vitesse que Qwen4."}.get(z["fit"], "")
        got = await self.push_screen_wait(Pick(f"Installer {f['title']} {z['model']} ({core.fr(z['download_gb'])} Go au plus)", [
            ("0", f"Contexte conseillé  [{MUTED}]le réglage du modèle[/]"), ("32768", f"32K  [{MUTED}]le plus rapide[/]"), ("131072", f"128K  [{MUTED}]bien pour un harness[/]"),
            ("262144", f"256K  [{MUTED}]le plus long[/]")], hint=f["about"] + note + (f"\nLicence : {f['license']}" if f["license"] else "") + "\n\nEntrée installer   Échap annuler"))
        if got is None:
            return
        try:
            await asyncio.to_thread(catalog.start_install, f["family"], z["model"], int(got) or None, f["images"])
            self.notify("Téléchargement lancé. Il continue même si tu fermes EloBot.")
        except (EloError, OSError) as e:
            self.notify(str(e), severity="error", timeout=15)

    @work
    async def action_remove(self) -> None:
        if not self.on_modeles() or self.focused is not self.query_one("#table"):
            return
        table = self.query_one("#table", DataTable)
        if not table.row_count:
            return
        row = self.row_data.get(str(table.coordinate_to_cell_key(table.cursor_coordinate).row_key.value))
        if not row or row[0] != "mine":
            self.notify("Choisis d'abord un modèle installé.")
            return
        try:
            plan = await asyncio.to_thread(catalog.removal_plan, row[1])
            if await self.push_screen_wait(Ask(f"Supprimer {row[1]['title']} ?", catalog.removal_text(plan),
                                               [("non", "Garder", "default"), ("oui", "Supprimer", "error")])) == "oui":
                self.notify(await asyncio.to_thread(catalog.remove, row[1]))
                self.load_catalog(True)
        except Exception as e:                         # noqa: BLE001 - le refus de l'outil est un texte pour la personne
            self.notify(str(e), severity="error", timeout=12)

    @work
    async def action_cancel_job(self) -> None:
        if self.on_modeles() and (catalog.install_state() or {}).get("state") == "running" and self.focused is self.query_one("#table"):
            if await self.push_screen_wait(Ask("Arrêter l'installation ?", "Ce qui est déjà téléchargé est gardé : tu pourras la relancer.", [("non", "Continuer", "primary"), ("oui", "Arrêter", "default")])) == "oui":
                self.notify(await asyncio.to_thread(catalog.cancel_install))

    # ---------------------------------------------------------------- mesures, chaque seconde
    def tick(self) -> None:
        page = self.query_one("#pages", ContentSwitcher).current
        if page == "moniteur":
            self.measure()
        elif page == "modeles":
            self.draw_job(catalog.install_state())

    def draw_job(self, j: dict | None) -> None:
        box, was = self.query_one("#job"), self.job_state
        self.job_state = (j or {}).get("state")
        box.display = bool(j) and (self.job_state == "running" or time.time() - (j.get("finished") or 0) < 600)
        if was == "running" and self.job_state != "running":
            self.load_catalog(True)
            if self.job_state == "done" and j.get("again") and (core.health() or {}).get("id") == j.get("installed"):
                self.run_worker(self.offer_restart())
        if not box.display:
            return
        t = f"[b]{escape(j['title'])}[/]  "
        if self.job_state == "running":
            t += f"[{SOFT}]{escape(j['step'])}[/]"
            if j["total_bytes"]:
                t += f"  {catalog.size_text(j['done_bytes'], j['total_bytes'])}" + (f"  {j['speed'] / 1e6:.0f} Mo/s  encore {max(1, int((j['total_bytes'] - j['done_bytes']) / j['speed'] / 60))} min" if j["speed"] > 1e5 else "")
        else:
            t += f"[#34d399]✓ {'réglé' if j.get('again') else 'installé : choisis-le dans la liste'}[/]" if self.job_state == "done" else f"[#fb7185]{'arrêtée' if self.job_state == 'cancelled' else 'échec'}[/] {escape(j.get('error') or '')}"
        self.query_one("#job-text", Static).update(t)
        bar = self.query_one("#job-bar", ProgressBar)
        bar.display = self.job_state == "running"
        bar.update(total=j["total_bytes"] or None, progress=j["done_bytes"])

    @work(thread=True, group="measure", exclusive=True)
    def measure(self) -> None:
        m = core.monitor()
        self.call_from_thread(self.draw_monitor, m)

    def draw_monitor(self, m: dict | None) -> None:
        info = self.query_one("#mon-info", Static)
        if not m:
            info.update("Aucun modèle ne tourne.")
            return
        h, hist, live, reqs = m.get("hardware") or {}, m.get("history") or {}, m.get("live") or {}, m.get("requests") or []
        g = 1 << 30
        state = {"idle": "Au repos", "reading": "Lit la demande", "generating": "Écrit", "queued": "En attente"}.get(live.get("state"), live.get("state") or "Au repos")
        info.update(f"{state}   ·   {m['engine'].get('model')}   ·   {(m.get('totals') or {}).get('requests', 0)} réponses depuis le démarrage")
        tile = lambda i: self.query_one(f"#t-{i}", Tile)      # noqa: E731
        now = live.get("tok_s") or 0
        speed = now or (reqs[0].get("decode_tok_s") if reqs else 0)
        tile("speed").put(f"{speed:.0f}" if speed else "–", "tokens/s", "en ce moment" if now else "dernière réponse" if speed else "", hist.get("tok_s") or ())
        if h.get("gpu_mem_total"):
            tile("vram").put(core.fr(h["gpu_mem_used"] / g), f"/ {core.fr(h['gpu_mem_total'] / g)} Go", "", [x or 0 for x in hist.get("gpu_mem_used") or ()])
        hot = (h.get("gpu_temp") or 0) >= 87
        tile("temp").put(f"{h.get('gpu_temp') or 0}", "°C", "très chaud" if hot else "", hist.get("gpu_temp") or (), hot)
        lim = h.get("gpu_power_limit") or 0
        top = lim * 1.6 or 1000                       # une carte endormie renvoie parfois des milliers de watts : on ne les montre pas
        watts, clock = h.get("gpu_power"), h.get("gpu_sm_clock_mhz") or 0
        watts = watts if watts is not None and watts <= top else None
        tile("gpu").put(f"{h.get('gpu_util') or 0}", "%", f"{clock} MHz" if 0 < clock <= 4000 else "", hist.get("gpu_util") or ())
        tile("power").put(f"{watts:.0f}" if watts is not None else "–", "W", f"limite {lim:.0f} W" if lim else "", [x for x in hist.get("gpu_power") or () if x is not None and x <= top], 0 < lim < 55)
        if h.get("ram_total"):
            free = (h["ram_total"] - h["ram_used"]) / g
            tile("ram").put(core.fr(h["ram_used"] / g), f"/ {core.fr(h['ram_total'] / g)} Go", f"{core.fr(free)} Go libres", hist.get("ram_used") or (), free < 1.5)
        tile("cpu").put(f"{h.get('cpu') or 0:.0f}", "%", "", hist.get("cpu") or ())
        tile("disk").put(f"{h.get('disk_read_mb') or 0:.0f}", "Mo/s", "", hist.get("disk_read_mb") or ())
        t = Table(box=None, padding=(0, 3, 0, 0), header_style=MUTED)
        for c in ("Heure", "Lus", "Déjà en mémoire", "Écrits", "Vitesse", "Durée"):
            t.add_column(c, justify="left" if c == "Heure" else "right")
        for r in reqs[:8]:
            t.add_row(time.strftime("%H:%M:%S", time.localtime(r["time"])), str(r.get("prompt_tokens") or 0), str(r.get("reused") or 0), str(r.get("output_tokens") or 0),
                      f"{r['decode_tok_s']:.0f} t/s" if r.get("decode_tok_s") else "–", f"{core.fr(r.get('duration_s') or 0)} s")
        self.query_one("#reqs", Static).update(t if reqs else "")

    # ---------------------------------------------------------------- harness
    def draw_harness(self) -> None:
        box = self.query_one("#apps", OptionList)
        keep = box.highlighted
        box.clear_options()
        for a in harness.apps():
            mark = "[#34d399]✓[/]" if a["installed"] else f"[{MUTED}]·[/]"
            box.add_option(Option(Text.from_markup(f"{mark} [b]{a['title']:<20}[/] [{SOFT}]{escape(a['about'])}[/]\n  [{MUTED}]{escape(a['command'] if a['installed'] and a['terminal'] else 'elobot connect ' + a['id'] if a['installed'] else 'à installer : ' + a['install'])}[/]"), id=a["id"]))
        box.highlighted = keep or 0
        try:
            g = harness.generic()
            self.query_one("#generic", Static).update(f"[b {SOFT}]Un autre outil[/]\nOpenAI  [{BLUE}]{g['openai']}[/]    Anthropic  [{BLUE}]{g['anthropic']}[/]\nModèle  [{BLUE}]{escape(g['model'])}[/]    Clé  [{BLUE}]{g['key']}[/]")
        except EloError as e:
            self.query_one("#generic", Static).update(Text(str(e)))

    @on(OptionList.OptionSelected, "#apps")
    @work
    async def open_harness(self, event: OptionList.OptionSelected) -> None:
        await self.open_app(event.option.id)

    @work
    async def action_code(self) -> None:
        if len(self.screen_stack) == 1:
            await self.open_app("elobot")

    async def open_app(self, name: str) -> None:
        app = next(a for a in harness.apps() if a["id"] == name)
        if not app["installed"]:
            self.notify(f"Pour l'installer : {app['install']}", title=app["title"], timeout=12)
            return
        if not app["terminal"]:
            if await self.push_screen_wait(Ask("Ajouter EloBot à VS Code ?", "EloBot s'ajoute à la liste des modèles du chat de VS Code. Tes autres modèles restent, et l'ancien fichier est gardé à côté.",
                                               [("oui", "Ajouter", "primary"), ("non", "Annuler", "default")])) == "oui":
                try:
                    self.notify(await asyncio.to_thread(harness.connect_vscode), timeout=12)
                except (EloError, OSError) as e:
                    self.notify(str(e), severity="error", timeout=15)
            return
        if not self.ready:
            self.notify("Le modèle charge encore : réessaie dans un instant.")
            return
        got = await self.push_screen_wait(Ask(f"Ouvrir {app['title']}", "Dans quel dossier doit-il travailler ?", [("ok", "Ouvrir", "primary"), ("non", "Annuler", "default")], field=os.getcwd()))
        if not got or got[0] != "ok":
            return
        folder = Path(got[1].strip().strip('"')).expanduser()
        if not folder.is_dir():
            self.notify(f"Ce dossier n'existe pas : {folder}", severity="warning")
            return
        try:
            with self.suspend():
                harness.run(app["id"], cwd=str(folder))
            self.refresh(layout=True)
        except SuspendNotSupported:
            self.notify(await asyncio.to_thread(harness.open_window, app["id"], str(folder)))
        except (EloError, OSError) as e:
            self.notify(str(e), severity="error", timeout=15)

    # ---------------------------------------------------------------- quitter
    @work
    async def action_leave(self) -> None:
        if len(self.screen_stack) > 1:
            return
        self.cancel.set()
        if self.started_here and (core.health(timeout=0.5) or core.starting()):
            got = await self.push_screen_wait(Ask("Quitter EloBot", "Laisser le modèle en marche ? La page web et les harness continuent de marcher, et le prochain démarrage est immédiat. "
                                                  "L'arrêter rend la mémoire de la carte graphique.", [("garder", "Laisser en marche", "primary"), ("stop", "Tout arrêter", "default")]))
            if got is None:
                return
            if got == "stop":
                self.status("wait", "Arrêt…")
                try:
                    await asyncio.to_thread(core.stop_server)
                except EloError:
                    pass
        self.exit()


def run(page: str = "discuter", model: dict | None = None) -> None:
    EloApp(page, model).run()
