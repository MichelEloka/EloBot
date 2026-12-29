# Utilisation

## Dans le terminal

`elobot` ouvre l'interface. `F1` à `F4` passent de Discuter à Modèles, Moniteur et Harness, et `F5` ouvre EloBot Code dans le dossier courant.

| Touche | Effet |
|---|---|
| `Ctrl+K` | le menu de toutes les fonctions : tape un mot pour trouver une fonction, une discussion ou un modèle |
| `Ctrl+E` | changer la réflexion : de Rapide à Maximal |
| `Ctrl+N`, `Ctrl+O` | nouvelle discussion, discussions passées |
| `Ctrl+J` | aller à la ligne |
| `Ctrl+Q` | quitter ; EloBot demande si le modèle doit continuer à tourner |

La page web (`elobot web`) montre les mêmes discussions.

## Les modèles

| Commande | Effet |
|---|---|
| `elobot models` | les modèles installés |
| `elobot use NOM` | charger un autre modèle |
| `elobot install` | parcourir la liste et installer |
| `elobot install CHEMIN/modele.gguf` | utiliser un fichier déjà sur le PC |
| `elobot config NOM --context 128k` | changer le contexte, sans rien retélécharger |
| `elobot remove NOM` | supprimer un modèle et ses fichiers |

Un seul modèle tourne à la fois. En changer prend environ une minute sur une carte de 8 Go. EloBot choisit le moteur qui convient à chacun :
PolyStrata pour presque tous, Antchonk pour Mistral 5 Nano sous Windows.

Si [Strata](https://github.com/Niko1221/Strata) est installé sous Windows, ses modèles apparaissent aussi, avec `@strata` à la fin de leur nom.
Les supprimer dans EloBot les supprime dans Strata.

## Le serveur

| Commande | Effet |
|---|---|
| `elobot start`, `elobot stop`, `elobot restart` | démarrer, arrêter, redémarrer |
| `elobot status`, `elobot logs` | ce qui tourne, et la fin du journal |
| `elobot unload` | rendre la mémoire de la carte sans arrêter le serveur |
| `elobot doctor` | vérifier la carte, la mémoire, le disque et les modèles |
| `elobot benchmark` | mesurer la vitesse |

Il parle les formats habituels, aux adresses que rappelle `elobot connect` :

- OpenAI Chat Completions et Responses : `http://127.0.0.1:8081/v1`
- Anthropic Messages : `http://127.0.0.1:8081`

## Depuis un téléphone

Par défaut, EloBot ne répond qu'à ton PC. `elobot access on` l'ouvre aux appareils du même Wi-Fi, avec une clé, et donne le lien à ouvrir.
`elobot access off` le referme. La connexion n'est pas chiffrée : garde ça pour un réseau à toi.

## Donner des outils au modèle

`elobot tools add NOM ADRESSE` ajoute un serveur MCP, par une adresse ou par la commande qui le lance. Le modèle s'en sert **sans demander** :
n'ajoute que ceux en qui tu as confiance.
