#!/usr/bin/env python3
"""Create or check the service-to-service key (contract K).

Standard library only. The key is never printed.

  python3 scripts/generate_service_key.py            # create if missing
  python3 scripts/generate_service_key.py --rotate   # replace it
  python3 scripts/generate_service_key.py --check    # print present/missing + permissions
  python3 scripts/generate_service_key.py --copy-from PATH
"""
from __future__ import annotations

import argparse
import os
import secrets
import stat
import subprocess
import sys
from pathlib import Path

KEY_DIR_NAME = "local-keys"
KEY_FILE_NAME = "service.key"


def default_path() -> Path:
    return Path(__file__).resolve().parent.parent / KEY_DIR_NAME / KEY_FILE_NAME


def new_key() -> str:
    return secrets.token_urlsafe(32)


def write_owner_only(path: Path, text: str) -> None:
    """Create ``path`` with mode 0600 from the first byte.

    ``O_CREAT | O_EXCL`` means a second process cannot win the same file, and
    the mode is set by the OS rather than by a chmod that runs after the key is
    on disk. An existing ``.new`` temp file is written in place instead.
    """
    try:
        fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    except FileExistsError:
        path.write_text(text, encoding="utf-8")
        return
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        fh.write(text)



def git_ignores(path: Path) -> bool:
    """True when git check-ignore names the file.

    ``--no-index`` is what makes this answer about the pattern, not about
    whether the file happens to be committed already.
    """
    try:
        return subprocess.run(
            ["git", "check-ignore", "-q", "--no-index", str(path)],
            capture_output=True,
        ).returncode == 0
    except OSError:
        return False


def write_key(path: Path, rotate: bool) -> None:
    if path.exists() and not rotate:
        print(f"exists: {path}")
        return
    if not git_ignores(path):
        print(
            f"refusing to write {path}: git does not ignore it. "
            "Add /{KEY_DIR_NAME}/ to .gitignore first.",
            file=sys.stderr,
        )
        raise SystemExit(2)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".new")
    write_owner_only(tmp, new_key() + "\n")
    tmp.replace(path)
    print(f"{'rotated' if rotate else 'created'}: {path}")


def check(path: Path) -> int:
    if not path.exists():
        print(f"missing: {path}")
        return 1
    mode = stat.S_IMODE(path.stat().st_mode)
    print(f"present: {path} ({mode:04o}, owner-only={mode & 0o077 == 0})")
    return 0


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--path", type=Path, default=None, help="key file to act on")
    ap.add_argument("--rotate", action="store_true", help="replace an existing key")
    ap.add_argument("--check", action="store_true", help="report presence and permissions only")
    ap.add_argument("--copy-from", type=Path, default=None, help="take over another repository's key file")
    args = ap.parse_args(argv)

    path = args.path or default_path()
    if args.check:
        return check(path)
    if args.copy_from is not None:
        raw = args.copy_from.read_text(encoding="utf-8").strip()
        if not raw:
            print(f"{args.copy_from} holds no key", file=sys.stderr)
            return 2
        if not git_ignores(path):
            print(f"refusing to write {path}: git does not ignore it.", file=sys.stderr)
            return 2
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_name(path.name + ".new")
        write_owner_only(tmp, raw + "\n")
        tmp.replace(path)
        print(f"copied: {path}")
        return 0
    write_key(path, args.rotate)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
