# Private Voice Transcriber

Drop audio into `input\` and a text transcript appears in `transcripts\`. It runs **100% on this computer** with no internet.

## How to use
1. Double-click **`run.bat`**.
2. Drop `.mp3` files (or wav/m4a/ogg/flac/aac/wma/opus) into the **`input`** folder.
3. Watch the progress bar. When it finishes, `transcripts\<same name>.txt` is created.

The window keeps watching `input\`, so you can add more files any time. Close it or press Ctrl+C to stop.
Files that already have a transcript are skipped.

Options (add after `run.bat` in a terminal):
- `-l en`: force a language (default is auto-detect)
- `-t`: add `[mm:ss]` timestamps per line
- `-m medium`: use a different model (download it first, see below)
- `--once`: process what's there and exit

## Privacy / offline
- Python, the libraries and the Whisper model all live inside this folder (`.venv\`, `models\`).
- On every run the script forces offline mode **and** blocks all outbound network connections from its own process. Even if a library tried to phone home, it would fail.
- Audio is never copied, uploaded or logged. The only output is the `.txt` in `transcripts\`.
- The internet was used once, during setup (installing libraries and downloading the model).

## Extra models (optional, needs internet once)
```
.venv\Scripts\python.exe transcribe.py --download medium
```
| Model | Size | Notes |
|---|---|---|
| small | ~460MB | installed, good balance |
| medium | ~1.5GB | more accurate, about 3x slower |
| large-v3-turbo | ~1.6GB | best accuracy |
