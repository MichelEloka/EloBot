"""Antchonk, le moteur fait pour Mistral 5 Nano : où il marche, ce qu'il propose, son installation, sa vitesse et son retrait.

    python antchonk.py SPEC.json      le travail d'installation, lancé par catalog.py

Les téléchargements passent par setup.py de PolyStrata : reprise, contrôle SHA-256, mêmes événements JSON.
Tout va dans data/antchonk. Un Antchonk que la personne a déjà est utilisé tel quel, sans rien y écrire.
"""
from __future__ import annotations

import os
import shutil
import struct
import subprocess
import sys
import time
import zipfile
from array import array
from contextlib import suppress
from pathlib import Path
from typing import NamedTuple

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from elobot import checks, core  # noqa: E402
from elobot.core import ANTCHONK  # noqa: E402

VERSION = "0.3"
ZIP = (f"https://github.com/Makdok/antchonk/releases/download/v{VERSION}/antchonk-{VERSION}-win64-rtx30-40-50.zip",
       203383910, "748530d50a185e01ddb7076fb1499cc44b34c1481f2bcc7474bdd22ce4c74a3e")
PYPI = "https://files.pythonhosted.org/packages/"
# les bibliothèques CUDA 12.9 du moteur, prises dans les paquets de NVIDIA (rtx/requirements-cuda.txt)
CUDA = ((PYPI + "59/df/e7c3a360be4f7b93cee39271b792669baeb3846c58a4df6dfcf187a7ffab/nvidia_cuda_runtime_cu12-12.9.79-py3-none-win_amd64.whl",
         3591604, "8e018af8fa02363876860388bd10ccb89eb9ab8fb0aa749aaf58430a9f7c4891"),
        (PYPI + "45/a1/a17fade6567c57452cfc8f967a40d1035bb9301db52f27808167fbb2be2f/nvidia_cublas_cu12-12.9.1.4-py3-none-win_amd64.whl",
         553153899, "1e5fee10662e6e52bd71dec533fbbd4971bb70a5f24f3bc3793e5c2e9dc640bf"))
DLLS = ("cudart64_12.dll", "cublas64_12.dll", "cublasLt64_12.dll")
GGUF = "ISTA-DASLab/NemoChonk-Nano-95B-A7B-Preview-GSQ-RCO-GGUF/resolve/e91443894077fb5c48c426c242fe05e277bf9137/"
EXTRA = "strata-engine/NemoChonk-Nano-95B-A7B-Preview-Strata/resolve/d0bfcb0caf0f74feb6537c84bc82a1efff98fb36/"
NAME = "NemoChonk-Nano-95B-A7B-Preview-GSQ-RCO-{}.gguf"
# octets, SHA-256, Gio d'experts ; de la plus fidèle au modèle d'origine à la plus petite (rtx/models.json)
SIZES = {"IQ3_S": (39965122144, "39f1a2f2c07d827973a198e65a7ede995d5e137cf6562e0012c11c0c21276409", 33.2),
         "IQ3_XXS": (37009231456, "2cf406d8e2e4d1ac09012c77a5e47a0933ff91d2a80b174dffa053b067285276", 30.4),
         "IQ2_S": (34051706464, "b069ce9b8cccaf8d7fd03c632e9558d175b5d6b530da5990813cab950755816d", 27.7),
         "IQ2_XXS": (28141301344, "b989bc6f1353aae89e4678e8c46031fb3d699c4a245674e8d875a4c1f46b7906", 22.6)}
