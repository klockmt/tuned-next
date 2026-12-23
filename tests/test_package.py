"""The package builds from a plain clone and holds the expected files."""
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
PROFILE_DIR = "usr/lib/tuned/profiles"
EXPECTED_FILES = {
    "usr/bin/tuned-next-setup",
    "usr/share/tuned-next/ppd.conf",
    "usr/share/fish/vendor_conf.d/tuned-next.fish",
    f"{PROFILE_DIR}/Ultra-Saver/tuned.conf",
    f"{PROFILE_DIR}/Balanced/tuned.conf",
    f"{PROFILE_DIR}/Gaming-mode/tuned.conf",
    f"{PROFILE_DIR}/Kernel-comp/tuned.conf",
    f"{PROFILE_DIR}/tuned-next/wifi-powersave",
    "usr/lib/udev/rules.d/90-tuned-next-wifi.rules",
    "usr/lib/systemd/system-sleep/tuned-next-wifi",
    "usr/lib/NetworkManager/dispatcher.d/90-tuned-next-wifi",
    "usr/lib/tuned-next/low-battery",
    "usr/lib/udev/rules.d/90-tuned-next-low-battery.rules",
    "usr/lib/systemd/system/tuned-next-low-battery.service",
    "usr/lib/systemd/system/tuned-next-low-battery.timer",
}


@unittest.skipUnless(shutil.which("makepkg"), "makepkg is not installed")
class PackageTest(unittest.TestCase):
    def test_srcinfo_is_up_to_date(self) -> None:
        generated = subprocess.run(["makepkg", "--printsrcinfo"], cwd=REPO, capture_output=True, text=True, check=True)
        self.assertEqual((REPO / ".SRCINFO").read_text(), generated.stdout)

    def test_builds_from_the_clone(self) -> None:
        files = self.build_and_list()
        self.assertLessEqual(EXPECTED_FILES, files)
        self.assertFalse([name for name in files if name.startswith("etc/")], "/etc belongs to the user")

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
