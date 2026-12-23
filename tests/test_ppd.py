"""The slider mapping, checked with the configuration code of the installed tuned-ppd."""
import importlib.util
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
HAS_PPD = importlib.util.find_spec("tuned") is not None and importlib.util.find_spec("tuned.ppd") is not None

if HAS_PPD:
    import dbus
    from tuned.ppd import controller
    from tuned.ppd.config import PPDConfig


class FakeTuned:
    """Stands in for the TuneD D-Bus interface."""

    def __init__(self) -> None:
        self.active = "Balanced"

    def profiles(self) -> list[str]:
        return [path.name for path in (REPO / "profiles").iterdir()]

    def active_profile(self) -> str:
        return self.active

    def switch_profile(self, name: str) -> tuple[bool, str]:
        self.active = name
        return True, "OK"


class FakeHolds:
    def clear(self) -> None:
        pass


@unittest.skipUnless(HAS_PPD, "tuned-ppd is not installed")
class SliderTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tuned = FakeTuned()
        self.config = PPDConfig(str(REPO / "config" / "ppd.conf"), self.tuned)
        self.saved_bases: list[str] = []
        self.ppd = self.running_controller()

    def running_controller(self) -> "controller.Controller":
        """A controller past its start-up, without D-Bus or inotify."""
        ppd = controller.Controller.__new__(controller.Controller)
        ppd._tuned_interface, ppd._config, ppd._profile_holds = self.tuned, self.config, FakeHolds()
        ppd._on_battery, ppd._active_profile, ppd._base_profile = False, "balanced", "balanced"
        ppd._save_base_profile = self.saved_bases.append
        return ppd

    def switch_with_tuned_adm(self, profile: str) -> None:
        self.tuned.switch_profile(profile)
        self.ppd._tuned_profile_changed(profile, True, "OK")

    def test_mapping_is_the_same_on_battery(self) -> None:
        expected = {"power-saver": "Ultra-Saver", "balanced": "Balanced", "performance": "Gaming-mode"}
        for on_battery in (False, True):
            mapping = {name: self.config.ppd_to_tuned.get(name, on_battery) for name in expected}
            self.assertEqual(expected, mapping)

    def test_nothing_but_the_user_moves_the_slider(self) -> None:
        self.assertEqual("balanced", self.config.default_profile)
        self.assertFalse(self.config.battery_detection)

    def test_the_power_key_of_the_laptop_moves_the_slider(self) -> None:
        # Otherwise the firmware changes the watts while TuneD still reports the old profile.
        self.assertTrue(self.config.sysfs_acpi_monitor)

    def test_slider_still_works_after_kernel_comp(self) -> None:
        self.switch_with_tuned_adm("Kernel-comp")
        self.assertEqual("unknown", self.ppd.get_active_profile(None))
        self.assertEqual("balanced", self.ppd.base_profile)
        self.ppd.set_active_profile("performance", None)
        self.assertEqual("Gaming-mode", self.tuned.active)

    def test_unknown_cannot_be_written_back(self) -> None:
        """Whoever saves and restores the slider must use tuned-adm for Kernel-comp."""
        self.switch_with_tuned_adm("Kernel-comp")
        with self.assertRaises(dbus.exceptions.DBusException):
            self.ppd.set_active_profile("unknown", None)


if __name__ == "__main__":
    unittest.main()
