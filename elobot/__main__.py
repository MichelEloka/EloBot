"""La commande `elobot`."""
from __future__ import annotations

import os
import sys
import time
from pathlib import Path

from elobot import __version__, core
from elobot.core import EloError

HELP = """
  [b #7db4ff]elobot[/]                      l'interface complète : discuter, modèles, moniteur, harness
  [b #7db4ff]elobot "ta question"[/]        une réponse directe, sans ouvrir l'interface

  [b]Modèles[/]
  elobot models               modèles installés
  elobot use NOM              charger un modèle installé
  elobot install              parcourir et installer
  elobot install FAMILLE [VERSION] [--context 131072] [--no-images]
  elobot install CHEMIN/modele.gguf    utiliser un fichier déjà sur ton PC
  elobot remove NOM           supprimer un modèle

  [b]Serveur[/]
  elobot start [NOM]          démarrer en arrière-plan
  elobot stop                 arrêter et libérer la carte graphique
  elobot serve [NOM]          démarrer dans cette fenêtre
  elobot status               ce qui tourne
  elobot web                  ouvrir la page web
  elobot monitor              suivi en direct
  elobot logs                 fin du journal

  [b]Harness[/]
  elobot code                 EloBot Code, le harness d'EloBot, dans ce dossier (ou : elobot code DOSSIER)
  elobot code web             EloBot Code dans le navigateur
  elobot code install         installer EloBot Code, ou le remettre à jour après une nouvelle version d'EloBot
  elobot code -c              reprendre la dernière session
  elobot code run "travail"   lui donner un travail sans ouvrir l'interface (toutes ses commandes : elobot code --help)
  elobot code claude          un autre harness sur ton modèle : claude, codex, copilot, opencode, qwen, cline
  elobot harness              la liste des harness, et ceux qui sont installés
  elobot connect vscode       ajouter EloBot à Copilot dans VS Code
  elobot connect              adresse, clé et modèle pour n'importe quel autre outil

  [b]Réglages[/]
  elobot doctor               vérifier que tout va bien sur ce PC
  elobot benchmark            mesurer la vitesse
  elobot tune                 chercher les réglages les plus rapides (environ 20 minutes)
  elobot config NOM -c 128k   changer le contexte d'un modèle installé (et --no-images)
  elobot access on|off        ouvrir EloBot aux autres appareils de la maison, avec une clé
  elobot tools                outils donnés au modèle (MCP) : add NOM COMMANDE, remove NOM
  elobot unload               rendre la mémoire de la carte sans arrêter le serveur
  elobot restart              redémarrer pour appliquer un réglage
  elobot update               mettre le moteur à jour
  elobot engine ...           toutes les commandes du moteur PolyStrata
  elobot strata ...           toutes les commandes de ton Strata
"""


def console():
    from rich.console import Console
    return Console(highlight=False)


class Waiting:
    """« Chargement… 12 s » sur une ligne, effacée à la fin."""

    def __init__(self, text: str) -> None:
        self.status = console().status(f"[#a9b8d8]{text}[/]", spinner="dots", spinner_style="#5db2ff")
        self.text = text

    def __enter__(self):
        self.status.start()
        return lambda s: self.status.update(f"[#a9b8d8]{self.text} {int(s)} s[/]")

    def __exit__(self, *_exc):
        self.status.stop()


def ready(model: dict | None = None) -> dict:
    """Un modèle prêt à répondre, avec l'attente affichée."""
    h = core.health()
    if h and h.get("loaded") and (model is None or model["id"] == h["id"]):
        return h
    name = core.short_title(model["id"] if model else (h or {}).get("id") or core.default_model()["id"])
    with Waiting(f"Chargement de {name}…") as tick:
        return core.ensure_model(model, tick=tick)


