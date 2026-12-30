# Architecture

Pour comprendre le code, le modifier ou en reprendre un morceau.

## Vue d'ensemble

```mermaid
flowchart TB
  T["Terminal<br>elobot/tui.py"] --> S
  W["Navigateur<br>web/"] --> S
  C["EloBot Code<br>code/"] --> S
  H["Autres harness<br>Claude Code, Codex…"] --> S
  S["Serveur local, port 8081<br>elobot/serve.py"] --> E["Moteur<br>PolyStrata, Antchonk ou Strata"]
```

Tout passe par un seul serveur, sur le PC. `elobot/serve.py` prolonge la classe du serveur de PolyStrata : les API OpenAI et Anthropic restent
celles du moteur, et EloBot ajoute sa page et ses propres routes sous `/elobot/`.

## Les dossiers

| Dossier ou fichier | Contenu |
|---|---|
| `install.cmd`, `install.sh`, `install.py` | l'installation ; la partie commune est en Python |
| `bin/` | la commande `elobot` de chaque système |
| `elobot/__main__.py` | les commandes |
| `elobot/core.py` | ce que tout le monde partage : dossiers, serveur, modèles installés, discussions |
| `elobot/serve.py` | le serveur |
| `elobot/catalog.py` | la liste des modèles et leur installation ; `strata_job.py` pour ceux de Strata |
| `elobot/antchonk.py` | le moteur de Mistral 5 Nano : où il marche, son installation, ses réglages, son profil d'usage (`mistral.profile`, appris sur `questions.txt`) |
| `elobot/harness.py` | les réglages donnés à chaque harness |
| `elobot/tui.py`, `mascot.py`, `logo.py` | l'interface de terminal, faite avec [Textual](https://textual.textualize.io), et son robot |
| `elobot/checks.py` | `elobot doctor` |
| `web/` | la page : HTML, CSS et JavaScript sans bibliothèque à compiler |
| `code/` | EloBot Code : nos changements à OpenCode, et ce qui le fabrique |
| `tests/` | les tests, avec un faux serveur |
| `data/` | créé à l'usage : discussions, réglages, journaux, et Antchonk avec ses modèles. Jamais dans Git |

## Les moteurs

| Moteur | Il sert | Où EloBot le trouve |
|---|---|---|
| PolyStrata | presque tous les modèles | `PolyStrata`, dans EloBot ou à côté |
| Antchonk | Mistral 5 Nano, sous Windows avec une carte RTX 30, 40 ou 50 de 8 Go ou plus | `data/antchonk`, installé avec le modèle |
| Strata | les modèles que les autres n'ont pas | `%LOCALAPPDATA%\Strata`, si la personne l'a installé |

`core.root()` donne le dossier de chacun. Leurs serveurs ont le même code d'origine, et `elobot/serve.py` les prolonge de la même façon. Leurs
paquets Python portent les mêmes noms : un programme n'en charge jamais qu'un, choisi par la variable `ELOBOT_RUN_ENGINE`.

## Les règles

- **Les moteurs ne sont jamais modifiés.** EloBot les lance et lit leurs tables ; leurs mises à jour continuent donc de marcher.
- **Rien ne sort du PC**, sauf ce que la personne demande : un modèle à télécharger, un outil, un fournisseur en ligne.
- **La configuration des autres programmes ne change pas.** Les harness reçoivent des réglages à part, dans `data/harness/`. `elobot connect`, qui
  complète un vrai fichier, le montre d'abord et garde l'ancien.
- **Les textes sont en français, et simples.** Le code et ses commentaires aussi.

## EloBot Code

Le dépôt ne contient pas OpenCode, seulement ce qui le transforme :

| Fichier | Rôle |
|---|---|
| `code/get.py` | télécharge le programme de cette version d'EloBot, sinon le fabrique |
| `code/build.py` | prend les sources d'OpenCode 2.6.7, applique les changements et compile avec Bun |
| `code/web.py` | prend la page web du programme officiel et l'habille |
| `code/changes/p1.py` à `p4.py` | les changements du code : fournisseur EloBot, dossiers, logo, textes à part |
| `code/changes/french.txt` | la traduction, une phrase par ligne : `anglais => français` |
| `code/changes/texts.mjs` | trouve les phrases dans le code et les remplace |

Chaque changement vérifie que le texte remplacé existe bien une seule fois. Si une nouvelle version d'OpenCode déplace quelque chose, la
fabrication s'arrête en disant où, au lieu de produire un programme faux.

## Reprendre un morceau

- **Ajouter un harness** : une fonction qui rend `(commande, environnement)` et une ligne dans `APPS`, dans `elobot/harness.py`.
- **Ajouter une commande** : une fonction `cmd_…` et une ligne dans `COMMANDS`, dans `elobot/__main__.py`.
- **Ajouter une fonction au menu `Ctrl+K`** : une ligne dans `web/features.json`, lue par le terminal et par la page.
- **Utiliser le serveur seul** : `elobot start`, puis n'importe quel client OpenAI ou Anthropic sur le port 8081.
