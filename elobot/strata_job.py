"""Installe un modèle du moteur Strata, avec le Python et le code de Strata lui-même (lancé par catalog.py).

    python strata_job.py DOSSIER_DE_STRATA SPEC.json

C'est le travail de `strata launch` sans l'écran et sans le démarrage : le moteur s'il manque, le modèle, ses réglages.
Écrit une ligne JSON par événement ; la dernière est {"event": "done", "config": …} ou {"event": "error", "message": …}.
"""
import json
import sys

if sys.platform == "win32":
    sys.modules["_wmi"] = None                         # comme strata.py : évite un plantage de Python 3.12 sous Windows

root, spec_path = sys.argv[1], sys.argv[2]
sys.path.insert(0, root)
out, sys.stdout = sys.stdout, sys.stderr              # les modules de Strata écrivent parfois : pas dans les événements


def say(**event) -> None:
    out.write(json.dumps(event, ensure_ascii=False) + "\n")
    out.flush()


def main() -> int:
    from strata_cli.launch import settings as S
    from strata_cli.launch.catalog import Catalog
    from strata_cli.launch.cmd import apply_defaults
    from strata_cli.launch.runner import LaunchError, Runner
    with open(spec_path, encoding="utf-8") as f:
        spec = json.load(f)
    catalog = Catalog()
    s = S.LaunchSettings(family=spec["family"].removeprefix("strata/"), model=spec["model"], context=spec.get("context"),
                         vision=None if spec.get("images") else "off", tune="skip")
    s, notes = apply_defaults(s, catalog)
    errors = [n for n in notes if n.level == "error"]
    if errors:
        say(event="error", message=errors[0].line())
        return 1
    s.name = f"{s.model} {S.context_label(s.context)}"
    # sans moteur pour cette carte, on s'arrête avant de télécharger le modèle : la question reçoit « non »
    runner = Runner(s, catalog=catalog, confirm=lambda _title, _text: False,
                    emit=lambda e: say(event="step", stage=e.stage, text=e.text, pct=e.pct, level=e.level))
    try:
        result = runner.run(start=False)
    except LaunchError as e:
        say(event="error", message=f"{e.text} {e.next}".strip())
        return 1
    if result.engine_problem:
        say(event="error", message=result.engine_problem)
        return 1
    say(event="done", config=result.config)
    return 0


if __name__ == "__main__":
    sys.exit(main())
