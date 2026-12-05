# /// script
# requires-python = ">=3.12"
# dependencies = []
# ///
"""Session bookkeeping for the dhrroovv-debug skill.

Commands:
  start                 Create a debug session and print its id and log file.
  clear <id>            Empty a session's log file before a new reproduction.
  logs <id>             Summarise a session's log, grouped by hypothesis.
  check                 List leftover probes. Exit 1 if any remain.
  cleanup <id>|--all    Remove probes from source files.
  stop-hook             Stop-hook entry point: block finishing while probes remain.
  install-hook          Add the Stop hook to ~/.claude/settings.json.

A probe is source code wrapped in comments carrying one of these markers:

  DEBUG-PROBE[<id>] BEGIN   ...   DEBUG-PROBE[<id>] END    (a block, removed whole)
  DEBUG-PROBE[<id>] LINE                                    (a single line)
"""

from __future__ import annotations

import argparse
import json
import re
import secrets
import shutil
import subprocess
import sys
from collections import defaultdict
from pathlib import Path

DEBUG_DIR = ".debug"
ALLOW_FILE = "ALLOW"  # .debug/ALLOW lets the Stop hook pass while probes remain.
MAX_FILE_BYTES = 2_000_000
SKILL_DIR = Path(__file__).resolve().parent.parent
SKIP_DIRS = {".git", ".venv", "node_modules", "__pycache__", DEBUG_DIR, "dist", "build"}

# Built from parts so this file never matches its own pattern.
TOKEN = "DEBUG" + "-PROBE"
MARKER = re.compile(rf"{TOKEN}\[(?P<id>[A-Za-z0-9_-]+)\]\s+(?P<kind>BEGIN|END|LINE)\b")


