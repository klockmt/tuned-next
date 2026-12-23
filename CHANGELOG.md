# Changelog

Format: [Keep a Changelog](https://keepachangelog.com/en/1.1.0/). Versions follow
[SemVer](https://semver.org/).

## [Unreleased]

Next version: 2.0.0.

### Added

- `check.sh` runs every test with one command.

### Changed

- The package is built from the clone that holds the PKGBUILD, so `makepkg -si`
  works without a published release. It used to download a GitLab tag.

### Removed

- The zram configuration and the `zram-generator` dependency. Size zram in
  `/etc/systemd/zram-generator.conf`; without it, a machine that relied on this
  package has no zram after the next boot.
