"""Every profile option must exist in the installed TuneD and do something."""
import configparser
import importlib
import importlib.util
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
HAS_TUNED = importlib.util.find_spec("tuned") is not None
PROFILES = {"Ultra-Saver", "Balanced", "Gaming-mode", "Kernel-comp"}
FREE_FORM_SECTIONS = {"sysctl", "sysfs"}  # their keys are kernel paths, not plugin options
# Values that exist on every kernel driver TuneD can meet, used as last resort.
UNIVERSAL_GOVERNORS = {"powersave", "performance"}
PLATFORM_PROFILES = {"low-power", "cool", "quiet", "balanced", "balanced-performance", "performance"}


def load(profile: str) -> configparser.ConfigParser:
    parser = configparser.ConfigParser(delimiters=("=",), interpolation=None)
    parser.optionxform = str
    parser.read_string((REPO / "profiles" / profile / "tuned.conf").read_text())
    return parser


class ProfileTest(unittest.TestCase):
    def test_only_the_four_profiles_exist(self) -> None:
        self.assertEqual(PROFILES, {path.parent.name for path in (REPO / "profiles").glob("*/tuned.conf")})

    @unittest.skipUnless(HAS_TUNED, "TuneD is not installed")
    def test_tuned_can_parse_every_profile(self) -> None:
        locator = importlib.import_module("tuned.profiles.locator").Locator([str(REPO / "profiles")])
        self.assertEqual(sorted(PROFILES), locator.get_known_names())
        for profile in PROFILES:
            with self.subTest(profile=profile):
                self.assertIsNotNone(locator.parse_config(profile))

    @unittest.skipUnless(HAS_TUNED, "TuneD is not installed")
    def test_options_exist_in_the_tuned_plugins(self) -> None:
        for profile, section, option in self.options():
            with self.subTest(profile=profile, section=section, option=option):
                self.assertIn(option, self.plugin_options(section))

    def test_kernel_paths_exist(self) -> None:
        for profile in PROFILES:
            conf = load(profile)
            sysctls = [Path("/proc/sys") / key.replace(".", "/") for key in conf["sysctl"]]
            sysfs = [Path(key) for key in conf["sysfs"]] if "sysfs" in conf else []
            for path in sysctls + sysfs:
                with self.subTest(profile=profile, path=path):
                    self.assertTrue(path.exists())

    def test_power_choices(self) -> None:
        expected = {
            "Ultra-Saver": ("low-power", "power", "0"),
            "Balanced": ("balanced", "balance_performance", "1"),
            "Gaming-mode": ("performance", "performance", "1"),
            "Kernel-comp": ("performance", "performance", "1"),
        }
        for profile, choices in expected.items():
            conf = load(profile)
            platform = conf["acpi"]["platform_profile"].split("|")
            with self.subTest(profile=profile):
                self.assertEqual(choices, (platform[0], conf["cpu"]["energy_performance_preference"], conf["cpu"]["boost"]))
                self.assertLessEqual(set(platform), PLATFORM_PROFILES)
                self.assertIn(conf["cpu"]["governor"].split("|")[-1], UNIVERSAL_GOVERNORS)

    def test_options_measured_as_harmful_stay_out(self) -> None:
        for profile in PROFILES:
            text = (REPO / "profiles" / profile / "tuned.conf").read_text()
            for option in ("force_latency=", "vm.swappiness", "nvme_core", "wifi_power_save"):
                with self.subTest(profile=profile, option=option):
                    self.assertNotIn(option, text)

    def options(self) -> list[tuple[str, str, str]]:
        return [(profile, section, option)
                for profile in sorted(PROFILES)
                for section, options in load(profile).items()
                if section not in FREE_FORM_SECTIONS | {"DEFAULT", "main"}
                for option in options]

    def plugin_options(self, section: str) -> set[str]:
        module = importlib.import_module(f"tuned.plugins.plugin_{section}")
        plugins = [item for item in vars(module).values()
                   if isinstance(item, type) and item.__module__ == module.__name__]
        return set(plugins[0]._get_config_options())


if __name__ == "__main__":
    unittest.main()
