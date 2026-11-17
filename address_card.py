#!/usr/bin/env python3
"""The boot address card: where this frame's admin page lives.

Shown once at power-up by boot_sequence.py, after the network
comes up and before the photo/poster sequence: the network the
frame joined and the full admin URL (http://<ip>:8080), read
from the live interface at that moment. It exists for the
frame's second life in someone else's house — after a rehome
or a router change, the person standing in front of the panel
is the person who needs the address, and e-paper is the one
screen they are guaranteed to be looking at. (Standing rule,
Nov 16, 2026: a connected device says where its admin page
lives.)

Fail-soft by design: no network yet — mid-rehome, Comitup's
setup access point up, cable unplugged — returns None and the
boot sequence carries on exactly as it did before this card
existed. Nothing here is on any refresh path; boot only.

The card itself is drawn in the title page's language
(make_title): the triple frame, the same fonts, the panel's
six Spectra colours, so it reads as part of the set.
"""
import json
import os
import subprocess
import time

HERE = os.path.dirname(os.path.abspath(__file__))
W, H = 800, 480
ADMIN_PORT = 8080

BLACK = (0, 0, 0)
WHITE = (255, 255, 255)
BLUE = (0, 0, 200)
RED = (210, 0, 0)
GREEN = (0, 160, 0)
YELLOW = (240, 200, 0)


# ---- network discovery ----------------------------------------------

def _run(args):
    try:
        r = subprocess.run(args, capture_output=True, text=True,
                           timeout=10)
        return r.stdout if r.returncode == 0 else ""
    except Exception:
        return ""


def _ip_addresses():
    """[(interface, ipv4)] for global addresses, best first."""
    out = _run(["ip", "-json", "-4", "addr", "show", "scope",
                "global"])
    found = []
    if out:
        try:
            for iface in json.loads(out):
                for a in iface.get("addr_info", []):
                    ip = a.get("local", "")
                    if ip and not ip.startswith("127."):
                        found.append((iface.get("ifname", ""), ip))
        except ValueError:
            found = []
    if not found:  # no ip(8) — fall back to hostname -I
        for ip in _run(["hostname", "-I"]).split():
            if not ip.startswith("127."):
                found.append(("", ip))
    rank = {"wlan0": 0, "eth0": 1}
    found.sort(key=lambda t: rank.get(t[0], 2))
    return found


def _ssid():
    """The Wi-Fi network we are joined to, or None."""
    for line in _run(["nmcli", "-t", "-f", "ACTIVE,SSID",
                      "dev", "wifi"]).splitlines():
        if line.startswith("yes:"):
            return line[4:].replace("\\:", ":").strip() or None
    return _run(["iwgetid", "-r"]).strip() or None


def net_info():
    """{"ip", "ssid", "iface"} once we are on a real network,
    else None. Comitup's setup AP does not count as joined —
    the frame is mid-rehome then, and its admin address is
    about to change anyway."""
    addrs = _ip_addresses()
    if not addrs:
        return None
    iface, ip = addrs[0]
    ssid = _ssid() if iface != "eth0" else None
    if ssid and ssid.lower().startswith("comitup"):
        return None
    return {"ip": ip, "ssid": ssid, "iface": iface}


def wait_for_network(timeout=60, interval=2.0):
    """Poll net_info() until the network is up or `timeout`
    seconds pass. Returns the info dict, or None — the caller
    treats None as "skip the card", never as an error."""
    deadline = time.time() + timeout
    while True:
        info = net_info()
        if info:
            return info
        if time.time() >= deadline:
            return None
        time.sleep(interval)


# ---- the card --------------------------------------------------------

def _fit(draw, text, path, size, max_w):
    """Largest font at or below `size` that keeps text within max_w."""
    from PIL import ImageFont
    while size > 12:
        f = ImageFont.truetype(path, size)
        if draw.textlength(text, font=f) <= max_w:
            return f
        size -= 4
    return ImageFont.truetype(path, size)


def render(out, ip, ssid=None):
    """Draw the address card PNG (800x480, Spectra colours)."""
    from PIL import Image, ImageDraw, ImageFont
    from make_boot import SERIF_B, SANS, to_spectra

    img = Image.new("RGB", (W, H), WHITE)
    d = ImageDraw.Draw(img)

    # triple frame, poster style — same as the title page
    d.rectangle([16, 16, W - 16, H - 16], outline=BLACK, width=3)
    d.rectangle([24, 24, W - 24, H - 24], fill=YELLOW)
    d.rectangle([34, 34, W - 34, H - 34], fill=WHITE)
    d.rectangle([34, 34, W - 34, H - 34], outline=RED, width=2)

    f_head = ImageFont.truetype(SANS, 19)
    d.text((W // 2, 76), "V I S U A L   L O G B O O K", font=f_head,
           fill=BLUE, anchor="mm")

    f_title = ImageFont.truetype(SERIF_B, 58)
    d.text((W // 2, 138), "CONNECTED", font=f_title, fill=BLUE,
           anchor="mm")
    d.rectangle([W // 2 - 110, 176, W // 2 + 110, 180], fill=RED)

    f_label = ImageFont.truetype(SANS, 16)
    d.text((W // 2, 214), "NETWORK", font=f_label, fill=GREEN,
           anchor="mm")
    net = ssid if ssid else "WIRED NETWORK"
    f_net = _fit(d, net, SERIF_B, 38, 660)
    d.text((W // 2, 252), net, font=f_net, fill=BLACK, anchor="mm")

    d.text((W // 2, 306), "ADMIN PAGE", font=f_label, fill=GREEN,
           anchor="mm")
    url = f"http://{ip}:{ADMIN_PORT}"
    f_url = _fit(d, url, SERIF_B, 56, 680)
    d.text((W // 2, 348), url, font=f_url, fill=BLACK, anchor="mm")

    f_foot = ImageFont.truetype(SANS, 15)
    d.text((W // 2, H - 64),
           "TYPE THIS ADDRESS INTO A BROWSER ON THE SAME NETWORK",
           font=f_foot, fill=BLUE, anchor="mm")
    d.text((W // 2, H - 44), "THE FLIGHT POSTER FOLLOWS IN A MOMENT",
           font=f_foot, fill=BLUE, anchor="mm")

    to_spectra(img).save(out)
    print("wrote", out)


def show(info):
    """Render the card for a net_info() dict and put it on the
    panel. One full Spectra refresh (~30 s) — a boot-time cost,
    paid once."""
    out = os.path.join(HERE, "address_card.png")
    render(out, info["ip"], info.get("ssid"))

    from inky.auto import auto
    from PIL import Image
    inky = auto(ask_user=True, verbose=True)
    inky.set_image(Image.open(out))
    inky.show()
    print(f"address card on the panel: http://{info['ip']}"
          f":{ADMIN_PORT}")


if __name__ == "__main__":
    info = net_info()
    if info:
        print(info)
    else:
        print("not on a network")
