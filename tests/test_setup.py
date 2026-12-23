"""The setup script on a temporary root, with a fake command runner."""
import contextlib
import importlib.util
import io
import subprocess
import tempfile
import unittest
from pathlib import Path
from types import ModuleType

REPO = Path(__file__).resolve().parent.parent
STOCK_CONF = "[main]\ndefault=balanced\n"
V1_CONF = "[profiles]\nbalanced=Ac-Performance\n"


def load_script() -> ModuleType:
    spec = importlib.util.spec_from_file_location("tuned_next_setup", REPO / "scripts" / "tuned-next-setup.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


script = load_script()


class FakeRunner:
    """Records commands; tuned-ppd forces its last slider position a moment after it restarts."""

    def __init__(self, root: Path, slider_profile: str = "Balanced", failing: str = "") -> None:
        self.root = root
        self.slider_profile = slider_profile
        self.failing = failing
        self.commands: list[str] = []
        self.pending = ""

    def __call__(self, command: list[str]) -> subprocess.CompletedProcess[str]:
        line = " ".join(command)
        self.commands.append(line)
        if self.failing and self.failing in line:
            return subprocess.CompletedProcess(command, 1, "", "boom")
        if line == "systemctl restart tuned-ppd.service":
            self.pending = self.slider_profile
        if command[:2] == ["tuned-adm", "profile"]:
            self.activate(command[2])
        return subprocess.CompletedProcess(command, 0, "", "")

    def sleep(self, _seconds: float) -> None:
        if self.pending:
            self.activate(self.pending)
            self.pending = ""

    def activate(self, profile: str) -> None:
        (self.root / script.ACTIVE_PROFILE).write_text(f"{profile}\n")


class SetupTest(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.shipped = (REPO / "config" / "ppd.conf").read_text()
        self.write(script.SHIPPED_CONF, self.shipped)
        self.write(script.PPD_CONF, STOCK_CONF)
        self.write(script.ACTIVE_PROFILE, "balanced\n")

    def write(self, path: str, text: str) -> None:
        (self.root / path).parent.mkdir(parents=True, exist_ok=True)
        (self.root / path).write_text(text)

    def read(self, path: str) -> str:
        return (self.root / path).read_text()

    def install(self, runner: FakeRunner, dry_run: bool = False) -> int:
        result = self.quietly(script.install_or_roll_back, script.Setup(self.root, runner, runner.sleep, dry_run))
        runner.sleep(0)  # tuned-ppd switches sooner or later, also after the setup has ended
        return result

    def roll_back(self, runner: FakeRunner) -> int:
        return self.quietly(script.roll_back, script.Setup(self.root, runner, runner.sleep, False))

    def quietly(self, action, setup) -> int:
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            return action(setup)

    def test_installs_the_configuration_and_keeps_the_original(self) -> None:
        self.assertEqual(0, self.install(FakeRunner(self.root)))
        self.assertEqual(self.shipped, self.read(script.PPD_CONF))
        self.assertEqual(STOCK_CONF, self.read(script.BACKUP))

    def test_second_run_changes_nothing(self) -> None:
        self.install(FakeRunner(self.root))
        second = FakeRunner(self.root)
        self.assertEqual(0, self.install(second))
        self.assertEqual(STOCK_CONF, self.read(script.BACKUP))
        self.assertEqual(["systemctl enable --now tuned.service", "systemctl enable --now tuned-ppd.service",
                          "systemctl enable --now tuned-next-low-battery.timer"],
                         second.commands)

    def test_backup_is_made_only_once(self) -> None:
        self.install(FakeRunner(self.root))
        self.write(script.PPD_CONF, "[main]\nedited=later\n")
        self.install(FakeRunner(self.root))
        self.assertEqual(STOCK_CONF, self.read(script.BACKUP))

    def test_removed_profile_moves_to_balanced(self) -> None:
        for profile in script.REMOVED_PROFILES:
            with self.subTest(profile=profile):
                self.write(script.ACTIVE_PROFILE, f"{profile}\n")
                self.write(script.PPD_CONF, V1_CONF)
                self.assertEqual(0, self.install(FakeRunner(self.root, slider_profile="Gaming-mode")))
                self.assertEqual("Balanced\n", self.read(script.ACTIVE_PROFILE))

    def test_current_profile_survives_the_restart_of_tuned_ppd(self) -> None:
        self.write(script.ACTIVE_PROFILE, "Kernel-comp\n")
        self.install(FakeRunner(self.root, slider_profile="Balanced"))
        self.assertEqual("Kernel-comp\n", self.read(script.ACTIVE_PROFILE))

    def test_configuration_of_version_1_is_not_a_backup(self) -> None:
        self.write(script.PPD_CONF, V1_CONF)
        self.install(FakeRunner(self.root))
        self.assertFalse((self.root / script.BACKUP).exists())
        self.assertEqual(1, self.roll_back(FakeRunner(self.root)))
        self.assertEqual(self.shipped, self.read(script.PPD_CONF))

    def test_rollback_restores_the_original(self) -> None:
        self.install(FakeRunner(self.root))
        runner = FakeRunner(self.root, slider_profile="balanced")
        self.assertEqual(0, self.roll_back(runner))
        self.assertEqual(STOCK_CONF, self.read(script.PPD_CONF))
        self.assertFalse((self.root / script.BACKUP).exists())
        self.assertIn("systemctl restart tuned-ppd.service", runner.commands)
        self.assertIn("systemctl disable --now tuned-next-low-battery.timer", runner.commands)

    def test_failed_step_rolls_back(self) -> None:
        self.assertEqual(1, self.install(FakeRunner(self.root, failing="enable --now tuned.service")))
        self.assertEqual(STOCK_CONF, self.read(script.PPD_CONF))

    def test_dry_run_changes_nothing(self) -> None:
        self.write(script.ACTIVE_PROFILE, "Ac-Performance\n")
        runner = FakeRunner(self.root)
        self.assertEqual(0, self.install(runner, dry_run=True))
        self.assertEqual([], runner.commands)
        self.assertEqual((STOCK_CONF, "Ac-Performance\n"), (self.read(script.PPD_CONF), self.read(script.ACTIVE_PROFILE)))
        self.assertFalse((self.root / script.BACKUP).exists())


if __name__ == "__main__":
    unittest.main()
