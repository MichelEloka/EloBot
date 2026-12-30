"""Le contrôle du PC : ce qui doit être bon pour que le modèle tourne vite, dit simplement."""
from __future__ import annotations

import platform
import shutil
import subprocess

from elobot import core


def gpu() -> dict | None:
    """La carte NVIDIA qui a le plus de mémoire, None si aucune ne répond."""
    q = "index,name,driver_version,memory.total,memory.used,temperature.gpu,power.limit,enforced.power.limit,compute_cap,display_active"
    try:
        r = subprocess.run(["nvidia-smi", f"--query-gpu={q}", "--format=csv,noheader,nounits"], capture_output=True, text=True, timeout=15,
                           creationflags=subprocess.CREATE_NO_WINDOW if core.WIN else 0)
    except (OSError, subprocess.SubprocessError):
        return None
    num = lambda s: float(s) if s.replace(".", "", 1).isdigit() else None      # noqa: E731
    rows = [[x.strip() for x in line.split(",")] for line in r.stdout.splitlines()]
    cards = [{"index": int(v[0]), "name": v[1], "driver": v[2], "total": num(v[3]) or 0, "used": num(v[4]), "temp": num(v[5]), "limit": num(v[7]) or num(v[6]),
              "cap": num(v[8]), "screen": v[9] == "Enabled"} for v in rows if len(v) == 10]      # une phrase d'erreur n'a pas ces colonnes
    return max(cards, key=lambda c: c["total"], default=None)


def heaviest(count: int = 3) -> str:
    """Les programmes qui tiennent le plus de mémoire, hors EloBot et son moteur : « navigateur 4,1 Go, jeu 2,4 Go »."""
    import psutil
    from contextlib import suppress
    roots = [psutil.Process(), core._own_process()]
    with suppress(psutil.Error):                      # un serveur lancé dans une fenêtre (`elobot serve`) : celui qui écoute sur notre port
        roots += [psutil.Process(c.pid) for c in psutil.net_connections("tcp") if c.status == psutil.CONN_LISTEN and c.laddr.port == core.port()]
    ours = {p.pid for root in roots if root for p in (root, *root.children(recursive=True))}
    held: dict = {}
    for p in psutil.process_iter(["pid", "name", "memory_info"]):
        m = p.info["memory_info"]
        if m and p.info["pid"] not in ours:
            name = (p.info["name"] or "?").removesuffix(".exe")
            held[name] = held.get(name, 0) + getattr(m, "private", m.rss)
    return ", ".join(f"{name} {core.fr(size / 2**30)} Go" for name, size in sorted(held.items(), key=lambda x: -x[1])[:count])


def run() -> list[dict]:
    """[{"state": "ok" | "warn" | "bad", "name", "text"}]"""
    import psutil
    out: list[dict] = []
    add = lambda state, name, text: out.append({"state": state, "name": name, "text": text})      # noqa: E731
    g, h = None if core.MAC else gpu(), core.health()
    if core.MAC:
        if platform.machine() == "arm64":
            add("ok", "Carte graphique", "Puce Apple : la mémoire est partagée entre le processeur et la carte.")
        else:
            add("bad", "Carte graphique", "Mac à processeur Intel : le moteur a besoin d'une puce Apple (M1 ou plus récente).")
    elif g:
        add("ok", "Carte graphique", f"{g['name']}, {core.fr(g['total'] / 1024, 0)} Go, pilote {g['driver']}")
        if g["limit"] and g["limit"] < 55:
            add("warn", "Puissance", f"Limitée à {g['limit']:.0f} W : branche le PC et choisis le mode Performance, le modèle écrira plus vite.")
        elif g["limit"]:
            add("ok", "Puissance", f"Jusqu'à {g['limit']:.0f} W")
        if (g["temp"] or 0) >= 87:
            add("warn", "Température", f"{g['temp']:.0f} °C : la carte va ralentir. Dégage les aérations.")
    else:
        add("warn", "Carte graphique", "Aucune carte NVIDIA ne répond. Avec une carte AMD, c'est normal ; sinon, vérifie le pilote NVIDIA.")
    battery = psutil.sensors_battery() if hasattr(psutil, "sensors_battery") else None
    if battery is not None and not battery.power_plugged:
        add("warn", "Alimentation", "Le PC est sur batterie : la carte graphique est bridée.")
    ram = psutil.virtual_memory()
    free = ram.available / 2**30
    add("ok" if free > 2 else "warn", "Mémoire vive", f"{core.fr(free)} Go libres sur {ram.total / 2**30:.0f} Go"
        + ("" if free > 2 else f" : ferme d'autres programmes. Les plus gros : {heaviest()}"))
    disk = shutil.disk_usage(core.engine_root()).free / 1e9
    add("ok" if disk > 40 else "warn", "Disque", f"{disk:.0f} Go libres" + ("" if disk > 40 else " : trop peu pour la plupart des modèles"))
    rows = core.installed()
    good = [r for r in rows if r["ok"]]
    add("ok" if good else "bad", "Modèles", f"{len(good)} prêt" + ("s" if len(good) > 1 else "") if good else "Aucun modèle prêt : installe-en un.")
    for r in rows:
        if not r["ok"]:
            add("bad", core.short_title(r["id"]), str(r["problem"]))
    add("ok", "Moteurs", ", ".join(["PolyStrata", *(["Antchonk"] if any(r["engine"] == "antchonk" for r in rows) else []), *(["Strata"] if core.strata_home() else [])]))
    if h:
        add("ok" if h.get("loaded") else "warn", "Serveur", f"{core.short_title(h['id'])} " + ("répond" if h.get("loaded") else "est déchargé") + f" sur {core.base_url()}")
    else:
        add("warn", "Serveur", "Arrêté. Pour le démarrer : elobot start")
    return out
