# Contribuer

## Préparer le projet

```
git clone https://github.com/MichelEloka/EloBot.git
cd EloBot
./install.sh --no-code          (.\install.cmd --no-code sous Windows)
```

Aucune carte graphique n'est nécessaire pour travailler sur EloBot : les tests utilisent un faux serveur. Le code est expliqué dans
[l'architecture](docs/architecture.md).

## Lancer les tests

```sh
PolyStrata/terminal/.venv/bin/python -X utf8 -m unittest discover -t . -s tests
```

Sous Windows : `PolyStrata\terminal\.venv\Scripts\python.exe` avec les mêmes options. Ils durent une dizaine de secondes. Ceux d'EloBot Code sont
sautés tant qu'il n'est pas installé (`elobot code install`).

## Branches

| Branche | Rôle |
|---|---|
| `main` | toujours utilisable. On n'y écrit pas directement |
| `ajout/…` | une nouveauté, par exemple `ajout/harness-aider` |
| `correction/…` | un bug, par exemple `correction/port-occupe` |
| `doc/…` | la documentation seule |

Chaque branche part de `main` et y revient par une pull request, une fois les tests verts sur Windows, Linux et macOS. Elle est ensuite supprimée.

## Commits

- Un commit, un sujet.
- Un titre court, en français, qui commence par un verbe : « Corrige la liste des modèles sous Linux ».
- Si le pourquoi ne se devine pas, une ou deux phrases en dessous.

## Versions

Les numéros suivent [SemVer](https://semver.org/lang/fr/). Pour publier :

1. Dans une branche, change `__version__` dans `elobot/__init__.py` et ajoute la version en haut de `CHANGELOG.md`. Un test vérifie que les deux
   se correspondent.
2. Fusionne dans `main`.
3. Publie la version, avec le même numéro précédé de `v` :

   ```
   gh release create v1.1.0 --target main --title "EloBot 1.1.0" --notes "Ce qui change"
   ```

GitHub fabrique alors EloBot Code pour Windows, Linux et macOS et l'ajoute à la version, en cinq minutes environ. L'installeur l'y trouve tout seul.

## Changer de version d'OpenCode ou d'un moteur

- **OpenCode** : `VERSION` et `COMMIT` dans `code/build.py`, `VERSION` et `SHA256` dans `code/web.py`. Lance ensuite `python code/build.py` : il
  s'arrête à chaque changement qui ne s'applique plus.
- **PolyStrata** : `TAG` dans `install.sh` et `install.cmd`.
- **Antchonk** : `VERSION` et `ZIP` dans `elobot/antchonk.py`. Compare aussi `SIZES`, `CUDA` et `run_config` avec son dossier `rtx`. Pour
  essayer, renomme un éventuel dossier `Antchonk` placé dans EloBot ou à côté et retire `ELOBOT_ANTCHONK` (sinon c'est lui qui sert), arrête
  EloBot, puis réinstalle le modèle : l'ancien moteur est remplacé. Le profil d'usage livré avec EloBot, `elobot/mistral.profile`, se refait
  avec `elobot tune mistral --base` : le modèle écrit sur `elobot/questions.txt`. Deux profils appris de la même façon peuvent différer de 10 %
  en vitesse : ne garde le nouveau que s'il gagne sur plusieurs mesures alternées avec l'ancien. Pour revenir à l'ancien :
  `git restore elobot/mistral.profile`, puis `elobot config mistral -c 256k`, qui le redonne au moteur. Si la commande est coupée en route,
  `elobot stop` arrête le serveur qu'elle avait lancé.

## Signaler un problème

Ouvre une [issue](https://github.com/MichelEloka/EloBot/issues) avec ton système, le résultat de `elobot doctor`, ce que tu as fait et ce que tu
as vu. Relis `elobot logs` avant de le joindre.
