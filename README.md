# HussMode

Your AI agent finished cooking. Now you'll know.

Plays the **Roblox HUSS HUSS HUSS sound** when Codex CLI or Claude Code finishes a response.

## Install

Install from GitHub with Python 3.8 or newer:

**Codex CLI**

```sh
codex plugin marketplace add sumitaryal/huss-mode
codex plugin add huss-mode@hussmode
```

Start a fresh Codex session. **Open `/hooks`, review HussMode’s `Stop` hook, and trust it.**

**Claude Code**

```sh
claude plugin marketplace add sumitaryal/huss-mode
claude plugin install huss-mode@hussmode --scope user
```

Start a fresh Claude Code session and accept workspace trust if prompted.

To install from a local checkout, run the commands from the repo root and use `.` for Codex or `"$(pwd)"` for Claude Code in the marketplace add command.

You can also ask your agent: “Install HussMode from this checkout using the README.”

## Test the sound

Send a prompt like `Reply with exactly Ready.` and listen after the reply. From a local checkout, you can also run:

```sh
python3 plugins/huss-mode/hooks/huss.py --test
```

To use your own sound, save a PCM WAV at `~/.hussmode/huss.wav`.

## Uninstall

```sh
codex plugin remove huss-mode@hussmode
codex plugin marketplace remove hussmode
```

```sh
claude plugin uninstall huss-mode@hussmode --scope user
claude plugin marketplace remove hussmode --scope user
```

Restart the agent after uninstalling.

The code is [MIT licensed](LICENSE).

Sound credit: [@larpniverse’s “While they are out partying”](https://www.tiktok.com/@larpniverse/video/7707635922652630285).

Contributed by [Sumit Aryal](https://github.com/sumitaryal).
