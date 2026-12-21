"""Check the company build's application sources and deployed task checksums against Git."""
import argparse
import re
import hashlib
from pathlib import Path
import subprocess


def tracked(repo):
    rows = subprocess.check_output(["git", "-C", repo, "ls-tree", "-rz", "HEAD"])
    files = {}
    for row in rows.split(b"\0"):
        if row:
            attrs, name = row.split(b"\t", 1)
            files[name.decode()] = attrs.split()[-1].decode()
    return files


def blob_id(path):
    data = path.read_bytes()
    return hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()


def read_hashes(path):
    return [line.split(maxsplit=1) for line in path.read_text().splitlines() if line]


def source_path(path):
    if path.startswith("jobs/xhs/"):
        return "companions/xhs-watch/" + path[len("jobs/xhs/"):]
    if path.startswith("jobs/news/"):
        return "companions/company-service/news/" + path[len("jobs/news/"):]
    if path == "host/schema.sql":
        return "scripts/cloudbase-objects.sql"
    if path.startswith("host/"):
        if path.endswith(".mjs"):
            return "companions/company-service/" + path
        return "companions/company-service/" + Path(path).name
    raise ValueError(f"Unknown deployment path: {path}")


def unit_path(path):
    name = Path(path).name
    if name in {"40-private-ipc.conf", "auspex-stage-db.service", "auspex-trial-1203.service"}:
        return "companions/company-service/" + name
    return "companions/company-service/systemd/" + path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("site", type=Path, help="Source tree used for the company build")
    parser.add_argument("product", type=Path, help="Product repository checkout")
    parser.add_argument("release", type=Path, help="Release directory containing verified checksums")
    args = parser.parse_args()
    private = Path(__file__).resolve().parent
    public_tree = tracked(args.product)
    private_tree = tracked(private)
    record = "releases/" + args.release.name
    def recorded(name):
        return subprocess.check_output(["git", "-C", private, "show", f"HEAD:{record}/{name}"])

    text = recorded("README.md").decode()
    revision = re.search(r"/auspex/commit/([0-9a-f]{40})", text)
    build = re.search(r"构建(?: ID 为)? *`([a-zA-Z0-9_-]+)`", text)
    actual = subprocess.check_output(["git", "-C", args.product, "rev-parse", "HEAD"]).decode().strip()
    if not revision or revision[1] != actual:
        raise SystemExit("Unmatched product revision")
    build_path = args.site / ".next/BUILD_ID"
    if not build or not build_path.is_file() or build_path.is_symlink() or build_path.read_text().strip() != build[1]:
        raise SystemExit("Unmatched or missing BUILD_ID")
    # The public repo uses separate company datasets and a synthetic ticket fixture.
    external = {
        "lib/opportunities/store-map-points.ts", "lib/opportunities/national-store-directory.ts",
        "lib/archive/monthly-audit.json", "lib/merch/photos.json", "lib/merch/catalog.json",
        "tests/agent-ticket.test.mjs",
    }
    mismatches = []
    count = 0
    roots = ("app", "lib", "agents", "shared", "cloud-scheduler", "scripts", "tests", "public", "ops")
    required = {name for name in public_tree if name.split("/")[0] in roots}
    required.update({"package.json", "package-lock.json", "next.config.ts", "tsconfig.json", "postcss.config.mjs"})
    for name in sorted(required):
        path = args.site / name
        if not path.is_file() or not path.stat().st_size or path.resolve() != args.site.resolve() / name:
            mismatches.append(name)
        elif name not in external:
            count += 1
            if public_tree.get(name) != blob_id(path):
                mismatches.append(name)
    for directory in roots:
        for path in (args.site / directory).rglob("*"):
            name = path.relative_to(args.site).as_posix()
            if path.is_symlink() or (path.is_file() and name not in required):
                mismatches.append(name)
    for manifest, mapping in (("deployed-source.sha256", source_path), ("systemd.sha256", unit_path)):
        path = args.release / manifest
        if path.is_symlink() or path.read_bytes() != recorded(manifest) or not path.read_bytes().strip():
            raise SystemExit("Missing or modified manifest: " + manifest)
        seen = set()
        for expected, deployed in read_hashes(path):
            if deployed in seen or not re.fullmatch("[a-f0-9]{64}", expected):
                raise SystemExit("Invalid manifest entry")
            seen.add(deployed)
            name = mapping(deployed)
            repo = private if name in private_tree else args.product
            data = subprocess.run(["git", "-C", repo, "show", "HEAD:" + name], capture_output=True)
            count += 1
            if data.returncode or hashlib.sha256(data.stdout).hexdigest() != expected:
                mismatches.append(deployed)
    if mismatches:
        raise SystemExit("Source differences:\n" + "\n".join(sorted(mismatches)))
    print(f"{count} source and deployment file checks matched")


if __name__ == "__main__":
    main()
