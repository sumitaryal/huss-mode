"""Native hook entry point and manual sound check. Uses only the Python standard library."""

import hashlib
import json
import os
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
import time
import wave

DEFAULT_SOUND = Path(__file__).resolve().parents[1] / "assets" / "huss.wav"
MAX_EVENT_BYTES = 8 * 1024 * 1024
STATE_TTL_SECONDS = 7 * 24 * 60 * 60


def sound_path():
    override = os.environ.get("HUSSMODE_AUDIO")
    local_sound = Path.home() / ".hussmode" / "huss.wav"
    path = Path(override).expanduser() if override else local_sound
    if not override and not path.is_file():
        path = DEFAULT_SOUND
    if not path.is_absolute() or not path.is_file():
        raise ValueError(f"Expected an absolute path to an existing audio file: {path}")
    try:
        with wave.open(str(path), "rb") as audio:
            if audio.getnframes() == 0:
                raise wave.Error("audio is empty")
            audio.setpos(audio.getnframes() - 1)
            if len(audio.readframes(1)) != audio.getnchannels() * audio.getsampwidth():
                raise wave.Error("audio is truncated")
    except (EOFError, wave.Error) as error:
        raise ValueError(f"Invalid PCM WAV: {path}") from error
    return path


def windows_play(path):
    import winsound

    winsound.PlaySound(str(path), winsound.SND_FILENAME | winsound.SND_NODEFAULT)


def player_command(path):
    if sys.platform == "win32":
        return [sys.executable, "-I", str(Path(__file__).resolve()), "--play-windows", str(path)]

    if sys.platform == "darwin":
        candidates = [("afplay",)]
    elif sys.platform.startswith("linux"):
        candidates = [
            ("pw-play",),
            ("paplay",),
            ("aplay", "-q"),
            ("ffplay", "-nodisp", "-autoexit", "-loglevel", "error", "-protocol_whitelist", "file", "-f", "wav"),
        ]
    else:
        raise ValueError(f"Unsupported audio platform: {sys.platform}")
    absolute_path = os.pathsep.join(
        entry for entry in os.get_exec_path() if Path(entry).is_absolute()
    )
    for name, *options in candidates:
        executable = shutil.which(name, path=absolute_path)
        if executable:
            return [executable, *options, str(path)]
    raise ValueError("No audio player found. Expected " + ", ".join(row[0] for row in candidates))


def play_in_background(command):
    if sys.platform == "win32":
        detach = {"creationflags": subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP}
    else:
        detach = {"start_new_session": True}
    subprocess.Popen(
        command,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        **detach,
    )


def update_state(data_dir, key, operation):
    directory = Path(data_dir)
    if not directory.is_absolute():
        return False
    directory = directory / "hussmode"
    database = directory / "state.sqlite3"
    if operation == "clear" and not database.is_file():
        return False
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    connection = sqlite3.connect(str(database), timeout=0.25)
    try:
        with connection:
            connection.execute(
                "CREATE TABLE IF NOT EXISTS markers (key TEXT PRIMARY KEY, expires INTEGER NOT NULL)"
            )
            connection.execute("CREATE INDEX IF NOT EXISTS markers_expiry ON markers (expires)")
            now = int(time.time())
            connection.execute("DELETE FROM markers WHERE expires <= ?", (now,))
            if operation == "clear" or operation == "consume":
                removed = connection.execute("DELETE FROM markers WHERE key = ?", (key,))
                return operation == "consume" and removed.rowcount == 1
            if operation == "arm":
                connection.execute("INSERT OR REPLACE INTO markers VALUES (?, ?)", (key, now + STATE_TTL_SECONDS))
                return False
            claimed = connection.execute("INSERT OR IGNORE INTO markers VALUES (?, ?)", (key, now + STATE_TTL_SECONDS))
            return claimed.rowcount == 1
    finally:
        connection.close()


def claim_completion(host, event):
    name = event.get("hook_event_name")
    session = event.get("session_id")
    if not isinstance(session, str) or not session or event.get("agent_id"):
        return False

    if host == "claude":
        data_dir = os.environ.get("CLAUDE_PLUGIN_DATA")
        if not data_dir:
            return False
        if name == "UserPromptSubmit":
            operation = "arm"
        elif name == "Stop" and not event.get("stop_hook_active"):
            operation = "consume"
        elif name in ("SessionEnd", "StopFailure"):
            operation = "clear"
        else:
            return False
        identifiers = (host, session)
    else:
        turn = event.get("turn_id")
        data_dir = os.environ.get("PLUGIN_DATA")
        if (
            not data_dir
            or name != "Stop"
            or event.get("stop_hook_active")
            or not isinstance(turn, str)
            or not turn
            or not isinstance(event.get("last_assistant_message"), str)
            or not event["last_assistant_message"].strip()
        ):
            return False
        operation = "claim"
        identifiers = (host, session, turn)

    key = hashlib.sha256(json.dumps(identifiers).encode()).hexdigest()
    return update_state(data_dir, key, operation)


def run_hook(host):
    try:
        # The clients write one UTF-8 JSON object. Keep response text out of logs and state.
        payload = sys.stdin.buffer.read(MAX_EVENT_BYTES + 1)
        event = json.loads(payload) if len(payload) <= MAX_EVENT_BYTES else None
        if isinstance(event, dict) and claim_completion(host, event):
            play_in_background(player_command(sound_path()))
    except (OSError, ValueError, RuntimeError, sqlite3.Error):
        # Audio and state failures are independent of the coding agent's response.
        pass
    if host == "codex":
        print("{}")


def main():
    args = sys.argv[1:]
    if args in (["codex"], ["claude"]):
        run_hook(args[0])
        return 0

    try:
        if len(args) == 2 and args[0] == "--play-windows":
            windows_play(Path(args[1]))
        elif args == ["--test"]:
            path = sound_path()
            if sys.platform == "win32":
                windows_play(path)
            else:
                subprocess.run(player_command(path), check=True)
        else:
            raise ValueError("Usage: python3 hooks/huss.py --test")
    except (OSError, ValueError, RuntimeError, subprocess.CalledProcessError) as error:
        print(f"HussMode: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
