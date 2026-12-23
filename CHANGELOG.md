# Changelog

Format: [Keep a Changelog](https://keepachangelog.com/en/1.1.0/). Versions follow
[SemVer](https://semver.org/).

## [Unreleased]

Next version: 2.0.0.

### Added

- Wi-Fi power save is off in every profile, except in `Ultra-Saver` on battery.
  It is recomputed after a profile switch, a charger change, a resume, a new
  interface and a NetworkManager connection.
- Below 15 % on battery, the machine switches to `Ultra-Saver`; the charger brings
  back the profile from before.
- Fish commands `ultra-saver`, `balanced`, `gaming` and `kernel-comp`.
- `tuned-next-setup --rollback` restores the previous `tuned-ppd` configuration,
  and `DRY_RUN=1` prints the steps without changing anything.
- `check.sh` runs every test with one command.

### Changed

- Four profiles instead of six. `Balanced` is the one everyday mode and does not
  change with the charger; `Ultra-Saver`, `Gaming-mode` and `Kernel-comp` keep
  their names.
- Every profile sets the ACPI `platform_profile`, with fallback names.
- The power slider maps to `Ultra-Saver`, `Balanced` and `Gaming-mode`, the same
  on battery, and starts at `Balanced`. The laptop's power key (Fn+Q on Lenovo)
  moves it too.
- CPU governors are fallback lists: `schedutil` does not exist under
  `amd-pstate-epp`.
- `Ultra-Saver` and `Balanced` leave the dirty page limits to the system.
- Profiles are installed in `/usr/lib/tuned/profiles`. A copy in
  `/etc/tuned/profiles` overrides them and survives updates.
- `tuned-next-setup` keeps the original `/etc/tuned/ppd.conf` once, moves a
  machine with a removed profile active to `Balanced`, keeps the current profile
  otherwise, and can run again safely. It stops touching `power-profiles-daemon`,
  which cannot be installed next to `tuned-ppd`.
- The package is built from the clone that holds the PKGBUILD, so `makepkg -si`
  works without a published release. It used to download a GitLab tag.

### Fixed

- `tuned-next-setup` restarts `tuned-ppd` after changing its configuration; the
  new slider mapping used to wait for the next boot.
- A failed setup no longer disables TuneD, which left the machine without any
  power management.

### Removed

- The profiles `Bat-Balanced`, `Bat-Performance` and `Ac-Performance`.
- Options that did nothing: `wifi_power_save` (unknown to TuneD), the NVMe
  latency default (only read when a drive is probed), server-side TCP Fast Open
  and a writeback interval equal to the kernel default.
- `force_latency` in `Gaming-mode`: it kept cores out of deep idle and burned
  power that an integrated GPU shares with the CPU.
- `vm.swappiness`: low values work against zram.
- The zram configuration and the `zram-generator` dependency. Size zram in
  `/etc/systemd/zram-generator.conf`; without it, a machine that relied on this
  package has no zram after the next boot.
