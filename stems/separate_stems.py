from __future__ import annotations

import argparse
import importlib.util
import json
from pathlib import Path
import platform
import re
import shutil
import subprocess
import sys
import tempfile

AUDIO_EXTENSIONS = {".mp3", ".wav", ".flac", ".m4a", ".ogg", ".aac", ".wma"}
DEFAULT_PROFILES_FILE = "presets_profiles.json"

DEFAULT_PROFILES_DATA: dict[str, dict[str, dict]] = {
    "default": {
        "repere_guitare": {
            "description": "Guitare à 15 % en repère, voix coupée",
            "tag": "repere_guitare",
            "format": "mp3",
            "stem_volumes": {"guitar": 15.0, "vocals": 0.0},
        },
        "repere_basse": {
            "description": "Basse à 12 % en repère, voix coupée",
            "tag": "repere_basse",
            "format": "mp3",
            "stem_volumes": {"bass": 12.0, "vocals": 0.0},
        },
        "sans_voix": {
            "description": "Instrumental sans voix (voix à 0 %)",
            "tag": "instrumental",
            "format": "mp3",
            "stem_volumes": {"vocals": 0.0},
        },
    }
}

REQUIRED_PACKAGES: list[tuple[str, str]] = [
    ("numpy", "numpy"),
    ("soundfile", "soundfile"),
    ("sounddevice", "sounddevice"),
    ("torch", "torch"),
    ("demucs", "demucs"),
]


def check_python_version(min_version: tuple[int, int] = (3, 9)) -> None:
    current = sys.version_info[:2]
    version_str = f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}"

    if current < min_version:
        raise RuntimeError(
            f"Version de Python incompatible ({version_str}). "
            f"Installe Python {min_version[0]}.{min_version[1]} ou supérieur."
        )

    if current >= (3, 13):
        print(
            f"Attention : Python {version_str} détecté. Certaines versions de PyTorch/Demucs "
            "sont plus stables sous Python 3.10 à 3.12."
        )
    else:
        print(f"Version de Python validée : {version_str}")


def is_module_installed(module_name: str) -> bool:
    return importlib.util.find_spec(module_name) is not None


def install_pip_packages(packages: list[str]) -> None:
    if not packages:
        return
    print(f"Installation automatique des paquets manquants : {', '.join(packages)}...")
    cmd = [sys.executable, "-m", "pip", "install", "-U", *packages]
    subprocess.run(cmd, check=True)


def try_install_ffmpeg() -> bool:
    if shutil.which("ffmpeg") is not None:
        return True

    system = platform.system().lower()
    print("ffmpeg n'est pas détecté sur le système (utile pour le MP3, la découpe et certains formats).")

    install_cmd: list[str] | None = None
    if system == "windows" and shutil.which("winget"):
        install_cmd = ["winget", "install", "-e", "--id", "Gyan.FFmpeg", "--silent"]
    elif system == "darwin" and shutil.which("brew"):
        install_cmd = ["brew", "install", "ffmpeg"]
    elif system == "linux" and shutil.which("apt-get"):
        subprocess.run(["sudo", "apt-get", "update"], check=False)
        install_cmd = ["sudo", "apt-get", "install", "-y", "ffmpeg"]

    if install_cmd:
        try:
            print(f"Tentative d'installation de ffmpeg ({' '.join(install_cmd)})...")
            subprocess.run(install_cmd, check=True)
        except Exception as exc:
            print(f"Installation automatique de ffmpeg impossible ({exc}).")

    if shutil.which("ffmpeg") is not None:
        print("ffmpeg est maintenant installé et prêt.")
        return True

    print(
        "Installe ffmpeg manuellement si besoin (ex. : 'winget install Gyan.FFmpeg', "
        "'brew install ffmpeg' ou 'sudo apt install ffmpeg')."
    )
    return False


