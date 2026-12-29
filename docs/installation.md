# Installation

## Ce que fait l'installeur

`install.cmd` (Windows) et `install.sh` (Linux, macOS) font les mêmes étapes :

1. télécharger PolyStrata, à la version essayée avec cette version d'EloBot, dans `EloBot/PolyStrata` ;
2. préparer un Python à part pour le moteur, dans `PolyStrata/terminal/.venv`, et installer Python s'il manque. Sous Linux, ton mot de passe
   peut être demandé à ce moment-là ;
3. rendre la commande `elobot` disponible : par le PATH de ton compte sous Windows, par un lien dans `~/.local/bin` ailleurs ;
4. installer EloBot Code. S'il existe tout prêt pour ton système, il est téléchargé ; sinon il est fabriqué sur place, et il faut alors
   [Node.js](https://nodejs.org).

Tu peux relancer l'installeur autant de fois que tu veux : ce qui est déjà fait est gardé.

PolyStrata examine le PC à l'étape 2. S'il écrit `no NVIDIA GPU found` ou `Setup stopped`, l'installation d'EloBot continue quand même, mais il
faudra régler ce point avant d'installer un modèle.

## Options

| Option | Effet |
|---|---|
| `--no-code` | sans EloBot Code ; tu pourras l'ajouter avec `elobot code install` |
| `--build` | fabriquer EloBot Code au lieu de le télécharger (il faut Node.js) |
| `--no-path` | ne pas rendre la commande `elobot` disponible partout |
| `--uninstall` | retirer la commande ; les fichiers restent |

Deux variables d'environnement changent les dossiers :

| Variable | Rôle |
|---|---|
| `ELOBOT_ENGINE` | le dossier d'un PolyStrata déjà installé. Un dossier `PolyStrata` placé à côté d'`EloBot` est trouvé sans elle |
| `ELOBOT_DATA` | où ranger les discussions et les réglages, au lieu de `EloBot/data` |

Pour les garder, écris-les dans les variables de ton compte sous Windows, ou dans `~/.bashrc` ou `~/.zshrc` ailleurs.

## Le premier modèle

`elobot install` ouvre la liste. Chaque version dit si elle tient dans la mémoire de ton PC. Pour installer directement :

```
elobot install qwen4-gsq IQ3_XXS --context 131072
```

L'installation continue si tu fermes EloBot, et reprend où elle en était si elle est coupée. Sur Mac, le moteur est compilé pendant la
première installation : compte jusqu'à 15 minutes de plus.

## Mettre à jour

Dans le dossier `EloBot` :

```
git pull
.\install.cmd          (ou ./install.sh)
elobot restart
```

L'installeur remplace EloBot Code si la version a changé, et laisse le moteur où il en est. `elobot update` met à jour le moteur, vers sa dernière
version : elle peut être plus récente que celle essayée avec EloBot.

## Désinstaller

1. `elobot stop`, puis `elobot code service stop`.
2. `.\install.cmd --uninstall` (ou `./install.sh --uninstall`).
3. Supprime le dossier `EloBot`. Il contient aussi le moteur, les modèles (`PolyStrata-data`), et tes discussions (`data`).

## Problèmes courants

**`elobot` n'est pas reconnu.** Ouvre un nouveau terminal. Sous Linux et macOS, vérifie que `~/.local/bin` est dans ton PATH :

```sh
export PATH="$HOME/.local/bin:$PATH"
```

**Aucune carte NVIDIA ne répond.** Installe ou mets à jour le [pilote NVIDIA](https://www.nvidia.com/drivers) (version 580 ou plus récente), puis
redémarre le PC. La commande `nvidia-smi` doit afficher ta carte. Avec une carte AMD, vois
[la page de PolyStrata](https://github.com/simplexai-labs/PolyStrata/blob/main/docs/AMD_HIP.md).

**Le modèle est lent.** Lance `elobot doctor` : un PC portable sur batterie, une carte trop chaude ou une mémoire pleine se voient tout de suite.
Ensuite, vois [Aller plus vite](vitesse.md).

**Le port 8081 est déjà pris.** Choisis-en un autre avec la variable `ELOBOT_PORT`.

**EloBot Code ne s'installe pas.** Le reste d'EloBot marche sans lui. Installe Node.js, puis lance `elobot code install --build`.
