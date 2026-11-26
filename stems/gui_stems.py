from __future__ import annotations

from pathlib import Path
import queue
import threading
import time
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

import soundfile as sf

from separate_stems import (
    DEFAULT_PROFILES_FILE,
    build_output_basename,
    convert_audio_file,
    ensure_environment,
    get_preset_config,
    load_profiles,
    load_stems,
    parse_timecode,
    render_mix_from_stems,
    run_separation,
    slice_for_preview,
    upsert_preset_in_profile,
)

STEM_NAMES = ["vocals", "drums", "bass", "guitar", "piano", "other"]
SEEK_STEP_SECONDS = 5.0

TRANSLATIONS: dict[str, dict[str, str]] = {
    "fr": {
        "window_title": "Separateur de Stems & Playbacks",
        "lang_label": "Langue :",
        "lang_button": "Traduire",
        "dark_on": "Mode sombre",
        "dark_off": "Mode clair",
        "clear_stems": "Clear (100 %)",
        "files_box": "Fichiers et séparation",
        "source_label": "Source (fichier ou dossier) :",
        "file_btn": "Fichier...",
        "dir_btn": "Dossier...",
        "out_dir_label": "Dossier sortie :",
        "model_label": "Modèle :",
        "device_label": "Matériel :",
        "format_label": "Format export :",
        "tag_label": "Mot ajouté au nom (<origine>_<mot>) :",
        "trim_box": "Découpe avant conversion (secondes ou mm:ss)",
        "start_label": "Début :",
        "end_label": "Fin :",
        "duration_label": "Ou durée :",
        "vol_box": "Volumes des pistes en pourcentage (0 % à 100 %)",
        "repere_15": "Repère 15 %",
        "mute_0": "Muet 0 %",
        "full_100": "100 %",
        "preset_box": "Profils et presets",
        "profile_label": "Profil :",
        "preset_label": "Preset :",
        "load_preset": "Charger preset",
        "new_name_label": "Nouveau nom :",
        "save_preset": "Sauvegarder dans profil",
        "action_box": "Pré-écoute, séparation et export",
        "prev_start_label": "Début pré-écoute (s) :",
        "prev_dur_label": "Durée (s, 0=tout) :",
        "pos_label": "Position :",
        "run_sep": "Lancer séparation",
        "export_pb": "Exporter playback",
        "seek_back": "⏪ -5s",
        "play": "▶ Lecture",
        "pause": "⏸ Pause",
        "stop": "⏹ Stop",
        "seek_fwd": "⏩ +5s",
        "log_box": "Journal",
        "log_clear_stems": "Pistes remises à 100 % (Clear).",
        "log_dark_on": "Mode sombre activé.",
        "log_dark_off": "Mode clair activé.",
        "log_lang_changed": "Langue sélectionnée : {lang}.",
    },
    "en": {
        "window_title": "Stems & Playbacks Separator",
        "lang_label": "Language:",
        "lang_button": "Translate",
        "dark_on": "Dark mode",
        "dark_off": "Light mode",
        "clear_stems": "Clear (100%)",
        "files_box": "Files and separation",
        "source_label": "Source (file or folder):",
        "file_btn": "File...",
        "dir_btn": "Folder...",
        "out_dir_label": "Output folder:",
        "model_label": "Model:",
        "device_label": "Device:",
        "format_label": "Export format:",
        "tag_label": "Filename tag (<original>_<tag>):",
        "trim_box": "Trim before processing (seconds or mm:ss)",
        "start_label": "Start:",
        "end_label": "End:",
        "duration_label": "Or duration:",
        "vol_box": "Stem volumes in percentage (0% to 100%)",
        "repere_15": "Cue 15%",
        "mute_0": "Mute 0%",
        "full_100": "100%",
        "preset_box": "Profiles and presets",
        "profile_label": "Profile:",
        "preset_label": "Preset:",
        "load_preset": "Load preset",
        "new_name_label": "New name:",
        "save_preset": "Save to profile",
        "action_box": "Preview, separation, and export",
        "prev_start_label": "Preview start (s):",
        "prev_dur_label": "Duration (s, 0=all):",
        "pos_label": "Position:",
        "run_sep": "Run separation",
        "export_pb": "Export playback",
        "seek_back": "⏪ -5s",
        "play": "▶ Play",
        "pause": "⏸ Pause",
        "stop": "⏹ Stop",
        "seek_fwd": "⏩ +5s",
        "log_box": "Log",
        "log_clear_stems": "Stems reset to 100% (Clear).",
        "log_dark_on": "Dark mode enabled.",
        "log_dark_off": "Light mode enabled.",
        "log_lang_changed": "Language selected: {lang}.",
    },
    "es": {
        "window_title": "Separador de Stems y Playbacks",
        "lang_label": "Idioma:",
        "lang_button": "Traducir",
        "dark_on": "Modo oscuro",
        "dark_off": "Modo claro",
        "clear_stems": "Clear (100 %)",
        "files_box": "Archivos y separación",
        "source_label": "Origen (archivo o carpeta):",
        "file_btn": "Archivo...",
        "dir_btn": "Carpeta...",
        "out_dir_label": "Carpeta salida:",
        "model_label": "Modelo:",
        "device_label": "Hardware:",
        "format_label": "Formato export.:",
        "tag_label": "Etiqueta (<origen>_<etiqueta>):",
        "trim_box": "Recorte antes de procesar (segundos o mm:ss)",
        "start_label": "Inicio:",
        "end_label": "Fin:",
        "duration_label": "O duración:",
        "vol_box": "Volumen de pistas en porcentaje (0 % a 100 %)",
        "repere_15": "Guía 15 %",
        "mute_0": "Silencio 0 %",
        "full_100": "100 %",
        "preset_box": "Perfiles y presets",
        "profile_label": "Perfil:",
        "preset_label": "Preset:",
        "load_preset": "Cargar preset",
        "new_name_label": "Nuevo nombre:",
        "save_preset": "Guardar en perfil",
        "action_box": "Vista previa, separación y exportación",
        "prev_start_label": "Inicio vista (s):",
        "prev_dur_label": "Duración (s, 0=todo):",
        "pos_label": "Posición:",
        "run_sep": "Iniciar separación",
        "export_pb": "Exportar playback",
        "seek_back": "⏪ -5s",
        "play": "▶ Reproducir",
        "pause": "⏸ Pausa",
        "stop": "⏹ Detener",
        "seek_fwd": "⏩ +5s",
        "log_box": "Registro",
        "log_clear_stems": "Pistas restablecidas al 100 % (Clear).",
        "log_dark_on": "Modo oscuro activado.",
        "log_dark_off": "Modo claro activado.",
        "log_lang_changed": "Idioma seleccionado: {lang}.",
    },
    "de": {
        "window_title": "Stems- & Playback-Separator",
        "lang_label": "Sprache:",
        "lang_button": "Übersetzen",
        "dark_on": "Dunkelmodus",
        "dark_off": "Hellmodus",
        "clear_stems": "Clear (100 %)",
        "files_box": "Dateien und Trennung",
        "source_label": "Quelle (Datei oder Ordner):",
        "file_btn": "Datei...",
        "dir_btn": "Ordner...",
        "out_dir_label": "Zielordner:",
        "model_label": "Modell:",
        "device_label": "Gerät:",
        "format_label": "Exportformat:",
        "tag_label": "Namenszusatz (<original>_<tag>):",
        "trim_box": "Zuschneiden vor Trennung (Sekunden oder mm:ss)",
        "start_label": "Start:",
        "end_label": "Ende:",
        "duration_label": "Oder Dauer:",
        "vol_box": "Spurlautstärke in Prozent (0 % bis 100 %)",
        "repere_15": "Referenz 15 %",
        "mute_0": "Stumm 0 %",
        "full_100": "100 %",
        "preset_box": "Profile und Presets",
        "profile_label": "Profil:",
        "preset_label": "Preset:",
        "load_preset": "Preset laden",
        "new_name_label": "Neuer Name:",
        "save_preset": "Im Profil speichern",
        "action_box": "Vorschau, Trennung und Export",
        "prev_start_label": "Vorschau-Start (s):",
        "prev_dur_label": "Dauer (s, 0=alles):",
        "pos_label": "Position:",
        "run_sep": "Trennung starten",
        "export_pb": "Playback exportieren",
        "seek_back": "⏪ -5s",
        "play": "▶ Abspielen",
        "pause": "⏸ Pause",
        "stop": "⏹ Stopp",
        "seek_fwd": "⏩ +5s",
        "log_box": "Protokoll",
        "log_clear_stems": "Spuren auf 100 % zurückgesetzt (Clear).",
        "log_dark_on": "Dunkelmodus aktiviert.",
        "log_dark_off": "Hellmodus aktiviert.",
        "log_lang_changed": "Sprache gewählt: {lang}.",
    },
    "it": {
        "window_title": "Separatore di Stems e Playbacks",
        "lang_label": "Lingua:",
        "lang_button": "Traduci",
        "dark_on": "Modalità scura",
        "dark_off": "Modalità chiara",
        "clear_stems": "Clear (100 %)",
        "files_box": "File e separazione",
        "source_label": "Origine (file o cartella):",
        "file_btn": "File...",
        "dir_btn": "Cartella...",
        "out_dir_label": "Cartella uscita:",
        "model_label": "Modello:",
        "device_label": "Hardware:",
        "format_label": "Formato export:",
        "tag_label": "Tag nome (<originale>_<tag>):",
        "trim_box": "Taglio prima della separazione (secondi o mm:ss)",
        "start_label": "Inizio:",
        "end_label": "Fine:",
        "duration_label": "O durata:",
        "vol_box": "Volumi tracce in percentuale (0 % a 100 %)",
        "repere_15": "Guida 15 %",
        "mute_0": "Muto 0 %",
        "full_100": "100 %",
        "preset_box": "Profili e preset",
        "profile_label": "Profilo:",
        "preset_label": "Preset:",
        "load_preset": "Carica preset",
        "new_name_label": "Nuovo nome:",
        "save_preset": "Salva nel profilo",
        "action_box": "Anteprima, separazione ed esportazione",
        "prev_start_label": "Inizio anteprima (s):",
        "prev_dur_label": "Durata (s, 0=tutto):",
        "pos_label": "Posizione:",
        "run_sep": "Avvia separazione",
        "export_pb": "Esporta playback",
        "seek_back": "⏪ -5s",
        "play": "▶ Riproduci",
        "pause": "⏸ Pausa",
        "stop": "⏹ Stop",
        "seek_fwd": "⏩ +5s",
        "log_box": "Registro",
        "log_clear_stems": "Tracce reimpostate al 100 % (Clear).",
        "log_dark_on": "Modalità scura attivata.",
        "log_dark_off": "Modalità chiara attivata.",
        "log_lang_changed": "Lingua selezionata: {lang}.",
    },
    "pt": {
        "window_title": "Separador de Stems e Playbacks",
        "lang_label": "Idioma:",
        "lang_button": "Traduzir",
        "dark_on": "Modo escuro",
        "dark_off": "Modo claro",
        "clear_stems": "Clear (100 %)",
        "files_box": "Arquivos e separação",
        "source_label": "Origem (arquivo ou pasta):",
        "file_btn": "Arquivo...",
        "dir_btn": "Pasta...",
        "out_dir_label": "Pasta saída:",
        "model_label": "Modelo:",
        "device_label": "Hardware:",
        "format_label": "Formato export.:",
        "tag_label": "Tag no nome (<original>_<tag>):",
        "trim_box": "Corte antes da separação (segundos ou mm:ss)",
        "start_label": "Início:",
        "end_label": "Fim:",
        "duration_label": "Ou duração:",
        "vol_box": "Volumes das faixas em porcentagem (0 % a 100 %)",
        "repere_15": "Guia 15 %",
        "mute_0": "Mudo 0 %",
        "full_100": "100 %",
        "preset_box": "Perfis e presets",
        "profile_label": "Perfil:",
        "preset_label": "Preset:",
        "load_preset": "Carregar preset",
        "new_name_label": "Novo nome:",
        "save_preset": "Salvar no perfil",
        "action_box": "Prévia, separação e exportação",
        "prev_start_label": "Início prévia (s):",
        "prev_dur_label": "Duração (s, 0=tudo):",
        "pos_label": "Posição:",
        "run_sep": "Iniciar separação",
        "export_pb": "Exportar playback",
        "seek_back": "⏪ -5s",
        "play": "▶ Reproduzir",
        "pause": "⏸ Pausar",
        "stop": "⏹ Parar",
        "seek_fwd": "⏩ +5s",
        "log_box": "Registro",
        "log_clear_stems": "Faixas redefinidas para 100 % (Clear).",
        "log_dark_on": "Modo escuro ativado.",
        "log_dark_off": "Modo claro ativado.",
        "log_lang_changed": "Idioma selecionado: {lang}.",
    },
}

