<p align="center"><img src="assets/logo.png" width="140" alt="Logo d'EloBot : un petit robot qui fait un clin d'œil"></p>

# EloBot

Ton modèle d'IA, sur ton PC. Une page de discussion, une interface de terminal, un harness pour coder, l'installation des
modèles et le branchement sur les autres assistants de code, au-dessus de deux moteurs : [PolyStrata](https://github.com/simplexai-labs/PolyStrata) et le Strata
installé sur le PC.

Le modèle, les discussions et les réglages restent sur le PC. Rien ne part sur Internet, sauf si tu donnes au modèle un outil qui
s'en sert.

## Commencer

```
elobot                     l'interface complète, dans le terminal
elobot web                 la page de discussion, dans le navigateur
elobot code                EloBot Code, le harness, dans le dossier courant
elobot "ta question"       une réponse directe
elobot stop                arrêter et rendre la mémoire de la carte graphique
elobot help                toutes les commandes
```

**`Ctrl+K` ouvre le menu de toutes les fonctions**, sur la page web comme dans le terminal. Tape un mot pour trouver une fonction,
une discussion ou un modèle.

Dans le terminal, `F1` à `F4` passent de Discuter à Modèles, Moniteur et Harness, et `F5` ouvre EloBot Code. `Ctrl+Q` quitte, et demande si le modèle doit
continuer à tourner.

La page web et le terminal partagent les mêmes discussions.

## Modèles

| Commande | Effet |
|---|---|
| `elobot models` | les modèles installés |
| `elobot use NOM` | charger un autre modèle |
| `elobot install` | parcourir les 34 familles et installer |
| `elobot install qwen4-gsq IQ3_XXS --context 131072` | installer directement |
| `elobot install C:\chemin\modele.gguf` | utiliser un fichier déjà sur le PC |
| `elobot config NOM --context 128k` | changer le contexte, sans rien retélécharger |
| `elobot remove NOM` | supprimer un modèle et ses fichiers |

La liste dit si chaque version tient dans la mémoire du PC. Une installation continue si on ferme EloBot, et reprend où elle en
était si elle est coupée. Trois familles (GLM, DeepSeek V4 et Qwen3-Next) ont un moteur qui n'existe que sous Linux.

Les modèles que seul Strata propose passent par le Strata du PC : ils y apparaissent aussi, et les supprimer ici les supprime
là-bas. Passer d'un moteur à l'autre redémarre le serveur, en une vingtaine de secondes.

### Vitesse de Qwen4 35B sur ce PC

RTX 5070 Laptop 8 Go, Core Ultra 9 275HX, 32 Go de RAM, contexte 256K. Moyenne de 6 questions, 3 fois chacune.

| Version | Écriture |
|---|---|
| Q3_K | 92 tokens/s |
| Q3_K avec le brouillon DFlash2 | 102 tokens/s |
| IQ3_XXS | 99 tokens/s |
| **IQ3_XXS avec le brouillon DFlash2** (réglage actuel) | **109 tokens/s** |

La vitesse dépend du texte : plus haute pour du code, plus basse pour un récit. Avec 211 000 tokens déjà en mémoire, elle est de
71 tokens/s.

## EloBot Code, le harness d'EloBot

Il lit ton projet, écrit le code, lance les commandes et corrige ses erreurs, avec le modèle de ton PC.

| Commande | Effet |
|---|---|
| `elobot code` | l'ouvrir dans le dossier courant (ou `elobot code DOSSIER`) |
| `elobot code web` | l'ouvrir dans le navigateur, avec les mêmes sessions |
| `elobot code -c` | reprendre la dernière session |
| `elobot code run "travail"` | lui donner un travail sans ouvrir l'interface |
| `elobot code mcp add` | lui ajouter un outil (serveur MCP) |
| `elobot code service stop` | arrêter son service en arrière-plan |
| `elobot code --help` | tout le reste : sessions, plugins, statistiques, éditeurs (ACP), autres machines |

Dedans : `Ctrl+P` montre toutes les actions, `/` les commandes, `@` ajoute un fichier, `Maj+Tab` change d'agent (Build écrit le code,
Plan prépare sans rien modifier), `/undo` annule le dernier message et ses modifications.

