# EloBot Code et les autres harness

Un harness est un assistant de code : il lit ton projet, écrit dans les fichiers et lance des commandes, avec un modèle derrière.
EloBot a le sien, et sait aussi en ouvrir d'autres.

## EloBot Code

| Commande | Effet |
|---|---|
| `elobot code` | l'ouvrir dans le dossier courant (ou `elobot code DOSSIER`) |
| `elobot code web` | l'ouvrir dans le navigateur, avec les mêmes sessions |
| `elobot code -c` | reprendre la dernière session |
| `elobot code run "travail"` | lui donner un travail sans ouvrir l'interface |
| `elobot code mcp add` | lui ajouter un outil (serveur MCP) |
| `elobot code service stop` | arrêter son service, qui reste sinon ouvert en arrière-plan |
| `elobot code install` | l'installer, ou le remplacer par celui de ta version d'EloBot |
| `elobot code --help` | tout le reste |

Dedans :

| Touche | Effet |
|---|---|
| `Ctrl+P` | toutes les actions |
| `Maj+Tab` | changer d'agent : Build écrit le code, Plan prépare sans rien modifier |
| `/` | les commandes ; `/undo` annule le dernier message et ses modifications |
| `@` | ajouter un fichier à la question |

### Lui faire demander avant d'agir

Écris ceci dans `data/code/config/elobot.json` pour tous tes projets, ou dans un fichier `elobot.json` à la racine d'un seul :

```json
{ "permissions": [
  { "action": "edit", "resource": "*", "effect": "ask" },
  { "action": "shell", "resource": "*", "effect": "ask" }
] }
```

### Ce qui change par rapport à OpenCode

EloBot Code est OpenCode 2.6.7 : même interface, mêmes outils, mêmes plugins. En plus : le français, le modèle d'EloBot trouvé tout seul, le
thème bleu et le robot. Il lit aussi les fichiers `opencode.json`, `AGENTS.md` et `.opencode/` d'un projet. Ses sessions sont dans `data/code/`,
séparées d'un OpenCode déjà installé.

Ne sont pas repris : les services en ligne d'OpenCode (Go, Console), son application de bureau et ses mises à jour automatiques. Les modèles en
ligne restent possibles avec `/connect`.

## Les autres

| Outil | Commande |
|---|---|
| Claude Code | `elobot code claude` |
| Codex | `elobot code codex` |
| Copilot CLI | `elobot code copilot` |
| Copilot dans VS Code | `elobot connect vscode`, puis choisir EloBot dans le menu des modèles du chat |
| OpenCode | `elobot code opencode` |
| Qwen Code | `elobot code qwen` |
| Cline | `elobot code cline` |
| Pi, Oh My Pi, Hermes Agent, OpenClaw | `elobot connect pi` (ou `omp`, `hermes`, `openclaw`) |

`elobot harness` dit lesquels sont installés. `elobot code` les ouvre dans le dossier courant avec des réglages à part, dans `data/harness/` : leur
configuration habituelle ne change pas. `elobot connect` complète le fichier de l'outil, après te l'avoir montré, et garde l'ancien à côté.

Pour tout autre outil, `elobot connect` donne l'adresse, la clé et le nom du modèle.