LANGUAGE_CHOICES: list[tuple[str, str]] = [
    ("Français (fr)", "fr"),
    ("English (en)", "en"),
    ("Español (es)", "es"),
    ("Deutsch (de)", "de"),
    ("Italiano (it)", "it"),
    ("Português (pt)", "pt"),
]


class StemsApp(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.current_lang = "fr"
        self.dark_mode = False

        self.title(self._tr("window_title"))
        self.geometry("920x840")
        self.minsize(810, 730)

        self.log_queue: queue.Queue[str] = queue.Queue()
        self.profiles_path = Path(DEFAULT_PROFILES_FILE)
        self.last_stems_dir: Path | None = None
        self.last_source_stem: str = "morceau"

        self._playback_lock = threading.Lock()
        self._playback_token = 0
        self._is_playing = False
        self._is_paused = False
        self._current_pos_sec = 0.0
        self._play_started_wall = 0.0
        self._play_base_sec = 0.0

        self.lang_choice_var = tk.StringVar(value=LANGUAGE_CHOICES[0][0])
        self.input_var = tk.StringVar()
        self.output_dir_var = tk.StringVar(value="stems_output")
        self.model_var = tk.StringVar(value="htdemucs_6s")
        self.device_var = tk.StringVar(value="auto")
        self.format_var = tk.StringVar(value="mp3")
        self.tag_var = tk.StringVar(value="playback")

        self.start_var = tk.StringVar()
        self.end_var = tk.StringVar()
        self.duration_var = tk.StringVar()

        self.preview_start_var = tk.StringVar(value="0")
        self.preview_duration_var = tk.StringVar(value="30")
        self.position_var = tk.StringVar(value="0.0s")

        self.profile_var = tk.StringVar(value="default")
        self.preset_var = tk.StringVar()
        self.new_preset_name_var = tk.StringVar()

        self.stem_vars: dict[str, tk.DoubleVar] = {
            stem: tk.DoubleVar(value=100.0) for stem in STEM_NAMES
        }
        self.stem_labels: dict[str, ttk.Label] = {}
        self.stem_repere_btns: dict[str, ttk.Button] = {}
        self.stem_mute_btns: dict[str, ttk.Button] = {}
        self.stem_full_btns: dict[str, ttk.Button] = {}

        self.style = ttk.Style(self)
        self._build_ui()
        self._apply_theme()
        self._apply_language(self.current_lang, log_change=False)
        self._refresh_profiles_ui()
        self._poll_logs()

    def _tr(self, key: str) -> str:
        lang_dict = TRANSLATIONS.get(self.current_lang, TRANSLATIONS["fr"])
        return lang_dict.get(key, TRANSLATIONS["fr"].get(key, key))

    def _build_ui(self) -> None:
        self.main_frame = ttk.Frame(self, padding=12)
        self.main_frame.pack(fill=tk.BOTH, expand=True)

        # Barre supérieure : Traduction + Mode sombre + Clear pistes
        top_bar = ttk.Frame(self.main_frame)
        top_bar.pack(fill=tk.X, pady=(0, 8))

        self.lang_lbl = ttk.Label(top_bar, text=self._tr("lang_label"))
        self.lang_lbl.pack(side=tk.LEFT, padx=(0, 4))

        self.lang_combo = ttk.Combobox(
            top_bar,
            textvariable=self.lang_choice_var,
            values=[label for label, _code in LANGUAGE_CHOICES],
            width=18,
            state="readonly",
        )
        self.lang_combo.pack(side=tk.LEFT, padx=(0, 4))

        self.translate_btn = ttk.Button(
            top_bar,
            text=self._tr("lang_button"),
            command=self._on_translate_click,
        )
        self.translate_btn.pack(side=tk.LEFT, padx=(0, 12))

        self.dark_btn = ttk.Button(
            top_bar,
            text=self._tr("dark_on"),
            command=self._toggle_dark_mode,
        )
        self.dark_btn.pack(side=tk.LEFT, padx=(0, 6))

        self.clear_stems_btn = ttk.Button(
            top_bar,
            text=self._tr("clear_stems"),
            command=self._clear_all_stems,
        )
        self.clear_stems_btn.pack(side=tk.RIGHT)

        # Bloc 1 : Fichiers et séparation
        self.files_box = ttk.LabelFrame(self.main_frame, text=self._tr("files_box"), padding=10)
        self.files_box.pack(fill=tk.X, pady=(0, 8))

        self.source_lbl = ttk.Label(self.files_box, text=self._tr("source_label"))
        self.source_lbl.grid(row=0, column=0, sticky=tk.W, padx=(0, 6))
        ttk.Entry(self.files_box, textvariable=self.input_var).grid(row=0, column=1, columnspan=3, sticky=tk.EW, padx=4)
        self.file_btn = ttk.Button(self.files_box, text=self._tr("file_btn"), command=self._choose_file)
        self.file_btn.grid(row=0, column=4, padx=2)
        self.dir_btn = ttk.Button(self.files_box, text=self._tr("dir_btn"), command=self._choose_dir)
        self.dir_btn.grid(row=0, column=5, padx=(2, 0))

        self.out_dir_lbl = ttk.Label(self.files_box, text=self._tr("out_dir_label"))
        self.out_dir_lbl.grid(row=1, column=0, sticky=tk.W, padx=(0, 6), pady=(6, 0))
        ttk.Entry(self.files_box, textvariable=self.output_dir_var).grid(row=1, column=1, sticky=tk.EW, padx=4, pady=(6, 0))

        self.model_lbl = ttk.Label(self.files_box, text=self._tr("model_label"))
        self.model_lbl.grid(row=1, column=2, sticky=tk.E, padx=(8, 4), pady=(6, 0))
        ttk.Combobox(
            self.files_box,
            textvariable=self.model_var,
            values=["htdemucs_6s", "htdemucs", "htdemucs_ft"],
            width=14,
            state="readonly",
        ).grid(row=1, column=3, sticky=tk.W, pady=(6, 0))

        self.device_lbl = ttk.Label(self.files_box, text=self._tr("device_label"))
        self.device_lbl.grid(row=1, column=4, sticky=tk.E, padx=(8, 4), pady=(6, 0))
        ttk.Combobox(
            self.files_box,
            textvariable=self.device_var,
            values=["auto", "cuda", "cpu"],
            width=8,
            state="readonly",
        ).grid(row=1, column=5, sticky=tk.W, pady=(6, 0))

        self.format_lbl = ttk.Label(self.files_box, text=self._tr("format_label"))
        self.format_lbl.grid(row=2, column=0, sticky=tk.W, padx=(0, 6), pady=(6, 0))
        ttk.Combobox(
            self.files_box,
            textvariable=self.format_var,
            values=["mp3", "wav24", "wav32"],
            width=10,
            state="readonly",
        ).grid(row=2, column=1, sticky=tk.W, padx=4, pady=(6, 0))

        self.tag_lbl = ttk.Label(self.files_box, text=self._tr("tag_label"))
        self.tag_lbl.grid(row=2, column=2, columnspan=2, sticky=tk.E, padx=(8, 4), pady=(6, 0))
        ttk.Entry(self.files_box, textvariable=self.tag_var, width=20).grid(
            row=2, column=4, columnspan=2, sticky=tk.EW, pady=(6, 0)
        )

        self.files_box.columnconfigure(1, weight=1)

        # Bloc 2 : Découpe
        self.trim_box = ttk.LabelFrame(self.main_frame, text=self._tr("trim_box"), padding=10)
        self.trim_box.pack(fill=tk.X, pady=(0, 8))

        self.start_lbl = ttk.Label(self.trim_box, text=self._tr("start_label"))
        self.start_lbl.grid(row=0, column=0, sticky=tk.W)
        ttk.Entry(self.trim_box, textvariable=self.start_var, width=12).grid(row=0, column=1, padx=(4, 14))

        self.end_lbl = ttk.Label(self.trim_box, text=self._tr("end_label"))
        self.end_lbl.grid(row=0, column=2, sticky=tk.W)
        ttk.Entry(self.trim_box, textvariable=self.end_var, width=12).grid(row=0, column=3, padx=(4, 14))

        self.duration_lbl = ttk.Label(self.trim_box, text=self._tr("duration_label"))
        self.duration_lbl.grid(row=0, column=4, sticky=tk.W)
        ttk.Entry(self.trim_box, textvariable=self.duration_var, width=12).grid(row=0, column=5, padx=(4, 0))

        # Bloc 3 : Volumes des pistes
        self.vol_box = ttk.LabelFrame(self.main_frame, text=self._tr("vol_box"), padding=10)
        self.vol_box.pack(fill=tk.X, pady=(0, 8))

        for idx, stem in enumerate(STEM_NAMES):
            var = self.stem_vars[stem]
            ttk.Label(self.vol_box, text=stem, width=10).grid(row=idx, column=0, sticky=tk.W, pady=2)

            scale = ttk.Scale(
                self.vol_box,
                from_=0.0,
                to=100.0,
                variable=var,
                command=lambda val, s=stem: self._on_slider_change(s, float(val)),
            )
            scale.grid(row=idx, column=1, sticky=tk.EW, padx=8, pady=2)

            pct_lbl = ttk.Label(self.vol_box, text="100 %", width=7, anchor=tk.E)
            pct_lbl.grid(row=idx, column=2, padx=(0, 8))
            self.stem_labels[stem] = pct_lbl

            rep_btn = ttk.Button(
                self.vol_box,
                text=self._tr("repere_15"),
                command=lambda s=stem: self._set_stem_pct(s, 15.0),
            )
            rep_btn.grid(row=idx, column=3, padx=2)
            self.stem_repere_btns[stem] = rep_btn

            mute_btn = ttk.Button(
                self.vol_box,
                text=self._tr("mute_0"),
                command=lambda s=stem: self._set_stem_pct(s, 0.0),
            )
            mute_btn.grid(row=idx, column=4, padx=2)
            self.stem_mute_btns[stem] = mute_btn

            full_btn = ttk.Button(
                self.vol_box,
                text=self._tr("full_100"),
                command=lambda s=stem: self._set_stem_pct(s, 100.0),
            )
            full_btn.grid(row=idx, column=5, padx=2)
            self.stem_full_btns[stem] = full_btn

        self.vol_box.columnconfigure(1, weight=1)

        # Bloc 4 : Profils et presets
        self.preset_box = ttk.LabelFrame(self.main_frame, text=self._tr("preset_box"), padding=10)
        self.preset_box.pack(fill=tk.X, pady=(0, 8))

        self.profile_lbl = ttk.Label(self.preset_box, text=self._tr("profile_label"))
        self.profile_lbl.grid(row=0, column=0, sticky=tk.W)
        self.profile_combo = ttk.Combobox(self.preset_box, textvariable=self.profile_var, width=16)
        self.profile_combo.grid(row=0, column=1, padx=4)
        self.profile_combo.bind("<<ComboboxSelected>>", lambda _e: self._refresh_presets_combo())

        self.preset_lbl = ttk.Label(self.preset_box, text=self._tr("preset_label"))
        self.preset_lbl.grid(row=0, column=2, sticky=tk.W, padx=(10, 0))
        self.preset_combo = ttk.Combobox(self.preset_box, textvariable=self.preset_var, width=18, state="readonly")
        self.preset_combo.grid(row=0, column=3, padx=4)

        self.load_preset_btn = ttk.Button(
            self.preset_box,
            text=self._tr("load_preset"),
            command=self._load_selected_preset,
        )
        self.load_preset_btn.grid(row=0, column=4, padx=4)

        self.new_name_lbl = ttk.Label(self.preset_box, text=self._tr("new_name_label"))
        self.new_name_lbl.grid(row=1, column=0, sticky=tk.W, pady=(8, 0))
        ttk.Entry(self.preset_box, textvariable=self.new_preset_name_var, width=16).grid(
            row=1, column=1, padx=4, pady=(8, 0)
        )
        self.save_preset_btn = ttk.Button(
            self.preset_box,
            text=self._tr("save_preset"),
            command=self._save_current_preset,
        )
        self.save_preset_btn.grid(row=1, column=2, columnspan=2, sticky=tk.W, padx=4, pady=(8, 0))

        # Bloc 5 : Pré-écoute, séparation et export
        self.action_box = ttk.LabelFrame(self.main_frame, text=self._tr("action_box"), padding=10)
        self.action_box.pack(fill=tk.X, pady=(0, 8))

        self.prev_start_lbl = ttk.Label(self.action_box, text=self._tr("prev_start_label"))
        self.prev_start_lbl.grid(row=0, column=0, sticky=tk.W)
        ttk.Entry(self.action_box, textvariable=self.preview_start_var, width=7).grid(row=0, column=1, padx=(4, 8))

        self.prev_dur_lbl = ttk.Label(self.action_box, text=self._tr("prev_dur_label"))
        self.prev_dur_lbl.grid(row=0, column=2, sticky=tk.W)
        ttk.Entry(self.action_box, textvariable=self.preview_duration_var, width=7).grid(row=0, column=3, padx=(4, 10))

        self.pos_lbl = ttk.Label(self.action_box, text=self._tr("pos_label"))
        self.pos_lbl.grid(row=0, column=4, sticky=tk.E)
        ttk.Label(self.action_box, textvariable=self.position_var, width=8).grid(row=0, column=5, padx=(2, 8))

        self.run_sep_btn = ttk.Button(
            self.action_box,
            text=self._tr("run_sep"),
            command=self._start_separation_thread,
        )
        self.run_sep_btn.grid(row=0, column=6, padx=2)

        self.export_pb_btn = ttk.Button(
            self.action_box,
            text=self._tr("export_pb"),
            command=self._export_playback,
        )
        self.export_pb_btn.grid(row=0, column=7, padx=2)

        transport_row = ttk.Frame(self.action_box)
        transport_row.grid(row=1, column=0, columnspan=8, sticky=tk.W, pady=(8, 0))

        self.seek_back_btn = ttk.Button(transport_row, text=self._tr("seek_back"), width=9, command=self._seek_backward)
        self.seek_back_btn.pack(side=tk.LEFT, padx=(0, 4))
        self.play_btn = ttk.Button(transport_row, text=self._tr("play"), width=13, command=self._play_preview)
        self.play_btn.pack(side=tk.LEFT, padx=4)
        self.pause_btn = ttk.Button(transport_row, text=self._tr("pause"), width=12, command=self._pause_preview)
        self.pause_btn.pack(side=tk.LEFT, padx=4)
        self.stop_btn = ttk.Button(transport_row, text=self._tr("stop"), width=11, command=self._stop_preview)
        self.stop_btn.pack(side=tk.LEFT, padx=4)
        self.seek_fwd_btn = ttk.Button(transport_row, text=self._tr("seek_fwd"), width=9, command=self._seek_forward)
        self.seek_fwd_btn.pack(side=tk.LEFT, padx=4)

        # Bloc 6 : Journal
        self.log_box = ttk.LabelFrame(self.main_frame, text=self._tr("log_box"), padding=8)
        self.log_box.pack(fill=tk.BOTH, expand=True)

        self.log_text = tk.Text(self.log_box, height=9, wrap=tk.WORD, state=tk.DISABLED)
        self.log_text.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        scrollbar = ttk.Scrollbar(self.log_box, orient=tk.VERTICAL, command=self.log_text.yview)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        self.log_text.configure(yscrollcommand=scrollbar.set)

    def _apply_theme(self) -> None:
        if self.dark_mode:
            bg = "#1e1f24"
            panel_bg = "#262830"
            fg = "#f0f2f5"
            entry_bg = "#2f323c"
            btn_bg = "#343844"
            accent = "#3b82f6"
        else:
            bg = "#f4f5f7"
            panel_bg = "#f4f5f7"
            fg = "#111827"
            entry_bg = "#ffffff"
            btn_bg = "#e5e7eb"
            accent = "#2563eb"

        self.configure(bg=bg)
        try:
            self.style.theme_use("clam")
        except tk.TclError:
            pass

        self.style.configure("TFrame", background=bg, foreground=fg)
        self.style.configure("TLabel", background=panel_bg, foreground=fg)
        self.style.configure("TLabelframe", background=panel_bg, foreground=fg, bordercolor="#6b7280")
        self.style.configure("TLabelframe.Label", background=panel_bg, foreground=fg)
        self.style.configure("TButton", background=btn_bg, foreground=fg, padding=(6, 3))
        self.style.map("TButton", background=[("active", accent)])
        self.style.configure("TEntry", fieldbackground=entry_bg, foreground=fg, insertcolor=fg)
        self.style.configure("TCombobox", fieldbackground=entry_bg, foreground=fg)
        self.style.configure("Horizontal.TScale", background=panel_bg)

        self.log_text.configure(
            bg=entry_bg,
            fg=fg,
            insertbackground=fg,
            selectbackground=accent,
            selectforeground="#ffffff",
        )
        self.dark_btn.configure(text=self._tr("dark_off") if self.dark_mode else self._tr("dark_on"))

    def _toggle_dark_mode(self) -> None:
        self.dark_mode = not self.dark_mode
        self._apply_theme()
        self._log(self._tr("log_dark_on") if self.dark_mode else self._tr("log_dark_off"))

    def _on_translate_click(self) -> None:
        selected_label = self.lang_choice_var.get()
        code_map = {label: code for label, code in LANGUAGE_CHOICES}
        lang_code = code_map.get(selected_label, "fr")
        self._apply_language(lang_code, log_change=True)

    def _apply_language(self, lang_code: str, log_change: bool = True) -> None:
        self.current_lang = lang_code if lang_code in TRANSLATIONS else "fr"
        self.title(self._tr("window_title"))

        self.lang_lbl.configure(text=self._tr("lang_label"))
        self.translate_btn.configure(text=self._tr("lang_button"))
        self.dark_btn.configure(text=self._tr("dark_off") if self.dark_mode else self._tr("dark_on"))
        self.clear_stems_btn.configure(text=self._tr("clear_stems"))

        self.files_box.configure(text=self._tr("files_box"))
        self.source_lbl.configure(text=self._tr("source_label"))
        self.file_btn.configure(text=self._tr("file_btn"))
        self.dir_btn.configure(text=self._tr("dir_btn"))
        self.out_dir_lbl.configure(text=self._tr("out_dir_label"))
        self.model_lbl.configure(text=self._tr("model_label"))
        self.device_lbl.configure(text=self._tr("device_label"))
        self.format_lbl.configure(text=self._tr("format_label"))
        self.tag_lbl.configure(text=self._tr("tag_label"))

        self.trim_box.configure(text=self._tr("trim_box"))
        self.start_lbl.configure(text=self._tr("start_label"))
        self.end_lbl.configure(text=self._tr("end_label"))
        self.duration_lbl.configure(text=self._tr("duration_label"))

        self.vol_box.configure(text=self._tr("vol_box"))
        for stem in STEM_NAMES:
            self.stem_repere_btns[stem].configure(text=self._tr("repere_15"))
            self.stem_mute_btns[stem].configure(text=self._tr("mute_0"))
            self.stem_full_btns[stem].configure(text=self._tr("full_100"))

        self.preset_box.configure(text=self._tr("preset_box"))
        self.profile_lbl.configure(text=self._tr("profile_label"))
        self.preset_lbl.configure(text=self._tr("preset_label"))
        self.load_preset_btn.configure(text=self._tr("load_preset"))
        self.new_name_lbl.configure(text=self._tr("new_name_label"))
        self.save_preset_btn.configure(text=self._tr("save_preset"))

        self.action_box.configure(text=self._tr("action_box"))
        self.prev_start_lbl.configure(text=self._tr("prev_start_label"))
        self.prev_dur_lbl.configure(text=self._tr("prev_dur_label"))
        self.pos_lbl.configure(text=self._tr("pos_label"))
        self.run_sep_btn.configure(text=self._tr("run_sep"))
        self.export_pb_btn.configure(text=self._tr("export_pb"))

        self.seek_back_btn.configure(text=self._tr("seek_back"))
        self.play_btn.configure(text=self._tr("play"))
        self.pause_btn.configure(text=self._tr("pause"))
        self.stop_btn.configure(text=self._tr("stop"))
        self.seek_fwd_btn.configure(text=self._tr("seek_fwd"))

        self.log_box.configure(text=self._tr("log_box"))

        if log_change:
            self._log(self._tr("log_lang_changed").format(lang=self.current_lang.upper()))

    def _clear_all_stems(self) -> None:
        for stem in STEM_NAMES:
            self._set_stem_pct(stem, 100.0)
        self._log(self._tr("log_clear_stems"))

    def _log(self, message: str) -> None:
        self.log_queue.put(message)

    def _poll_logs(self) -> None:
        while not self.log_queue.empty():
            msg = self.log_queue.get_nowait()
            self.log_text.configure(state=tk.NORMAL)
            self.log_text.insert(tk.END, msg + "\n")
            self.log_text.see(tk.END)
            self.log_text.configure(state=tk.DISABLED)

        with self._playback_lock:
            if self._is_playing:
                pos = self._play_base_sec + (time.monotonic() - self._play_started_wall)
            else:
                pos = self._current_pos_sec
        self.position_var.set(f"{max(0.0, pos):.1f}s")

        self.after(120, self._poll_logs)

    def _choose_file(self) -> None:
        path = filedialog.askopenfilename(
            title="Choisir un fichier audio",
            filetypes=[("Audio", "*.mp3 *.wav *.flac *.m4a *.ogg *.aac *.wma"), ("Tous", "*.*")],
        )
        if path:
            self.input_var.set(path)
            self.last_source_stem = Path(path).stem
            start_val = float(self.preview_start_var.get().strip() or 0.0)
            with self._playback_lock:
                self._current_pos_sec = max(0.0, start_val)
                self._is_paused = False

    def _choose_dir(self) -> None:
        path = filedialog.askdirectory(title="Choisir un dossier de morceaux")
        if path:
            self.input_var.set(path)

    def _on_slider_change(self, stem: str, value: float) -> None:
        rounded = round(value, 1)
        label_txt = f"{int(rounded)} %" if rounded.is_integer() else f"{rounded} %"
        self.stem_labels[stem].configure(text=label_txt)

    def _set_stem_pct(self, stem: str, pct: float) -> None:
        self.stem_vars[stem].set(pct)
        self._on_slider_change(stem, pct)

    def _get_volumes_dict(self) -> dict[str, float]:
        return {stem: float(round(var.get(), 2)) for stem, var in self.stem_vars.items()}

    def _refresh_profiles_ui(self) -> None:
        data = load_profiles(self.profiles_path)
        profiles = list(data.keys()) or ["default"]
        self.profile_combo.configure(values=profiles)
        if self.profile_var.get() not in profiles:
            self.profile_var.set(profiles[0])
        self._refresh_presets_combo()

    def _refresh_presets_combo(self) -> None:
        data = load_profiles(self.profiles_path)
        presets = list(data.get(self.profile_var.get(), {}).keys())
        self.preset_combo.configure(values=presets)
        if presets:
            if self.preset_var.get() not in presets:
                self.preset_var.set(presets[0])
        else:
            self.preset_var.set("")

    def _load_selected_preset(self) -> None:
        profile = self.profile_var.get().strip()
        preset = self.preset_var.get().strip()
        if not profile or not preset:
            messagebox.showwarning("Preset manquant", "Sélectionne un profil et un preset.")
            return
        try:
            cfg = get_preset_config(self.profiles_path, profile, preset)
        except Exception as exc:
            messagebox.showerror("Erreur", str(exc))
            return

        if "model" in cfg:
            self.model_var.set(cfg["model"])
        if "format" in cfg:
            self.format_var.set(cfg["format"])
        if "tag" in cfg:
            self.tag_var.set(cfg["tag"])
        if "start" in cfg and cfg["start"] is not None:
            self.start_var.set(str(cfg["start"]))
        if "end" in cfg and cfg["end"] is not None:
            self.end_var.set(str(cfg["end"]))
        if "duration" in cfg and cfg["duration"] is not None:
            self.duration_var.set(str(cfg["duration"]))

        for stem in STEM_NAMES:
            self._set_stem_pct(stem, 100.0)
        for stem, pct in cfg.get("stem_volumes", {}).items():
            key = stem.lower()
            if key in self.stem_vars:
                self._set_stem_pct(key, float(pct))

        self._log(f"Preset '{preset}' chargé depuis le profil '{profile}'.")

    def _save_current_preset(self) -> None:
        profile = self.profile_var.get().strip() or "default"
        preset_name = self.new_preset_name_var.get().strip() or self.preset_var.get().strip()
        if not preset_name:
            messagebox.showwarning("Nom requis", "Saisis un nom de preset dans 'Nouveau nom'.")
            return

        cfg: dict = {
            "description": f"Preset {preset_name} ({self.tag_var.get().strip() or 'playback'})",
            "model": self.model_var.get(),
            "format": self.format_var.get(),
            "tag": self.tag_var.get().strip() or "playback",
            "stem_volumes": self._get_volumes_dict(),
        }
        if self.start_var.get().strip():
            cfg["start"] = self.start_var.get().strip()
        if self.end_var.get().strip():
            cfg["end"] = self.end_var.get().strip()
        if self.duration_var.get().strip():
            cfg["duration"] = self.duration_var.get().strip()

        upsert_preset_in_profile(self.profiles_path, profile, preset_name, cfg)
        self.preset_var.set(preset_name)
        self._refresh_profiles_ui()
        self._log(f"Preset '{preset_name}' sauvegardé dans le profil '{profile}'.")

    def _resolve_stems_dir(self) -> tuple[Path, str] | None:
        if self.last_stems_dir and self.last_stems_dir.exists():
            return self.last_stems_dir, self.last_source_stem

        src_raw = self.input_var.get().strip()
        if not src_raw:
            return None
        src_path = Path(src_raw)
        if src_path.is_file():
            candidate = Path(self.output_dir_var.get().strip() or "stems_output") / self.model_var.get() / src_path.stem
            if candidate.exists():
                return candidate, src_path.stem
        return None

    def _pause_preview(self) -> None:
        with self._playback_lock:
            if not self._is_playing:
                return
            self._current_pos_sec = max(
                0.0, self._play_base_sec + (time.monotonic() - self._play_started_wall)
            )
            self._is_playing = False
            self._is_paused = True
            self._playback_token += 1
            pos = self._current_pos_sec

        try:
            import sounddevice as sd

            sd.stop()
        except Exception:
            pass

        self.position_var.set(f"{pos:.1f}s")
        self._log(f"Pause à {pos:.1f}s.")

    def _stop_preview(self) -> None:
        reset_pos = max(0.0, float(self.preview_start_var.get().strip() or 0.0))
        with self._playback_lock:
            self._current_pos_sec = reset_pos
            self._is_playing = False
            self._is_paused = False
            self._playback_token += 1

        try:
            import sounddevice as sd

            sd.stop()
        except Exception:
            pass

        self.position_var.set(f"{reset_pos:.1f}s")
        self._log(f"Stop — position remise à {reset_pos:.1f}s.")

    def _play_preview(self, start_override: float | None = None) -> None:
        resolved = self._resolve_stems_dir()
        if not resolved:
            messagebox.showinfo(
                "Pistes non disponibles",
                "Lance d'abord la séparation sur un morceau pour pouvoir écouter le playback.",
            )
            return

        stems_dir, _ = resolved
        loaded = load_stems(stems_dir)
        if not loaded:
            messagebox.showwarning("Aucune piste", f"Aucun fichier WAV trouvé dans {stems_dir}.")
            return

        stems, sr = loaded
        total_sec = max(track.shape[0] for track in stems.values()) / float(sr)

        if start_override is not None:
            start_s = max(0.0, min(start_override, total_sec))
        else:
            with self._playback_lock:
                was_paused = self._is_paused
                saved_pos = self._current_pos_sec
            typed_start = float(self.preview_start_var.get().strip() or 0.0)
            start_s = saved_pos if (was_paused or saved_pos > 0.0) else typed_start
            start_s = max(0.0, min(start_s, total_sec))

        dur_raw = float(self.preview_duration_var.get().strip() or 0.0)
        duration_s = None if dur_raw <= 0 else dur_raw

        mix = render_mix_from_stems(stems, self._get_volumes_dict())
        segment = slice_for_preview(mix, sr, start_s, duration_s)

        try:
            import sounddevice as sd

            sd.stop()
        except Exception:
            pass

        with self._playback_lock:
            self._playback_token += 1
            token = self._playback_token
            self._is_playing = True
            self._is_paused = False
            self._current_pos_sec = start_s
            self._play_base_sec = start_s
            self._play_started_wall = time.monotonic()

        self._log(
            f"Lecture à {start_s:.1f}s "
            f"(durée={'fin' if duration_s is None else f'{duration_s:g}s'})..."
        )

        def _play_worker() -> None:
            try:
                import sounddevice as sd

                sd.play(segment, samplerate=sr)
                sd.wait()
            except Exception as exc:
                self._log(f"Erreur de lecture audio : {exc}")
            finally:
                with self._playback_lock:
                    if token == self._playback_token and self._is_playing:
                        played_sec = time.monotonic() - self._play_started_wall
                        self._current_pos_sec = min(total_sec, self._play_base_sec + played_sec)
                        self._is_playing = False
                        self._is_paused = False
                        self._log(f"Lecture terminée ({self._current_pos_sec:.1f}s).")

        threading.Thread(target=_play_worker, daemon=True).start()

    def _seek_by(self, delta_sec: float) -> None:
        with self._playback_lock:
            was_playing = self._is_playing
            base = (
                self._play_base_sec + (time.monotonic() - self._play_started_wall)
                if self._is_playing
                else self._current_pos_sec
            )
            new_pos = max(0.0, base + delta_sec)
            self._current_pos_sec = new_pos
            if self._is_playing:
                self._is_playing = False
                self._playback_token += 1

        try:
            import sounddevice as sd

            sd.stop()
        except Exception:
            pass

        self.position_var.set(f"{new_pos:.1f}s")
        direction = "Avance" if delta_sec >= 0 else "Retour"
        self._log(f"{direction} -> position {new_pos:.1f}s.")

        if was_playing:
            self._play_preview(start_override=new_pos)

    def _seek_backward(self) -> None:
        self._seek_by(-SEEK_STEP_SECONDS)

    def _seek_forward(self) -> None:
        self._seek_by(SEEK_STEP_SECONDS)

    def _export_playback(self) -> None:
        self._stop_preview()

        resolved = self._resolve_stems_dir()
        if not resolved:
            messagebox.showinfo(
                "Pistes non disponibles",
                "Lance d'abord la séparation sur un morceau avant d'exporter le playback.",
            )
            return

        stems_dir, source_stem = resolved
        loaded = load_stems(stems_dir)
        if not loaded:
            messagebox.showwarning("Aucune piste", f"Aucun fichier WAV trouvé dans {stems_dir}.")
            return

        stems, sr = loaded
        mix = render_mix_from_stems(stems, self._get_volumes_dict())
        tag = self.tag_var.get().strip() or "playback"
        fmt = self.format_var.get()

        out_base = build_output_basename(source_stem=source_stem, tag=tag)
        temp_wav = stems_dir / f".tmp_{out_base}.wav"
        sf.write(temp_wav, mix, sr, subtype="FLOAT")

        ext = ".mp3" if fmt == "mp3" else ".wav"
        target = stems_dir / f"{out_base}{ext}"
        converted = convert_audio_file(temp_wav, output_format=fmt, mp3_bitrate=320, remove_source=True)
        if converted != target:
            if target.exists():
                target.unlink()
            converted.replace(target)

        self._log(f"Playback exporté : {target}")
        messagebox.showinfo("Export réussi", f"Fichier créé :\n{target}")

    def _start_separation_thread(self) -> None:
        self._stop_preview()

        src_raw = self.input_var.get().strip()
        if not src_raw:
            messagebox.showwarning("Source manquante", "Sélectionne un fichier audio ou un dossier.")
            return

        try:
            start_sec = parse_timecode(self.start_var.get())
            end_sec = parse_timecode(self.end_var.get())
            duration_sec = parse_timecode(self.duration_var.get())
        except Exception as exc:
            messagebox.showerror("Format de temps invalide", str(exc))
            return

        out_dir = self.output_dir_var.get().strip() or "stems_output"
        model = self.model_var.get()
        device = self.device_var.get()
        fmt = self.format_var.get()
        tag = self.tag_var.get().strip() or "playback"
        vols = self._get_volumes_dict()
        src_path = Path(src_raw)

        self._log("Vérification de l'environnement et démarrage de la séparation...")

        def _worker() -> None:
            try:
                ensure_environment(
                    auto_install=True,
                    check_ffmpeg=(
                        fmt == "mp3"
                        or any(v is not None for v in (start_sec, end_sec, duration_sec))
                    ),
                )
                run_separation(
                    input_path=str(src_path),
                    output_dir=out_dir,
                    model=model,
                    device=device,
                    output_format=fmt,
                    stem_volumes=vols,
                    tag=tag,
                    preview=False,
                    start_sec=start_sec,
                    end_sec=end_sec,
                    duration_sec=duration_sec,
                )
                if src_path.is_file():
                    self.last_source_stem = src_path.stem
                    self.last_stems_dir = Path(out_dir) / model / src_path.stem
                    reset_pos = float(self.preview_start_var.get().strip() or 0.0)
                    with self._playback_lock:
                        self._current_pos_sec = max(0.0, reset_pos)
                        self._is_paused = False
                self._log("Séparation terminée avec succès.")
            except Exception as exc:
                self._log(f"Erreur : {exc}")

        threading.Thread(target=_worker, daemon=True).start()


if __name__ == "__main__":
    app = StemsApp()
    app.mainloop()