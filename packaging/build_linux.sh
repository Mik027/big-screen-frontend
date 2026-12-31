#!/usr/bin/env bash
# Construit un executable unique "Big Screen" + dossier distribuable pour Linux.
# Prérequis : python3, pip, tkinter (python3-tk), pip install pygame pyinstaller
set -euo pipefail
cd "$(dirname "$0")/.."
VERSION="${1:-$(python3 -c 'import big_screen; print(big_screen.__version__)')}"
NAME="big-screen-v${VERSION}-linux-x86_64"

rm -rf build dist/pkg-linux
python3 -m PyInstaller --noconfirm --clean --onefile --windowed \
  --name "Big Screen" \
  --hidden-import big_screen.options \
  --hidden-import big_screen.mamewindow \
  main.py

mkdir -p "dist/pkg-linux/roms"
cp "dist/Big Screen" dist/pkg-linux/
cp -r assets dist/pkg-linux/assets
cp -r config dist/pkg-linux/config
cp LICENSE README.md CHANGELOG.md dist/pkg-linux/
touch dist/pkg-linux/roms/.gitkeep
tar -czf "dist/${NAME}.tar.gz" -C dist/pkg-linux .
echo "Archive créée : dist/${NAME}.tar.gz"
