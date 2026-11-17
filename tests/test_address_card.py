#!/usr/bin/env python3
"""Host-side checks for the boot address card (address_card.py)
and its place in boot_sequence.py. No panel, no network:

    python3 tests/test_address_card.py

- the card renders to an 800x480 PNG with a stub IP/SSID, and
  with no SSID (the wired case)
- wait_for_network returns None when the probe finds no
  network (the no-network path), and the info dict when it does
- boot_sequence skips the card and runs photo -> poster
  unchanged when there is no network, and shows the card
  (held 45 s) before the photo when there is
"""
import os
import sys
import tempfile
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

import address_card  # noqa: E402

failures = []


def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name +
          (f" — {detail}" if detail and not ok else ""))
    if not ok:
        failures.append(name)


# 1. the card renders, stub IP/SSID and wired (no SSID)
from PIL import Image  # noqa: E402

with tempfile.TemporaryDirectory() as td:
    out = os.path.join(td, "card.png")
    address_card.render(out, "192.168.0.213", "AH _HOME_COX_24")
    img = Image.open(out)
    check("card renders 800x480 with stub IP/SSID",
          img.size == (800, 480), str(img.size))
    out2 = os.path.join(td, "card_wired.png")
    address_card.render(out2, "192.168.0.213", None)
    check("card renders with no SSID (wired)",
          Image.open(out2).size == (800, 480))

# 2. wait_for_network: no network -> None; network -> the info
with mock.patch.object(address_card, "net_info", return_value=None):
    check("no network -> wait_for_network is None",
          address_card.wait_for_network(timeout=0) is None)
INFO = {"ip": "192.168.0.213", "ssid": "AH _HOME_COX_24",
        "iface": "wlan0"}
with mock.patch.object(address_card, "net_info", return_value=INFO):
    check("network up -> wait_for_network returns the info",
          address_card.wait_for_network(timeout=0) == INFO)

# a Comitup setup AP is not "joined" — net_info must refuse it
with mock.patch.object(address_card, "_ip_addresses",
                       return_value=[("wlan0", "192.168.50.1")]), \
     mock.patch.object(address_card, "_ssid",
                       return_value="comitup-1234"):
    check("Comitup AP up -> net_info is None",
          address_card.net_info() is None)

# 3. boot_sequence ordering, both ways
import boot_sequence  # noqa: E402

calls = []
sleeps = []


def run_boot(info):
    calls.clear()
    sleeps.clear()
    fake_boot = mock.Mock()
    fake_boot.show = lambda tail: calls.append(("photo", tail))
    fake_poster = mock.Mock()
    fake_poster.show = lambda tail: calls.append(("poster", tail))
    fake_card = mock.Mock()
    fake_card.wait_for_network = lambda timeout: info
    fake_card.show = lambda i: calls.append(("card", i["ip"]))
    cfg = {"display_tail": "N26MR", "dwell_seconds": 7}
    with mock.patch.object(boot_sequence, "show_boot", fake_boot), \
         mock.patch.object(boot_sequence, "show_poster", fake_poster), \
         mock.patch.object(boot_sequence.logbook, "load_config",
                           return_value=cfg), \
         mock.patch.dict(sys.modules, {"address_card": fake_card}), \
         mock.patch.object(boot_sequence.time, "sleep",
                           lambda s: sleeps.append(s)):
        boot_sequence.main()
    return list(calls), list(sleeps)


c, s = run_boot(None)
check("no network: card skipped, photo -> poster unchanged",
      c == [("photo", "N26MR"), ("poster", "N26MR")] and s == [7],
      f"{c} {s}")

c, s = run_boot(INFO)
check("network: card first (45 s hold), then photo -> poster",
      c == [("card", "192.168.0.213"), ("photo", "N26MR"),
            ("poster", "N26MR")] and
      s == [boot_sequence.ADDRESS_HOLD_SECONDS, 7], f"{c} {s}")

print()
if failures:
    print("FAILURES:", failures)
    sys.exit(1)
print("ALL CHECKS PASSED")
