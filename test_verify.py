"""Offline regression against the recorded product checkout. No production I/O."""
import subprocess
import sys
import tempfile
import shutil
from pathlib import Path

root = Path(__file__).resolve().parent
product = Path(sys.argv[1]).resolve()
with tempfile.TemporaryDirectory() as work:
    site = Path(work) / "site"
    site.mkdir()
    release = Path(work) / "company-20261216-review-loop"
    shutil.copytree(root / "releases" / release.name, release)

    def verify(label, valid=False):
        result = subprocess.run([sys.executable, root / "verify-release.py", site, product, release],
                                capture_output=True, text=True)
        assert (result.returncode == 0) == valid, (label, result.stdout, result.stderr)
        print(label, result.returncode, result.stdout.strip() or result.stderr[:100].strip())

    verify("empty")
    subprocess.run(["git", "-C", product, "archive", "HEAD", "-o", str(Path(work) / "source.tar")], check=True)
    subprocess.run(["tar", "-xf", str(Path(work) / "source.tar"), "-C", site], check=True)
    (site / ".next").mkdir()
    marker = site / ".next/BUILD_ID"
    marker.write_text("synthetic-wrong")
    verify("wrong build")
    marker.write_text("Epkj5dGGulekGlNjCbedK")
    verify("recorded sources + synthetic build marker", True)
    for path in (site / "app/layout.tsx", site / "package-lock.json", site / "lib/merch/catalog.json",
                 site / "tsconfig.json", release / "deployed-source.sha256", release / "systemd.sha256"):
        content = path.read_bytes()
        if path.suffix == ".sha256":
            path.write_bytes(b"")
        elif path.name == "tsconfig.json":
            path.write_bytes(content + b" ")
        else:
            path.unlink()
        verify(path.name)
        path.write_bytes(content)