def cmd_models(_args) -> int:
    from rich.table import Table
    rows, now = core.installed(), (core.health() or {}).get("id")
    if not rows:
        console().print("Aucun modèle installé. Pour en ajouter un : [b]elobot install[/]")
        return 0
    t = Table(box=None, padding=(0, 3, 0, 0), header_style="#7f90b5")
    for c in ("Modèle", "Contexte", "Images", "État"):
        t.add_column(c)
    for r in rows:
        t.add_row(f"[b]{r['id']}[/]", f"{(r['context'] or 0) // 1024}K", "oui" if r["images"] else "non",
                  "[#34d399]● en marche[/]" if r["id"] == now else "installé" if r["ok"] else f"[#fb7185]{r['problem']}[/]")
    console().print(t)
    return 0


def cmd_status(_args) -> int:
    c, h = console(), core.health()
    if not h:
        c.print("[#fbbf24]●[/] EloBot démarre…" if core.starting() else "[#7f90b5]●[/] EloBot est arrêté. Pour le démarrer : [b]elobot start[/]")
        return 0 if core.starting() else 1
    m = core.monitor() or {}
    hw, reqs = m.get("hardware") or {}, m.get("requests") or []
    c.print(f"[#34d399]●[/] [b]{core.short_title(h['id'])}[/] {'est prêt' if h.get('loaded') else 'est déchargé (il se recharge à la prochaine question)'}   [#7f90b5]{h['model']}[/]")
    c.print(f"  Page web      {core.base_url()}\n  Contexte      {h['max_context'] // 1024}K")
    if reqs and reqs[0].get("decode_tok_s"):
        c.print(f"  Vitesse       {reqs[0]['decode_tok_s']:.0f} tokens/s à la dernière réponse")
    if hw.get("gpu_mem_total"):
        c.print(f"  Carte         {core.fr(hw['gpu_mem_used'] / 2**30)} sur {core.fr(hw['gpu_mem_total'] / 2**30)} Go, {hw.get('gpu_temp')} °C")
    return 0


def cmd_start(args) -> int:
    model = core.find_model(" ".join(args), launch=True) if args else None
    h = ready(model)
    console().print(f"[#34d399]●[/] [b]{core.short_title(h['id'])}[/] est prêt : {core.base_url()}\n  [#7f90b5]Il tourne en arrière-plan. Pour l'arrêter : elobot stop[/]")
    return 0


def cmd_serve(args) -> int:
    if core.health() or core.starting():
        raise EloError(f"EloBot tourne déjà sur {core.base_url()}.")
    return core.start_server(core.find_model(" ".join(args), launch=True) if args else core.default_model(), foreground=True)


def cmd_stop(_args) -> int:
    with Waiting("Arrêt…"):
        text = core.stop_server()
    console().print(text)
    return 0


def cmd_web(_args) -> int:
    import webbrowser
    ready()
    webbrowser.open(core.base_url())
    console().print(f"EloBot est ouvert dans ton navigateur : {core.base_url()}")
    return 0


def parse_context(text: str) -> int:
    text = text.lower()
    if not text.rstrip("k").isdigit():
        raise EloError("Donne un nombre après --context, par exemple 131072 ou 128k.")
    return int(text.rstrip("k")) * (1024 if text.endswith("k") else 1)


def cmd_install(args) -> int:
    from elobot import catalog
    if not args:
        from elobot import tui
        tui.run("modeles")
        return 0
    context, images, names, i = None, True, [], 0
    while i < len(args):
        a = args[i]
        if a == "--no-images":
            images = False
        elif a in ("--context", "-c"):
            i += 1
            context = parse_context(args[i] if i < len(args) else "")
        elif a.startswith("-"):
            raise EloError(f"Option inconnue : {a}. Celles d'install : --context 128k et --no-images")
        else:
            names.append(a)
        i += 1
    if names and (names[0].lower().endswith(".gguf") or "\\" in names[0] or "/" in names[0] and Path(names[0]).exists()):
        catalog.start_own(" ".join(names), context, images)
        return follow_install()
    f, z = catalog.resolve(names[0], names[1] if len(names) > 1 else None)
    c = console()
    c.print(f"[b]{f['title']} {z['model']}[/]   {core.fr(z['download_gb'])} Go au plus\n[#a9b8d8]{f['about']}[/]" + (f"\n[#7f90b5]Licence : {f['license']}[/]" if f["license"] else ""))
    if z["fit"] == "slow":
        c.print("[#fbbf24]Il dépasse la mémoire de ton PC : il marchera, mais lentement.[/]")
    if input("Installer ? [O/n] ").strip().lower() not in ("", "o", "oui", "y"):
        return 1
    catalog.start_install(f["family"], z["model"], context, images)
    return follow_install()


