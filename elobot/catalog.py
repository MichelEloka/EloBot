"""Le catalogue des modèles installables et l'installation, au-dessus des outils de PolyStrata.

    python -m elobot.catalog list            écrit le catalogue (JSON) sur la sortie
    python -m elobot.catalog job SPEC.json   le travail d'installation, lancé en arrière-plan par start_install()
    python -m elobot.catalog removal FICHIER [oui]   ce que supprimer ce modèle efface, ou la suppression

`list` et `removal` tournent avec le Python et le code du moteur concerné (variable ELOBOT_RUN_ENGINE).
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
from contextlib import contextmanager
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from elobot import __version__, antchonk, core  # noqa: E402
from elobot.core import DATA, MAC, WIN, EloError  # noqa: E402

CACHE = DATA / "catalog.json"
JOB = DATA / "install.json"
LOG = DATA / "install.log"
CACHE_S = 6 * 3600

# ce que chaque famille est, en une phrase simple
ABOUT = {
    "qwen4-gsq": "Le Qwen4 polyvalent en versions compactes de 2 à 3 bits. Le meilleur choix pour une carte de 8 Go.",
    "qwen4-gsq-swift": "Qwen4 réentraîné pour réfléchir plus court : les réponses arrivent plus tôt.",
    "qwen4": "Qwen4 dans les versions d'Unsloth, de 2 à 8 bits.",
    "qwen36": "La génération avant Qwen4 : 35 milliards de paramètres, polyvalent, lit les images.",
    "qwen36-strata": "Qwen3.6 en 4 à 8 bits sur le moteur de Strata.",
    "gemma4": "Le modèle de Google, 26 milliards de paramètres, lit les images.",
    "tiel": "Ornith 1.5 préparé pour écrire du code.",
    "ornith": "Même architecture que Qwen3.6 avec un autre entraînement, orienté code et agents.",
    "clover": "Modèle de 35 milliards de paramètres de DiffuSpace, version d'essai.",
    "minicpmv": "Le modèle d'OpenBMB, fait pour lire les images.",
    "groot": "Petit modèle de 19 milliards de paramètres, léger pour la carte graphique.",
    "lfm25": "Petit modèle rapide de Liquid AI, 24 milliards de paramètres.",
    "inkling": "Le petit modèle de Thinking Machines, encore expérimental.",
    "flint": "Modèle de 40 milliards de paramètres de Recursive.",
    "kolibri": "Le modèle européen d'Aleph Alpha.",
    "qwen": "Le grand Qwen3.8 : très capable, mais lourd pour 8 Go de mémoire graphique.",
    "swift": "Le grand Qwen3.8 réentraîné pour réfléchir plus court.",
    "coder": "Le grand Qwen3.8 réduit au code. Lent sur une carte de 8 Go : 13 à 24 tokens/s mesurés.",
    "gyro": "Les plus petites versions du grand Qwen3.8.",
    "unsloth": "Le grand Qwen3.8 dans les versions d'Unsloth, de 1 à 8 bits.",
    "nvfp4": "Le grand Qwen3.8 en 4 bits pour cartes NVIDIA. Demande beaucoup de RAM.",
    "ornith122": "Le grand Ornith, 122 milliards de paramètres. Demande beaucoup de RAM.",
    "hy4-flash": "Le très grand modèle de Tencent, lu en partie depuis le SSD.",
    "glm": "GLM 5.3 Flash. Son moteur n'existe pas sous Windows.",
    "deepseek": "DeepSeek V4 Flash. Son moteur n'existe pas sous Windows.",
    "qwen3next": "Qwen3-Next 80B. Son moteur n'existe pas sous Windows.",
    "nemochonk": "Mistral 5 Nano. Sous Windows, il demande une carte RTX 30, 40 ou 50 d'au moins 8 Go.",
    # les familles qui passent par le moteur de Strata
    "strata/nemochonk": "Mistral 5 Nano : 95 milliards de paramètres, 7 actifs. Lit les images.",
    "strata/inkling-2-mini": "Le petit modèle de Thinking Machines, en versions de 1 à 4 bits.",
    "strata/glimmer": "Muse-Glimmer de Meta. Pas un MoE : ses 30 milliards de paramètres servent tous, donc plus lent ici.",
    "strata/ornith": "Ornith 1.5 dans ses versions complètes, de 4 à 8 bits.",
    "strata/qwen4-35b-a3b": "Qwen4 dans les versions de Strata (Compact, Balanced, Ultra) et d'Unsloth.",
    "strata/ling-3.2-air": "Ling 3.2 Air : très gros, lu en partie depuis le SSD.",
    "strata/deepseek41": "DeepSeek V4.1 Flash, le plus gros de la liste. Demande beaucoup de RAM.",
    "strata/hy4-flash": "Le très grand modèle de Tencent, dans les versions de Strata.",
}
ORDER = ["qwen4-gsq", "qwen4-gsq-swift", "qwen4", "strata/qwen4-35b-a3b", "strata/glimmer", "strata/inkling-2-mini", "strata/nemochonk", "nemochonk",
         *(k for k in ABOUT if not k.startswith("strata/")), "strata/ornith", "strata/hy4-flash", "strata/ling-3.2-air", "strata/deepseek41"]
# sur Mac, la liste du moteur s'arrête à Qwen3.8 et Hy4, mais son installeur accepte aussi ces familles (docs/MAC.md de PolyStrata)
MAC_FAMILIES = ("qwen36", "gemma4", "ornith", "tiel", "minicpmv", "lfm25", "inkling", "glm", "deepseek")
SAME = {"qwen36": "qwen36-strata", "qwen4-35b-a3b": "qwen4", "inkling-2-mini": "inkling"}                    # la même famille sous un autre nom : (Strata, PolyStrata)


# ------------------------------------------------------------------------------------------------ catalogue

def _build() -> dict:
    """Lit les tables de setup.py et les mesure à ce PC (quelques secondes : à faire dans un programme à part)."""
    strata = core.RUN_ENGINE == "strata"
    _m, s = _strata_mcp()
    S = s.setup_module()
    hw = s.hardware()
    cards = [g for g in hw.get("gpus", []) if g.get("usable")]
    vram = max((float(g.get("vram_gb") or 0) for g in cards), default=0.0)
    ram = float(hw.get("ram_gb") or 0)
    have = _installed_tags()
    tables = {k: v for n in dir(S) if n.endswith("FAMILIES") and isinstance(getattr(S, n), dict) for k, v in getattr(S, n).items() if isinstance(v, dict)}
    if strata:
        rows = [{"family": f"strata/{r['family']}", "title": r["title"], "about": ABOUT.get(f"strata/{r['family']}") or str(r.get("about") or "")[:160],
                 "by": str(tables.get(r["family"], {}).get("by") or ""), "images": bool(r.get("images")), "license": tables.get(r["family"], {}).get("license"),
                 "engine": "strata-app", "rec": [], "sizes": [
                     {"model": z["model"], "download_gb": round(float(z["download_gb"]), 1), "need_gb": round(float(z.get("fit_gb") or z["download_gb"]), 1),
                      "fit": _fit(float(z.get("fit_gb") or z["download_gb"]), ram, vram), "installed": have.get(f"{tables.get(r['family'], {}).get('tag', '')}{z['model']}@strata".lower())}
                     for z in r["sizes"]]} for r in s.model_table(hw)]
        return {"families": rows}
    families = []

    def family(fid: str, sizes: list[dict], images) -> None:
        fam = tables[fid]
        poly = fam.get("engine") == "poly"
        linux_only = WIN and poly and fid not in S.QWEN4_FAMILIES and not fam.get("windows")
        rows = []
        for z in sizes:
            need = float(z["need"] or 0)
            fit = "linux" if linux_only else _fit(need, ram, vram)
            tag = f"{fam.get('tag', '')}{z['model']}".lower()
            rows.append({"model": z["model"], "download_gb": round(float(z["download"]), 1), "need_gb": round(need, 1),
                         "fit": fit, "installed": have.get(tag)})
        rec = list(fam.get("rec") or ())[:1]
        if not rec and poly and not linux_only:        # sinon le choix de setup lui-même pour ce PC
            rec = [S.poly_default(fam.get("models") or S.family_models(fid), ram, vram)]
        families.append({"family": fid, "title": fam["title"], "about": ABOUT.get(fid) or str(fam.get("about") or "")[:160],
                         "by": str(fam.get("by") or ""), "images": bool(images), "license": fam.get("license"),
                         "engine": "poly" if poly else "strata", "rec": rec, "sizes": rows})

    for r in s.model_table(hw):
        family(r["family"], [{"model": z["model"], "download": z["download_gb"], "need": z.get("fit_gb") or z["download_gb"]} for z in r["sizes"]],
               r.get("images"))
    more = {fid: fam["models"] for fid, fam in S.QWEN4_FAMILIES.items()}      # la liste de PolyStrata n'a pas encore Qwen4 : ses propres tables
    if MAC:
        more.update({fid: S.family_models(fid) for fid in MAC_FAMILIES if fid in S.FAMILIES})
    for fid, models in more.items():
        if all(f["family"] != fid for f in families):
            family(fid, [{"model": m, "download": d["download_gb"], "need": S.poly_ram_need(d, vram) + vram} for m, d in models.items()],
                   tables[fid].get("vision"))
    return {"built": time.time(), "families": families,
            "pc": {"ram_gb": ram, "vram_gb": vram, "gpu": (cards[0]["name"].replace("NVIDIA GeForce ", "") if cards else None),
                   "disk_free_gb": hw.get("disk_free_gb")}}


def _fit(need: float, ram: float, vram: float) -> str:
    return "ok" if need <= 0.8 * (ram + vram) else "tight" if need <= ram + vram else "slow"


def _strata_mcp():
    """(le module, l'outil) de gestion des modèles du moteur en cours."""
    strata = core.RUN_ENGINE == "strata"
    t = core.root(core.RUN_ENGINE)
    for p in (str(t / "tools"), str(t)):
        if p not in sys.path:
            sys.path.insert(0, p)
    import strata_mcp
    return strata_mcp, strata_mcp.Strata(core.strata_home() / "install" if strata else t, t)


def _installed_tags() -> dict:
    """{nom du réglage : modèle installé}, avec @strata pour ceux de Strata."""
    return {Path(r.get("base_config") or r["config"]).stem.replace("strata-", "", 1).lower() + ("@strata" if r["engine"] == "strata" else ""): r["id"]
            for r in core.installed()}


def _merge(poly: dict, strata: dict, alone: dict | None) -> dict:
    """Tout PolyStrata, plus ce que seul Strata propose. Une famille que PolyStrata n'a que sous Linux est prise dans Strata.
    `alone` : celle d'Antchonk quand il marche ici ; elle remplace celle de PolyStrata."""
    have = {f["family"]: f for f in [*poly["families"], *([alone] if alone else [])]}
    for f in strata.get("families") or []:
        name = f["family"].removeprefix("strata/")
        twin = have.get(SAME.get(name, name))
        if twin and twin is not alone and all(z["fit"] != "linux" for z in twin["sizes"]) and {z["model"] for z in f["sizes"]} <= {z["model"] for z in twin["sizes"]}:
            continue
        if twin and all(z["fit"] == "linux" for z in twin["sizes"]):
            have.pop(twin["family"])
        elif twin:
            f["title"] += " (Strata)"
        have[f["family"]] = f
    families = sorted(have.values(), key=lambda f: ORDER.index(f["family"]) if f["family"] in ORDER else len(ORDER))
    return {**poly, "families": families}


def _list_with(engine: str) -> subprocess.Popen:
    return subprocess.Popen([core.python(engine), "-X", "utf8", str(Path(__file__).resolve()), "list"], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                            stderr=subprocess.PIPE, text=True, encoding="utf-8", errors="replace", cwd=str(core.root(engine)), env=core.engine_env(engine),
                            creationflags=subprocess.CREATE_NO_WINDOW if WIN else 0)


def _read_list(p: subprocess.Popen) -> dict:
    try:
        out, err = p.communicate(timeout=180)
    except subprocess.TimeoutExpired:
        p.kill()
        raise EloError("Le catalogue met trop de temps à répondre.") from None
    try:
        return json.loads(out[out.index("{"):])
    except ValueError:
        raise EloError("Le catalogue n'a pas pu être lu : " + (err.strip().splitlines() or ["pas de réponse"])[-1]) from None


def catalog(fresh: bool = False) -> dict:
    """Le catalogue, gardé quelques heures. Les modèles installés et la place libre sont toujours relus."""
    c = core.read_json(CACHE)
    if fresh or not isinstance(c, dict) or time.time() - c.get("built", 0) > CACHE_S or c.get("version") != __version__:
        poly, strata = _list_with("poly"), _list_with("strata") if core.strata_home() else None
        c, alone = {**_read_list(poly), "version": __version__}, antchonk.family()
        try:
            c = _merge(c, _read_list(strata) if strata else {}, alone)
        except EloError as e:                          # Strata absent ou en cours de mise à jour : le reste du catalogue sert quand même
            c = {**_merge(c, {}, alone), "strata_problem": str(e)}
        core.write_json(CACHE, c)
    have = _installed_tags()
    for f in c["families"]:
        strata, name = f["family"].startswith("strata/"), f["family"].removeprefix("strata/")
        for z in f["sizes"]:
            z["installed"] = have.get(f"{name}-{z['model']}".lower() + ("@strata" if strata else "")) or \
                (z["installed"] if z["installed"] in have.values() else None)
    if any(f["engine"] == "antchonk" for f in c["families"]):      # le même modèle dans Strata : montré seulement à qui l'y a déjà
        c["families"] = [f for f in c["families"] if f["family"] != "strata/nemochonk" or any(z["installed"] for z in f["sizes"])]
    try:
        c["pc"]["disk_free_gb"] = round(shutil.disk_usage(core.engine_root()).free / 1e9, 1)
    except OSError:
        pass
    return c


def resolve(text: str, model: str | None = None) -> tuple[dict, dict]:
    """(famille, taille) pour « qwen4-gsq IQ3_XXS », « gemma4 » ou un bout de titre. EloError avec les choix sinon."""
    fams = catalog()["families"]
    want = core._plain(text)
    f = next((f for f in fams if core._plain(f["family"]) == want), None) or \
        next((f for f in fams if core._plain(f["family"].removeprefix("strata/")) == want), None) or \
        next((f for f in fams if core._plain(f["title"]) == want), None)
    if f is None:
        hits = [f for f in fams if want and (core._plain(f["family"]).startswith(want) or want in core._plain(f["title"]))]
        if len(hits) != 1:
            raise EloError((f"« {text} » désigne plusieurs familles : " if hits else f"Famille inconnue : « {text} ». Familles : ")
                           + ", ".join(x["family"] for x in (hits or fams)))
        f = hits[0]
    if model:
        z = next((z for z in f["sizes"] if core._plain(z["model"]) == core._plain(model)), None)
        if z is None:
            raise EloError(f"{f['title']} n'a pas de taille « {model} ». Tailles : " + ", ".join(z["model"] for z in f["sizes"]))
        return f, z
    return f, pick_size(f)


def pick_size(f: dict) -> dict:
    """La taille conseillée : celle de la famille si elle tient, sinon la plus grande qui tient, sinon la plus petite."""
    good = [z for z in f["sizes"] if z["fit"] == "ok"] or [z for z in f["sizes"] if z["fit"] == "tight"]
    return next((z for z in good if z["model"] in f["rec"]), None) or \
        (max(good, key=lambda z: z["download_gb"]) if good else min(f["sizes"], key=lambda z: z["download_gb"]))


# ------------------------------------------------------------------------------------------------ installation

def install_state() -> dict | None:
    """L'installation en cours ou la dernière. « running » n'est vrai que si son programme vit encore."""
    j = core.read_json(JOB)
    if not isinstance(j, dict):
        return None
    if j.get("state") == "running" and core.process(j) is None:
        j.update(state="failed", error="L'installation s'est arrêtée avant la fin. Relance-la : elle reprend où elle en était.")
    return j


PICTURES_GB = 10                                      # Qwen-Image Turbo et ses fichiers


def start_install(family: str, model: str, context: int | None = None, images: bool = False, pictures: bool = False, again: bool = False) -> dict:
    """Lance l'installation en arrière-plan et rend son état. Elle continue si on ferme EloBot.
    `pictures` : aussi le modèle qui crée des images. `again` : déjà installé, seuls ses réglages changent."""
    f, z = resolve(family, model)
    if z["fit"] == "linux":
        raise EloError(f"Impossible sur ce PC. {f['about']}")
    if f["engine"] == "antchonk":
        antchonk.check_folder()
    free = shutil.disk_usage(DATA if f["engine"] == "antchonk" else core.engine_root()).free / 1e9
    need = (0 if again else antchonk.download_gb(z["model"]) if f["engine"] == "antchonk" else z["download_gb"]) + (PICTURES_GB if pictures else 0) + 8
    if free < need:
        raise EloError(f"Pas assez de place : il faut environ {need:.0f} Go, il reste {free:.0f} Go.")
    longest = antchonk.CONTEXT if f["engine"] == "antchonk" else 1048576
    if context is not None and not 4096 <= int(context) <= longest:
        raise EloError(f"Le contexte doit être compris entre 4096 et {longest} tokens.")
    spec = {"family": f["family"], "model": z["model"], "title": f"{f['title']} {z['model']}", "engine": f["engine"],
            "download_gb": z["download_gb"], "context": int(context) if context else None, "images": bool(images and f["images"]), "pictures": bool(pictures), "again": again}
    return _start(spec)


def configure(model: dict, context: int | None, images: bool, pictures: bool = False) -> dict:
    """Change le contexte ou les images d'un modèle déjà installé : la même installation, sans rien retélécharger."""
    for f in catalog()["families"]:
        for z in f["sizes"]:
            if z["installed"] == model["id"]:
                if pictures and model["engine"] != "poly":
                    raise EloError("La création d'images s'ajoute seulement à un modèle du moteur PolyStrata.")
                return start_install(f["family"], z["model"], context, images, pictures, again=True)
    raise EloError("Ce modèle n'est pas dans la liste d'EloBot : installe-le de nouveau avec le contexte voulu.")


def start_own(path: str, context: int | None = None, images: bool = False) -> dict:
    """Installe un modèle à partir d'un fichier .gguf (ou d'un dossier de morceaux) déjà sur le PC."""
    p = Path(path.strip().strip('"')).expanduser()
    if not p.exists() or (p.is_file() and p.suffix.lower() != ".gguf") or (p.is_dir() and not any(p.glob("*.gguf"))):
        raise EloError("Donne le chemin d'un fichier .gguf, ou d'un dossier qui en contient.")
    return _start({"family": "", "model": "", "title": p.stem if p.is_file() else p.name, "engine": "own", "path": str(p), "download_gb": 0,
                   "context": int(context) if context else None, "images": bool(images)})


def _start(spec: dict) -> dict:
    import psutil
    now = install_state()
    if now and now["state"] == "running":
        raise EloError(f"Une installation est déjà en cours : {now['title']}.")
    DATA.mkdir(parents=True, exist_ok=True)
    core.write_json(DATA / "install-spec.json", spec)
    log = open(LOG, "w", encoding="utf-8")
    p = subprocess.Popen([core.python(), "-X", "utf8", str(Path(__file__).resolve()), "job", str(DATA / "install-spec.json")],
                         cwd=str(core.engine_root()), stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT,
                         creationflags=(subprocess.CREATE_NO_WINDOW | subprocess.CREATE_NEW_PROCESS_GROUP) if WIN else 0, start_new_session=not WIN)
    log.close()
    state = {**spec, "state": "running", "pid": p.pid, "created": psutil.Process(p.pid).create_time(), "started": time.time(),
             "step": "Préparation", "done_bytes": 0, "total_bytes": 0, "speed": 0}
    core.write_json(JOB, state)
    (DATA / "install.go").write_text(str(p.pid))       # le travail attend ce signal : son état existe avant qu'il n'écrive
    return state


def cancel_install() -> str:
    import psutil
    j = install_state()
    if not j or j["state"] != "running":
        return "Aucune installation en cours."
    p = psutil.Process(int(j["pid"]))
    tree = [*p.children(recursive=True), p]
    for x in tree:
        try:
            x.kill()
        except psutil.Error:
            pass
    psutil.wait_procs(tree, timeout=10)
    j.update(state="cancelled", step="Arrêtée")
    core.write_json(JOB, j)
    return "Installation arrêtée. Ce qui est déjà téléchargé est gardé : relance-la pour continuer."


STEPS = {1: "Vérification du PC", 2: "Choix du modèle", 3: "Programmes nécessaires", 4: "Moteur", 5: "Téléchargement du modèle",
         6: "Préparation du modèle", 7: "Derniers réglages"}


def _safe_env(env: dict | None = None) -> dict:
    """L'environnement de setup sans winget : sans lui, setup ne peut pas installer Visual Studio de son propre chef."""
    env = env or dict(os.environ, PYTHONUTF8="1", PYTHONUNBUFFERED="1")
    key = next((k for k in env if k.upper() == "PATH"), "PATH")
    env[key] = os.pathsep.join(p for p in env.get(key, "").split(os.pathsep) if "windowsapps" not in p.lower())
    return env


def _get_strata_engine(update) -> None:
    """Le moteur des modèles Flash-Next, s'il manque : pris prêt à l'emploi sur le flux signé, avant setup.

    Le test de démarrage du flux se trompe de réglages quand un modèle de l'autre moteur est installé : ces réglages sont
    mis de côté le temps de l'étape, puis toujours remis."""
    t = core.engine_root()
    eng = t / "engine"
    if (eng / ("strata-engine.exe" if WIN else "strata-engine")).is_file():
        return
    if core.health():
        raise EloError("Ce modèle a besoin d'un second moteur, qui ne peut pas être installé pendant qu'un modèle tourne. "
                       "Arrête EloBot (elobot stop), puis relance l'installation.")
    update(step="Téléchargement du second moteur")
    aside = []
    try:
        for cfg in t.glob("strata-*.json"):
            if "strata-poly" in str((core.read_json(cfg, {}) or {}).get("exe")):
                hidden = cfg.with_suffix(".json.elobot-pause")
                cfg.rename(hidden)
                aside.append((hidden, cfg))
        code = ("import sys; sys.path.insert(0, '.'); import setup; from pathlib import Path; "
                "sys.exit(0 if setup.engine_from_feed(Path('engine').resolve()) else 3)")
        r = subprocess.run([core.python(), "-X", "utf8", "-c", code], cwd=str(t), env=_safe_env(), stdin=subprocess.DEVNULL)
    finally:
        for hidden, cfg in aside:
            hidden.rename(cfg)
    if r.returncode != 0:
        raise EloError("Le second moteur n'a pas pu être téléchargé.")


def repair_paused_configs() -> None:
    """Remet des réglages laissés de côté par une installation tuée au mauvais moment."""
    j = install_state()
    if j and j["state"] == "running":
        return
    for hidden in core.engine_root().glob("strata-*.json.elobot-pause"):
        target = hidden.with_name(hidden.name.removesuffix(".elobot-pause"))
        if not target.exists():
            hidden.rename(target)


STAGES = {"engine": "Moteur Strata", "model": "Téléchargement et préparation du modèle", "config": "Derniers réglages"}


@contextmanager
def _card_free():
    """Rend la carte et la RAM le temps d'un réglage, puis remet le modèle qui tournait. Donne False s'il n'y avait rien à libérer."""
    h = core.health()
    if not h or not h.get("loaded"):
        yield False
        return
    for _ in range(90):                                # une réponse en cours se termine d'abord
        code, _r = core.call("/unload", {}, 60)
        if code != 409:
            break
        time.sleep(2)
    try:
        yield code == 200
    finally:
        if code == 200:
            core.call("/load", {}, 300)


def _job_strata(spec: dict, spec_path: str, update) -> int:
    """Une installation par le Strata de ce PC, en deux temps : Strata partage le modèle entre la carte, la RAM et le SSD selon la mémoire
    libre à cet instant. Le modèle d'EloBot reste donc en marche pendant le téléchargement, puis laisse la place pour les réglages."""
    config, began = None, time.time()
    if not spec.get("again"):
        config = _run_strata(spec, spec_path, update)
    with _card_free() as freed:
        if config and freed:
            # Strata ne refait pas un partage déjà écrit : on met de côté celui que ce travail vient d'écrire (jamais un plus ancien)
            row = next((r for r in core.installed() if r["engine"] == "strata" and Path(r["config"]) == Path(config)), None)
            base = Path(row["base_config"]) if row else None
            if base and base.is_file() and base.stat().st_mtime >= began:
                aside = base.with_suffix(".json.elobot")
                base.replace(aside)
                try:
                    config = _run_strata(spec, spec_path, update)
                except EloError as e:                  # le premier partage marche, en plus lent : on le garde
                    print("partage non refait :", e, flush=True)
                if base.exists():
                    aside.unlink()
                else:
                    aside.replace(base)
        elif not config:
            config = _run_strata(spec, spec_path, update)
        update(step="Le modèle qui tournait revient" if freed else "Réglages", done_bytes=0, total_bytes=0, speed=0)
    model = next((r["id"] for r in core.installed() if r["engine"] == "strata" and Path(r["config"]) == Path(config)), None)
    update(state="done", step="Terminé", installed=model, finished=time.time())
    return 0


def _run_strata(spec: dict, spec_path: str, update) -> str:
    """Un passage de l'installateur de Strata. Ses textes sont en anglais : l'écran montre l'étape, le journal garde tout."""
    total = int(spec["download_gb"] * 1e9)
    p = subprocess.Popen([core.python("strata"), "-X", "utf8", str(Path(__file__).with_name("strata_job.py")), str(core.strata_root()), spec_path],
                         cwd=str(core.strata_root()), env=_safe_env(core.engine_env("strata")), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, text=True,
                         encoding="utf-8", errors="replace")
    config, error, last, shown = None, None, None, 0.0
    for line in p.stdout:
        try:
            e = json.loads(line)
        except ValueError:
            continue
        now = time.time()
        if e["event"] == "step":
            if e["level"] != "info" or e["pct"] is None:
                print(f"[{e['stage']}] {e['text']}", flush=True)
            step = STAGES.get(e["stage"], e["text"][:80])
            if e["stage"] == "model" and e["pct"]:
                done = int(total * min(100.0, float(e["pct"])) / 100)
                if last is None or now - last[0] >= 3:
                    speed = max(0.0, (done - last[1]) / (now - last[0])) if last else 0.0
                    last = (now, done)
                    update(step=step, done_bytes=done, total_bytes=total, speed=speed)
            elif now - shown > 0.5:
                shown = now
                update(step=step, done_bytes=0, total_bytes=0, speed=0)
        elif e["event"] == "error":
            error = e["message"]
        elif e["event"] == "done":
            config = e["config"]
    code = p.wait()
    if code or not config:
        raise EloError(error or f"L'installation par Strata s'est arrêtée (code {code}). Journal : {LOG}")
    return config


def _command(spec: dict, spec_path: str) -> list[str]:
    """Le programme qui installe ce modèle. Il écrit ses étapes en JSON."""
    if spec["engine"] == "antchonk":
        return [core.python(), "-X", "utf8", antchonk.__file__, spec_path]
    which = ["--custom-gguf", spec["path"]] if spec["engine"] == "own" else ["--family", spec["family"], "--model", spec["model"]]
    cmd = [core.python(), "-X", "utf8", "setup.py", "--setup", *which, "--yes", "--no-start",
           "--no-browser", "--port", str(core.port()), "--vision", "yes" if spec["images"] else "no", "--output", "jsonl"]
    if spec.get("context"):
        cmd += ["--context", str(spec["context"])]
    if spec.get("pictures"):
        cmd += ["--images", "qwen-image"]
    return cmd


def _job(spec_path: str) -> int:
    for _ in range(100):
        try:
            if (DATA / "install.go").read_text() == str(os.getpid()):
                break
        except OSError:
            pass
        time.sleep(0.1)
    spec = core.read_json(Path(spec_path))
    lock = threading.Lock()

    def update(**values):
        with lock:
            core.write_json(JOB, {**(core.read_json(JOB, {}) or {}), **values})
    try:
        if spec["engine"] == "strata-app":
            return _job_strata(spec, spec_path, update)
        if spec["engine"] == "strata":
            _get_strata_engine(update)
        cmd = _command(spec, spec_path)
        print("commande :", " ".join(cmd), flush=True)
        began, said = time.time(), ""
        p = subprocess.Popen(cmd, cwd=str(core.engine_root()), env=_safe_env(), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, text=True,
                             encoding="utf-8", errors="replace")
        error, config, last = None, None, (time.time(), 0)
        for line in p.stdout:
            try:
                e = json.loads(line)
            except ValueError:                         # sur Mac, setup n'écrit pas d'événements : ses phrases vont au journal, la dernière à l'écran
                if MAC and line.strip():
                    print(line.rstrip(), flush=True)
                    said = line.strip()
                    update(step=re.sub(r"\x1b\[[0-9;]*m", "", said)[:90], done_bytes=0, total_bytes=0, speed=0)
                continue
            kind = e.get("event") if isinstance(e, dict) else None
            if kind != "progress":
                print(line.rstrip(), flush=True)
            if kind == "step":
                update(step=STEPS.get(e.get("n"), str(e.get("title"))), done_bytes=0, total_bytes=0, speed=0)
            elif kind == "progress":
                now, done = time.time(), e["done_bytes"]
                speed = max(0, (done - last[1]) / max(0.2, now - last[0]))
                last = (now, done)
                update(file=e.get("label"), done_bytes=done, total_bytes=e["total_bytes"], speed=speed)
            elif kind == "error":
                error = " ".join(str(x) for x in (e.get("message"), e.get("hint")) if x)
            elif kind == "done":
                config = e.get("run_config")
        code = p.wait()
        if MAC and code == 0 and not config:           # les réglages que cette installation vient d'écrire
            new = [f for f in core.engine_root().glob("strata-*.json") if f.stat().st_mtime >= began - 1]
            config = str(max(new, key=lambda f: f.stat().st_mtime)) if new else None
        error = error or (said if code else None)
        if code or not config:
            raise EloError(error or f"setup s'est arrêté (code {code}). Journal : {LOG}")
        model = next((r["id"] for r in core.installed() if Path(r["config"]).name == Path(config).name), None)
        update(state="done", step="Terminé", installed=model, finished=time.time())
        return 0
    except Exception as e:                             # noqa: BLE001 - tout échec doit se lire à l'écran
        print("échec :", e, flush=True)
        update(state="failed", error=str(e), finished=time.time())
        return 1


# ------------------------------------------------------------------------------------------------ suppression

def _removal(stem: str, confirm: bool) -> dict:
    m, s = _strata_mcp()
    try:
        return m.Tools(s).strata_remove(stem, confirm=confirm)
    except m.ToolError as e:
        return {"error": str(e)}


def _removal_apart(model: dict, confirm: bool) -> dict:
    """Le plan ou la suppression, par l'outil du moteur du modèle."""
    engine = model["engine"]
    if engine == "antchonk":
        return antchonk.removal(model, confirm)
    stem = Path(model.get("base_config") or model["config"]).stem.replace("strata-", "", 1)
    r = subprocess.run([core.python(engine), "-X", "utf8", str(Path(__file__).resolve()), "removal", stem, *(["oui"] if confirm else [])],
                       capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300, env=core.engine_env(engine),
                       cwd=str(core.root(engine)), creationflags=subprocess.CREATE_NO_WINDOW if WIN else 0)
    try:
        out = json.loads(r.stdout[r.stdout.index("{"):])
    except ValueError:
        raise EloError("La suppression n'a pas pu être préparée : " + (r.stderr.strip().splitlines() or ["pas de réponse"])[-1]) from None
    if out.get("error"):
        raise EloError(out["error"])
    return out


def removal_plan(model: dict) -> dict:
    """Ce que supprimer ce modèle effacerait. `gb` : la place vraiment libérée ; `shared` : des fichiers restent, car un autre
    modèle ou Strata utilise les mêmes (deux noms pour un seul fichier sur le disque)."""
    plan = _removal_apart(model, False)["plan"]
    seen: dict = {}
    for item in plan["remove"]:
        p = Path(item["path"])
        for f in (p.rglob("*") if p.is_dir() else [p]):
            try:
                st = os.stat(f)
            except OSError:
                continue
            if f.is_file():
                seen.setdefault((st.st_dev, st.st_ino), [st.st_size, st.st_nlink, set()])[2].add(str(f).lower())
    kept = [size for size, links, names in seen.values() if links > len(names)]
    return {**plan, "gb": (sum(v[0] for v in seen.values()) - sum(kept)) / 1e9, "shared": sum(kept) > 1e8, "strata": model["engine"] == "strata"}


def removal_text(plan: dict) -> str:
    return (f"{core.fr(plan['gb'])} Go seront libérés sur ton disque." if plan["gb"] >= 0.05 else "Presque aucune place ne sera libérée.") + \
        (" Une partie de ses fichiers sert aussi à un autre modèle ou à Strata : elle reste." if plan["shared"] else "") + \
        (" Il disparaîtra aussi de Strata." if plan["strata"] else "") + " Pour le retrouver, il faudra le réinstaller."


def remove(model: dict) -> str:
    h = core.health()
    if h and h["id"] == model["id"]:
        raise EloError("Ce modèle est chargé : choisis-en un autre ou arrête EloBot avant de le supprimer.")
    j = install_state()
    if j and j["state"] == "running":
        raise EloError("Une installation est en cours : attends qu'elle finisse.")
    freed = removal_plan(model)["gb"]
    out = _removal_apart(model, True)
    if out.get("failed"):
        raise EloError("Certains fichiers n'ont pas pu être effacés : " + "; ".join(out["failed"][:3]))
    return f"{model['title']} est supprimé ({core.fr(freed)} Go libérés)."


def size_text(done: float, total: float) -> str:
    return f"{core.fr(done / 1e9)} / {core.fr(total / 1e9)} Go" if total >= 1e9 else f"{done / 1e6:.0f} / {total / 1e6:.0f} Mo"


if __name__ == "__main__":
    if sys.argv[1:2] == ["list"]:
        keep, sys.stdout = sys.stdout, sys.stderr      # les outils de PolyStrata écrivent parfois : pas dans le JSON
        built = _build()
        keep.write(json.dumps(built, ensure_ascii=False))
        keep.flush()
    elif sys.argv[1:2] == ["removal"]:
        keep, sys.stdout = sys.stdout, sys.stderr
        answer = _removal(sys.argv[2], sys.argv[3:4] == ["oui"])
        keep.write(json.dumps(answer, ensure_ascii=False, default=str))
        keep.flush()
    elif sys.argv[1:2] == ["job"]:
        sys.exit(_job(sys.argv[2]))