**Il modifie les fichiers et lance des commandes sans demander**, comme OpenCode. Pour qu'il demande avant, écris ceci dans
`data/code/config/elobot.json` (pour tous tes projets) ou dans `elobot.json` à la racine d'un projet :

```json
{ "permissions": [
  { "action": "edit", "resource": "*", "effect": "ask" },
  { "action": "shell", "resource": "*", "effect": "ask" }
] }
```

EloBot Code est une copie modifiée d'[OpenCode](https://github.com/anomalyco/opencode) 2.6.7 (licence MIT) : même interface, mêmes
outils, mêmes plugins, plus le français, le modèle d'EloBot trouvé tout seul, le thème bleu et le robot. Il n'est ni fait ni
soutenu par l'équipe d'OpenCode. Il lit aussi les fichiers `opencode.json`, `AGENTS.md` et `.opencode/` d'un projet. Ses sessions
et ses réglages sont dans `data/code/`, séparés d'un OpenCode déjà installé.

Ce qui n'est pas copié : les services en ligne d'OpenCode (Go, Console), son application de bureau, et ses mises à jour
automatiques. Les modèles en ligne restent possibles avec `/connect`.

## Brancher un autre harness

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

L'outil s'ouvre dans le dossier courant. Ses réglages habituels ne changent pas : ceux d'EloBot sont à part, dans
`data/harness/`. `elobot connect` complète le fichier de l'outil, après te l'avoir montré, et garde l'ancien à côté.

Pour tout autre outil, `elobot connect` donne l'adresse, la clé et le nom du modèle. Le serveur parle les trois formats courants :

- OpenAI Chat Completions : `http://127.0.0.1:8081/v1`
- OpenAI Responses : `http://127.0.0.1:8081/v1`
- Anthropic Messages : `http://127.0.0.1:8081`

## Réglages

| Commande | Effet |
|---|---|
| `elobot doctor` | vérifier la carte, la mémoire, le disque et les modèles |
| `elobot benchmark` | mesurer la vitesse |
| `elobot tune` | chercher des réglages plus rapides, en 20 minutes environ |
| `elobot unload` | rendre la mémoire de la carte sans arrêter le serveur |
| `elobot access on` | utiliser EloBot depuis un téléphone sur le même Wi-Fi, avec une clé |
| `elobot tools add NOM ADRESSE` | donner un outil (serveur MCP) au modèle |
| `elobot update` | mettre le moteur à jour |
| `elobot engine …`, `elobot strata …` | toutes les commandes des deux moteurs |

Le modèle se sert des outils sans demander : n'ajoute que ceux en qui tu as confiance.

## Où sont les choses

| Dossier | Contenu |
|---|---|
| `elobot/` | le programme (Python) |
| `web/` | la page de discussion |
| `code/` | EloBot Code : nos changements (`changes/`), et les scripts qui refont le programme (`build.py`) et sa page web (`web.py`) |
| `assets/` | le logo (SVG, PNG, icône Windows) |
| `data/` | tes discussions, tes réglages, les journaux. Jamais envoyé sur Git |
| `../PolyStrata/` | le moteur. EloBot ne modifie pas ses fichiers, pour que ses mises à jour continuent de marcher |

Si le moteur est ailleurs, indique son dossier dans la variable `ELOBOT_ENGINE`.

## Licence

MIT, voir [LICENSE](LICENSE). Le moteur PolyStrata est aussi sous licence MIT, comme OpenCode, dont vient EloBot Code
([licence](code/LICENSE-OpenCode)). Strata est un programme à part, avec ses propres
conditions : EloBot le lance s'il est installé, sans contenir son code. La page utilise KaTeX (MIT) pour les formules et la
police Outfit (OFL).
