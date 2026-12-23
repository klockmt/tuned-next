"""When the low battery script switches profile, with a fake tuned-adm and charger."""
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
SCRIPT = REPO / "scripts" / "low-battery.sh"
SERVICE = REPO / "config" / "tuned-next-low-battery.service"
RULES = REPO / "config" / "90-tuned-next-low-battery.rules"
TIMER = REPO / "config" / "tuned-next-low-battery.timer"


class FakeLaptop:
    """A temporary root with batteries, a charger and a tuned-adm that keeps the active profile."""

    def __init__(self, root: Path) -> None:
        self.root = root
        for directory in ("bin", "etc/tuned", "sys/class/power_supply", "var/lib/tuned-next"):
            (root / directory).mkdir(parents=True)
        for tool in ("cat", "rm"):
            (root / "bin" / tool).symlink_to(shutil.which(tool))
        self.let_tuned_adm(work=True)
        self.plug(False)
        self.activate("Balanced")

    def add_command(self, name: str, body: str) -> None:
        path = self.root / "bin" / name
        path.write_text(f"#!/bin/sh\n{body}\n")
        path.chmod(0o755)

    def let_tuned_adm(self, work: bool) -> None:
        self.add_command("tuned-adm", 'echo "$2" > "$TUNED_NEXT_ROOT/etc/tuned/active_profile"' if work else "exit 1")

    def plug(self, on_ac: bool) -> None:
        self.add_command("systemd-ac-power", f"exit {0 if on_ac else 1}")

    def set_battery(self, charge: int, name: str = "BAT0", scope: str = "") -> None:
        supply = self.root / "sys/class/power_supply" / name
        supply.mkdir(exist_ok=True)
        (supply / "type").write_text("Battery\n")
        (supply / "capacity").write_text(f"{charge}\n")
        if scope:
            (supply / "scope").write_text(f"{scope}\n")

    def activate(self, profile: str) -> None:
        (self.root / "etc/tuned/active_profile").write_text(f"{profile}\n")

    def tick(self) -> str:
        """Run the script once, as the timer does, and return the active profile."""
        env = {"PATH": str(self.root / "bin"), "TUNED_NEXT_ROOT": str(self.root)}
        subprocess.run(["/bin/sh", SCRIPT], env=env, capture_output=True, text=True)
        return (self.root / "etc/tuned/active_profile").read_text().strip()


class LowBatteryTest(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.laptop = FakeLaptop(Path(tmp.name))

    def test_switches_below_15_percent_on_battery_only(self) -> None:
        for charge, on_ac, expected in ((15, False, "Balanced"), (14, False, "Ultra-Saver"), (3, True, "Balanced")):
            with self.subTest(charge=charge, on_ac=on_ac):
                self.laptop.activate("Balanced")
                self.laptop.set_battery(charge)
                self.laptop.plug(on_ac)
                self.assertEqual(expected, self.laptop.tick())

    def test_charger_brings_back_the_profile_from_before(self) -> None:
        self.laptop.activate("Kernel-comp")
        self.laptop.set_battery(10)
        self.laptop.tick()
        self.assertEqual("Ultra-Saver", self.laptop.tick())
        self.laptop.plug(True)
        self.assertEqual("Kernel-comp", self.laptop.tick())

    def test_a_profile_chosen_after_the_switch_stays(self) -> None:
        self.laptop.set_battery(10)
        self.laptop.tick()
        self.laptop.activate("Gaming-mode")
        self.assertEqual("Gaming-mode", self.laptop.tick())
        self.laptop.plug(True)
        self.assertEqual("Gaming-mode", self.laptop.tick())

    def test_switches_again_on_the_next_discharge(self) -> None:
        self.laptop.set_battery(10)
        self.laptop.tick()
        self.laptop.plug(True)
        self.laptop.tick()
        self.laptop.plug(False)
        self.assertEqual("Ultra-Saver", self.laptop.tick())

    def test_ultra_saver_chosen_by_the_user_stays_on_the_charger(self) -> None:
        self.laptop.activate("Ultra-Saver")
        self.laptop.set_battery(10)
        self.laptop.tick()
        self.laptop.plug(True)
        self.assertEqual("Ultra-Saver", self.laptop.tick())

    def test_battery_of_a_mouse_does_not_count(self) -> None:
        self.laptop.set_battery(80)
        self.laptop.set_battery(5, name="hidpp_battery_0", scope="Device")
        self.assertEqual("Balanced", self.laptop.tick())

    def test_waits_for_the_last_of_two_batteries(self) -> None:
        self.laptop.set_battery(5)
        self.laptop.set_battery(90, name="BAT1")
        self.assertEqual("Balanced", self.laptop.tick())
        self.laptop.set_battery(14, name="BAT1")
        self.assertEqual("Ultra-Saver", self.laptop.tick())

    def test_does_nothing_without_a_battery(self) -> None:
        self.assertEqual("Balanced", self.laptop.tick())

    def test_failed_switch_is_tried_again(self) -> None:
        self.laptop.set_battery(10)
        self.laptop.let_tuned_adm(work=False)
        self.assertEqual("Balanced", self.laptop.tick())
        self.laptop.let_tuned_adm(work=True)
        self.assertEqual("Ultra-Saver", self.laptop.tick())
        self.laptop.plug(True)
        self.assertEqual("Balanced", self.laptop.tick())

    @unittest.skipUnless(shutil.which("udevadm"), "udevadm is not installed")
    def test_charger_starts_the_check_at_once(self) -> None:
        # With the timer alone, the profile came back up to a minute after plugging in.
        result = subprocess.run(["udevadm", "verify", RULES], capture_output=True, text=True)
        self.assertEqual(0, result.returncode, result.stdout + result.stderr)
        self.assertIn(f'RUN+="/usr/bin/systemctl --no-block start {SERVICE.name}"', RULES.read_text())

    def test_disabling_the_timer_also_stops_the_charger_rule(self) -> None:
        self.assertIn(f"ConditionPathExists=/etc/systemd/system/timers.target.wants/{TIMER.name}\n", SERVICE.read_text())

    @unittest.skipUnless(shutil.which("systemd-analyze"), "systemd-analyze is not installed")
    def test_units_are_valid(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            service = Path(tmp) / SERVICE.name
            service.write_text(SERVICE.read_text().replace("/usr/lib/tuned-next/low-battery", "/bin/true"))
            shutil.copy(TIMER, tmp)
            check = subprocess.run(["systemd-analyze", "verify", "--man=no", service, Path(tmp) / TIMER.name],
                                   capture_output=True, text=True)
        self.assertEqual((0, ""), (check.returncode, check.stderr))


if __name__ == "__main__":
    unittest.main()
