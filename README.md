# Big Screen Frontend v2.0

Frontend Pygame pour écran vertical (**tate**) : parcourt une bibliothèque de ROMs et lance **MAME** en 1 ou 2 joueurs, en mode tate, avec une résolution de fenêtre calculée pour conserver le ratio natif de chaque jeu.

Fonctionne sous **Windows** et **Linux**. OpenCV est optionnel (uniquement pour les fonds/attract en `.mp4`).

![version](https://img.shields.io/badge/version-2.0.0-blue) ![licence](https://img.shields.io/badge/licence-GPL--3.0-green)

## Nouveautés de la v2.0

- **Mode tate complet** : les jeux verticaux s'affichent à l'endroit (`-rotate`), les jeux horizontaux sont pivotés pour l'écran vertical (`ROTATION_HORIZONTAUX = "ror"` ou `"rol"`).
- **Bonne résolution par jeu** : la fenêtre MAME est dimensionnée au ratio natif du jeu pour tenir dans la fenêtre du frontend (`config/roms_tate.json`). Fini l'étirement : DoDonPachi 240×320, DoDonPachi DaiOuJou / Ketsui (224×448) → 160×320, Raiden (224×256) → 240×274, Contra (224×280) → 240×300, 19XX (224×384) → 187×320…
- **Base de 236 jeux 2 joueurs tate vérifiés MAME 0.264** dans `config/roms_tate.json` (joueurs, rotation, résolution native/tate, statut d'émulation, mode simultané pour les run & gun) et `config/liste_jeux.txt` nettoyée (250 entrées, noms affichés uniques).
- **Ligne de détails** dans le pied de page : fichier, nombre de joueurs, résolution tate (`ddonpach.zip | 2J | tate 240x320`).
- **Refonte du code** en package `big_screen/` (`frontend`, `options`, `mamewindow`, `mame_launch`, `config_io`, `paths`, `proc_util`, `mame_windows`) et **exécutable unique** `Big Screen.exe` (les modes options et suivi de fenêtre sont lancés via `--options` / `--mamewindow`).
- **Corrections** : navigation par nom réel de fichier, `rompath` récursif (séparateur `;`), support `.7z`, noms en double de `liste_jeux.txt`, fichier signal Options fiable, `mamewindow` lancé uniquement sous Windows et arrêté proprement, menu contextuel borné à la fenêtre, messages d'erreur à l'écran (ROM/MAME introuvable), Options bornées à l'écran + case « Sans contours », gestion des assets/listes manquants, OpenCV optionnel.
- **Qualité** : 46 tests automatisés (unitaires + intégration headless SDL) et workflows GitHub Actions (tests, builds Windows/Linux, publication de release).

## Arborescence

```
big-screen-frontend/
├── main.py                     # point d'entrée (frontend, --options, --mamewindow, --version)
├── big_screen/                 # code de l'application
│   ├── frontend.py             # interface Pygame, navigation, menu contextuel
│   ├── mame_launch.py          # commande MAME tate/2P + résolution adaptée
│   ├── config_io.py            # lecture/écriture config/variables.ini
│   ├── options.py              # fenêtre Tk de réglage (position, taille, contours)
│   ├── mamewindow.py           # suivi des fenêtres MAME (Windows)
│   ├── mame_windows.py         # API Win32 (centrage sans redimensionnement)
│   ├── paths.py / proc_util.py
├── config/
│   ├── variables.ini           # réglages (écran, tate, MAME, touches…)
│   ├── liste_jeux.txt          # archive.zip; Nom affiché
│   └── roms_tate.json          # métadonnées MAME des ROMs (236 jeux 2J tate)
├── assets/                     # fond, header, footer, vidéos, icône
├── roms/                       # vos ROMs (non versionnées, ignorées par git)
├── tools/
│   ├── generate_rom_metadata.py # régénère config/roms_tate.json via mame -listxml
│   └── prepare_roms_tate.py     # prépare un dossier roms/ 2J tate vérifié
├── packaging/                  # builds Windows (.bat) / Linux (.sh) + icônes
├── tests/                      # tests unittest
└── .github/workflows/          # CI tests + release
```

## Installation

### Prérequis communs

- Python 3.10+
- **MAME** installé (version testée : 0.264). La commande `mame` doit être dans le `PATH`, ou `mame.exe`/`mame` à la racine du projet, ou renseigner `MAME_EXECUTABLE` dans `config/variables.ini`.
- Des ROMs dans `roms/` (ou le dossier indiqué par `CHEMIN_INITIAL`).

### Linux

```bash
sudo apt install python3-pygame python3-tk   # Debian / Ubuntu
cd big-screen-frontend
python3 main.py
```

Sans `apt` : `pip install pygame` (et tkinter fourni avec Python pour la fenêtre Options).
Fonds/attract vidéo `.mp4` : `pip install -r requirements-video.txt` puis `UTILISER_VIDEO = True`.

### Windows

```powershell
pip install -r requirements.txt
python main.py
```

Ou utilisez l'exécutable de la release : dézippez `big-screen-v2.0-windows.zip`, placez `mame.exe` et vos ROMs dans le dossier, puis lancez `Big Screen.exe`.
`requirements.txt` installe `pywin32` et `psutil` pour le placement des fenêtres MAME.

## Pack ROMs 2 joueurs tate (préparé localement)

Le dossier `roms/` de ce projet contient un pack prêt à jouer de **236 jeux 2 joueurs tate** (248 fichiers avec les ROMs de périphérique nécessaires : `pgm.zip`, `nmk004.zip`, `skns.zip`, `qsound_hle.zip`, etc., ~1,7 Go) :

- tous verticaux (`rotate` 90/270 dans MAME), 2 joueurs et plus (220 à 2J, 5 à 3J, 11 à 4J) ;
- vérifiés avec `mame -verifyroms` **et** démarrés 2 s chacun sous MAME 0.264 (aucun échec) ;
- statuts MAME : 184 `good`, 44 `imperfect` (surtout Cave CV1000 / PGM, jouables), 8 `preliminary` ;
- catégories : 63 shoot'em up verticaux (DoDonPachi, DOJ, Ketsui, Espgaluda, Ibara, Mushihime-sama, Batsugun, Raiden, Battle Garegga, Strikers 1945, Gunbird, Vasara…), 12 run & gun (Contra, Super Contra, Ikari Warriors, Victory Road, Mercs, Desert Breaker, FixEight, Heavy Barrel…), action/versus/casse-briques.

Ce pack **n'est pas versionné sur GitHub** (`.gitignore`) et n'est pas inclus dans la release pour respecter le droit d'auteur des ROMs : il est issu de la collection personnelle et des archives MAME locales.

Pour reconstruire un pack équivalent depuis vos propres fichiers :

```bash
python3 tools/prepare_roms_tate.py --source "/chemin/vers/roms" --extra-dir "/chemin/sets_corriges" --dest roms --boot-test
python3 tools/generate_rom_metadata.py --rom-dir roms --output config/roms_tate.json
```

À noter : la collection d'origine contenait quelques ZIP corrompus et des sets de périphérique manquants ; ils ont été remplacés par les sets sains de l'archive MAME 0.258 locale. 6 jeux restent hors pack car non valides avec MAME 0.264 (`cosmogng`, `cybattlr`, `gunnail`, `gwarj`, `kikikai`, `macross`), ainsi que `ddpsdoj`, `sdojak`, `mercsc` (absents de MAME 0.264).

## Navigation

- **Flèches haut / bas** : parcourir la liste (défilement continu)
- **Flèches gauche / droite** : défilement rapide
- **Ctrl** (`TOUCHE_ENTREE`) : entrer dans un dossier ou lancer le jeu sélectionné
- **Alt** (`TOUCHE_RETOUR`) : revenir au dossier précédent

## Menu contextuel (clic droit)

- **Fermer** : quitte le frontend et arrête le suivi MAME
- **Mode attract** : vidéo `assets/attract.mp4` si OpenCV est installé, sinon image `CHEMIN_IMAGE_ATTRACT` ; une touche ou clic droit → « Retour menu »
- **Options** : fenêtre Tk (X, Y, largeur, hauteur, sans contours). Les modifications sont appliquées en direct au frontend, écrites dans `config/variables.ini`, et la fenêtre MAME en cours est recentrée (Windows)
- **À propos** : créé par Mik, GPL 3.0, version 2.0.0

## Configuration (`config/variables.ini`)

| Clé | Défaut | Rôle |
|---|---|---|
| `X`, `Y`, `LARGEUR_FENETRE`, `HAUTEUR_FENETRE` | `600`, `700`, `240`, `320` | Position/taille de la fenêtre du frontend (format tate 240×320) |
| `SANS_CONTOURS` | `True` | Fenêtre sans barre de titre ni bordure |
| `CHEMIN_INITIAL` | `"roms"` | Dossier des ROMs (sous-dossiers inclus) |
| `MODE_TATE` | `True` | Écran vertical : jeux verticaux à l'endroit, horizontaux pivotés |
| `MAME_EXECUTABLE` | `"auto"` | `"auto"` : `mame.exe`/`mame` local puis `PATH`, ou chemin explicite |
| `MAME_RESOLUTION_AUTO` | `True` | Calcule la fenêtre MAME au ratio natif du jeu dans `LARGEUR_FENETRE`×`HAUTEUR_FENETRE` |
| `ROTATION_HORIZONTAUX` | `"ror"` | Rotation des jeux horizontaux sur écran tate : `"ror"`, `"rol"` ou `"aucune"` |
| `MAME_ARGS_SUPPLEMENTAIRES` | `""` | Arguments MAME supplémentaires (ex. `"-autofire -frameskip 1"`) |
| `UTILISER_VIDEO` / `CHEMIN_VIDEO` | `False` / `assets/bg.mp4` | Fond vidéo (nécessite OpenCV) |
| `UTILISER_COULEUR_FOND` / `COULEUR_FOND` | `True` / `"#ffd600"` | Fond uni |
| `CHEMIN_IMAGE_FOND` / `CHEMIN_IMAGE_ATTRACT` | `assets/bg.jpg` | Fond image / mode attract sans vidéo |
| `CHEMIN_IMAGE_HEADER`, `MARGE_HEADER`, `MARGE_HEADER_HAUT`, `CHEMIN_IMAGE_FOOTER` | | Bandeaux haut/bas |
| `CHEMIN_LISTE_JEUX` / `CHEMIN_METADONNEES_JEUX` | `config/liste_jeux.txt` / `config/roms_tate.json` | Noms affichés / métadonnées tate 2J |
| `AFFICHER_DETAILS_JEU` | `True` | Ligne d'infos du jeu sélectionné dans le pied de page |
| `TOUCHE_HAUT` … `TOUCHE_RETOUR` | `pygame.K_*` | Touches de navigation |

Exemple de commande générée pour `roms/ddonpach.zip` :
`mame -rompath "<...>/roms" ddonpach -window -skip_gameinfo -rotate -resolution 240x320 -nokeepaspect`

Sous Windows, `mamewindow` (lancé automatiquement) centre la fenêtre MAME dans la zone configurée **sans la redimensionner**, ce qui préserve la résolution calculée.

## Tests et construction

```bash
python3 -m unittest discover -s tests -v     # 46 tests (unitaires + intégration headless)
```

Build local :

```bash
./packaging/build_linux.sh                   # dist/big-screen-v2.0.0-linux-x86_64.tar.gz
packaging\build_windows.bat                  # dist\big-screen-v2.0.0-windows.zip
```

Le workflow `.github/workflows/release.yml` construit automatiquement les archives Windows et Linux puis publie la release GitHub sur un tag `v*`.

## Licence

GPL 3.0 — voir [LICENSE](LICENSE). Créé par Mik.

---

## English summary

**Big Screen Frontend v2.0** is a cross-platform Pygame frontend for vertical (tate) arcade screens. It lists ROMs under `roms/`, launches MAME with explicit tate handling (`-rotate` for vertical games, `ror`/`rol` for horizontal ones) and computes a per-game window resolution that preserves the native aspect ratio inside the 240×320 frontend window (metadata in `config/roms_tate.json`, 236 verified 2-player tate games for MAME 0.264).

- Run from source: `python3 main.py` (needs Python 3.10+, `pygame`, `tkinter`; Windows also `pip install -r requirements.txt`; MAME 0.264 on `PATH` or `MAME_EXECUTABLE`).
- Controls: arrows to browse, Ctrl to enter/launch, Alt to go back, right-click context menu (Close, Attract mode, Options, About).
- A locally prepared pack of 236 verified 2-player tate ROMs lives in `roms/` (ignored by git, not part of the GitHub release for copyright reasons).
- Tests: `python3 -m unittest discover -s tests -v`. Release workflow builds `big-screen-v2.0-windows.zip` and `big-screen-v2.0-linux-x86_64.tar.gz`.