READER = ("NemoChonk-Nano-95B-A7B-Vision.strata", 1742110720, "61441ddcea8bba6e78495407f3e85ce6b2d04b9c15a16012b664d32c4b7259bf")
DRAFTER = ("NemoChonk-Nano-95B-A7B-DMTP5.strata", 1075544064, "af6e03223b72cf7533fee38bd378751f35c94bb081b6051ea75d68ab227aa86a")
DRAFT_FROM = 11                                       # Gio de carte : en dessous, les experts qui tiennent à sa place valent mieux
CONTEXT = 262144
# Le modèle est fait de 28 couches de 512 experts, et chaque token en prend 10 par couche. Le moteur garde en mémoire les plus pris d'après un
# profil d'usage ; le sien vient de textes lus, alors qu'une réponse écrite en prend d'autres (docs/vitesse.md).
LAYERS, EXPERTS, TAKEN = 28, 512, 10
LEARNED = Path(__file__).with_name("mistral.profile")  # le profil d'EloBot, appris en faisant écrire le modèle sur questions.txt (CONTRIBUTING.md)
PROFILE = ANTCHONK / "usage.profile"                  # sa copie, dans le dossier que le moteur sait lire
QUESTIONS = Path(__file__).with_name("questions.txt")
OURS = 0.7                                            # part de ce qui est appris ; le reste vient du profil du moteur, pour ce qu'aucune question n'a montré
LOW = 1.75 * 2**30                                    # octets libres : à 1,25 Gio, le moteur rend à Windows des parties du modèle, qu'il relira du SSD


# ------------------------------------------------------------------------------------------------ catalogue

class PC(NamedTuple):
    card: float                                       # Gio de la carte
    ram: float                                        # Gio de RAM
    index: int                                        # le numéro de la carte, pour nvidia-smi
    screen: bool                                      # un écran est branché dessus


def this_pc() -> PC | None:
    """None si Antchonk n'y marche pas : il lui faut Windows et une carte RTX 30, 40 ou 50 d'au moins 8 Go."""
    import psutil
    g = checks.gpu() if core.WIN else None
    if not g or g["total"] < 7.5 * 1024 or (g["cap"] or 0) < 8.6:
        return None
    return PC(round(g["total"] / 1024, 1), round(psutil.virtual_memory().total / 2**30, 1), g["index"], g["screen"])


def _need(experts: float, card: float) -> float:
    """Les Gio de RAM qu'il faut : les experts qui ne tiennent pas sur la carte, et 1 pour le moteur (Get-RamNeed de rtx/common.ps1)."""
    return max(0.0, experts - max(0.0, card - 4.5 - (card >= DRAFT_FROM))) + 1


def _spare(experts: float, card: float, ram: float) -> float:
    """Ce qu'il reste de RAM sur un PC où ni navigateur ni jeu n'est ouvert."""
    return max(0.0, ram - 8.5) - _need(experts, card)


def family() -> dict | None:
    """Mistral 5 Nano pour ce PC, comme les autres familles du catalogue. None s'il ne peut pas y marcher."""
    pc, sizes = this_pc(), []
    if pc is None:
        return None
    beside = READER[1] + ZIP[1] + sum(size for _url, size, _sha in CUDA) + (DRAFTER[1] if pc.card >= DRAFT_FROM else 0)
    for model, (size, _sha, experts) in SIZES.items():
        spare = _spare(experts, pc.card, pc.ram)
        sizes.append({"model": model, "download_gb": round((size + beside) / 1e9, 1), "need_gb": round(_need(experts, pc.card) + pc.card, 1),
                      "fit": "ok" if spare >= 0 else "tight" if spare >= -2.5 else "slow", "installed": None})
    return {"family": "nemochonk", "title": "Mistral 5 Nano", "by": "Mistral AI", "images": True, "license": "Mistral 5 Ecosystem Open-Weight License",
            "about": "95 milliards de paramètres, 7 actifs. Lit les images. Passe par Antchonk, un moteur à part, de Makdok.",
            "engine": "antchonk", "rec": [next((z["model"] for z in sizes if z["fit"] == "ok"), "IQ2_XXS")], "sizes": sizes}


# ------------------------------------------------------------------------------------------------ installation

