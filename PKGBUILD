# Maintainer: @klock.mt

pkgname=tuned-next
pkgver=1.1.2
pkgrel=1
pkgdesc="Four TuneD power profiles for laptops, wired to the desktop power slider"
arch=('any')
url="https://github.com/klockmt/tuned-next"
license=('GPL-3.0-or-later')
depends=('tuned' 'tuned-ppd' 'python')
# No source array: the package is built from the clone that holds this file, so
# `makepkg -si` needs no published release. An AUR package would need one.

package() {
    cd "${startdir}"

    for profile in Ultra-Saver Bat-Balanced Bat-Performance Ac-Performance Gaming-mode Kernel-comp; do
        install -Dm644 "profiles/${profile}/tuned.conf" "${pkgdir}/etc/tuned/profiles/${profile}/tuned.conf"
    done

    install -Dm644 "config/ppd.conf" "${pkgdir}/usr/share/tuned-next/ppd.conf"
    install -Dm755 "scripts/tuned-next-setup.py" "${pkgdir}/usr/bin/tuned-next-setup"
}
