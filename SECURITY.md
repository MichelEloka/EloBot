# Sécurité

Une faille se signale en privé : onglet [Security](https://github.com/MichelEloka/EloBot/security/advisories/new) du dépôt, puis
« Report a vulnerability ». N'ouvre pas d'issue publique pour cela. Seule la dernière version est corrigée.

Ce qu'il faut savoir :

- Le serveur ne répond qu'à ton PC. `elobot access on` l'ouvre au réseau local, toujours avec une clé.
- EloBot Code modifie des fichiers et lance des commandes sans demander :
  [voici comment lui faire demander avant](docs/elobot-code.md#lui-faire-demander-avant-dagir).
- EloBot Code et Antchonk sont comparés à leur somme SHA-256 avant d'être installés. Ces programmes ne sont pas signés.

*In English: please report vulnerabilities privately, through "Report a vulnerability" in the Security tab.*
