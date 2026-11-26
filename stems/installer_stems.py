from pathlib import Path

DOSSIER = Path(__file__).resolve().parent

FICHIERS = {
    "lancer_stems.bat": """@echo off
chcp 65001 >nul
cd /d "%~dp0"
where python >nul 2>nul
if %errorlevel% neq 0 (
    echo Python n'est pas trouve dans le PATH.
    pause
    exit /b 1
)
python gui_stems.py
if %errorlevel% neq 0 pause
""",
    "build_exe.bat": """@echo off
chcp 65001 >nul
cd /d "%~dp0"
where python >nul 2>nul
if %errorlevel% neq 0 (
    echo Python n'est pas trouve dans le PATH.
    pause
    exit /b 1
)
python -m pip show pyinstaller >nul 2>nul
if %errorlevel% neq 0 python -m pip install -U pyinstaller
if exist "build" rmdir /s /q "build"
if exist "dist\\SeparateurStems" rmdir /s /q "dist\\SeparateurStems"
python -m PyInstaller --noconfirm --clean --onedir --windowed --name "SeparateurStems" --paths "." gui_stems.py
if exist "presets_profiles.json" copy /y "presets_profiles.json" "dist\\SeparateurStems\\presets_profiles.json" >nul
echo Termine ! Executable : dist\\SeparateurStems\\SeparateurStems.exe
pause
""",
    "presets_profiles.json": """{
  "default": {
    "repere_guitare": {
      "description": "Guitare a 15 % en repere, voix coupee",
      "tag": "repere_guitare",
      "format": "mp3",
      "stem_volumes": {"guitar": 15.0, "vocals": 0.0}
    },
    "repere_basse": {
      "description": "Basse a 12 % en repere, voix coupee",
      "tag": "repere_basse",
      "format": "mp3",
      "stem_volumes": {"bass": 12.0, "vocals": 0.0}
    },
    "sans_voix": {
      "description": "Instrumental sans voix (voix a 0 %)",
      "tag": "instrumental",
      "format": "mp3",
      "stem_volumes": {"vocals": 0.0}
    }
  }
}
""",
    "explication_gui_fr.txt": """Interface graphique (gui_stems.py) :
- Choisir un fichier audio ou un dossier.
- Choisir le modele, le format (mp3, wav24, wav32) et le mot ajoute au nom.
- Regler le volume de chaque piste de 0 % a 100 %.
- Utiliser les boutons -5s, Lecture, Pause, Stop, +5s puis Exporter playback.
""",
    "explanation_gui_en.txt": """Graphical interface (gui_stems.py):
- Pick an audio file or folder.
- Pick the model, format (mp3, wav24, wav32), and filename tag.
- Set each stem volume from 0% to 100%.
- Use -5s, Play, Pause, Stop, +5s, then Export playback.
""",
    "explication_tous_les_fichiers.txt": """Tous les fichiers du dossier :
- lancer_stems.bat : ouvre l'interface graphique.
- build_exe.bat : cree l'executable Windows (.exe).
- gui_stems.py : la fenetre graphique.
- separate_stems.py : le moteur de separation audio.
- presets_profiles.json : les reglages sauvegardes.
- Les fichiers .txt : les explications.
""",
}

for nom, contenu in FICHIERS.items():
    (DOSSIER / nom).write_text(contenu, encoding="utf-8")

print("Fichiers crees dans :", DOSSIER)