def follow_install() -> int:
    from rich.progress import BarColumn, Progress, TextColumn
    from elobot import catalog
    with Progress(TextColumn("[#a9b8d8]{task.description}"), BarColumn(complete_style="#4f8dff", finished_style="#34d399"), TextColumn("{task.fields[more]}"),
                  console=console(), transient=True) as p:
        task = p.add_task("Préparation", total=None, more="")
        try:
            while (j := catalog.install_state()) and j["state"] == "running":
                p.update(task, description=j["step"], completed=j["done_bytes"], total=j["total_bytes"] or None,
                         more=(catalog.size_text(j["done_bytes"], j["total_bytes"]) + (f"  {j['speed'] / 1e6:.0f} Mo/s" if j["speed"] > 1e5 else "")) if j["total_bytes"] else "")
                time.sleep(0.5)
        except KeyboardInterrupt:
            console().print("L'installation continue en arrière-plan. Pour la suivre : [b]elobot install[/]")
            return 0
    if j and j["state"] == "done":
        console().print(f"[#34d399]✓[/] [b]{j['title']}[/] est installé. Pour l'utiliser : [b]elobot use {j.get('installed') or j['model']}[/]")
        return 0
    raise EloError((j or {}).get("error") or "L'installation s'est arrêtée.")


def cmd_remove(args) -> int:
    from elobot import catalog
    model = core.find_model(" ".join(args))
    print(catalog.removal_text(catalog.removal_plan(model)))
    if input(f"Supprimer {model['title']} ? [o/N] ").strip().lower() not in ("o", "oui", "y"):
        return 1
    console().print(catalog.remove(model))
    return 0


OWN = set("upgrade update uninstall acp api debug auth mcp plugin models stats mini run session service reload machine pair serve".split())


def cmd_harness(_args) -> int:
    from elobot import harness
    c = console()
    for a in harness.apps():
        c.print(f"{'[#34d399]✓[/]' if a['installed'] else '[#7f90b5]·[/]'} [b]{a['title']:<22}[/][#a9b8d8]{a['command'] if a['terminal'] else 'elobot connect ' + a['id']}[/]"
                + ("" if a["installed"] else f"   [#7f90b5]à installer : {a['install']}[/]"))
    return 0


def cmd_code(args) -> int:
    from elobot import harness
    if args and harness.known(args[0]):
        name, args = harness.known(args[0])["id"], args[1:]
    else:
        name = "elobot"
    if name == "elobot":
        word = args[0] if args else ""
        if word == "install":                         # le programme prêt à l'emploi, sinon fabriqué ici
            import subprocess
            return subprocess.call([core.python(), "-X", "utf8", str(harness.CODE / "get.py"), *args[1:]])
        if word == "web":
            import webbrowser
            ready()
            webbrowser.open(harness.page())
            console().print("EloBot Code est ouvert dans ton navigateur.")
            return 0
        if word and not word.startswith("-") and word not in OWN and not Path(word).is_dir():
            raise EloError(f"« {word} » n'est ni un dossier, ni un harness, ni une commande d'EloBot Code. La liste des harness : elobot harness")
        harness.prepare(name)
        if word in ("acp", "serve"):                  # un autre programme lit ce qu'ils écrivent : rien d'autre ne s'affiche
            core.ensure_model(None)
        elif word in ("", "run", "mini", "-c", "--continue", "-s", "--session", "-p", "--prompt", "--auto") or Path(word).is_dir():
            ready()
        return harness.run(name, args)
    harness.prepare(name)                             # un outil absent se dit avant de charger le modèle
    h = ready()
    console().print(f"[#34d399]●[/] {harness.find(name)['title']} avec [b]{core.short_title(h['id'])}[/], sur ton PC")
    return harness.run(name, args)


