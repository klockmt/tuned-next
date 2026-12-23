"""The fish commands call tuned-adm and do not hide an existing program."""
import re
import shutil
import subprocess
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
FISH_FILE = REPO / "config" / "tuned-next.fish"
COMMANDS = {
    "ultra-saver": "Ultra-Saver",
    "balanced": "Balanced",
    "gaming": "Gaming-mode",
    "kernel-comp": "Kernel-comp",
}


class FishTest(unittest.TestCase):
    def test_no_command_shadows_a_program(self) -> None:
        self.assertEqual(set(COMMANDS), set(re.findall(r"^function (\S+)", FISH_FILE.read_text(), re.MULTILINE)))
        for command in COMMANDS:
            with self.subTest(command=command):
                self.assertIsNone(shutil.which(command))

    @unittest.skipUnless(shutil.which("fish"), "fish is not installed")
    def test_each_command_switches_the_profile(self) -> None:
        for command, profile in COMMANDS.items():
            with self.subTest(command=command):
                self.assertEqual(f"sudo tuned-adm profile {profile}\n", self.run_with_fake_sudo(command))

    @unittest.skipUnless(shutil.which("fish"), "fish is not installed")
    def test_no_command_shadows_a_fish_builtin_or_function(self) -> None:
        for command in COMMANDS:
            with self.subTest(command=command):
                self.assertNotEqual(0, self.fish(f"type --query {command}").returncode)

    def run_with_fake_sudo(self, command: str) -> str:
        return self.fish(f"function sudo; echo sudo $argv; end; source '{FISH_FILE}'; {command}").stdout

    def fish(self, code: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(["fish", "--no-config", "-c", code], capture_output=True, text=True)


if __name__ == "__main__":
    unittest.main()
