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

Trois variables d'environnement changent les dossiers :

| Variable | Rôle |
|---|---|
| `ELOBOT_ENGINE` | le dossier d'un PolyStrata déjà installé. Un dossier `PolyStrata` placé à côté d'`EloBot` est trouvé sans elle |
| `ELOBOT_ANTCHONK` | le dossier d'un [Antchonk](https://github.com/Makdok/antchonk) déjà installé, trouvé sans elle s'il est à côté d'`EloBot` |
| `ELOBOT_DATA` | où ranger les discussions, les réglages et Antchonk, au lieu de `EloBot/data` |

Pour les garder, écris-les dans les variables de ton compte sous Windows, ou dans `~/.bashrc` ou `~/.zshrc` ailleurs.

## Le premier modèle

`elobot install` ouvre la liste. Chaque version dit si elle tient dans la mémoire de ton PC. Pour installer directement :

```
elobot install qwen4-gsq IQ3_XXS --context 131072
```

L'installation continue si tu fermes EloBot, et reprend où elle en était si elle est coupée. Sur Mac, le moteur est compilé pendant la
première installation : compte jusqu'à 15 minutes de plus.

### Mistral 5 Nano

```
elobot install nemochonk
```

Le moteur dépend du PC :

| PC | Moteur |
|---|---|
| Windows, carte RTX 30, 40 ou 50 de 8 Go ou plus, 32 Go de mémoire vive | [Antchonk](https://github.com/Makdok/antchonk), fait pour ce modèle |
| Windows, autre carte | Strata, s'il est installé |
| Linux | PolyStrata, en versions plus grosses : 53 Go ou plus, avec environ 57 Go de mémoire vive |
| Mac | pas proposé |

EloBot télécharge Antchonk avec le modèle, ainsi que trois bibliothèques de NVIDIA (557 Mo) qui gardent leur propre licence, et contrôle chaque
fichier. Un fichier du modèle déjà présent dans Strata ou dans un autre Antchonk est partagé, sans copie, s'il est sur le même disque. Antchonk
est un projet indépendant, d'un seul auteur, sans lien avec l'équipe de Strata. Il ne lit que les noms de dossier écrits avec les lettres de la
langue de Windows.

## Mettre à jour

Dans le dossier `EloBot` :

```
git pull
.\install.cmd          (ou ./install.sh)
elobot restart
```

L'installeur remplace EloBot Code si la version a changé, et laisse le moteur où il en est. `elobot update` met à jour le moteur, vers sa dernière
version : elle peut être plus récente que celle essayée avec EloBot. Quand une version d'EloBot change celle d'Antchonk, arrête EloBot
(`elobot stop`) et relance `elobot install nemochonk` : seul le moteur est téléchargé.

## Désinstaller

1. `elobot stop`, puis `elobot code service stop`.
2. `.\install.cmd --uninstall` (ou `./install.sh --uninstall`).
3. Supprime le dossier `EloBot`. Il contient aussi le moteur, les modèles (`PolyStrata-data`), et le dossier `data` : tes discussions, Antchonk et ses modèles.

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

**Mistral 5 Nano ne démarre pas.** Le programme d'Antchonk n'est pas signé : si le Contrôle intelligent des applications de Windows est actif, il le
bloque. Regarde aussi `elobot logs` : il faut presque toute la mémoire d'un PC de 32 Go, donc ferme le navigateur et les jeux.

**Le port 8081 est déjà pris.** Choisis-en un autre avec la variable `ELOBOT_PORT`.

**EloBot Code ne s'installe pas.** Le reste d'EloBot marche sans lui. Installe Node.js, puis lance `elobot code install --build`.
Son programme n'est pas signé : le Contrôle intelligent des applications de Windows peut le bloquer.
