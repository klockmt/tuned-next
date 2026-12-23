#!/bin/sh
# Wi-Fi power save is off, except in Ultra-Saver on battery.
#
# Callers only say "something changed"; the state is computed here, from the
# active profile and the charger, so no caller can pass a stale one:
#   TuneD script plugin   start | stop | verify
#   udev                  (no argument) charger changed, wireless interface added
#   systemd-sleep         pre | post
#   NetworkManager        <interface> <event>; it may set its own value on connect
root=${TUNED_NEXT_ROOT:-} # set by the tests only

on_battery() {
    systemd-ac-power
    [ $? -eq 1 ]
}

wanted_state() {
    # TuneD writes the file before it calls "start"; it may list several profiles.
    active=$(cat "$root/etc/tuned/active_profile" 2>/dev/null)
    case " $active " in
        *" Ultra-Saver "*) if on_battery; then echo on; else echo off; fi ;;
        *) echo off ;;
    esac
}

set_state() {
    iw dev "$1" set power_save "$2" && return
    echo "wifi-powersave: could not turn power save $2 on $1" >&2
    return 1
}

has_state() {
    [ "$(iw dev "$1" get power_save)" = "Power save: $2" ]
}

# Usage: for_each_wifi set_state off
for_each_wifi() {
    result=0
    for phy in "$root"/sys/class/net/*/phy80211; do
        [ -e "$phy" ] || continue
        interface=${phy%/phy80211}
        "$1" "${interface##*/}" "$2" || result=1
    done
    return "$result"
}

[ "${1:-}" = pre ] && exit 0
command -v iw >/dev/null || exit 0

# One run at a time, and the state is read inside the lock: when a plug event
# and a profile switch overlap, the last run sees the final state.
exec 9>"$root/run/tuned-next-wifi.lock"
flock 9

case ${1:-} in
    stop) for_each_wifi set_state off ;;
    verify) for_each_wifi has_state "$(wanted_state)" ;;
    *) for_each_wifi set_state "$(wanted_state)" ;;
esac
