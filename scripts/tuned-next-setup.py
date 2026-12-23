#!/usr/bin/env python3
"""Switch this machine to the tuned-next profiles, or back.

    sudo tuned-next-setup              configure tuned-ppd and start the services
    sudo tuned-next-setup --rollback   restore the previous tuned-ppd configuration
    DRY_RUN=1 tuned-next-setup         print the steps and change nothing
"""

import os
import shutil
import subprocess
import sys
import time
from collections.abc import Callable
from pathlib import Path

PROFILES = {"Ultra-Saver", "Balanced", "Gaming-mode", "Kernel-comp"}
REMOVED_PROFILES = {"Bat-Balanced", "Bat-Performance", "Ac-Performance"}  # gone in 2.0.0
SHIPPED_CONF = "usr/share/tuned-next/ppd.conf"
PPD_CONF = "etc/tuned/ppd.conf"
BACKUP = "etc/tuned/ppd.conf.before-tuned-next"
ACTIVE_PROFILE = "etc/tuned/active_profile"
LOW_BATTERY_TIMER = "tuned-next-low-battery.timer"

SLIDER_POLL_SECONDS = 0.25
SLIDER_POLLS = 12  # tuned-ppd took about 0.3 s

CommandRunner = Callable[[list[str]], subprocess.CompletedProcess[str]]


def run_command(command: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(command, capture_output=True, text=True)


class StepFailed(Exception):
    """A command that the setup cannot go on without has failed."""


class Setup:
    def __init__(self, root: Path, runner: CommandRunner, sleep: Callable[[float], None], dry_run: bool) -> None:
        self.root = root
        self.runner = runner
        self.sleep = sleep
        self.dry_run = dry_run

    def install(self) -> None:
        active = self.active_profile()
        conf_changed = self.install_ppd_conf()
        if active in REMOVED_PROFILES:
            # TuneD applies no profile at start when the saved one is missing.
            self.write_active_profile("Balanced")
        self.run("systemctl", "enable", "--now", "tuned.service")
        self.run("systemctl", "enable", "--now", "tuned-ppd.service")
        if conf_changed:
            self.run("systemctl", "restart", "tuned-ppd.service")
            self.wait_for_slider()
        self.settle_profile(active)
        self.run("systemctl", "enable", "--now", LOW_BATTERY_TIMER)

    def wait_for_slider(self) -> None:
        """systemctl returns before tuned-ppd switches; wait until it does, or keeps the profile."""
        before = self.active_profile()
        for _ in range(0 if self.dry_run else SLIDER_POLLS):
            if self.active_profile() != before:
                return
            self.sleep(SLIDER_POLL_SECONDS)

    def settle_profile(self, before: str) -> None:
        """tuned-ppd applies the last slider position when it starts; undo that."""
        if before in REMOVED_PROFILES:
            self.run("tuned-adm", "profile", "Balanced")
        elif before in PROFILES and before != self.active_profile():
            self.run("tuned-adm", "profile", before)

    def rollback(self) -> bool:
        """Return False when there is no backup to restore."""
        self.run("systemctl", "disable", "--now", LOW_BATTERY_TIMER)
        # Version 1 masked it, which would keep it from starting after a reinstall.
        self.run("systemctl", "unmask", "power-profiles-daemon.service")
        backup = self.root / BACKUP
        if not backup.exists():
            print(f"[!] No /{BACKUP}: /{PPD_CONF} stays as it is.")
            print("    To get the stock file, delete it and reinstall tuned-ppd.")
            return False
        self.change(f"restore /{PPD_CONF}", lambda: backup.replace(self.root / PPD_CONF))
        self.run("systemctl", "restart", "tuned-ppd.service")
        return True

    def active_profile(self) -> str:
        path = self.root / ACTIVE_PROFILE
        return path.read_text().strip() if path.exists() else ""

    def write_active_profile(self, profile: str) -> None:
        path = self.root / ACTIVE_PROFILE
        self.change(f"replace the removed profile with {profile}", lambda: path.write_text(f"{profile}\n"))

    def install_ppd_conf(self) -> bool:
        """Return whether the file had to change."""
        shipped, target = self.root / SHIPPED_CONF, self.root / PPD_CONF
        if target.exists() and target.read_text() == shipped.read_text():
            return False
        self.back_up(target)
        self.change(f"write /{PPD_CONF}", lambda: shutil.copyfile(shipped, target))
        return True

    def back_up(self, target: Path) -> None:
        """Keep the user's file once; a file written by version 1 is not theirs."""
        backup = self.root / BACKUP
        if backup.exists() or not target.exists():
            return
        if any(profile in target.read_text() for profile in REMOVED_PROFILES):
            print(f"[!] /{PPD_CONF} comes from tuned-next 1.x, so it is not backed up.")
            return
        self.change(f"keep the original as /{BACKUP}", lambda: shutil.copy2(target, backup))

    def change(self, description: str, action: Callable[[], object]) -> None:
        print(f"[{'dry run' if self.dry_run else '*'}] {description}")
        if not self.dry_run:
            action()

    def run(self, *command: str) -> None:
        print(f"[{'dry run' if self.dry_run else '*'}] {' '.join(command)}")
        if self.dry_run:
            return
        result = self.runner(list(command))
        if result.returncode != 0:
            raise StepFailed(f"{' '.join(command)}: exit {result.returncode}: {result.stderr.strip()}")


def install_or_roll_back(setup: Setup) -> int:
    try:
        setup.install()
    except StepFailed as error:
        print(f"[!] {error}\n[!] Rolling back.", file=sys.stderr)
        roll_back(setup)
        return 1
    print("[+] Done. TuneD now decides the power mode.")
    return 0


def roll_back(setup: Setup) -> int:
    try:
        return 0 if setup.rollback() else 1
    except StepFailed as error:
        print(f"[!] {error}", file=sys.stderr)
        return 1


def main() -> int:
    arguments = sys.argv[1:]
    if arguments not in ([], ["--rollback"]):
        print(__doc__)
        return 2
    dry_run = os.environ.get("DRY_RUN") == "1"
    if os.geteuid() != 0 and not dry_run:
        print("[!] Run this as root (sudo).", file=sys.stderr)
        return 1
    setup = Setup(Path("/"), run_command, time.sleep, dry_run)
    return roll_back(setup) if arguments else install_or_roll_back(setup)


if __name__ == "__main__":
    sys.exit(main())
