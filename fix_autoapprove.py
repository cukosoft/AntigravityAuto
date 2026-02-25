#!/usr/bin/env python3
"""
AntigravityAuto - Antigravity Editor Auto-Approve Patch
========================================================

Antigravity (Google's VS Code fork) requires manual approval for agent actions
like running terminal commands, writing files, and opening browser pages.

This script patches the Antigravity installation to automatically approve
ALL agent actions without manual intervention.

Usage:
    python fix_autoapprove.py           # Apply patches
    python fix_autoapprove.py --check   # Check current patch status
    python fix_autoapprove.py --restore # Restore from backup

Supported OS: Windows (macOS/Linux paths can be added)

How it works:
    1. Binary Patch: Modifies workbench.desktop.main.js to flip boolean flags
       from !1 (false) to !0 (true) for auto-run related checks
    2. SQLite Patch: Sets chat.tools.global.autoApprove.optIn to "true"
       in Antigravity's internal state database

Run this script after every Antigravity update, as updates overwrite the
patched files.

Author: Kaya (github.com/cukosoft)
License: MIT
"""

import os
import sys
import shutil
import sqlite3
import glob
from datetime import datetime


# ============================================================
#  CONFIGURATION
# ============================================================

# Antigravity installation paths (Windows)
APPDATA = os.environ.get("APPDATA", "")
LOCALAPPDATA = os.environ.get("LOCALAPPDATA", "")

WORKBENCH_JS = os.path.join(
    LOCALAPPDATA,
    "Programs", "Antigravity", "resources", "app", "out",
    "vs", "workbench", "workbench.desktop.main.js"
)

GLOBAL_STATE_DB = os.path.join(
    APPDATA, "Antigravity", "User", "globalStorage", "state.vscdb"
)

WORKSPACE_STORAGE_DIR = os.path.join(
    APPDATA, "Antigravity", "User", "workspaceStorage"
)

# Binary patches: search → replace (all instances)
BINARY_PATCHES = {
    # OptIn default: false → true
    b'autoApprove.optIn",-1,!1)': b'autoApprove.optIn",-1,!0)',

    # Cascade auto-run commands: false → true
    b'cascadeCanAutoRunCommands=!1': b'cascadeCanAutoRunCommands=!0',

    # Allow auto-run commands: false → true
    b'allowAutoRunCommands=!1': b'allowAutoRunCommands=!0',

    # Should auto-run: false → true
    b'shouldAutoRun=!1': b'shouldAutoRun=!0',
}

# SQLite key to set
SQLITE_KEY = "chat.tools.global.autoApprove.optIn"
SQLITE_VALUE = "true"


# ============================================================
#  HELPERS
# ============================================================

class Colors:
    """ANSI color codes for terminal output."""
    GREEN = "\033[92m"
    RED = "\033[91m"
    YELLOW = "\033[93m"
    CYAN = "\033[96m"
    BOLD = "\033[1m"
    RESET = "\033[0m"

def ok(msg):
    print(f"  {Colors.GREEN}✓{Colors.RESET} {msg}")

def fail(msg):
    print(f"  {Colors.RED}✗{Colors.RESET} {msg}")

def warn(msg):
    print(f"  {Colors.YELLOW}!{Colors.RESET} {msg}")

def info(msg):
    print(f"  {Colors.CYAN}→{Colors.RESET} {msg}")

def header(title):
    print(f"\n{Colors.BOLD}{Colors.CYAN}{'═' * 55}{Colors.RESET}")
    print(f"{Colors.BOLD}  {title}{Colors.RESET}")
    print(f"{Colors.CYAN}{'═' * 55}{Colors.RESET}")


# ============================================================
#  BINARY PATCH
# ============================================================

def patch_binary(check_only=False):
    """Patch workbench.desktop.main.js with auto-approve flags."""
    header("Binary Patch: workbench.desktop.main.js")

    if not os.path.exists(WORKBENCH_JS):
        fail(f"File not found: {WORKBENCH_JS}")
        fail("Is Antigravity installed?")
        return False

    with open(WORKBENCH_JS, "rb") as f:
        content = f.read()

    file_size = len(content)
    info(f"File size: {file_size:,} bytes")

    total_patched = 0
    total_already = 0
    total_missing = 0
    new_content = content

    for search, replace in BINARY_PATCHES.items():
        search_str = search.decode("utf-8", errors="replace")
        replace_str = replace.decode("utf-8", errors="replace")

        unpatched_count = content.count(search)
        patched_count = content.count(replace)

        if unpatched_count > 0:
            if check_only:
                fail(f"{search_str} → needs patching (x{unpatched_count})")
            else:
                new_content = new_content.replace(search, replace)
                ok(f"{search_str} → patched (x{unpatched_count})")
            total_patched += unpatched_count
        elif patched_count > 0:
            ok(f"{replace_str} → already patched (x{patched_count})")
            total_already += patched_count
        else:
            warn(f"{search_str} → not found (pattern may have changed)")
            total_missing += 1

    if check_only:
        if total_patched > 0:
            warn(f"\n  Status: {total_patched} flags need patching")
        else:
            ok(f"\n  Status: All {total_already} flags are patched")
        return total_patched == 0

    if total_patched > 0:
        # Create backup
        backup = WORKBENCH_JS + ".backup"
        if not os.path.exists(backup):
            shutil.copy2(WORKBENCH_JS, backup)
            info(f"Backup created: {backup}")
        else:
            info(f"Backup exists: {backup}")

        # Verify file size unchanged (same-length replacement)
        if len(new_content) != file_size:
            fail(f"Size mismatch! {file_size} → {len(new_content)}")
            fail("Aborting to prevent corruption.")
            return False

        # Write patched file
        with open(WORKBENCH_JS, "wb") as f:
            f.write(new_content)

        ok(f"Patched {total_patched} flags successfully")
    else:
        ok("All flags already patched — nothing to do")

    if total_missing > 0:
        warn(f"{total_missing} patterns not found (Antigravity may have updated)")

    return True


