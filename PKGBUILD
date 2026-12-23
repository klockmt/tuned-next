# Maintainer: @klock.mt

pkgname=tuned-next
pkgver=2.0.0
pkgrel=1
pkgdesc="Four TuneD power profiles for laptops, wired to the desktop power slider"
arch=('any')
url="https://github.com/klockmt/tuned-next"
license=('GPL-3.0-or-later')
depends=('tuned' 'tuned-ppd' 'python' 'iw')
install=tuned-next.install
# No source array: the package is built from the clone that holds this file, so
# `makepkg -si` needs no published release. An AUR package would need one.

package() {
    cd "${startdir}"

    for profile in Ultra-Saver Balanced Gaming-mode Kernel-comp; do
        install -Dm644 "profiles/${profile}/tuned.conf" "${pkgdir}/usr/lib/tuned/profiles/${profile}/tuned.conf"
    done

    # TuneD only runs scripts that live in a profile directory. NetworkManager and
    # systemd-sleep call the same file through links.
    local wifi=/usr/lib/tuned/profiles/tuned-next/wifi-powersave
    install -Dm755 "scripts/wifi-powersave.sh" "${pkgdir}${wifi}"
    install -Dm644 "config/90-tuned-next-wifi.rules" "${pkgdir}/usr/lib/udev/rules.d/90-tuned-next-wifi.rules"
    install -dm755 "${pkgdir}/usr/lib/systemd/system-sleep" "${pkgdir}/usr/lib/NetworkManager/dispatcher.d"
    ln -s "${wifi}" "${pkgdir}/usr/lib/systemd/system-sleep/tuned-next-wifi"
    ln -s "${wifi}" "${pkgdir}/usr/lib/NetworkManager/dispatcher.d/90-tuned-next-wifi"

    install -Dm755 "scripts/low-battery.sh" "${pkgdir}/usr/lib/tuned-next/low-battery"
    install -Dm644 -t "${pkgdir}/usr/lib/systemd/system" config/tuned-next-low-battery.service config/tuned-next-low-battery.timer
    install -Dm644 config/90-tuned-next-low-battery.rules "${pkgdir}/usr/lib/udev/rules.d/90-tuned-next-low-battery.rules"

    install -Dm644 "config/ppd.conf" "${pkgdir}/usr/share/tuned-next/ppd.conf"
    install -Dm644 "config/tuned-next.fish" "${pkgdir}/usr/share/fish/vendor_conf.d/tuned-next.fish"
    install -Dm755 "scripts/tuned-next-setup.py" "${pkgdir}/usr/bin/tuned-next-setup"
}
