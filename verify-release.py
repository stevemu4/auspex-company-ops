"""Check the company build's application sources and deployed task checksums against Git."""
import argparse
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
    # The public repo uses separate company datasets and a synthetic ticket fixture.
    external = {
        "lib/opportunities/store-map-points.ts", "lib/opportunities/national-store-directory.ts",
        "lib/archive/monthly-audit.json", "lib/merch/photos.json", "lib/merch/catalog.json",
        "tests/agent-ticket.test.mjs",
    }
    mismatches = []
    count = 0
    for directory in ("app", "lib", "agents", "shared", "cloud-scheduler", "scripts", "tests", "public", "ops"):
        for path in (args.site / directory).rglob("*"):
            if not path.is_file():
                continue
            name = path.relative_to(args.site).as_posix()
            if name in external:
                continue
            count += 1
            if public_tree.get(name) != blob_id(path):
                mismatches.append(name)
    for manifest, mapping in (("deployed-source.sha256", source_path), ("systemd.sha256", unit_path)):
        for expected, deployed in read_hashes(args.release / manifest):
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
