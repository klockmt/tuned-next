"""The package builds from a plain clone and holds the expected files."""
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent


@unittest.skipUnless(shutil.which("makepkg"), "makepkg is not installed")
class PackageTest(unittest.TestCase):
    def test_srcinfo_is_up_to_date(self) -> None:
        generated = subprocess.run(["makepkg", "--printsrcinfo"], cwd=REPO, capture_output=True, text=True, check=True)
        self.assertEqual((REPO / ".SRCINFO").read_text(), generated.stdout)

    def test_builds_from_the_clone(self) -> None:
        self.assertIn("usr/bin/tuned-next-setup", self.build_and_list())

    def build_and_list(self) -> set[str]:
        with tempfile.TemporaryDirectory() as tmp:
            dirs = {name: tmp for name in ("BUILDDIR", "PKGDEST", "SRCDEST", "LOGDEST")}
            subprocess.run(["makepkg", "--nodeps", "--force"], cwd=REPO, env={**os.environ, **dirs},
                           capture_output=True, text=True, check=True)
            package = next(Path(tmp).glob("tuned-next-*.pkg.tar*"))
            listing = subprocess.run(["bsdtar", "-tf", package], capture_output=True, text=True, check=True)
        return {line for line in listing.stdout.splitlines() if not line.endswith("/")}


if __name__ == "__main__":
    unittest.main()