def cmd_connect(args) -> int:
    from elobot import harness
    c = console()
    if args:
        app = harness.find(args[0])
        if app.get("outside"):
            print(harness.outside(app["id"]))
            if input(f"\nÉcrire ces réglages dans {app['title']} ? L'ancien fichier est gardé. [o/N] ").strip().lower() in ("o", "oui", "y"):
                print(harness.outside(app["id"], write=True))
            return 0
        if app["id"] != "copilot-vscode":
            raise EloError(f"{app['title']} s'ouvre directement avec : elobot code {app['id']}")
        c.print(harness.connect_vscode())
        return 0
    g = harness.generic()
    c.print(f"  Adresse OpenAI      [b]{g['openai']}[/]\n  Adresse Anthropic   [b]{g['anthropic']}[/]\n  Clé                 [b]{g['key']}[/]  [#7f90b5](n'importe laquelle marche)[/]\n"
            f"  Modèle              [b]{g['model']}[/]\n  Contexte            [b]{g['context']}[/]")
    return 0


def cmd_ask(question: str) -> int:
    """Une question, une réponse, puis retour au terminal."""
    ready()
    st = core.settings()
    messages = [*([{"role": "system", "content": st["system"]}] if st["system"] else []), {"role": "user", "content": question}]
    stats = {}
    try:
        for e in core.stream_chat(messages, effort=st["effort"], **core.sampling()):
            if e[0] == "texte":
                print(e[1], end="", flush=True)
            elif e[0] == "fin":
                stats = e[1]
    except KeyboardInterrupt:
        pass
    print()
    if sys.stdout.isatty():
        console().print(f"[#7f90b5]{core.speed_line(stats)}[/]")
    return 0


def cmd_benchmark(_args) -> int:
    ready()
    with Waiting("Mesure : deux questions…"):
        rows = list(core.benchmark())
    for name, speed in rows:
        console().print(f"  {name:<8}[b]{speed:.0f} tokens/s[/]")
    return 0


def cmd_logs(_args) -> int:
    print(core.log_tail(40) or "Le journal est vide.")
    return 0


def engine_command(engine: str, args: list[str]) -> int:
    import subprocess
    return subprocess.call([core.python(engine), "-X", "utf8", str(core.root(engine) / "strata.py"), *args], env={**core.engine_env(engine), "STRATA_URL": core.base_url()})


def cmd_engine(args) -> int:
    return engine_command("poly", args)


def cmd_strata(args) -> int:
    return engine_command("strata", args)


def cmd_restart(_args) -> int:
    with Waiting("Redémarrage…") as tick:
        h = core.restart(tick=tick)
    console().print(f"[#34d399]●[/] [b]{core.short_title(h['id'])}[/] est prêt : {core.base_url()}")
    return 0


def cmd_unload(_args) -> int:
    if not core.health():
        raise EloError("EloBot est arrêté : la carte est déjà libre.")
    code, answer = core.call("/unload", {}, timeout=60)
    if code != 200:
        raise EloError("Une réponse est en cours : réessaie quand elle est finie." if code == 409 else core.error_text(code, answer))
    console().print("La mémoire de la carte est libre. Le modèle se recharge à ta prochaine question.")
    return 0


def cmd_doctor(_args) -> int:
    from elobot import checks
    rows = checks.run()
    for r in rows:
        mark = {"ok": "[#34d399]✓[/]", "warn": "[#fbbf24]▲[/]", "bad": "[#fb7185]✗[/]"}[r["state"]]
        console().print(f"  {mark} [b]{r['name']:<17}[/][#a9b8d8]{r['text']}[/]")
    return int(any(r["state"] == "bad" for r in rows))


