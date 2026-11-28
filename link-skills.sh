#!/usr/bin/env bash
# Mirror skill folders from ~/.agents/skills into ~/.claude/skills as symlinks,
# so Claude Code sees them. ~/.agents/skills stays the source of truth.
#
# Usage:
#   link-skills.sh            sync links (silent: SessionStart stdout becomes Claude's context)
#   link-skills.sh --install  one-time: add a SessionStart hook to ~/.claude/settings.json
#
# Rules: only folders containing SKILL.md are linked; real files/folders and links
# you made yourself in the destination are never touched; only dangling links (or
# links whose skill lost its SKILL.md) that point into the source are removed.

SRC="${SKILLS_SRC:-$HOME/.agents/skills}"
DST="${SKILLS_DST:-$HOME/.claude/skills}"
SELF="$(cd "$(dirname "$0")" && pwd)/$(basename "$0")"

sync_links() {
  mkdir -p "$DST" || return 0

  # Remove stale links created by this script (target deleted, renamed, or no SKILL.md).
  for link in "$DST"/*; do
    [ -L "$link" ] || continue
    case "$(readlink "$link")" in
      "$SRC"/*) ;;
      *) continue ;;
    esac
    [ -f "$link/SKILL.md" ] || rm -f "$link"
  done

  # Link every skill folder that has a SKILL.md.
  for dir in "$SRC"/*/; do
    dir="${dir%/}"
    [ -f "$dir/SKILL.md" ] || continue
    dest="$DST/$(basename "$dir")"
    if [ -e "$dest" ] || [ -L "$dest" ]; then
      continue
    fi
    ln -s "$dir" "$dest"
  done
}

install_hook() {
  mkdir -p "$HOME/.claude" || exit 1
  python3 - "$HOME/.claude/settings.json" "bash $SELF" <<'PY'
import json, os, shutil, sys

path, command = sys.argv[1], sys.argv[2]
data = {}
if os.path.exists(path):
    with open(path) as f:
        raw = f.read()
    if raw.strip():
        try:
            data = json.loads(raw)
        except ValueError as e:
            sys.exit(f"{path} is not plain JSON ({e}); not touching it. Add the hook by hand.")
    shutil.copy(path, path + ".bak")

entries = data.setdefault("hooks", {}).setdefault("SessionStart", [])
for entry in entries:
    for hook in entry.get("hooks", []):
        if hook.get("command") == command:
            print("Hook already installed.")
            sys.exit(0)

entries.append({
    "matcher": "startup|clear",
    "hooks": [{"type": "command", "command": command, "timeout": 30}],
})
with open(path, "w") as f:
    json.dump(data, f, indent=2)
    f.write("\n")
print(f"Installed SessionStart hook in {path} (backup: {path}.bak if it existed).")
PY
}

case "${1:-}" in
  --install) sync_links; install_hook ;;
  "") sync_links ;;
  *) echo "usage: $(basename "$0") [--install]" >&2; exit 2 ;;
esac
exit 0
