#!/bin/bash

current=$(powerprofilesctl get) || exit $?

case "$current" in
    balanced)
        powerprofilesctl set performance
        ;;
    performance)
        powerprofilesctl set power-saver
        ;;
    power-saver)
        powerprofilesctl set balanced
        ;;
    *)
        printf 'Unknown power profile: %s\n' "$current" >&2
        exit 1
        ;;
esac
