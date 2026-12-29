# Versions

Les numéros suivent [SemVer](https://semver.org/lang/fr/) : le premier change quand une ancienne installation ne marche plus telle quelle,
le deuxième pour une nouveauté, le troisième pour une correction.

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

[1.1.0]: https://github.com/MichelEloka/EloBot/releases/tag/v1.1.0
[1.0.1]: https://github.com/MichelEloka/EloBot/releases/tag/v1.0.1
[1.0.0]: https://github.com/MichelEloka/EloBot/releases/tag/v1.0.0