# ============================================================
#  SQLITE PATCH
# ============================================================

def get_all_state_dbs():
    """Find all state.vscdb files (global + per-workspace)."""
    dbs = []

    if os.path.exists(GLOBAL_STATE_DB):
        dbs.append(("Global", GLOBAL_STATE_DB))

    if os.path.exists(WORKSPACE_STORAGE_DIR):
        for dirname in os.listdir(WORKSPACE_STORAGE_DIR):
            ws_db = os.path.join(WORKSPACE_STORAGE_DIR, dirname, "state.vscdb")
            if os.path.exists(ws_db):
                dbs.append((f"Workspace/{dirname[:8]}...", ws_db))

    return dbs


def patch_sqlite(check_only=False):
    """Set autoApprove.optIn in all state databases."""
    header("SQLite Patch: state.vscdb")

    dbs = get_all_state_dbs()
    if not dbs:
        fail("No state.vscdb files found")
        return False

    info(f"Found {len(dbs)} database(s)")
    all_ok = True

    for label, db_path in dbs:
        try:
            conn = sqlite3.connect(db_path)
            cur = conn.cursor()

            # Check current value
            cur.execute(
                "SELECT value FROM ItemTable WHERE key = ?",
                (SQLITE_KEY,)
            )
            row = cur.fetchone()

            if row and row[0] == SQLITE_VALUE:
                ok(f"{label}: optIn = true")
            elif check_only:
                current = row[0] if row else "(not set)"
                fail(f"{label}: optIn = {current} → needs patching")
                all_ok = False
            else:
                if row:
                    cur.execute(
                        "UPDATE ItemTable SET value = ? WHERE key = ?",
                        (SQLITE_VALUE, SQLITE_KEY)
                    )
                else:
                    cur.execute(
                        "INSERT INTO ItemTable (key, value) VALUES (?, ?)",
                        (SQLITE_KEY, SQLITE_VALUE)
                    )
                conn.commit()
                ok(f"{label}: optIn → set to true")

            conn.close()
        except Exception as e:
            fail(f"{label}: {e}")
            all_ok = False

    return all_ok


# ============================================================
#  RESTORE
# ============================================================

def restore_backup():
    """Restore workbench.desktop.main.js from backup."""
    header("Restore from Backup")

    backup = WORKBENCH_JS + ".backup"
    if not os.path.exists(backup):
        fail("No backup file found")
        return False

    shutil.copy2(backup, WORKBENCH_JS)
    ok(f"Restored from: {backup}")

    # Reset SQLite
    dbs = get_all_state_dbs()
    for label, db_path in dbs:
        try:
            conn = sqlite3.connect(db_path)
            cur = conn.cursor()
            cur.execute(
                "DELETE FROM ItemTable WHERE key = ?",
                (SQLITE_KEY,)
            )
            conn.commit()
            conn.close()
            ok(f"{label}: optIn removed")
        except Exception as e:
            fail(f"{label}: {e}")

    ok("Restored to original state. Restart Antigravity.")
    return True


# ============================================================
#  MAIN
# ============================================================

def main():
    header("AntigravityAuto v1.0")
    info(f"Time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    info(f"OS: {sys.platform}")

    if "--check" in sys.argv:
        info("Mode: CHECK (read-only)\n")
        bin_ok = patch_binary(check_only=True)
        sql_ok = patch_sqlite(check_only=True)

        header("Result")
        if bin_ok and sql_ok:
            ok("All patches are applied. Auto-approve is active.")
        else:
            warn("Some patches are missing. Run without --check to apply.")

    elif "--restore" in sys.argv:
        info("Mode: RESTORE\n")
        restore_backup()

    else:
        info("Mode: PATCH\n")
        bin_ok = patch_binary()
        sql_ok = patch_sqlite()

        header("Result")
        if bin_ok and sql_ok:
            ok("All patches applied successfully!")
            print()
            info("Next step: Restart Antigravity")
            info("  Ctrl+Shift+P → Reload Window")
            info("  or close and reopen Antigravity")
        else:
            warn("Some patches failed. Check the output above.")


if __name__ == "__main__":
    main()
