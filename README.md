# AntigravityAuto 🚀

**Automatically approve all agent actions in Antigravity Editor.**

Antigravity (Google's VS Code fork) requires manual approval for agent actions — running commands, writing files, opening browsers. This tool patches your local installation to skip all approval dialogs.

## How It Works

Antigravity uses boolean flags in its bundled JavaScript to control whether agent actions require approval. This script flips those flags from `false` to `true`:

| Flag | What It Controls |
|---|---|
| `autoApprove.optIn` | Global auto-approve opt-in gate |
| `shouldAutoRun` | Terminal command auto-execution |
| `cascadeCanAutoRunCommands` | Cascading command chains |
| `allowAutoRunCommands` | General command approval |

It also writes `chat.tools.global.autoApprove.optIn = true` to Antigravity's SQLite state database.

## Usage

```bash
# Apply all patches
python fix_autoapprove.py

# Check current status (read-only)
python fix_autoapprove.py --check

# Restore original (undo all patches)
python fix_autoapprove.py --restore
```

After patching, restart Antigravity:
- `Ctrl+Shift+P` → `Reload Window`
- Or close and reopen the editor

## ⚠️ Important Notes

- **Run after every Antigravity update** — updates overwrite patched files
- **Backup is automatic** — first run creates `.backup` file
- **Safe to re-run** — script skips already-patched flags
- **Windows only** (for now) — paths are hardcoded for Windows

## Requirements

- Python 3.6+
- Antigravity installed at default location
- No additional dependencies (uses only stdlib)

## How We Found This

The approval system lives in `workbench.desktop.main.js` (~25MB minified). Key discoveries:

1. **Settings don't work** — `settings.json` keys like `antigravity.agent.reviewPolicy` are not recognized
2. **Built-in `autoclick.js` is dead** — exists in the install but never loaded
3. **Binary flags are the gate** — `shouldAutoRun=!1` etc. control all approval flows
4. **SQLite opt-in is required** — `state.vscdb` must have the optIn key set to "true"

## License

MIT
