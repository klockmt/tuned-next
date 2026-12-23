# tuned-next

Four [TuneD](https://tuned-project.org/) power profiles for Linux laptops, packaged for Arch
Linux and wired to the power slider of GNOME and KDE through `tuned-ppd`. TuneD is the only
place that decides the power mode.

This package started as a university extension project in Software Engineering.

## Profiles

| Profile | Slider | fish command | For |
|---|---|---|---|
| `Ultra-Saver` | Power Saver | `ultra-saver` | The most economical mode, on battery or charger |
| `Balanced` | Balanced | `balanced` | Everyday use. Plugging or unplugging the charger does not change it |
| `Gaming-mode` | Performance | `gaming` | Low latency, with power to spare |
| `Kernel-comp` | none | `kernel-comp` | Maximum throughput for compiling kernels |

What each one sets:

| | `Ultra-Saver` | `Balanced` | `Gaming-mode` | `Kernel-comp` |
|---|---|---|---|---|
| ACPI `platform_profile` | low-power | balanced | performance | performance |
| CPU energy preference | power | balance_performance | performance | performance |
| CPU governor | schedutil or powersave | schedutil or powersave | performance | performance |
| CPU boost | off | on | on | on |
| PCIe link power saving | powersave | as the system has it | off | off |
| SATA link power saving | on | on | off | off |
| NMI watchdog | off | off | as the system has it | as the system has it |
| Memory | dirty data flushed every 15 s | | no proactive compaction, many memory maps | early writeback |
| Wi-Fi power save | on battery only | off | off | off |

A setting that the hardware lacks is skipped, and names the firmware does not offer fall back
to the closest one.

`Kernel-comp` starts writing object files at 3 % of available memory (kernel default 10 %), so
they become clean cache that the linker can reclaim at once, and caps unwritten data at 10 %
(default 20 %), so the final link does not wait for a huge flush.

`Kernel-comp` has no slider position. While it is active, the slider shows no known mode;
moving the slider leaves it. It lasts until the next boot, when `tuned-ppd` applies the last
slider position. A script that saves and restores the mode must read
`/etc/tuned/active_profile` and call `tuned-adm profile`, because `tuned-ppd` reports `unknown`
for `Kernel-comp` and refuses it back.

### Wi-Fi power save

Always off, except in `Ultra-Saver` on battery. One script,
`/usr/lib/tuned/profiles/tuned-next/wifi-powersave`, works out the state from the active
profile and the charger. It runs after a profile switch, a charger change, a resume, a new
wireless interface and a NetworkManager connection. With iwd, a reconnect needs nothing: the
kernel keeps the setting for as long as the interface exists.

### Low battery

Below 15 % on battery, the machine switches to `Ultra-Saver`. The charger brings back the
profile from before, also after a reboot. It switches once per discharge, so you can still
choose another profile. The check runs every minute and when the charger changes; to stop the
switch: `sudo systemctl disable --now tuned-next-low-battery.timer`.

## Install

The package is not on the AUR. Build it from a clone; no published release is needed:

```bash
git clone https://github.com/klockmt/tuned-next.git
cd tuned-next
makepkg -si
sudo tuned-next-setup
```

`pacman` asks to replace `power-profiles-daemon` if it is installed: `tuned-ppd` takes its place.

`tuned-next-setup` puts the slider mapping in `/etc/tuned/ppd.conf`, keeps the original next to
it as `ppd.conf.before-tuned-next`, and starts `tuned`, `tuned-ppd` and the low battery check. It is safe to run again.
`DRY_RUN=1 tuned-next-setup` prints the steps and changes nothing.

To change a profile, copy its directory from `/usr/lib/tuned/profiles` to `/etc/tuned/profiles`
and edit the copy.

The package does not configure zram or swap.

### Upgrade from 1.x

Run `sudo tuned-next-setup` after the upgrade. It moves a machine that uses `Bat-Balanced`,
`Bat-Performance` or `Ac-Performance` to `Balanced`. Version 1 also configured zram; if you
relied on it, create your own `/etc/systemd/zram-generator.conf`.

### Uninstall

Restore the slider mapping first, or `tuned-ppd` will not start without the profiles:

```bash
sudo tuned-next-setup --rollback
sudo pacman -R tuned-next
```

## Related

[ryzen-klock](https://github.com/klockmt/ryzen-77735hs-klock) is optional and only for the
Ryzen 7 7735HS: it follows the active TuneD profile and sets the CPU power limits.

## Development

`./check.sh` runs every test, without root and without touching the running system. It needs
`tuned`, `tuned-ppd` and `base-devel`; `fish` and `shellcheck` are used when installed.

## License

GPL-3.0-or-later
