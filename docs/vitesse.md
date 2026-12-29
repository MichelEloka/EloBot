# Aller plus vite

## D'abord

1. `elobot doctor` : un PC portable doit être branché, en mode Performance. Sur batterie, la carte graphique est bridée.
2. `elobot tune` cherche tout seul de meilleurs réglages, en 20 minutes environ. Si rien ne va plus vite, rien ne change.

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
| **Antchonk** | **63 à 92 tokens/s**, 76 dans EloBot |

Il lit un texte de 17 000 tokens en 6 secondes. Avec 50 000 tokens en mémoire, il écrit encore à 60 tokens/s.

- **La mémoire vive décide de la vitesse.** Le moteur en prend 17 Go. Sur un PC de 32 Go, ferme le navigateur et les jeux : ce qui ne tient plus
  est relu depuis le SSD.
- **Sans écran branché sur la carte**, EloBot ne laisse que 512 Mo de sa mémoire à Windows, au lieu de 1 024 : une plus grande part du modèle
  y tient, et il est un peu plus rapide en moyenne (78 tokens/s contre 75). Il en décide à l'installation. Si tu branches un écran sur la carte
  ensuite, relance `elobot config mistral -c 256k`.
- `elobot tune` ne sert pas à ce modèle : ses réglages sont ceux de l'auteur d'Antchonk et d'EloBot.
