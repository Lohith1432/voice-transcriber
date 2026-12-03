"""
Private Voice Transcriber: drop audio in  input/  and get text in  transcripts/.

100% local. Once setup has downloaded the model, this script never touches the internet:
  * HF offline mode is forced, and
  * every outbound socket connection from this process is blocked.

Usage:
  python transcribe.py            # transcribe everything new in input/, then keep watching
  python transcribe.py --once     # transcribe what's there now, then exit
  python transcribe.py --download small   # one-time model fetch (setup only)
"""
from __future__ import annotations

import argparse
import os
import shutil
import socket
import sys
import time
from pathlib import Path

APP_DIR = Path(__file__).resolve().parent
INPUT_DIR = APP_DIR / "input"
OUTPUT_DIR = APP_DIR / "transcripts"
MODELS_DIR = APP_DIR / "models"
DEFAULT_MODEL = "small"
MODEL_SIZES = ["tiny", "base", "small", "medium", "large-v3-turbo", "large-v3"]
AUDIO_TYPES = {".mp3", ".wav", ".m4a", ".ogg", ".flac", ".aac", ".wma", ".opus", ".webm", ".mp4"}


# ----------------------------------------------------------------------------- offline lock
def go_offline() -> None:
    os.environ["HF_HUB_OFFLINE"] = "1"
    os.environ["HF_HUB_DISABLE_TELEMETRY"] = "1"

    def _blocked(*_a, **_k):
        raise ConnectionError("Network access is disabled in Private Voice Transcriber.")

    socket.socket.connect = _blocked  # type: ignore[assignment]
    socket.socket.connect_ex = _blocked  # type: ignore[assignment]
    socket.create_connection = _blocked  # type: ignore[assignment]
    socket.getaddrinfo = _blocked  # type: ignore[assignment]


# ----------------------------------------------------------------------------- model
def model_ready(size: str) -> bool:
    return (MODELS_DIR / size / "model.bin").exists()


def download_model(size: str) -> None:
    os.environ["HF_HUB_DISABLE_TELEMETRY"] = "1"
    from faster_whisper.utils import download_model as _dl

    dest = MODELS_DIR / size
    dest.mkdir(parents=True, exist_ok=True)
    print(f"Downloading Whisper '{size}' model to {dest} (one-time)...")
    _dl(size, output_dir=str(dest))
    print("Done. The transcriber now runs fully offline.")


def load_model(size: str):
    if not model_ready(size):
        sys.exit(f"Model '{size}' not found in {MODELS_DIR}. Run setup.ps1 first.")
    from faster_whisper import WhisperModel

    return WhisperModel(str(MODELS_DIR / size), device="cpu", compute_type="int8",
                        cpu_threads=max(1, (os.cpu_count() or 4) - 1))


# ----------------------------------------------------------------------------- progress bar
def fmt_time(sec: float) -> str:
    sec = int(max(sec, 0))
    h, rem = divmod(sec, 3600)
    m, s = divmod(rem, 60)
    return f"{h}:{m:02}:{s:02}" if h else f"{m:02}:{s:02}"


def draw_bar(frac: float, started: float, audio_pos: float, audio_len: float) -> None:
    width = max(10, min(40, shutil.get_terminal_size((80, 20)).columns - 45))
    filled = int(width * frac)
    elapsed = time.time() - started
    eta = (elapsed / frac - elapsed) if frac > 0.01 else 0
    bar = "#" * filled + "-" * (width - filled)
    sys.stdout.write(f"\r  [{bar}] {frac*100:5.1f}%  {fmt_time(audio_pos)}/{fmt_time(audio_len)}"
                     f"  ETA {fmt_time(eta)} ")
    sys.stdout.flush()


# ----------------------------------------------------------------------------- core
def ts(sec: float) -> str:
    return fmt_time(sec) if sec < 3600 else fmt_time(sec)


def transcribe_file(model, src: Path, language: str | None, timestamps: bool) -> Path:
    segments, info = model.transcribe(str(src), language=language, vad_filter=True, beam_size=5)
    total = info.duration or 0.0
    started = time.time()
    lines: list[str] = []
    draw_bar(0.0, started, 0, total)
    for seg in segments:
        text = seg.text.strip()
        lines.append(f"[{ts(seg.start)}] {text}" if timestamps else text)
        if total:
            draw_bar(min(seg.end / total, 1.0), started, seg.end, total)
    draw_bar(1.0, started, total, total)
    print(f"\n  done in {fmt_time(time.time() - started)}  (language: {info.language})")

    OUTPUT_DIR.mkdir(exist_ok=True)
    out = OUTPUT_DIR / f"{src.stem}.txt"
    tmp = out.with_suffix(".txt.part")
    tmp.write_text(("\n" if timestamps else " ").join(lines).strip() + "\n", encoding="utf-8")
    tmp.replace(out)
    return out


def pending_files() -> list[Path]:
    files = []
    for p in sorted(INPUT_DIR.iterdir()):
        if p.is_file() and p.suffix.lower() in AUDIO_TYPES and not (OUTPUT_DIR / f"{p.stem}.txt").exists():
            files.append(p)
    return files


def is_stable(p: Path, wait: float = 1.0) -> bool:
    """Skip files that are still being copied in."""
    try:
        a = p.stat().st_size
        time.sleep(wait)
        return a > 0 and a == p.stat().st_size
    except OSError:
        return False


def main() -> int:
    ap = argparse.ArgumentParser(description="Local, offline audio-to-text: input/ -> transcripts/")
    ap.add_argument("-m", "--model", default=DEFAULT_MODEL, choices=MODEL_SIZES)
    ap.add_argument("-l", "--language", default=None, help="e.g. en, hi, te (default: auto-detect)")
    ap.add_argument("-t", "--timestamps", action="store_true", help="add [mm:ss] before each line")
    ap.add_argument("--once", action="store_true", help="process current files then exit (no watching)")
    ap.add_argument("--download", metavar="SIZE", choices=MODEL_SIZES, help="one-time model download")
    args = ap.parse_args()

    if args.download:
        download_model(args.download)
        return 0

    go_offline()
    INPUT_DIR.mkdir(exist_ok=True)
    OUTPUT_DIR.mkdir(exist_ok=True)
    print("Private Voice Transcriber  (offline: network blocked)")
    print(f"  drop audio in : {INPUT_DIR}")
    print(f"  transcripts in: {OUTPUT_DIR}")
    print(f"  loading '{args.model}' model...")
    model = load_model(args.model)

    failed: set[Path] = set()
    announced_idle = False
    try:
        while True:
            todo = [p for p in pending_files() if p not in failed]
            for i, src in enumerate(todo, 1):
                if not is_stable(src):
                    continue
                print(f"\n({i}/{len(todo)}) {src.name}")
                try:
                    out = transcribe_file(model, src, args.language, args.timestamps)
                    print(f"  -> {out}")
                except Exception as e:  # noqa: BLE001
                    failed.add(src)
                    print(f"\n  FAILED: {e}")
                announced_idle = False
            if args.once:
                return 1 if failed else 0
            if not announced_idle:
                print("\nWaiting for new files in input/ ... (Ctrl+C to stop)")
                announced_idle = True
            time.sleep(2)
    except KeyboardInterrupt:
        print("\nStopped.")
        return 0


if __name__ == "__main__":
    sys.exit(main())