def ensure_environment(auto_install: bool = True, check_ffmpeg: bool = True) -> None:
    check_python_version()

    missing_pip = [
        pip_pkg for mod_name, pip_pkg in REQUIRED_PACKAGES if not is_module_installed(mod_name)
    ]

    if missing_pip:
        if not auto_install:
            raise RuntimeError(
                f"Dépendances Python manquantes : {', '.join(missing_pip)}. "
                "Relance sans --no-auto-install ou installe-les avec pip."
            )
        install_pip_packages(missing_pip)

        still_missing = [
            pip_pkg for mod_name, pip_pkg in REQUIRED_PACKAGES if not is_module_installed(mod_name)
        ]
        if still_missing:
            raise RuntimeError(
                f"Impossible de charger les modules après installation : {', '.join(still_missing)}"
            )
    else:
        print("Toutes les dépendances Python sont déjà installées.")

    if check_ffmpeg:
        try_install_ffmpeg()


def load_profiles(profiles_path: Path) -> dict[str, dict[str, dict]]:
    if not profiles_path.exists():
        profiles_path.parent.mkdir(parents=True, exist_ok=True)
        with profiles_path.open("w", encoding="utf-8") as f:
            json.dump(DEFAULT_PROFILES_DATA, f, indent=2, ensure_ascii=False)
        return json.loads(json.dumps(DEFAULT_PROFILES_DATA))

    with profiles_path.open("r", encoding="utf-8") as f:
        data = json.load(f)

    if not isinstance(data, dict):
        raise ValueError(f"Format de fichier de profils invalide : {profiles_path}")
    return data


