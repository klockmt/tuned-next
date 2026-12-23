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
                self.assertEqual(f"tuned-adm profile {profile}\n", self.run_with_fakes(command, 0))

    @unittest.skipUnless(shutil.which("fish"), "fish is not installed")
    def test_asks_for_root_when_the_session_may_not_switch(self) -> None:
        for command, profile in COMMANDS.items():
            with self.subTest(command=command):
                call = f"tuned-adm profile {profile}\n"
                self.assertEqual(f"{call}sudo {call}", self.run_with_fakes(command, 1))

    @unittest.skipUnless(shutil.which("fish"), "fish is not installed")
    def test_no_command_shadows_a_fish_builtin_or_function(self) -> None:
        for command in COMMANDS:
            with self.subTest(command=command):
                self.assertNotEqual(0, self.fish(f"type --query {command}").returncode)

    def run_with_fakes(self, command: str, tuned_adm_exit: int) -> str:
        fakes = f"function sudo; echo sudo $argv; end; function tuned-adm; echo tuned-adm $argv; return {tuned_adm_exit}; end"
        return self.fish(f"{fakes}; source '{FISH_FILE}'; {command}").stdout

    def fish(self, code: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(["fish", "--no-config", "-c", code], capture_output=True, text=True)


if __name__ == "__main__":
    unittest.main()