def check_folder() -> None:
    """Le moteur n'ouvre que des noms écrits avec les lettres de la langue de Windows."""
    try:
        str(ANTCHONK).encode("mbcs")
    except UnicodeEncodeError:
        raise core.EloError(f"Antchonk ne sait pas lire le nom de ce dossier : {ANTCHONK}. Déplace EloBot, ou choisis un autre dossier avec ELOBOT_DATA.") from None


def _fetch(setup, url: str, size: int, sha: str, dst: Path, what: str) -> Path:
    """Un fichier téléchargé s'il manque, et toujours contrôlé."""
    setup.event("step", title=what)
    setup.download(url, dst, what)
    setup.verify_sha256(dst, size, sha)
    dst.with_name(dst.name + ".bad").unlink(missing_ok=True)      # celui d'un essai précédent, refusé
    return dst


def _engine(setup) -> Path:
    """Le dossier `rtx` du moteur : celui de la personne tel quel, ou le nôtre, téléchargé s'il manque ou s'il est d'une autre version."""
    home, fresh, old = (ANTCHONK / name for name in ("engine", "engine.new", "engine.old"))
    with suppress(core.EloError):
        found = core.antchonk_root().parent
        if found != home or (home / f"elobot-{VERSION}").is_file():
            return found / "rtx"
    archive = _fetch(setup, *ZIP, ANTCHONK / "engine.zip", f"Moteur Antchonk {VERSION}")
    for rest in (fresh, old):                         # d'une installation coupée
        shutil.rmtree(rest, ignore_errors=True)
    with zipfile.ZipFile(archive) as z:
        z.extractall(fresh)
    new = next(fresh.rglob("antchonk.exe")).parents[2]
    (new / f"elobot-{VERSION}").touch()
    try:
        if home.exists():
            home.rename(old)                          # Windows le refuse tant que ce moteur tourne
    except OSError:
        setup.fail("Le moteur Antchonk doit changer de version, mais il est en marche.", "Arrête EloBot (elobot stop), puis relance l'installation.")
    setup.atomic.replace(new, home)
    for rest in (fresh, old):
        shutil.rmtree(rest, ignore_errors=True)
    setup.drop_archive(archive)
    return home / "rtx"


def _cuda(setup, rtx: Path) -> Path:
    """Le dossier des bibliothèques NVIDIA : celui du moteur si son propre installeur les y a mises, sinon le nôtre."""
    ours = ANTCHONK / "cuda"
    for place in (rtx / "engine", ours):
        if all((place / d).is_file() for d in DLLS):
            return place
    for url, size, sha in CUDA:
        wheel = _fetch(setup, url, size, sha, ours / url.rsplit("/", 1)[1], "Bibliothèques NVIDIA")
        with zipfile.ZipFile(wheel) as z:
            for name in z.namelist():
                if Path(name).name in DLLS:           # à sa place seulement une fois entier
                    setup.atomic.replace(z.extract(name, ours / "new"), ours / Path(name).name)
        shutil.rmtree(ours / "new", ignore_errors=True)
        setup.drop_archive(wheel)
    return ours


def _have(name: str) -> Path | None:
    """Ce fichier du modèle s'il est déjà sur ce disque : le nôtre, celui d'un Antchonk installé à part, ou celui de Strata."""
    places = [ANTCHONK / "models" / name]
    with suppress(core.EloError):
        rtx = core.antchonk_root().parent / "rtx"
        places.append(Path((core.read_json(rtx / "data" / "local.json") or {}).get("folder") or rtx / "models") / name)
    places += [Path(a) for r in core._strata_models() for a in map(str, core.read_json(Path(r["config"]))["args"]) if Path(a).name == name]
    return next((f for f in places if f.is_file() and f.stat().st_dev == core.DATA.stat().st_dev), None)


def download_gb(model: str) -> float:
    """Ce qu'il reste à télécharger de cette version et du lecteur d'images."""
    return sum(size for name, size in ((NAME.format(model), SIZES[model][0]), READER[:2]) if not _have(name)) / 1e9