def save_profiles(profiles_path: Path, data: dict[str, dict[str, dict]]) -> None:
    profiles_path.parent.mkdir(parents=True, exist_ok=True)
    with profiles_path.open("w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)


def list_profiles_and_presets(profiles_path: Path) -> None:
    data = load_profiles(profiles_path)
    print(f"\nProfils enregistrés dans : {profiles_path}")
    for profile_name, presets in data.items():
        print(f"\nProfil [{profile_name}] :")
        if not presets:
            print("  (aucun preset)")
            continue
        for preset_name, cfg in presets.items():
            vols = cfg.get("stem_volumes", {})
            vols_str = ", ".join(f"{k}={v:g}%" for k, v in vols.items()) if vols else "défaut (100 %)"
            tag = cfg.get("tag", "playback")
            fmt = cfg.get("format", "wav24")
            model = cfg.get("model", "htdemucs_6s")
            desc = cfg.get("description", "")
            print(f"  - {preset_name} : {vols_str} | tag='{tag}' | format={fmt} | modèle={model}")
            if cfg.get("start") or cfg.get("end") or cfg.get("duration"):
                print(
                    f"    découpe : start={cfg.get('start') or '-'}, "
                    f"end={cfg.get('end') or '-'}, duration={cfg.get('duration') or '-'}"
                )
            if desc:
                print(f"    note : {desc}")


def upsert_preset_in_profile(
    profiles_path: Path,
    profile_name: str,
    preset_name: str,
    preset_cfg: dict,
) -> None:
    data = load_profiles(profiles_path)
    profile_presets = data.setdefault(profile_name, {})
    profile_presets[preset_name] = preset_cfg
    save_profiles(profiles_path, data)
    print(f"Preset '{preset_name}' sauvegardé dans le profil '{profile_name}' ({profiles_path}).")


def get_preset_config(profiles_path: Path, profile_name: str, preset_name: str) -> dict:
    data = load_profiles(profiles_path)
    if profile_name not in data:
        raise KeyError(
            f"Profil '{profile_name}' introuvable dans {profiles_path}. "
            f"Profils disponibles : {', '.join(data.keys())}"
        )
    profile_presets = data[profile_name]
    if preset_name not in profile_presets:
        raise KeyError(
            f"Preset '{preset_name}' introuvable dans le profil '{profile_name}'. "
            f"Presets disponibles : {', '.join(profile_presets.keys()) or 'aucun'}"
        )
    return dict(profile_presets[preset_name])


def parse_timecode(raw_value: str | None) -> float | None:
    if raw_value is None:
        return None
    s = raw_value.strip()
    if not s:
        return None

    if ":" not in s:
        val = float(s.replace(",", "."))
        if val < 0:
            raise ValueError(f"Temps négatif interdit : '{raw_value}'.")
        return val

    parts = s.split(":")
    if len(parts) not in (2, 3):
        raise ValueError(
            f"Format de temps invalide : '{raw_value}'. Utilise 'ss', 'mm:ss' ou 'hh:mm:ss'."
        )

    nums: list[float] = []
    for p in parts:
        num = float(p.strip().replace(",", "."))
        if num < 0:
            raise ValueError(f"Temps négatif interdit : '{raw_value}'.")
        nums.append(num)

    if len(nums) == 2:
        minutes, seconds = nums
        return minutes * 60.0 + seconds

    hours, minutes, seconds = nums
    return hours * 3600.0 + minutes * 60.0 + seconds


def format_seconds_for_filename(seconds: float) -> str:
    total_sec = max(0, int(round(seconds)))
    mins, secs = divmod(total_sec, 60)
    if mins > 0:
        return f"{mins}m{secs:02d}s"
    return f"{secs}s"


def sanitize_filename_part(text: str) -> str:
    cleaned = re.sub(r'[\\/:*?"<>|]+', "_", text.strip())
    cleaned = "_".join(cleaned.split())
    return cleaned or "segment"


def trim_audio_file(
    source_file: Path,
    temp_dir: Path,
    start_sec: float | None,
    end_sec: float | None,
    duration_sec: float | None,
) -> tuple[Path, str]:
    effective_start = start_sec if start_sec is not None else 0.0

    if duration_sec is not None:
        if duration_sec <= 0:
            raise ValueError("La durée (--duration) doit être supérieure à 0.")
        effective_end = effective_start + duration_sec
        if end_sec is not None:
            effective_end = min(effective_end, end_sec)
    else:
        effective_end = end_sec

    if effective_end is not None and effective_end <= effective_start:
        raise ValueError(
            f"La fin ({effective_end:.2f}s) doit être supérieure au début ({effective_start:.2f}s)."
        )

    has_trim = (effective_start > 0.0) or (effective_end is not None)
    if not has_trim:
        return source_file, ""

    start_label = format_seconds_for_filename(effective_start)
    if effective_end is not None:
        range_label = f"de_{start_label}_a_{format_seconds_for_filename(effective_end)}"
    else:
        range_label = f"depuis_{start_label}"

    trimmed_path = temp_dir / f"{source_file.stem}__{sanitize_filename_part(range_label)}.wav"

    if shutil.which("ffmpeg") is not None:
        cmd = ["ffmpeg", "-y", "-i", str(source_file), "-ss", f"{effective_start:.3f}"]
        if effective_end is not None:
            cmd.extend(["-to", f"{effective_end:.3f}"])
        cmd.extend(["-c:a", "pcm_f32le", str(trimmed_path)])
        subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return trimmed_path, range_label

    import soundfile as sf

    info = sf.info(str(source_file))
    sr = info.samplerate
    start_frame = min(info.frames, max(0, int(effective_start * sr)))
    if effective_end is not None:
        end_frame = min(info.frames, max(start_frame, int(effective_end * sr)))
    else:
        end_frame = info.frames

    data, _ = sf.read(
        str(source_file),
        start=start_frame,
        stop=end_frame,
        dtype="float32",
    )
    sf.write(trimmed_path, data, sr, subtype="FLOAT")
    return trimmed_path, range_label


def detect_device(requested_device: str) -> str:
    if requested_device != "auto":
        return requested_device

    try:
        import torch

        if torch.cuda.is_available():
            gpu_name = torch.cuda.get_device_name(0)
            print(f"GPU détecté : {gpu_name} -> utilisation de CUDA.")
            return "cuda"
    except ImportError:
        pass

    print("Aucun GPU CUDA détecté -> utilisation du CPU.")
    return "cpu"


def parse_stem_volumes(entries: list[str] | None) -> dict[str, float]:
    volumes: dict[str, float] = {}
    if not entries:
        return volumes

    for entry in entries:
        if "=" not in entry:
            raise ValueError(
                f"Format invalide : '{entry}'. Attendu : 'nom_piste=pourcentage' (ex. guitar=15)."
            )
        stem_name, raw_pct = entry.split("=", 1)
        stem_key = stem_name.strip().lower()
        if not stem_key:
            raise ValueError(f"Nom de piste vide dans : '{entry}'.")

        try:
            pct = float(raw_pct.strip().rstrip("%"))
        except ValueError as exc:
            raise ValueError(f"Pourcentage invalide dans : '{entry}'.") from exc

        if pct < 0:
            raise ValueError(f"Le pourcentage ne peut pas être négatif dans : '{entry}'.")

        volumes[stem_key] = pct

    return volumes


def parse_inline_adjustment(raw_text: str, current_volumes: dict[str, float]) -> dict[str, float]:
    updated = dict(current_volumes)
    tokens = [t.strip() for t in raw_text.replace(",", " ").split() if t.strip()]
    if not tokens:
        return updated

    if len(tokens) == 1 and "=" not in tokens[0]:
        pct = float(tokens[0].rstrip("%"))
        if pct < 0:
            raise ValueError("Le pourcentage ne peut pas être négatif.")
        target_keys = list(updated.keys()) if updated else ["guitar"]
        for key in target_keys:
            updated[key] = pct
        return updated

    parsed_updates = parse_stem_volumes(tokens)
    updated.update(parsed_updates)
    return updated


def build_demucs_command(
    input_files: list[Path],
    output_dir: Path,
    model: str,
    device: str,
    shifts: int = 1,
) -> list[str]:
    cmd = [
        sys.executable,
        "-m",
        "demucs",
        "-n",
        model,
        "-d",
        device,
        "--shifts",
        str(shifts),
        "-o",
        str(output_dir),
    ]
    cmd.extend(str(f) for f in input_files)
    return cmd


def convert_audio_file(
    wav_path: Path,
    output_format: str,
    mp3_bitrate: int = 320,
    remove_source: bool = False,
) -> Path:
    import soundfile as sf

    if output_format == "wav24":
        target = wav_path.with_suffix(".wav")
        data, sr = sf.read(wav_path, dtype="float32")
        sf.write(target, data, sr, subtype="PCM_24")
        if remove_source and target != wav_path and wav_path.exists():
            wav_path.unlink()
        return target

    if output_format == "wav32":
        target = wav_path.with_suffix(".wav")
        data, sr = sf.read(wav_path, dtype="float32")
        sf.write(target, data, sr, subtype="FLOAT")
        if remove_source and target != wav_path and wav_path.exists():
            wav_path.unlink()
        return target

    if output_format == "mp3":
        if shutil.which("ffmpeg") is None:
            raise RuntimeError("ffmpeg est requis pour exporter en MP3.")
        target = wav_path.with_suffix(".mp3")
        cmd = [
            "ffmpeg",
            "-y",
            "-i",
            str(wav_path),
            "-codec:a",
            "libmp3lame",
            "-b:a",
            f"{mp3_bitrate}k",
            str(target),
        ]
        subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        if remove_source and wav_path.exists():
            wav_path.unlink()
        return target

    raise ValueError(f"Format de sortie non supporté : {output_format}")


def sanitize_tag(tag: str) -> str:
    cleaned = "_".join(tag.strip().split())
    for ch in r'\/:*?"<>|':
        cleaned = cleaned.replace(ch, "_")
    return cleaned or "playback"


def build_output_basename(source_stem: str, tag: str, range_label: str = "") -> str:
    clean_tag = sanitize_tag(tag)
    if range_label:
        return f"{source_stem}_{clean_tag}_{range_label}"
    return f"{source_stem}_{clean_tag}"


def load_stems(stems_dir: Path):
    import numpy as np
    import soundfile as sf

    stem_files = [
        p for p in sorted(stems_dir.glob("*.wav")) if not p.name.startswith(".tmp_")
    ]
    if not stem_files:
        return None

    stems: dict[str, np.ndarray] = {}
    sample_rate: int | None = None

    for stem_file in stem_files:
        stem_name = stem_file.stem.lower()
        audio, sr = sf.read(stem_file, dtype="float32")
        if sample_rate is None:
            sample_rate = sr
        elif sr != sample_rate:
            raise ValueError(f"Sample rate incompatible dans {stem_file} ({sr} != {sample_rate})")
        stems[stem_name] = audio

    if not stems or sample_rate is None:
        return None

    return stems, sample_rate


def render_mix_from_stems(stems: dict, stem_volumes: dict[str, float]):
    import numpy as np

    max_len = max(track.shape[0] for track in stems.values())
    first_track = next(iter(stems.values()))
    channels = first_track.shape[1] if first_track.ndim > 1 else 1

    mix = (
        np.zeros((max_len, channels), dtype=np.float32)
        if channels > 1
        else np.zeros(max_len, dtype=np.float32)
    )

    for stem_name, track in stems.items():
        pct = stem_volumes.get(stem_name, 100.0)
        gain = pct / 100.0
        scaled = track * gain
        if scaled.shape[0] < max_len:
            pad_width = (
                ((0, max_len - scaled.shape[0]), (0, 0))
                if channels > 1
                else (0, max_len - scaled.shape[0])
            )
            scaled = np.pad(scaled, pad_width, mode="constant")
        mix += scaled

    peak = float(np.max(np.abs(mix)))
    if peak > 0.99:
        mix = mix * (0.99 / peak)

    return mix


def slice_for_preview(mix, sample_rate: int, preview_start: float = 0.0, preview_duration: float | None = 30.0):
    total_samples = mix.shape[0]
    start_idx = max(0, int(preview_start * sample_rate))
    if start_idx >= total_samples:
        return mix

    if preview_duration is None or preview_duration <= 0:
        return mix[start_idx:]

    end_idx = min(total_samples, start_idx + int(preview_duration * sample_rate))
    return mix[start_idx:end_idx]


def play_segment(segment, sample_rate: int, temp_wav_for_fallback: Path | None = None) -> None:
    played = False
    try:
        import sounddevice as sd

        sd.play(segment, samplerate=sample_rate)
        sd.wait()
        played = True
    except KeyboardInterrupt:
        try:
            import sounddevice as sd

            sd.stop()
        except Exception:
            pass
        print("\nPré-écoute interrompue.")
        played = True
    except ImportError:
        print("Module 'sounddevice' non installé (pip install sounddevice).")
    except Exception as exc:
        print(f"Lecture directe impossible via sounddevice ({exc}).")

    if not played and temp_wav_for_fallback and temp_wav_for_fallback.exists() and shutil.which("ffplay"):
        try:
            subprocess.run(
                ["ffplay", "-nodisp", "-autoexit", "-loglevel", "quiet", str(temp_wav_for_fallback)],
                check=True,
            )
            played = True
        except Exception:
            pass

    if not played:
        print("Aucune lecture audio n'a pu être lancée automatiquement.")


def format_volumes_summary(stem_volumes: dict[str, float]) -> str:
    if not stem_volumes:
        return "toutes les pistes à 100 %"
    return ", ".join(f"{k}={v:g}%" for k, v in sorted(stem_volumes.items()))


def preview_and_confirm_mix(
    stems: dict,
    sample_rate: int,
    stem_volumes: dict[str, float],
    preview_start: float,
    preview_duration: float | None,
    work_dir: Path,
):
    import soundfile as sf

    active_volumes = dict(stem_volumes)
    mix = render_mix_from_stems(stems, active_volumes)

    while True:
        duration_label = "fin du morceau" if not preview_duration else f"{preview_duration:g}s"
        print(f"\nRéglages actifs : {format_volumes_summary(active_volumes)}")
        print(f"Pré-écoute de {preview_start:g}s jusqu'à +{duration_label}... (Ctrl+C pour couper)")

        segment = slice_for_preview(mix, sample_rate, preview_start, preview_duration)
        temp_preview_wav = work_dir / ".tmp_preview_slice.wav"
        sf.write(temp_preview_wav, segment, sample_rate, subtype="FLOAT")

        try:
            play_segment(segment, sample_rate, temp_wav_for_fallback=temp_preview_wav)
        finally:
            if temp_preview_wav.exists():
                temp_preview_wav.unlink()

        while True:
            choice = input(
                "Action : [o] Exporter | [r] Réajuster les % | [n] Annuler l'export : "
            ).strip().lower()

            if choice in {"o", "oui", "y", "yes"}:
                return True, mix, active_volumes

            if choice in {"n", "non", "no", ""}:
                return False, mix, active_volumes

            if choice in {"r", "reajuster", "réajuster"}:
                raw_adj = input(
                    "Nouveaux pourcentages (ex. 'guitar=20 vocals=0' ou '15') : "
                ).strip()
                try:
                    active_volumes = parse_inline_adjustment(raw_adj, active_volumes)
                    mix = render_mix_from_stems(stems, active_volumes)
                    break
                except ValueError as exc:
                    print(f"Réglage invalide : {exc}")
            else:
                print("Réponds par 'o' (exporter), 'r' (réajuster) ou 'n' (annuler).")


def create_custom_mix(
    stems_dir: Path,
    source_stem: str,
    tag: str,
    stem_volumes: dict[str, float],
    output_format: str,
    mp3_bitrate: int = 320,
    preview: bool = False,
    preview_start: float = 0.0,
    preview_duration: float | None = 30.0,
    range_label: str = "",
) -> Path | None:
    import soundfile as sf

    loaded = load_stems(stems_dir)
    if loaded is None:
        return None

    stems, sample_rate = loaded
    active_volumes = dict(stem_volumes)

    if preview:
        should_export, mix, active_volumes = preview_and_confirm_mix(
            stems=stems,
            sample_rate=sample_rate,
            stem_volumes=active_volumes,
            preview_start=preview_start,
            preview_duration=preview_duration,
            work_dir=stems_dir,
        )
        if not should_export:
            print("Export annulé pour ce mixage.")
            return None
    else:
        mix = render_mix_from_stems(stems, active_volumes)

    out_basename = build_output_basename(source_stem=source_stem, tag=tag, range_label=range_label)
    temp_wav = stems_dir / f".tmp_{out_basename}.wav"
    sf.write(temp_wav, mix, sample_rate, subtype="FLOAT")

    final_ext = ".mp3" if output_format == "mp3" else ".wav"
    final_target = stems_dir / f"{out_basename}{final_ext}"
    converted = convert_audio_file(
        wav_path=temp_wav,
        output_format=output_format,
        mp3_bitrate=mp3_bitrate,
        remove_source=True,
    )
    if converted != final_target:
        if final_target.exists():
            final_target.unlink()
        converted.replace(final_target)

    return final_target


def collect_audio_files(input_path: Path, recursive: bool = False) -> list[Path]:
    if not input_path.exists():
        raise FileNotFoundError(f"Chemin introuvable : {input_path}")

    if input_path.is_file():
        if input_path.suffix.lower() not in AUDIO_EXTENSIONS:
            raise ValueError(f"Extension audio non supportée : {input_path.suffix}")
        return [input_path]

    pattern = "**/*" if recursive else "*"
    files = sorted(
        p
        for p in input_path.glob(pattern)
        if p.is_file() and p.suffix.lower() in AUDIO_EXTENSIONS
    )
    if not files:
        raise FileNotFoundError(f"Aucun fichier audio trouvé dans : {input_path}")
    return files


def run_separation(
    input_path: str,
    output_dir: str = "stems_output",
    model: str = "htdemucs_6s",
    device: str = "auto",
    output_format: str = "wav24",
    mp3_bitrate: int = 320,
    shifts: int = 1,
    recursive: bool = False,
    stem_volumes: dict[str, float] | None = None,
    tag: str = "playback",
    preview: bool = False,
    preview_start: float = 0.0,
    preview_duration: float | None = 30.0,
    start_sec: float | None = None,
    end_sec: float | None = None,
    duration_sec: float | None = None,
) -> None:
    src = Path(input_path)
    dst = Path(output_dir)
    dst.mkdir(parents=True, exist_ok=True)

    audio_files = collect_audio_files(src, recursive=recursive)
    resolved_device = detect_device(device)
    effective_volumes = stem_volumes or {}

    with tempfile.TemporaryDirectory(prefix="demucs_trim_") as tmp_str:
        tmp_dir = Path(tmp_str)
        prepared_files: list[Path] = []
        demucs_stem_to_meta: dict[str, tuple[str, str]] = {}

        for audio_file in audio_files:
            prepared_path, range_label = trim_audio_file(
                source_file=audio_file,
                temp_dir=tmp_dir,
                start_sec=start_sec,
                end_sec=end_sec,
                duration_sec=duration_sec,
            )
            prepared_files.append(prepared_path)
            demucs_stem_to_meta[prepared_path.stem] = (audio_file.stem, range_label)

        print(f"{len(prepared_files)} fichier(s) à traiter avec le modèle '{model}'...")
        cmd = build_demucs_command(
            input_files=prepared_files,
            output_dir=dst,
            model=model,
            device=resolved_device,
            shifts=shifts,
        )
        subprocess.run(cmd, check=True)

    for demucs_stem, (orig_stem, range_label) in demucs_stem_to_meta.items():
        track_stems_dir = dst / model / demucs_stem
        if not track_stems_dir.exists():
            continue

        if effective_volumes:
            playback_file = create_custom_mix(
                stems_dir=track_stems_dir,
                source_stem=orig_stem,
                tag=tag,
                stem_volumes=effective_volumes,
                output_format=output_format,
                mp3_bitrate=mp3_bitrate,
                preview=preview,
                preview_start=preview_start,
                preview_duration=preview_duration,
                range_label=range_label,
            )
            if playback_file:
                print(f"Playback exporté : {playback_file}")

        if output_format != "wav32":
            for stem_wav in sorted(track_stems_dir.glob("*.wav")):
                if stem_wav.name.startswith(".tmp_"):
                    continue
                convert_audio_file(
                    wav_path=stem_wav,
                    output_format=output_format,
                    mp3_bitrate=mp3_bitrate,
                    remove_source=True,
                )

    print(f"Terminé ! Fichiers disponibles dans : {dst / model}")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Séparation d'instruments avec profils/presets, découpe temporelle, pré-écoute et export <origine>_<tag>."
    )
    parser.add_argument("input_path", nargs="?", help="Chemin vers un fichier audio ou un dossier.")
    parser.add_argument("-o", "--output-dir", default="stems_output", help="Dossier de sortie.")
    parser.add_argument("-m", "--model", default="htdemucs_6s", help="Modèle Demucs (défaut : htdemucs_6s).")
    parser.add_argument("-d", "--device", choices=["auto", "cuda", "cpu"], default="auto", help="Matériel.")
    parser.add_argument("-f", "--format", choices=["wav24", "wav32", "mp3"], default="wav24", help="Format de sortie.")
    parser.add_argument("--mp3-bitrate", type=int, default=320, help="Débit MP3 en kbps (défaut : 320).")
    parser.add_argument("--shifts", type=int, default=1, help="Décalages temporels Demucs (défaut : 1).")
    parser.add_argument("-r", "--recursive", action="store_true", help="Inclure les sous-dossiers.")
    parser.add_argument(
        "--start",
        help="Début de conversion : secondes (ex. 45) ou mm:ss / hh:mm:ss (ex. 01:15).",
    )
    parser.add_argument(
        "--end",
        help="Fin de conversion : secondes (ex. 120) ou mm:ss / hh:mm:ss (ex. 02:30).",
    )
    parser.add_argument(
        "--duration",
        help="Durée à convertir à partir du début : secondes (ex. 60) ou mm:ss (ex. 01:30).",
    )
    parser.add_argument(
        "--stem-vol",
        nargs="+",
        help="Volume par piste en pourcentage : 'piste=pct' (ex. guitar=15 vocals=0).",
    )
    parser.add_argument(
        "--duck-stem",
        nargs="+",
        help="Raccourci : piste(s) à réduire au pourcentage de --duck-pct.",
    )
    parser.add_argument(
        "--duck-pct",
        type=float,
        help="Pourcentage appliqué à --duck-stem (0 à 100).",
    )
    parser.add_argument(
        "--tag",
        default="playback",
        help="Petit mot ajouté après le nom d'origine : <origine>_<tag> (défaut : playback).",
    )
    parser.add_argument(
        "--preview",
        action="store_true",
        help="Joue un extrait du playback avant l'export avec possibilité de réajuster les %.",
    )
    parser.add_argument(
        "--preview-start",
        type=float,
        default=0.0,
        help="Début de la pré-écoute en secondes (défaut : 0).",
    )
    parser.add_argument(
        "--preview-duration",
        type=float,
        default=30.0,
        help="Durée de la pré-écoute en secondes (défaut : 30 ; 0 = jusqu'à la fin).",
    )
    parser.add_argument(
        "--profiles-file",
        default=DEFAULT_PROFILES_FILE,
        help=f"Fichier JSON contenant les profils et presets (défaut : {DEFAULT_PROFILES_FILE}).",
    )
    parser.add_argument(
        "--profile",
        default="default",
        help="Nom du profil à utiliser ou dans lequel sauvegarder un preset (défaut : default).",
    )
    parser.add_argument(
        "--preset",
        help="Nom du preset à charger dans le profil sélectionné.",
    )
    parser.add_argument(
        "--save-preset",
        help="Sauvegarde la configuration courante sous ce nom de preset dans --profile.",
    )
    parser.add_argument(
        "--preset-desc",
        default="",
        help="Description optionnelle associée à --save-preset.",
    )
    parser.add_argument(
        "--list-presets",
        action="store_true",
        help="Affiche tous les profils et presets disponibles puis quitte.",
    )
    parser.add_argument(
        "--no-auto-install",
        action="store_true",
        help="Désactive l'installation automatique des dépendances au démarrage.",
    )
    return parser.parse_args()


