"""Build and compare offline release/recovery receipts. Never run service or restore commands."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import sqlite3
import subprocess

REQUIRED = (
    "postgres.snapshot", "xhs.sqlite", "gallery/index.json", "gallery/image.png",
    "avatars/index.json", "business/merch.version", "business/stores.version",
    "business/import.version", "queue/checkpoint.json", "services/timers.json",
    "database.version", "batch.id",
)

def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()

def git(path, *args):
    return subprocess.check_output(["git", "-C", str(path), *args], text=True).strip()

def revision(repo):
    if git(repo, "status", "--porcelain"):
        raise ValueError("uncommitted source")
    return git(repo, "rev-parse", "HEAD")

def inventory(root):
    if root.is_symlink() or not root.is_dir():
        raise ValueError("invalid offline snapshot directory")
    files = {}
    for p in sorted(root.rglob("*")):
        name = p.relative_to(root).as_posix()
        if p.is_symlink() or not (p.is_file() or p.is_dir()):
            raise ValueError("unsupported entry " + name)
        if p.is_file():
            if name.endswith(("-wal", "-shm", "-journal")):
                raise ValueError("use a consistent SQLite copy")
            files[name] = digest(p)
    for name in REQUIRED:
        if name not in files or not (root / name).stat().st_size:
            raise ValueError("missing or empty " + name)
    for name in ("database.version", "batch.id"):
        if not re.fullmatch(r"[a-zA-Z0-9._-]{1,80}", (root / name).read_text().strip()):
            raise ValueError("invalid " + name)
    uri = (root / "xhs.sqlite").resolve().as_uri() + "?mode=ro&immutable=1"
    db = sqlite3.connect(uri, uri=True)
    try:
        db.execute("pragma trusted_schema=off")
        if db.execute("pragma integrity_check").fetchall() != [("ok",)]:
            raise ValueError("SQLite integrity")
        pending = db.execute("select count(*) from notes where push_status in ('pending','failed')").fetchone()[0]
    finally:
        db.close()
    return files, pending

def receipt(product, ops, root, ping=None, legacy=False):
    repo = revision(product)
    build = (product / ".next/BUILD_ID").read_text().strip()
    if not re.fullmatch(r"[a-zA-Z0-9_-]{8,100}", build):
        raise ValueError("invalid build ID")
    if not legacy and not re.fullmatch(repo[:12] + "-[a-f0-9]{12}", build):
        raise ValueError("unbound build")
    if ping is not None and ping != build:
        raise ValueError("runtime revision differs from build")
    files, pending = inventory(root)
    return {
        "format": 1, "product": repo, "ops": revision(ops), "build": build,
        "binding": "legacy-unbound" if legacy else "commit-prefixed",
        "pingChecked": ping is not None, "pending": pending,
        "schema": (root / "database.version").read_text().strip(),
        "batch": (root / "batch.id").read_text().strip(),
        "collector": git(product, "rev-parse", "HEAD:companions/xhs-watch"),
        "web": git(product, "rev-parse", "HEAD:app"),
        "tasks": git(product, "rev-parse", "HEAD:companions/company-service"),
        "units": git(ops, "rev-parse", "HEAD:companions/company-service/systemd"),
        "files": files,
    }

def compare(expected, actual):
    if expected != actual:
        all_keys = sorted(set(expected) | set(actual))
        changes = [k for k in all_keys if expected.get(k) != actual.get(k)]
        changed_files = sorted(k for k in set(expected["files"]) | set(actual["files"])
                               if expected["files"].get(k) != actual["files"].get(k))
        raise ValueError("mismatch " + ", ".join(changes + changed_files))

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("product", "ops", "snapshot"):
        parser.add_argument(name, type=Path)
    parser.add_argument("--ping", help="previously read local build ID")
    parser.add_argument("--verify", type=Path)
    parser.add_argument("--legacy", action="store_true", help="explicitly label unbound historical builds")
    args = parser.parse_args()
    result = receipt(args.product, args.ops, args.snapshot, args.ping, args.legacy)
    if args.verify:
        compare(json.loads(args.verify.read_text()), result)
        print("offline snapshot matches receipt")
    else:
        print(json.dumps(result, indent=2, sort_keys=True))

if __name__ == "__main__":
    main()
