# Versions

Les numéros suivent [SemVer](https://semver.org/lang/fr/) : le premier change quand une ancienne installation ne marche plus telle quelle,
le deuxième pour une nouveauté, le troisième pour une correction.

## [1.2.0] - 2026-12-30

- **Mistral 5 Nano plus rapide** : 91 à 99 tokens/s sur une carte de 8 Go, contre 79 à 88. Le moteur garde en mémoire les parties du modèle qui
  servent le plus ; EloBot lui donne un classement appris en faisant écrire le modèle, au lieu de celui du moteur, tiré de textes lus.
- **Mémoire** : tant que ce modèle est chargé, quand la mémoire libre manque, les programmes à l'arrière-plan cèdent leur place en mémoire
  vive avant que le moteur ne rende des parties du modèle. La garde du moteur, qui laisse de la mémoire à Windows, est active à chaque démarrage.
- **`elobot doctor`** nomme les programmes qui tiennent le plus de mémoire quand elle manque.
- **Installation sous Windows** : elle marche aussi dans un dossier au chemin long.

Après la mise à jour, `elobot config mistral -c 256k` applique ces réglages à un Mistral 5 Nano déjà installé.

## [1.1.0] - 2026-12-29

- **Mistral 5 Nano** : 95 milliards de paramètres, 7 actifs, lit les images. Sous Windows avec une carte RTX 30, 40 ou 50 de 8 Go ou plus, il passe
  par [Antchonk](https://github.com/Makdok/antchonk), qu'EloBot installe avec lui : 63 à 92 tokens/s mesurés sur une carte de 8 Go.
- **Installation** : changer de modèle depuis la page n'arrête plus celle qui est en cours.
- **Plusieurs cartes NVIDIA** : `elobot doctor` décrit celle qui a le plus de mémoire. Une carte qui ne répond pas ne fait plus échouer la commande.
- **Modèle impossible sur ce PC** : le message donne la vraie raison.

## [1.0.1] - 2026-12-29

- **Réveil du PC** : après une longue veille, la carte graphique avait perdu le modèle et EloBot refusait toutes les questions en se disant prêt.
  Il recharge maintenant le modèle à la première question.

## [1.0.0] - 2026-12-29

Première version.

- **EloBot** : discussion dans le terminal et dans le navigateur, installation des modèles, suivi en direct, menu `Ctrl+K`.
- **EloBot Code** : le harness d'EloBot, une copie modifiée d'OpenCode 2.6.7, en français, dans le terminal et le navigateur.
- **Autres harness** : Claude Code, Codex, Copilot, OpenCode, Qwen Code, Cline, VS Code, Pi, Oh My Pi, Hermes Agent, OpenClaw.
- **Systèmes** : Windows, Linux et macOS (puce Apple), avec un installeur pour chacun.
- **Moteur** : PolyStrata v0.2.20-poly.18.

[1.2.0]: https://github.com/MichelEloka/EloBot/releases/tag/v1.2.0
[1.1.0]: https://github.com/MichelEloka/EloBot/releases/tag/v1.1.0
[1.0.1]: https://github.com/MichelEloka/EloBot/releases/tag/v1.0.1
[1.0.0]: https://github.com/MichelEloka/EloBot/releases/tag/v1.0.0