def project_root(start: Path) -> Path:
    """Git top-level when inside a repo, otherwise the given directory."""
    result = subprocess.run(
        ["git", "-C", str(start), "rev-parse", "--show-toplevel"],
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode == 0 and result.stdout.strip():
        return Path(result.stdout.strip())
    return start


def candidate_files(root: Path) -> list[Path]:
    """Tracked and untracked (non-ignored) files, or a directory walk outside git."""
    result = subprocess.run(
        [
            "git",
            "-C",
            str(root),
            "ls-files",
            "-z",
            "--cached",
            "--others",
            "--exclude-standard",
        ],
        capture_output=True,
        check=False,
    )
    if result.returncode == 0:
        names = [
            n for n in result.stdout.decode("utf-8", "surrogateescape").split("\0") if n
        ]
        paths = [root / n for n in names]
    else:
        paths = [
            p
            for p in root.rglob("*")
            if p.is_file() and not (set(p.relative_to(root).parts) & SKIP_DIRS)
        ]
    return [
        p
        for p in paths
        if p.is_file() and not _in_skill_dir(p) and not _in_debug_dir(p, root)
    ]


def _in_skill_dir(path: Path) -> bool:
    return SKILL_DIR in path.resolve().parents


def _in_debug_dir(path: Path, root: Path) -> bool:
    return DEBUG_DIR in path.relative_to(root).parts


def read_text(path: Path) -> str | None:
    try:
        if path.stat().st_size > MAX_FILE_BYTES:
            return None
        data = path.read_bytes()
    except OSError:
        return None
    if b"\0" in data[:4096]:
        return None
    return data.decode("utf-8", "surrogateescape")


def find_probes(root: Path) -> dict[Path, list[tuple[int, str, str]]]:
    """Map file -> [(line number, session id, kind)] for every marker found."""
    found: dict[Path, list[tuple[int, str, str]]] = {}
    for path in candidate_files(root):
        text = read_text(path)
        if text is None or TOKEN not in text:
            continue
        hits = [
            (number, m["id"], m["kind"])
            for number, line in enumerate(text.splitlines(), start=1)
            if (m := MARKER.search(line))
        ]
        if hits:
            found[path] = hits
    return found


def strip_probes(text: str, session: str | None) -> tuple[str, int, list[str]]:
    """Remove probes. Returns (new text, lines removed, problems)."""
    kept: list[str] = []
    removed = 0
    problems: list[str] = []
    open_block: str | None = None
    for line in text.splitlines(keepends=True):
        m = MARKER.search(line)
        mine = m is not None and (session is None or m["id"] == session)
        if open_block is not None:
            removed += 1
            if m and m["kind"] == "END" and m["id"] == open_block:
                open_block = None
            continue
        if not mine or m is None:
            kept.append(line)
        elif m["kind"] == "BEGIN":
            open_block = m["id"]
            removed += 1
        elif m["kind"] == "LINE":
            removed += 1
        else:
            problems.append(f"END for {m['id']} without BEGIN")
            kept.append(line)
    if open_block is not None:
        problems.append(f"BEGIN for {open_block} never closed")
    return "".join(kept), removed, problems


def cmd_start(args: argparse.Namespace) -> int:
    root = project_root(Path.cwd())
    debug_dir = root / DEBUG_DIR
    debug_dir.mkdir(exist_ok=True)
    (debug_dir / ".gitignore").write_text("*\n")
    session = secrets.token_hex(4)
    log = debug_dir / f"{session}.ndjson"
    log.touch()
    print(f"session: {session}")
    print(f"log:     {log}")
    print(f"marker:  {TOKEN}[{session}] BEGIN / END / LINE")
    print(f"collector: uv run --script {SKILL_DIR}/scripts/collector.py --out {log}")
    return 0


def log_path(session: str) -> Path:
    return project_root(Path.cwd()) / DEBUG_DIR / f"{session}.ndjson"


def cmd_clear(args: argparse.Namespace) -> int:
    path = log_path(args.session)
    if not path.exists():
        print(f"no such session: {args.session}", file=sys.stderr)
        return 1
    path.write_text("")
    print(f"cleared {path}")
    return 0


def cmd_logs(args: argparse.Namespace) -> int:
    path = log_path(args.session)
    if not path.exists():
        print(f"no such session: {args.session}", file=sys.stderr)
        return 1
    records: list[dict] = []
    bad = 0
    for line in path.read_text().splitlines():
        if not line.strip():
            continue
        try:
            record = json.loads(line)
        except ValueError:
            bad += 1
            continue
        records.append(record if isinstance(record, dict) else {"data": record})
    print(f"{len(records)} records, {bad} unparseable lines")
    grouped: dict[str, list[dict]] = defaultdict(list)
    for record in records:
        grouped[str(record.get("hypothesis", "?"))].append(record)
    for hypothesis in sorted(grouped):
        if args.hypothesis and hypothesis != args.hypothesis:
            continue
        items = grouped[hypothesis]
        labels = defaultdict(int)
        for item in items:
            labels[str(item.get("label", "?"))] += 1
        summary = ", ".join(f"{k} x{v}" for k, v in labels.items())
        print(f"\n== {hypothesis}: {len(items)} records ({summary})")
        for item in items[-args.tail :]:
            print(json.dumps(item, default=str))
    return 0


def cmd_check(args: argparse.Namespace) -> int:
    root = project_root(Path.cwd())
    found = find_probes(root)
    if not found:
        print("clean: no debug probes found")
        return 0
    for path, hits in sorted(found.items()):
        for number, session, kind in hits:
            print(f"{path.relative_to(root)}:{number}: {session} {kind}")
    return 1


def cmd_cleanup(args: argparse.Namespace) -> int:
    root = project_root(Path.cwd())
    session = None if args.all else args.session
    if session is None and not args.all:
        print("give a session id or --all", file=sys.stderr)
        return 2
    exit_code = 0
    total = 0
    for path in find_probes(root):
        text = read_text(path)
        if text is None:
            continue
        new_text, removed, problems = strip_probes(text, session)
        for problem in problems:
            print(
                f"{path.relative_to(root)}: {problem}; left that file untouched",
                file=sys.stderr,
            )
        if problems:
            exit_code = 1
            continue
        if removed:
            path.write_bytes(new_text.encode("utf-8", "surrogateescape"))
            print(f"{path.relative_to(root)}: removed {removed} lines")
            total += removed
    print(f"removed {total} lines")
    if args.purge:
        targets = (
            list((root / DEBUG_DIR).glob("*.ndjson"))
            if args.all
            else [log_path(args.session)]
        )
        for target in targets:
            target.unlink(missing_ok=True)
    return exit_code


def cmd_stop_hook(args: argparse.Namespace) -> int:
    try:
        payload = json.load(sys.stdin)
    except ValueError:
        payload = {}
    cwd = Path(payload.get("cwd") or Path.cwd())
    root = project_root(cwd)
    debug_dir = root / DEBUG_DIR
    if not debug_dir.is_dir() or (debug_dir / ALLOW_FILE).exists():
        return 0
    found = find_probes(root)
    if not found:
        return 0
    lines = [
        f"{path.relative_to(root)}:{hits[0][0]} (session {hits[0][1]}, {len(hits)} markers)"
        for path, hits in sorted(found.items())
    ]
    reason = (
        "Debug probes are still in the code. If the bug is fixed and verified, run "
        f"`uv run --script {SKILL_DIR}/scripts/debugctl.py cleanup --all`. "
        "If you must keep them for now, tell the user and create "
        f"{DEBUG_DIR}/{ALLOW_FILE}. Leftovers:\n" + "\n".join(lines)
    )
    print(json.dumps({"decision": "block", "reason": reason}))
    return 0


def cmd_install_hook(args: argparse.Namespace) -> int:
    settings = Path.home() / ".claude" / "settings.json"
    command = f"uv run --script {SKILL_DIR}/scripts/debugctl.py stop-hook"
    data: dict = {}
    if settings.exists():
        raw = settings.read_text()
        if raw.strip():
            try:
                data = json.loads(raw)
            except ValueError as e:
                print(
                    f"{settings} is not plain JSON ({e}); add the hook by hand.",
                    file=sys.stderr,
                )
                return 1
        shutil.copy(settings, f"{settings}.bak")
    entries = data.setdefault("hooks", {}).setdefault("Stop", [])
    for entry in entries:
        if any(h.get("command") == command for h in entry.get("hooks", [])):
            print("Hook already installed.")
            return 0
    entries.append({"hooks": [{"type": "command", "command": command, "timeout": 30}]})
    settings.parent.mkdir(exist_ok=True)
    settings.write_text(json.dumps(data, indent=2) + "\n")
    print(f"Installed Stop hook in {settings} (backup: {settings}.bak if it existed).")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawTextHelpFormatter
    )
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("start").set_defaults(func=cmd_start)
    p = sub.add_parser("clear")
    p.add_argument("session")
    p.set_defaults(func=cmd_clear)
    p = sub.add_parser("logs")
    p.add_argument("session")
    p.add_argument("--hypothesis", help="only this hypothesis id, e.g. H2")
    p.add_argument("--tail", type=int, default=20, help="records shown per hypothesis")
    p.set_defaults(func=cmd_logs)
    sub.add_parser("check").set_defaults(func=cmd_check)
    p = sub.add_parser("cleanup")
    p.add_argument("session", nargs="?")
    p.add_argument("--all", action="store_true")
    p.add_argument(
        "--purge", action="store_true", help="also delete the session log file(s)"
    )
    p.set_defaults(func=cmd_cleanup)
    sub.add_parser("stop-hook").set_defaults(func=cmd_stop_hook)
    sub.add_parser("install-hook").set_defaults(func=cmd_install_hook)
    return parser


def main() -> int:
    args = build_parser().parse_args()
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