def cmd_tune(args) -> int:
    """Le réglage automatique du moteur : il lui faut toute la carte, donc le serveur s'arrête pendant ce temps."""
    h, base = core.health(), "--base" in args
    args = [a for a in args if a != "--base"]
    model = core.find_model(" ".join(args)) if args else core.find_model(h["id"]) if h else core.default_model()
    c = console()
    if model["engine"] == "antchonk":
        if not base:
            raise core.EloError("Antchonk se règle tout seul à chaque démarrage, et EloBot lui donne déjà son profil d'usage : il n'y a rien à chercher.")
        return learn_profile(model, h)
    c.print(f"Recherche des réglages les plus rapides pour [b]{core.short_title(model['id'])}[/].\n[#a9b8d8]Compte environ 20 minutes. EloBot est arrêté pendant ce temps ; "
            "ne lance rien de lourd. Si rien ne va plus vite, rien ne change.[/]")
    if input("Commencer ? [O/n] ").strip().lower() not in ("", "o", "oui", "y"):
        return 1
    if h:
        core.stop_server()
    code = engine_command(model["engine"], ["tune", "auto", model["config"], "--mode", "quick"])
    if h:
        cmd_start([model["id"]])
    return code


def learn_profile(model: dict, running: dict | None) -> int:
    """`elobot tune NOM --base`, pour qui développe EloBot : refait le profil d'usage livré avec lui (CONTRIBUTING.md)."""
    from elobot import antchonk
    c = console()
    c.print(f"[b]{core.short_title(model['id'])}[/] va écrire sur les questions d'EloBot pendant que le moteur note les parties du modèle qui servent.\n"
            f"[#a9b8d8]Le résultat remplace {antchonk.LEARNED.name}. Compte environ 3 minutes. EloBot est arrêté pendant ce temps.[/]")
    if input("Commencer ? [O/n] ").strip().lower() not in ("", "o", "oui", "y"):
        return 1
    if running:
        core.stop_server()
    try:
        with c.status("[#a9b8d8]Démarrage…[/]", spinner="dots", spinner_style="#5db2ff") as status:
            tokens = antchonk.learn(model, lambda i, n: status.update(f"[#a9b8d8]Question {i} sur {n}[/]"))
        c.print(f"[#34d399]✓[/] Appris sur {tokens} tokens. Compare la vitesse avec celle d'avant, sur plusieurs mesures, avant de garder ce profil.")
    finally:
        if running:
            cmd_start([model["id"]])
    return 0


def cmd_update(_args) -> int:
    c = console()
    c.print("[b]Moteur PolyStrata[/]")
    code = engine_command("poly", ["update"])
    if core.strata_home():
        c.print("\n[#a9b8d8]Ton Strata se met à jour de son côté : elobot strata update[/]")
    return code


def cmd_config(args) -> int:
    from elobot import catalog
    images, context, names, it = True, None, [], iter(args)
    for a in it:
        if a == "--no-images":
            images = False
        elif a in ("-c", "--context"):
            context = parse_context(next(it, ""))
        else:
            names.append(a)
    if not names or not context:
        raise EloError("Exemple : elobot config qwen4 --context 128k")
    model = core.find_model(" ".join(names))
    catalog.configure(model, context, images and model["images"])
    if follow_install() == 0 and (core.health() or {}).get("id") == model["id"]:
        return cmd_restart([])
    return 0


def cmd_access(args) -> int:
    c = console()
    if args and args[0].lower() in ("on", "oui", "off", "non"):
        core.set_access(args[0].lower() in ("on", "oui"))
        if core.health():
            cmd_restart([])
    a = core.access()
    if not a["lan"]:
        c.print("EloBot ne répond qu'à ce PC. Pour l'ouvrir aux appareils de la maison : [b]elobot access on[/]")
        return 0
    c.print(f"  Adresse   [b]{a['address'] or 'pas de réseau'}[/]\n  Clé       [b]{a['key']}[/]\n  Lien      [b]{a['link']}[/]\n"
            "  [#7f90b5]Ouvre le lien sur ton téléphone, sur le même Wi-Fi. Si Windows demande d'autoriser Python, accepte pour les réseaux privés.[/]")
    return 0