def _model_file(setup, base: str, name: str, size: int, sha: str, what: str) -> Path:
    """Un fichier du modèle. S'il est déjà sur le disque, un second nom suffit : ni copie, ni téléchargement."""
    dst, have = ANTCHONK / "models" / name, _have(name)
    dst.parent.mkdir(parents=True, exist_ok=True)
    if have and have != dst:
        setup.event("step", title=f"{what} : contrôle du fichier déjà là")
        with suppress(OSError):                       # un disque sans liens (exFAT) : on télécharge
            os.link(have, dst)
        if not setup.sha256_matches(dst, size, sha):  # abîmé : le nôtre se télécharge, l'autre n'est pas touché
            dst.unlink(missing_ok=True)
    return _fetch(setup, f"{setup.hf_endpoint()}/{base}{name}", size, sha, dst, what)


def run_config(name: str, rtx: Path, libs: Path, model: Path, options: dict, context: int, experts: float, pc: PC) -> dict:
    """Le réglage de ce modèle, comme l'écrit rtx/start.ps1. Dans user_args, le serveur laisse ces options telles quelles."""
    shipped, spare = core.read_json(rtx / "config.json"), _spare(experts, pc.card, pc.ram)
    options = {**dict(zip(shipped["engine_args"][::2], shipped["engine_args"][1::2])), **options,
               "--conversation-cache-mib": "8192" if spare >= 16 else "4096" if spare >= 8 else "1024", "--ram-gib": "-1", "--vram-gib": "0"}
    if not pc.screen:                                 # sans écran, Windows n'a presque rien sur la carte : plus d'experts y tiennent (docs/vitesse.md)
        options["--vram-reserve-mib"] = "512"
    if pc.card >= experts + 8:                        # tout tient sur la carte : la mémoire des longues lectures est prise d'avance
        options["--tmax"] = "4096"
    env = {"NCX_PROFILE": str(PROFILE), **shipped["engine_env"]}
    if spare < 8:                                     # mémoire juste : avec une valeur, la garde du moteur existe à chaque démarrage. Sans elle,
        env["NCX_FILE_RAM_GIB"] = "1.5"               # elle manquait certains jours, et la mémoire libre est tombée à zéro
    return {"arch": "nemochonk", "family": "nemochonk", "backend": "cuda", "exe": str(rtx / "engine" / "antchonk.exe"), "cwd": str(rtx / "engine"),
            "lib_dirs": [str(libs)], "log": str(ANTCHONK / f"{name}.log"), "model": str(model), "tokenizer": str(ANTCHONK / "tokenizer"),
            "gpu": pc.index, "ctx": context, "max_tokens": shipped["max_tokens"], **shipped["server"], "model_name": name,
            "env": env,
            "args": ["--model", str(model), "--ctx", str(context), "--max-ctx", str(context)],
            "user_args": [x for pair in options.items() for x in pair]}


