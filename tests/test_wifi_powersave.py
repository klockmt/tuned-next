"""Decision table of the Wi-Fi power save script, with fake iw and charger."""
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
SCRIPT = REPO / "scripts" / "wifi-powersave.sh"
RULES = REPO / "config" / "90-tuned-next-wifi.rules"
INSTALLED_SCRIPT = "/usr/lib/tuned/profiles/tuned-next/wifi-powersave"
OTHER_PROFILES = ("Balanced", "Gaming-mode", "Kernel-comp", "balanced", "")


class FakeMachine:
    """A temporary root with network interfaces, a charger and an iw that keeps state."""

    def __init__(self, root: Path) -> None:
        self.root = root
        for directory in ("bin", "etc/tuned", "run", "sys/class/net/eth0", "state"):
            (root / directory).mkdir(parents=True)
        for tool in ("cat", "flock"):
            (root / "bin" / tool).symlink_to(shutil.which(tool))
        self.add_command("iw", IW)
        self.plug(True)

    def add_command(self, name: str, body: str) -> None:
        path = self.root / "bin" / name
        path.write_text(f"#!/bin/sh\n{body}\n")
        path.chmod(0o755)

    def plug(self, on_ac: bool) -> None:
        self.add_command("systemd-ac-power", f"exit {0 if on_ac else 1}")

    def add_wifi(self, name: str, state: str) -> None:
        (self.root / "sys/class/net" / name / "phy80211").mkdir(parents=True)
        (self.root / "state" / name).write_text(state)

    def activate(self, profile: str) -> None:
        (self.root / "etc/tuned/active_profile").write_text(profile + "\n")

    def run(self, *arguments: str) -> subprocess.CompletedProcess[str]:
        env = {"PATH": str(self.root / "bin"), "TUNED_NEXT_ROOT": str(self.root)}
        return subprocess.run(["/bin/sh", SCRIPT, *arguments], env=env, capture_output=True, text=True)

    def state(self, name: str) -> str:
        return (self.root / "state" / name).read_text().strip()


IW = """
file=$TUNED_NEXT_ROOT/state/$2
[ "$(cat "$file")" = broken ] && exit 161
case $3 in
    set) echo "$5" > "$file" ;;
    get) echo "Power save: $(cat "$file")" ;;
esac
"""


class WifiPowerSaveTest(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.machine = FakeMachine(Path(tmp.name))

    def test_on_only_in_ultra_saver_on_battery(self) -> None:
        table = [("Ultra-Saver", False, "on"), ("Ultra-Saver", True, "off"), ("Ultra-Saver extra", False, "on")]
        table += [(profile, on_ac, "off") for profile in OTHER_PROFILES for on_ac in (True, False)]
        for profile, on_ac, expected in table:
            for before in ("on", "off"):
                with self.subTest(profile=profile, on_ac=on_ac, before=before):
                    self.assertEqual(expected, self.outcome(profile, on_ac, before))

    def outcome(self, profile: str, on_ac: bool, before: str) -> str:
        shutil.rmtree(self.machine.root / "sys/class/net/wlan0", ignore_errors=True)
        self.machine.add_wifi("wlan0", before)
        self.machine.activate(profile)
        self.machine.plug(on_ac)
        self.assertEqual(0, self.machine.run("start").returncode)
        return self.machine.state("wlan0")

    def test_every_trigger_applies_the_wanted_state(self) -> None:
        self.machine.activate("Ultra-Saver")
        self.machine.plug(False)
        self.machine.add_wifi("wlan0", "off")
        for arguments in ((), ("start",), ("post", "suspend"), ("wlan0", "up")):
            with self.subTest(arguments=arguments):
                (self.machine.root / "state/wlan0").write_text("off")
                self.machine.run(*arguments)
                self.assertEqual("on", self.machine.state("wlan0"))

    def test_plug_and_unplug_without_a_profile_switch(self) -> None:
        self.machine.activate("Ultra-Saver")
        self.machine.add_wifi("wlan0", "off")
        for on_ac, expected in ((False, "on"), (True, "off"), (False, "on")):
            self.machine.plug(on_ac)
            self.machine.run()
            self.assertEqual(expected, self.machine.state("wlan0"))

    def test_leaving_the_profile_turns_it_off(self) -> None:
        self.machine.activate("Ultra-Saver")
        self.machine.plug(False)
        self.machine.add_wifi("wlan0", "on")
        self.machine.run("stop", "full_rollback")
        self.assertEqual("off", self.machine.state("wlan0"))

    def test_before_sleep_nothing_changes(self) -> None:
        self.machine.add_wifi("wlan0", "on")
        self.machine.run("pre", "suspend")
        self.assertEqual("on", self.machine.state("wlan0"))

    def test_any_interface_name_and_a_broken_one(self) -> None:
        self.machine.add_wifi("a-broken", "broken")
        self.machine.add_wifi("wlp2s0", "on")
        self.machine.add_wifi("wifi_usb", "on")
        result = self.machine.run()
        self.assertEqual(["off", "off"], [self.machine.state("wlp2s0"), self.machine.state("wifi_usb")])
        self.assertEqual(1, result.returncode)
        self.assertIn("a-broken", result.stderr)

    def test_no_wireless_interface(self) -> None:
        self.assert_silent_success()

    def test_no_iw(self) -> None:
        self.machine.add_wifi("wlan0", "on")
        (self.machine.root / "bin/iw").unlink()
        self.assert_silent_success()

    def test_no_active_profile_file(self) -> None:
        self.machine.plug(False)
        self.machine.add_wifi("wlan0", "on")
        self.assert_silent_success()
        self.assertEqual("off", self.machine.state("wlan0"))

    def assert_silent_success(self) -> None:
        result = self.machine.run()
        self.assertEqual((0, "", ""), (result.returncode, result.stdout, result.stderr))

    def test_verify_reports_a_mismatch(self) -> None:
        self.machine.add_wifi("wlan0", "on")
        self.assertEqual(1, self.machine.run("verify").returncode)
        self.machine.run("start")
        self.assertEqual(0, self.machine.run("verify").returncode)


class TriggerTest(unittest.TestCase):
    def test_every_profile_calls_the_script(self) -> None:
        for path in (REPO / "profiles").glob("*/tuned.conf"):
            with self.subTest(profile=path.parent.name):
                self.assertIn(f"[script]\nscript={INSTALLED_SCRIPT}\n", path.read_text())

    @unittest.skipUnless(shutil.which("udevadm"), "udevadm is not installed")
    def test_udev_rules_are_valid(self) -> None:
        result = subprocess.run(["udevadm", "verify", RULES], capture_output=True, text=True)
        self.assertEqual(0, result.returncode, result.stdout + result.stderr)
        self.assertEqual(2, RULES.read_text().count(f'RUN+="{INSTALLED_SCRIPT}"'))


if __name__ == "__main__":
    unittest.main()