def cmd_tools(args) -> int:
    c = console()
    if args and args[0] == "add" and len(args) > 2:
        core.save_tool(args[1], " ".join(f'"{a}"' if " " in a else a for a in args[2:]))
        c.print(f"Outil ajouté : [b]{args[1]}[/]. Pour l'utiliser : [b]elobot restart[/]")
    elif args and args[0] == "remove" and len(args) > 1:
        core.delete_tool(args[1])
        c.print("Outil retiré. Pour l'appliquer : [b]elobot restart[/]")
    else:
        for n, e in core.tools().items():
            c.print(f"  [b]{n:<16}[/][#a9b8d8]{e.get('url') or ' '.join([e.get('command') or '', *(e.get('args') or [])])}[/]")
        c.print("[#7f90b5]Ajouter : elobot tools add NOM ADRESSE-OU-COMMANDE   Retirer : elobot tools remove NOM[/]")
    return 0


def cmd_tui(page: str):
    def go(_args) -> int:
        from elobot import tui
        tui.run(page)
        return 0
    return go


COMMANDS = {"models": cmd_models, "list": cmd_models, "modeles": cmd_models, "use": cmd_start, "start": cmd_start, "serve": cmd_serve, "stop": cmd_stop,
            "status": cmd_status, "web": cmd_web, "install": cmd_install, "remove": cmd_remove, "code": cmd_code, "harness": cmd_harness, "connect": cmd_connect, "monitor": cmd_tui("moniteur"),
            "chat": cmd_tui("discuter"), "benchmark": cmd_benchmark, "logs": cmd_logs, "engine": cmd_engine, "strata": cmd_strata,
            "restart": cmd_restart, "unload": cmd_unload, "doctor": cmd_doctor, "tune": cmd_tune, "update": cmd_update, "config": cmd_config, "access": cmd_access,
            "tools": cmd_tools}


def main(argv: list[str]) -> int:
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="replace")
    if not argv:
        return cmd_tui("discuter")([])
    word = argv[0].lower()
    asks = word in COMMANDS and word not in ("code", "engine", "strata") and any(a in ("-h", "--help", "/?") for a in argv[1:])   # ces trois-là passent leurs options plus loin
    if asks or word in ("help", "aide", "-h", "--help", "/?"):
        from elobot import logo
        logo.print_banner()
        console().print(HELP)
        return 0
    if word in ("-v", "--version", "version"):
        print(f"EloBot {__version__}")
        return 0
    if word in COMMANDS:
        if word in ("use", "remove") and len(argv) < 2:
            raise EloError(f"Donne le nom d'un modèle : elobot {word} NOM   (la liste : elobot models)")
        return COMMANDS[word](argv[1:]) or 0
    if len(argv) == 1 and " " not in argv[0]:         # un seul mot : une commande mal tapée plutôt qu'une question
        from difflib import get_close_matches
        near = get_close_matches(word, COMMANDS, 1)
        raise EloError(f"Commande inconnue : {argv[0]}." + (f" Tu voulais dire « elobot {near[0]} » ?" if near else "") + " Toutes les commandes : elobot help")
    return cmd_ask(" ".join(argv))


if __name__ == "__main__":
    try:
        code = main(sys.argv[1:])
    except EloError as error:
        console().print(f"[#fb7185]●[/] {str(error).replace('[', chr(92) + '[')}")
        code = 1
    except KeyboardInterrupt:
        code = 130
    except EOFError:                                   # une question posée sans clavier (script, tâche planifiée)
        console().print("\n[#fb7185]●[/] Il faut répondre à cette question : lance la commande dans un terminal.")
        code = 1
    if os.environ.get("ELOBOT_PAUSE"):                # ouvert dans sa propre fenêtre par la page web
        input("\nEntrée pour fermer cette fenêtre. ")
    sys.exit(code)
