<p align="center"><img src="assets/logo.png" width="120" alt="Logo d'EloBot : un petit robot qui fait un clin d'œil"></p>

<h1 align="center">EloBot</h1>

<p align="center">Ton modèle d'IA, sur ton PC : pour discuter, et pour coder.<br>
Windows, Linux et macOS · <a href="README.en.md">English</a></p>

![L'interface de terminal d'EloBot](docs/images/terminal.png)

EloBot fait tourner de gros modèles de langage sur un PC ordinaire. Il réunit au même endroit :

- **une discussion**, dans le terminal et dans le navigateur ;
- **EloBot Code**, un assistant qui lit ton projet, écrit le code et lance les commandes ;
- **l'installation des modèles**, avec ceux qui tiennent dans la mémoire de ton PC ;
- **le branchement sur tes outils** : Claude Code, Codex, Copilot, OpenCode, Qwen Code, Cline, VS Code et d'autres.

Le modèle, les discussions et les réglages restent sur le PC. Le calcul est fait par le moteur
[PolyStrata](https://github.com/simplexai-labs/PolyStrata), qui partage le modèle entre la carte graphique et la mémoire vive.

## Installer

Il faut [Git](https://git-scm.com). L'installeur s'occupe du reste : Python, le moteur, la commande `elobot` et EloBot Code.

**Windows**, dans PowerShell :

```powershell
git clone https://github.com/MichelEloka/EloBot.git
cd EloBot
.\install.cmd
```

**Linux et macOS** :

```sh
git clone https://github.com/MichelEloka/EloBot.git
cd EloBot
./install.sh
```

Ouvre ensuite un nouveau terminal :

```
elobot doctor      vérifie la carte graphique, la mémoire et le disque
elobot install     choisis un premier modèle (11 Go ou plus à télécharger)
elobot             l'interface complète
```

### Ce qu'il faut comme machine

| | Minimum |
|---|---|
| Windows 10 ou 11, Linux | une carte NVIDIA RTX (série 20 ou plus récente) avec 8 Go de mémoire, ou une carte AMD Radeon récente |
| macOS 15 ou plus récent | une puce Apple (M1 ou plus récente) et les outils d'Apple : `xcode-select --install` |
| Mémoire vive | 32 Go pour les modèles de 35 milliards de paramètres, comme Qwen4 |
| Disque | 40 Go libres, sur un SSD |

### Ce qui a été essayé

| Système | EloBot et EloBot Code | Un vrai modèle |
|---|---|---|
| Windows 11 | oui | oui : RTX 5070 Laptop 8 Go, 32 Go de RAM, jusqu'à 109 tokens/s |
| Linux (Ubuntu 22.04 et 24.04) | oui, par les tests automatiques | pas encore |
| macOS 15 (puce Apple) | oui, par les tests automatiques | pas encore ; PolyStrata y est en version d'essai |

Si tu l'essaies sous Linux ou macOS, raconte ce que ça donne dans une
[issue](https://github.com/MichelEloka/EloBot/issues), avec le résultat de `elobot doctor`.

En cas de problème, vois [le guide d'installation](docs/installation.md).

## Utiliser

```
elobot                     l'interface complète, dans le terminal
elobot web                 la page de discussion, dans le navigateur
elobot code                EloBot Code, dans le dossier courant
elobot code claude         un autre assistant de code, avec ton modèle
elobot "ta question"       une réponse directe
elobot stop                arrête tout et rend la mémoire de la carte graphique
elobot help                toutes les commandes
```

`Ctrl+K` ouvre le menu de toutes les fonctions, dans le terminal comme dans le navigateur.

![La page de discussion d'EloBot](docs/images/web.png)

> [!WARNING]
> EloBot Code modifie les fichiers et lance des commandes **sans demander**, comme OpenCode dont il vient.
> [Voici comment lui faire demander avant](docs/elobot-code.md#lui-faire-demander-avant-dagir).

## Documentation

| Page | Pour |
|---|---|
| [Installation](docs/installation.md) | les options, les mises à jour, la désinstallation, les problèmes courants |
| [Utilisation](docs/utilisation.md) | les modèles, les réglages, l'accès depuis un téléphone, les outils |
| [EloBot Code](docs/elobot-code.md) | le harness d'EloBot, et les autres |
| [Aller plus vite](docs/vitesse.md) | les réglages qui donnent 109 tokens/s sur une carte de 8 Go |
| [Architecture](docs/architecture.md) | comprendre le code et le réutiliser |
| [Contribuer](CONTRIBUTING.md) | les branches, les tests, les versions |
| [Versions](CHANGELOG.md) | ce qui a changé |

## Licence

[MIT](LICENSE) : tu peux utiliser, modifier et redistribuer EloBot, même dans un produit payant, en gardant la notice de licence. Ce qui
vient d'autres projets est listé dans [THIRD-PARTY.md](THIRD-PARTY.md).

EloBot Code est une copie modifiée d'[OpenCode](https://github.com/anomalyco/opencode) 2.6.7, sous [licence MIT](code/LICENSE-OpenCode). Il
n'est ni fait ni soutenu par l'équipe d'OpenCode. Le moteur PolyStrata est aussi sous licence MIT ; l'installeur le prend sur son propre dépôt.
[Antchonk](https://github.com/Makdok/antchonk) (MIT), de Makdok, sert à Mistral 5 Nano sous Windows et se télécharge avec ce modèle.
Strata, un autre moteur facultatif, est aussi sous licence MIT : EloBot sait le lancer s'il est installé, sans contenir son code. La page
utilise KaTeX (MIT) pour les formules et la police Outfit (OFL). Chaque modèle a sa propre licence, affichée avant de l'installer.
