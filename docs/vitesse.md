# Aller plus vite

## D'abord

1. `elobot doctor` : un PC portable doit être branché, en mode Performance. Sur batterie, la carte graphique est bridée.
2. `elobot tune` cherche tout seul de meilleurs réglages, en 20 minutes environ. Si rien ne va plus vite, rien ne change. Il ne sert pas à
   Mistral 5 Nano, qui a sa section plus bas.

## Réglages mesurés sur une carte de 8 Go

PC : RTX 5070 Laptop 8 Go, Core Ultra 9 275HX, 32 Go de RAM, Windows 11, sur secteur. Modèle : Qwen4-35B-A3B (famille `qwen4-gsq`), contexte de
256K. Moyenne de 6 questions, posées 3 fois chacune.

| Version | Écriture |
|---|---:|
| Q3_K | 92 tokens/s |
| IQ3_XXS | 99 tokens/s |
| Q3_K avec le brouillon DFlash2 | 102 tokens/s |
| **IQ3_XXS avec le brouillon DFlash2** | **109 tokens/s** |

La vitesse dépend du texte : plus haute pour du code, plus basse pour un récit. Deux mesures du même réglage peuvent différer de 10 %. Avec
211 000 tokens déjà en mémoire, elle descend à 71 tokens/s.

Ces options du moteur s'ajoutent à celles de l'installation :

| Option | Rôle |
|---|---|
| `--max-context 262144` | un contexte de 256K |
| `--kv q8_0` | compresse la mémoire de la conversation |
| `--vram-pool --vram-physical` | utilise toute la mémoire de la carte ; aucun écran ne doit être branché dessus |
| `--ram-experts-mib -1` | garde le reste du modèle en mémoire vive (environ 9 Go réservés) |
| `--vram-reserve-mib 640` | ne laisse que 640 Mo de la carte aux autres programmes |
| `--draft-model …/qwen4-dflash2/model.safetensors` | un petit modèle devine plusieurs mots d'avance, le grand les vérifie |

### Les appliquer

1. Installe le modèle avec son brouillon, depuis le dossier de PolyStrata (`START-HERE.bat` sous Windows, `./setup.sh` ailleurs) :

   ```
   START-HERE.bat --setup --family qwen4-gsq --model IQ3_XXS --context 262144 --drafter dflash2 --port 8081 --no-start
   ```

2. Ouvre `PolyStrata/terminal/strata-qwen4-gsq-iq3_xxs.json` et ajoute à la fin de la liste `args` :

   ```json
   "--vram-pool", "--vram-physical", "--ram-experts-mib", "-1", "--kv", "q8_0"
   ```

3. `elobot restart`, puis `elobot benchmark` pour comparer.

Si le modèle ne démarre plus, retire ces options : elles sont faites pour une carte de 8 Go et 32 Go de mémoire vive.

## Mistral 5 Nano

Même PC, version IQ2_XXS (28 Go), contexte de 256K, quatre questions posées deux fois.

| Moteur | Écriture |
|---|---:|
| Strata | 30 à 35 tokens/s |
| Antchonk, avec le profil d'usage du moteur | 79 à 88 tokens/s |
| **Antchonk, avec celui d'EloBot** | **91 à 99 tokens/s** |

Il lit un texte de 17 000 tokens en 7 secondes. Avec 50 000 tokens en mémoire, il écrit encore à 60 tokens/s.

Ce modèle est fait de 28 couches de 512 « experts », et chaque token en prend dix par couche. Il ne tient pas en entier dans 32 Go : le moteur
garde sur la carte et en mémoire vive les experts qui servent le plus, et relit les autres depuis le SSD. Le chronomètre du moteur
(`NCX_C2_TIME=1`) compte alors environ 4 ms par token pour la carte et 4 à 5 ms pour le processeur, relectures comprises.

- **Le profil d'usage.** Le moteur choisit ce qu'il garde d'après un classement des experts. Le sien vient de textes lus, et une réponse écrite
  n'en prend pas les mêmes : sur des questions jamais vues, 8 % des demandes tombaient sur un expert laissé hors de la mémoire, contre 3 % avec
  le classement d'EloBot (`elobot/mistral.profile`), appris en faisant écrire le modèle sur `elobot/questions.txt`.
- **La mémoire libre.** Le moteur fixe à son démarrage, d'après la mémoire libre à ce moment, ce qu'il garde pour toute la séance. Lancé alors que
  d'autres programmes l'occupaient, il n'en gardait que 9 Go au lieu de 14,6 et écrivait à 53 tokens/s : ferme le navigateur et les jeux avant de le
  lancer, ou relance-le (`elobot restart`) après quelques réponses. `elobot doctor` nomme les programmes qui tiennent le plus de mémoire. Ensuite,
  quand la mémoire libre passe sous 1,75 Go, EloBot fait sortir de la mémoire vive les pages des programmes à l'arrière-plan, au plus une fois toutes
  les cinq minutes, pour que le moteur n'ait pas à rendre des experts qu'il relirait. Ces programmes répondent plus lentement quand tu y reviens.
- **La carte.** Sans écran branché dessus, EloBot ne laisse que 512 Mo de sa mémoire à Windows, au lieu de 1 024 (78 tokens/s contre 75 avec le
  profil du moteur). Il en décide à l'installation : si tu branches un écran sur la carte ensuite, relance `elobot config mistral -c 256k`.

Essayé sans gain sur ce PC, et donc laissé comme le moteur le règle : le nombre de fils de calcul (97 tokens/s avec 12, 16 ou 20, mais 62 avec
24), les seuls cœurs rapides du processeur, une priorité plus haute, les brouillons de tokens, moins d'échanges entre la carte et la mémoire, et
une réserve de carte encore plus petite.
