@echo off
REM Construit "Big Screen.exe" (executable unique) + dossier distribuable pour Windows.
REM Prerequis : Python 3.10+, pip install -r requirements.txt pyinstaller
setlocal
cd /d "%~dp0\.."

for /f "delims=" %%i in ('python -c "import big_screen; print(big_screen.__version__)"') do set VERSION=%%i
set NAME=big-screen-v%VERSION%-windows

rmdir /s /q build
rmdir /s /q dist\pkg-windows

python -m PyInstaller --noconfirm --clean --onefile --windowed ^
  --name "Big Screen" ^
  --icon packaging\icons\bs-frontend.ico ^
  --hidden-import big_screen.options ^
  --hidden-import big_screen.mamewindow ^
  main.py

if errorlevel 1 (
    echo Echec de la construction PyInstaller.
    exit /b 1
)

mkdir dist\pkg-windows\roms
copy "dist\Big Screen.exe" dist\pkg-windows\
xcopy /e /i /y assets dist\pkg-windows\assets
xcopy /e /i /y config dist\pkg-windows\config
copy LICENSE dist\pkg-windows\
copy README.md dist\pkg-windows\
copy CHANGELOG.md dist\pkg-windows\
type nul > dist\pkg-windows\roms\.gitkeep

powershell -NoProfile -Command "Compress-Archive -Path 'dist\pkg-windows\*' -DestinationPath 'dist\%NAME%.zip' -Force"
echo Archive creee : dist\%NAME%.zip
endlocal