def install(spec: dict) -> None:
    sys.path.insert(0, str(core.engine_root()))
    import setup
    setup.jsonl_start()
    pc, quant = this_pc(), spec["model"]
    if pc is None:
        setup.fail("La carte graphique ne répond pas, ou elle ne convient pas à Antchonk.", "Il lui faut une RTX 30, 40 ou 50 d'au moins 8 Go. Lance : elobot doctor")
    size, sha, experts = SIZES[quant]
    rtx = _engine(setup)
    libs = _cuda(setup, rtx)
    model = _model_file(setup, GGUF, NAME.format(quant), size, sha, "Téléchargement du modèle")
    options = {}
    if spec["images"]:
        options |= {"--vision": str(_model_file(setup, EXTRA, *READER, "Lecteur d'images")), "--vision-mode": "demand"}
    if pc.card >= DRAFT_FROM:
        options["--dmtp5"] = str(_model_file(setup, EXTRA, *DRAFTER, "Modèle d'appoint"))
    setup.event("step", title="Derniers réglages")
    words = ANTCHONK / "tokenizer"                    # le même pour toutes les versions ; ce fichier est écrit en dernier
    if not (words / "chat_template.jinja").is_file():
        script = str(rtx / "tokenizer_from_gguf.py")
        if subprocess.call([sys.executable, "-X", "utf8", "-I", "-B", script, str(model), str(words)], stdin=subprocess.DEVNULL):
            setup.fail("Le vocabulaire du modèle n'a pas pu être lu.", "Le détail est dans le journal d'installation.")
    shutil.copyfile(LEARNED, PROFILE)
    name = f"nemochonk-{quant.lower()}"
    config = ANTCHONK / f"{name}.json"
    before = core.read_json(config, {})
    chosen = {k: before[k] for k, *_ in core.read_json(core.WEB / "engine.json") if k in before}      # dans Réglages, Moteur : gardé
    core.write_json(config, {**run_config(name, rtx, libs, model, options, spec["context"] or CONTEXT, experts, pc), **chosen})
    setup.event("done", run_config=str(config))


# ------------------------------------------------------------------------------------------------ vitesse

def others_rest() -> None:
    """Windows sort de la mémoire vive les pages des autres programmes, sauf celui dont la fenêtre est devant. Ils les retrouvent en y revenant."""
    import ctypes
    import psutil
    kernel, user, me, front = ctypes.windll.kernel32, ctypes.windll.user32, psutil.Process(), ctypes.c_ulong()
    kernel.OpenProcess.restype = user.GetForegroundWindow.restype = ctypes.c_void_p
    user.GetWindowThreadProcessId(ctypes.c_void_p(user.GetForegroundWindow()), ctypes.byref(front))
    spared = {me.pid, *(p.pid for p in me.parents()), *(c.pid for c in me.children(recursive=True))}      # ni EloBot, ni son moteur
    with suppress(psutil.Error):                      # ni le programme que la personne a sous les yeux : lui et ceux du même nom qu'il a lancés
        app = psutil.Process(front.value) if front.value else None
        while app and app.parent() and app.parent().name() == app.name():
            app = app.parent()
        spared |= {app.pid, *(c.pid for c in app.children(recursive=True) if c.name() == app.name())} if app else set()
    for pid in psutil.pids():
        handle = pid not in spared and kernel.OpenProcess(0x1100, False, pid)      # droit de régler sa mémoire ; Windows le refuse pour ses propres programmes
        if handle:
            ctypes.windll.psapi.EmptyWorkingSet(ctypes.c_void_p(handle))
            kernel.CloseHandle(ctypes.c_void_p(handle))


def keep_room(working) -> None:
    """Tant que le serveur tourne. `working()` : le modèle est en train de répondre. Quand la mémoire libre approche du seuil où le moteur
    rendrait des parties du modèle, ce sont les autres programmes qui font place, au plus une fois toutes les cinq minutes : c'est ce que
    Windows ferait sans la garde du moteur."""
    import psutil
    while True:
        time.sleep(1)
        if working() and psutil.virtual_memory().available < LOW:
            others_rest()
            print("[elobot] mémoire juste : les programmes à l'arrière-plan font place au modèle", flush=True)
            time.sleep(300)


def uses(trace: Path) -> tuple[list[int], int]:
    """(le nombre de fois où chaque expert a servi, le nombre de tokens), d'après ce que le moteur note avec NCX_ROUTE_TRACE :
    pour chaque couche de chaque passe, trois int32 (couche, tokens, position), puis les dix experts de chaque token en uint16."""
    data, count, tokens, at = trace.read_bytes(), [0] * (LAYERS * EXPERTS), 0, 0
    while at + 12 <= len(data):
        layer, n, _position = struct.unpack_from("<3i", data, at)
        if not (0 <= layer < LAYERS and n > 0 and at + 12 + 2 * TAKEN * n <= len(data)):
            break                                     # la fin d'une trace coupée
        for expert in struct.unpack_from(f"<{TAKEN * n}H", data, at + 12):
            count[layer * EXPERTS + expert % EXPERTS] += 1
        tokens += n if layer == 0 else 0
        at += 12 + 2 * TAKEN * n
    return count, tokens