if __name__ == "__main__":
    args = parse_args()
    profiles_path = Path(args.profiles_file)

    if args.list_presets:
        load_profiles(profiles_path)
        list_profiles_and_presets(profiles_path)
        sys.exit(0)

    preset_cfg: dict = {}
    if args.preset:
        preset_cfg = get_preset_config(profiles_path, args.profile, args.preset)

    model = args.model if args.model != "htdemucs_6s" else preset_cfg.get("model", args.model)
    output_format = args.format if args.format != "wav24" else preset_cfg.get("format", args.format)
    tag = args.tag if args.tag != "playback" else preset_cfg.get("tag", args.tag)

    raw_start = args.start if args.start is not None else preset_cfg.get("start")
    raw_end = args.end if args.end is not None else preset_cfg.get("end")
    raw_duration = args.duration if args.duration is not None else preset_cfg.get("duration")

    volumes: dict[str, float] = dict(preset_cfg.get("stem_volumes", {}))
    volumes.update(parse_stem_volumes(args.stem_vol))

    if args.duck_stem:
        if args.duck_pct is None:
            raise SystemExit("Erreur : précise --duck-pct lorsque --duck-stem est utilisé.")
        for stem in args.duck_stem:
            key = stem.strip().lower()
            volumes.setdefault(key, args.duck_pct)

    if args.save_preset:
        cfg_to_save: dict = {
            "description": args.preset_desc or preset_cfg.get("description", ""),
            "model": model,
            "format": output_format,
            "tag": tag,
            "stem_volumes": volumes,
        }
        if raw_start is not None:
            cfg_to_save["start"] = raw_start
        if raw_end is not None:
            cfg_to_save["end"] = raw_end
        if raw_duration is not None:
            cfg_to_save["duration"] = raw_duration

        upsert_preset_in_profile(
            profiles_path=profiles_path,
            profile_name=args.profile,
            preset_name=args.save_preset,
            preset_cfg=cfg_to_save,
        )
        if not args.input_path:
            sys.exit(0)

    if not args.input_path:
        raise SystemExit("Erreur : indique un chemin vers un fichier audio ou un dossier (ou utilise --list-presets).")

    start_sec = parse_timecode(raw_start)
    end_sec = parse_timecode(raw_end)
    duration_sec = parse_timecode(raw_duration)

    has_trim_request = (start_sec is not None) or (end_sec is not None) or (duration_sec is not None)

    ensure_environment(
        auto_install=not args.no_auto_install,
        check_ffmpeg=(output_format == "mp3" or args.preview or has_trim_request),
    )

    duration = None if args.preview_duration == 0 else args.preview_duration

    run_separation(
        input_path=args.input_path,
        output_dir=args.output_dir,
        model=model,
        device=args.device,
        output_format=output_format,
        mp3_bitrate=args.mp3_bitrate,
        shifts=args.shifts,
        recursive=args.recursive,
        stem_volumes=volumes,
        tag=tag,
        preview=args.preview,
        preview_start=args.preview_start,
        preview_duration=duration,
        start_sec=start_sec,
        end_sec=end_sec,
        duration_sec=duration_sec,
    )