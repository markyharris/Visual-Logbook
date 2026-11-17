#!/usr/bin/env python3
"""Boot sequence: the address card, the display plane's intro
(photo, or a title page if it has no photo), a dwell, then its
poster.

Run by visual-logbook-boot.service — at power-up only. Routine
poster refreshes and admin restarts never run this file, so
the address card is a boot-time courtesy, not a recurring
interruption.

The address card comes first: once the network is up, the
frame shows the network it joined and its admin page URL
(http://<ip>:8080) for ADDRESS_HOLD_SECONDS, so whoever is
standing in front of it after a move or a router change can
find the admin page (standing rule, Nov 16, 2026: a connected
device says where its admin page lives). The network wait is
bounded and the card is fail-soft — no network (mid-rehome,
Comitup's setup AP up) skips it and the rest of the sequence
runs exactly as before.

The dwell (seconds the intro stays up, complete) is
dwell_seconds in config.json — set it on the admin page.
"""
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import logbook  # noqa: E402
import show_boot  # noqa: E402
import show_poster  # noqa: E402

ADDRESS_HOLD_SECONDS = 45
NETWORK_WAIT_SECONDS = 60


def show_address_card():
    """Best-effort address card. True if it was shown; any
    failure just means the boot carries on without it."""
    try:
        import address_card
        info = address_card.wait_for_network(NETWORK_WAIT_SECONDS)
        if not info:
            print("boot: no network yet — skipping the address card")
            return False
        address_card.show(info)
        time.sleep(ADDRESS_HOLD_SECONDS)
        return True
    except Exception as e:
        print("boot: address card failed, continuing:", e)
        return False


def main():
    cfg = logbook.load_config()
    show_address_card()
    show_boot.show(cfg["display_tail"])
    dwell = int(cfg.get("dwell_seconds", 30))
    if dwell:
        time.sleep(dwell)
    show_poster.show(cfg["display_tail"])


if __name__ == "__main__":
    main()
