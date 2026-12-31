# Changelog

## v2.0.0 — 2026-12-31

Refonte majeure du frontend Big Screen, orientée écran vertical (tate) et 2 joueurs.

### Ajouts

- Mode tate complet : `MODE_TATE = True`, `-rotate` explicite pour les jeux verticaux, rotation configurable (`ROTATION_HORIZONTAUX = "ror" | "rol" | "aucune"`) pour les jeux horizontaux.
- Résolution MAME calculée par jeu au ratio natif dans la fenêtre du frontend (`MAME_RESOLUTION_AUTO`) à partir de `config/roms_tate.json`.
- Métadonnées de 236 jeux 2 joueurs tate vérifiés MAME 0.264 (joueurs, rotation, résolution native/tate, statut, mode simultané pour les run & gun).
- Ligne de détails du jeu sélectionné dans le pied de page (fichier, joueurs, résolution tate).
- Outils `tools/generate_rom_metadata.py` et `tools/prepare_roms_tate.py`.
- 46 tests automatisés (unitaires + intégration headless SDL) et workflows GitHub Actions (tests, build Windows/Linux, release).
- Builds : `packaging/build_linux.sh`, `packaging/build_windows.bat`, exécutable unique `Big Screen.exe`.

### Corrections

- Navigation basée sur le nom réel des fichiers/dossiers (plus de confusion possible avec les noms affichés).
- `rompath` MAME récursif avec séparateur `;` (les sous-dossiers et sets parents/périphériques sont trouvés).
- Support des archives `.7z` en plus des `.zip`.
- `config/liste_jeux.txt` : noms affichés uniques (doublons Battle Garegga, DoDonPachi DaiOuJou, Pink Sweets, Terra Cresta, Mercs, etc.), faute `mishisam.7z` → `mushisam.zip`.
- Options : bornes à l'écran, champs vides gérés, case « Sans contours », fichier signal déterministe et nettoyé à la fermeture.
- `mamewindow` lancé uniquement sous Windows, arrêté proprement à la fermeture du frontend ; il recentre la fenêtre MAME sans la redimensionner (la résolution calculée est préservée).
- Menu contextuel borné à la fenêtre ; message visuel en cas de ROM ou de MAME introuvable ; assets/listes manquants tolérés ; OpenCV réellement optionnel.
- Nettoyage des ressources vidéo et arrêt propre de pygame.

### ROMs (hors dépôt)

- Pack local `roms/` : 236 jeux 2 joueurs tate (248 fichiers avec ROMs de périphérique, ~1,7 Go), tous validés par `mame -verifyroms` et un démarrage de 2 s sous MAME 0.264 ; 6 jeux invalides écartés (`cosmogng`, `cybattlr`, `gunnail`, `gwarj`, `kikikai`, `macross`).