def write_profile(count: list[int], tokens: int, engine: Path, out: Path) -> None:
    """Le profil d'usage, au format du moteur : « C2PR », le nombre de couches et d'experts, puis les usages par token de chaque expert."""
    theirs = engine.read_bytes()
    if theirs[:4] != b"C2PR" or len(theirs) < 12 + 4 * LAYERS * EXPERTS or struct.unpack_from("<2i", theirs, 4)[1] != EXPERTS:
        raise core.EloError(f"Le profil d'usage du moteur n'a plus le format attendu : {engine}")
    prior = array("f")
    prior.frombytes(theirs[12:12 + 4 * LAYERS * EXPERTS])
    mixed = array("f", (OURS * n / tokens + (1 - OURS) * p for n, p in zip(count, prior)))
    out.write_bytes(b"C2PR" + struct.pack("<2i", LAYERS, EXPERTS) + mixed.tobytes())


def learn(model: dict, each=None) -> int:
    """Refait le profil d'EloBot : le modèle écrit sur questions.txt pendant que le moteur note les experts qu'il prend.
    Le serveur doit être arrêté, et l'est de nouveau à la fin. Rend le nombre de tokens notés."""
    cfg = core.read_json(Path(model["config"]))
    asks = [q for q in QUESTIONS.read_text(encoding="utf-8").splitlines() if q.strip()]
    trace, config = ANTCHONK / "apprend.trace", ANTCHONK / "apprend.json"
    core.write_json(config, {**cfg, "env": {**cfg["env"], "NCX_ROUTE_TRACE": str(trace)}})
    try:
        core.wait_ready(core.start_server({**model, "config": str(config)}))
        for i, ask in enumerate(asks):                # une fois sur deux en réfléchissant : les deux façons d'écrire
            if each:
                each(i + 1, len(asks))
            for _ in core.stream_chat([{"role": "user", "content": ask}], effort=("none", "high")[i % 2], max_tokens=300):
                pass
            if not (trace.is_file() and trace.stat().st_size):
                raise core.EloError("Le moteur ne note rien sur ce PC : tout le modèle y tient sur la carte, et le profil d'usage ne lui sert pas.")
    finally:
        core.stop_server()                            # le moteur finit d'écrire sa trace en s'arrêtant
        count, tokens = uses(trace) if trace.is_file() else ([], 0)
        for f in ANTCHONK.glob("apprend.*"):
            f.unlink()
    if tokens < 1000:
        raise core.EloError("Le moteur n'a presque rien noté : le profil d'usage reste celui d'avant.")
    write_profile(count, tokens, Path(cfg["exe"]).parents[1] / "experts.profile", LEARNED)
    shutil.copyfile(LEARNED, PROFILE)
    return tokens


# ------------------------------------------------------------------------------------------------ suppression

def removal(model: dict, confirm: bool) -> dict:
    """La même réponse que l'outil des autres moteurs. Avec le dernier modèle part tout ce qu'EloBot avait installé pour Antchonk."""
    remove, failed = [ANTCHONK], []
    if len(core._antchonk_models()) > 1:
        remove = [*ANTCHONK.glob(model["id"] + ".*"), *(ANTCHONK / "models").glob(NAME.format(model["quant"]) + "*")]
    for p in remove if confirm else ():
        try:
            shutil.rmtree(p) if p.is_dir() else p.unlink()
        except OSError as e:
            failed.append(f"{p.name} : {e}")
    return {"plan": {"remove": [{"path": str(p)} for p in remove]}, "failed": failed}


if __name__ == "__main__":
    install(core.read_json(Path(sys.argv[1])))
