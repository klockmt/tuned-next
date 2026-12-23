#!/bin/sh
# Below 15 % on battery, switch to Ultra-Saver; on the charger, bring back the profile from before.
#
# It switches once per discharge: a profile chosen after that stays. udev runs it when the charger
# changes, and a timer every minute, because not every firmware sends an event when the charge changes.
root=${TUNED_NEXT_ROOT:-} # set by the tests only
limit=15
saver=Ultra-Saver
saved=$root/var/lib/tuned-next/before-low-battery # kept over a reboot: the battery may have run out

# The fullest battery counts: with two, the machine runs on until both are low.
# Batteries of a mouse or a headset have the scope Device.
charge() {
    fullest=-1
    for supply in "$root"/sys/class/power_supply/*; do
        [ "$(cat "$supply/type" 2>/dev/null)" = Battery ] || continue
        [ "$(cat "$supply/scope" 2>/dev/null)" != Device ] || continue
        percent=$(cat "$supply/capacity" 2>/dev/null) || continue
        [ "$percent" -le "$fullest" ] || fullest=$percent
    done
    echo "$fullest"
}

save_power() {
    if [ -e "$saved" ] || [ "$active" = "$saver" ]; then return 0; fi
    percent=$(charge)
    if [ "$percent" -lt 0 ] || [ "$percent" -ge "$limit" ]; then return 0; fi
    echo "$active" > "$saved" || return 1
    tuned-adm profile "$saver" && return 0
    rm -f "$saved"
    return 1
}

restore() {
    [ -e "$saved" ] || return 0
    if [ "$active" = "$saver" ]; then tuned-adm profile "$(cat "$saved")" || return 1; fi
    rm -f "$saved"
}

active=$(cat "$root/etc/tuned/active_profile" 2>/dev/null)
[ -n "$active" ] || exit 0
systemd-ac-power
case $? in
    0) restore ;;
    1) save_power ;;
esac
