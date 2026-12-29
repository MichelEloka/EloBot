#!/bin/sh
# Installe EloBot sous Linux et macOS : le moteur PolyStrata (version essayée avec EloBot), la commande elobot, EloBot Code.
# Options, passées à install.py : --no-code  --no-path  --build  --uninstall
TAG=v0.2.20-poly.18
app=$(cd "$(dirname "$0")" && pwd -P) || exit 1
stop() { echo "$1" >&2; exit 1; }

if [ "$(uname -s)" = Darwin ]; then
  [ "$(uname -m)" = arm64 ] || stop "EloBot a besoin d'un Mac à puce Apple (M1 ou plus récente)."
  xcode-select -p >/dev/null 2>&1 || stop "Il manque les outils d'Apple. Lance : xcode-select --install   puis relance ./install.sh"
fi

engine=$ELOBOT_ENGINE
if [ -z "$engine" ]; then
  engine=$app/PolyStrata
  [ -f "$engine/terminal/setup.py" ] || [ ! -f "$app/../PolyStrata/terminal/setup.py" ] || engine=$app/../PolyStrata
fi

if [ ! -f "$engine/terminal/setup.py" ]; then
  command -v git >/dev/null 2>&1 || stop "Git est introuvable. Installe-le (Ubuntu, Debian : sudo apt install git), puis relance ./install.sh"
  printf '\n[1/2] Le moteur PolyStrata %s\n' "$TAG"
  git -c advice.detachedHead=false clone --depth 1 --branch "$TAG" https://github.com/simplexai-labs/PolyStrata.git "$engine" ||
    stop "Le moteur n'a pas pu être téléchargé. Vérifie ta connexion, puis relance ./install.sh"
fi

py=$engine/terminal/.venv/bin/python
if [ ! -x "$py" ]; then
  printf "\nPython, puis l'examen de ce PC par PolyStrata :\n"
  sh "$engine/setup.sh" --check </dev/null
  [ -x "$py" ] || stop "Le Python du moteur n'a pas pu être préparé : regarde les messages au-dessus."
fi

printf '\n[2/2] EloBot\n'
PYTHONUTF8=1 exec "$py" "$app/install.py" "$@"
