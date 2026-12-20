# Visual Logbook — HOWTO

Build and run the flight-log poster on a Raspberry Pi with a Pimoroni
Inky Impression 7.3" (Spectra 6) colour e-paper display.

## Parts

- Pimoroni Inky Impression 7.3" (Spectra 6, 800×480) — PIM773
- Raspberry Pi with a 40-pin GPIO header (Pi 5 / 4 / 3 / Zero 2 W all
  work; the poster renders in a second or two on any of them)
- microSD card, Pi power supply
- A frame or stand of your choosing (the panel is the picture)

## 1. Prepare the Pi

1. Flash Raspberry Pi OS (Bookworm or later) with Raspberry Pi
   Imager. Set your Wi-Fi, hostname and SSH in the imager's settings
   if you want headless access.
2. Seat the Pi on the Inky Impression's GPIO header (or the panel on
   the Pi — the two boards stack), connect power, boot.
3. Enable the interfaces the panel needs:

   ```
   sudo raspi-config
   ```

   Interface Options → SPI → Yes, and I2C → Yes. Reboot.

4. Free the SPI chip-select pin. The inky library drives chip
   select in software, so the kernel's SPI driver must not claim
   GPIO8 — without this step the run stops with "some pins we need
   are in use! Chip Select … claimed by spi0 CS0" (Pimoroni's own
   troubleshooting note):

   ```
   echo "dtoverlay=spi0-0cs" | sudo tee -a /boot/firmware/config.txt
   sudo reboot
   ```

5. Turn off Wi-Fi power saving. With it on, the Pi's Wi-Fi dozes
   and the connection feels half-broken: SSH stalls, admin pages
   time out, gateway pings spike to hundreds of milliseconds —
   while plain page loads limp through. Fix it on the connection
   you just joined, both for the current session and permanently:

   ```
   sudo iwconfig wlan0 power off
   sudo nmcli connection modify "$(nmcli -g connection.id device show wlan0)" 802-11-wireless.powersave 2
   ```

   The setting is per-connection: a profile created later (a new
   home's Wi-Fi, say) starts with power saving back on and needs
   the same fix — see "Moving the frame to a new home" in
   section 7.

## 2. Install the software

```
sudo apt update
sudo apt install -y git python3-pip python3-pil fonts-dejavu-core
pip3 install --break-system-packages inky
git clone https://github.com/markyharris/Visual-Logbook.git
cd Visual-Logbook
```

## 3. First run

```
python3 show_poster.py
```

(On a fresh clone this also creates `config.json` and the first
plane's live log from the seed `legs.json` — see §7.)

The poster renders, then the panel refreshes — Spectra 6 takes
about 30 seconds and cycles through its colours while it works.
That is normal. The finished poster then stays on the panel even
with the power unplugged (e-paper holds its image).

To preview on any computer instead (no panel needed):

```
python3 make_poster.py poster.png
```

## 4. Your own log

- `legs.json` holds the flying. Each leg is
  `{"date": "2026-07-15", "dep": "KDLH", "arr": "KPWK", "nm": 338}`.
  Set `tail`, `aircraft` and `hours` at the top of the file.
- Every airport in the log needs an entry in `airports.json`:
  `{"lat": 46.8421, "lon": -92.1936, "name": "Duluth Intl, MN"}`.
  Lat/lon for any field is on its AirNav or SkyVector page.
- Airports you've only flown locally at (departure = arrival) draw
  as a dot with no line, which is honest — they were still flights,
  and they count in the footer.
- Re-run `python3 show_poster.py` after any edit. The map re-fits
  itself to the airports in the log.

## 5. The boot picture

Drop a photo of the aeroplane in the project folder as `plane.jpg`
(per plane: `plane_<TAIL>.jpg`), then:

```
python3 show_boot.py
```

builds the boot image (cropped to 5:3, caption band with the tail
number, converted to the panel's six colours) and puts it on the
panel. To have it greet you at every power-up, install the boot
service (§7): once the network is up it first shows an address
card — the network name and the admin page's full address,
http://<ip>:8080 — for about 45 seconds, then the display
plane's photo, waits the dwell time from the admin settings,
then settles on the poster. If the frame isn't on a network
(mid-rehome, say) the card is skipped and the boot is unchanged.
E-paper holds its last image, so the photo is also simply what
the frame shows whenever it's off.

## 6. Keeping it current (manual, for now)

After a flight, add the leg to `legs.json`, bump `hours`, and re-run.
Automatic FlightAware updates are on the roadmap.

## Notes and gotchas

- Colours are drawn from the panel's own six-colour palette, so
  there is no dithering guesswork: the PNG preview is faithful.
- Route line width encodes frequency: 2 px flown once, 3 px twice,
  4 px three or more. The home airport (KFLG) gets a red ring.
- State outlines are dashed, chart-style, and clipped to the map
  area, which is fitted to your airports — fly somewhere new and the
  map politely makes room.

## 7. The multi-plane system (admin, FlightAware, buttons)

Up to 6 planes, each with its own log, photo and poster, managed
from a web admin page. Install the services once:

```
sudo apt install -y python3-gpiozero
sudo cp visual-logbook-admin.service visual-logbook-buttons.service \
        visual-logbook-fetch.service visual-logbook-fetch.timer \
        visual-logbook-boot.service visual-logbook-rotate.service \
        /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now visual-logbook-admin \
    visual-logbook-buttons visual-logbook-boot \
    visual-logbook-rotate
sudo systemctl enable --now visual-logbook-fetch.timer
```

The updater and the rehome button restart things without a
password prompt; grant exactly those commands:

```
echo "vislog ALL=(root) NOPASSWD: /usr/bin/systemctl restart visual-logbook-admin.service visual-logbook-buttons.service visual-logbook-boot.service visual-logbook-rotate.service, /usr/bin/nmcli connection delete *, /usr/bin/reboot, /usr/bin/poweroff" | sudo tee /etc/sudoers.d/visual-logbook
```

(adjust the user name if yours differs).

Rehoming needs Comitup — install and enable it as part of the
build, not as a later step (the first frame skipped this and
its Rehome button would have stranded it):

```
sudo apt install -y comitup
sudo systemctl enable --now comitup
```

The admin's Rehome button checks that Comitup is present and
enabled and refuses to forget the Wi-Fi without it.

- **Admin page**: http://<pi>:8080 — add/edit planes, choose the
  one on display, show a poster or photo now, add flights by hand,
  fix unknown airports, set the photo dwell. Each plane's photo is
  uploaded right in its table row (any image; it's stored as
  `plane_<TAIL>.jpg` and its boot image rebuilds automatically) —
  or drop the file into the project folder yourself.
- **Admin page controls** — what each one does:
  - *Tail number* (plane row, and the Flights page heading):
    a US N-number links to its FAA Registry record — registered
    owner, serial, airworthiness and expiration dates — in a
    new tab. Non-US tails stay plain text.
  - *Poster* (plane row): render that plane's poster fresh and
    put it on the panel now (a full refresh takes ~30 s). The
    panel is e-paper — it holds the last image shown until
    something renders a new one, so after a code update a poster
    only picks up the new look when it's next rendered. If the
    log outgrows the map, Settings' "Poster map shows last N
    flights" windows the drawn routes to the N most recent —
    the poster then captions itself "MAP SHOWS LAST N OF M
    FLIGHTS", the header stats still describe the full log,
    and the log itself is never trimmed.
  - *Photo* (plane row): put that plane's photo on the panel —
    or its generated title page (tail, type, home base) if the
    plane has no photo.
  - *Flights* (plane row): that plane's full flight log as a
    table (date, from, to, NM, per-flight time, off/on in UTC)
    with a Download CSV link. Off/on and times are filled for
    fetched flights (FlightAware / OpenSky); spreadsheet-era
    flights show date, route and NM only.
  - *Set display* (plane row): make that plane the "home" plane
    (the ★ in the table). The display plane is the one shown at
    power-up, and the one whose poster redraws itself when a
    fetch adds a flight to it. It does not change what's on the
    panel right now — use Poster/Photo for that.
  - *Delete* (plane row): remove the plane from the list; its
    log file stays on disk.
  - *Upload photo* (plane row): store a new `plane_<TAIL>.jpg`;
    its panel photo page rebuilds from it automatically.
  - *Download all flights (CSV)* (page header): every plane's
    log in one CSV, with a Source column (FlightAware, OpenSky,
    manual or log).
  - *Self-refresh*: after Check now, Update now or Check
    flights now, the page watches in the background and reloads
    itself when the job's result lands — no manual refresh
    needed. (The watch lasts up to 5 minutes and tolerates the
    admin service's own restart during an update.)
  - *Settings*: the AeroAPI key and the OpenSky client ID/secret
    (password fields — blank keeps what's stored), the photo
    dwell in seconds, and the rotation on/off + minutes per
    poster. *Check flights now* runs both fetchers in the
    background; with OpenSky in the loop a run takes minutes,
    not seconds (it answers slowly, four day-requests per
    plane), and the per-plane "Last FA check" note only updates
    when the whole run finishes. The note names each source's
    result, e.g. "FlightAware +1; OpenSky no new".
  - *Add or edit a plane*: tail, type, home airport + label,
    and a starting hours figure for a plane with no log yet.
  - *Unknown airports*: an airport the dataset can't resolve —
    give its lat/lon and name once and it's never asked again.
  - *Add a flight by hand*: date, from, to, optional NM (blank
    = great-circle computed) and hours; marked "manual" in the
    CSV Source column.
  - *Power*: Blank screen (drives the panel to white; the frame
    stays on — with rotation on, the next plane's turn redraws
    it), Reboot, and Shut down. The buttons act immediately —
    there is no confirm checkbox (removed at the owner's
    request, Nov 12, 2026; same for the Rehome button).
    Shutdown blanks the panel FIRST and only then
    powers off, so a parked frame doesn't hold a poster forever.
    Reboot/poweroff need the sudoers entries from section 7 —
    note the /usr/bin/poweroff entry; frames set up before it
    was added need the sudoers command re-run once.
- **FlightAware**: get an AeroAPI key (flightaware.com → AeroAPI),
  paste it into Settings. The fetch timer then checks every 6
  hours: completed flights are appended with great-circle miles,
  airborne hours are added to the plane's total, and the poster
  redraws itself if that plane is on display. Each flight's
  flown track is saved with its leg (thinned to at most 100
  points), and the poster draws that real path and fits the
  map to it — a local out-and-back flight, which has no
  airport-to-airport line to draw, shows as its actual loop.
  Tracks are backfilled for recent legs missing one, but
  FlightAware only serves a track for 10 days, so older local
  flights keep just their airport dot (in the same tightened
  view: the map margin scales with the distance flown, with a
  minimum window of about 25 miles across). Airports not in the
  bundled US dataset appear under "Unknown airports" in the admin;
  give their coordinates once and they're never asked again.
- **OpenSky (free backup)**: create a free account at
  opensky-network.org, then create an API client in your account
  settings — that gives a client ID and a client secret. Paste
  both into Settings, under the FlightAware key. With those set,
  every fetch also asks OpenSky for the last 4 days: it's
  community ADS-B, a day behind FlightAware, and it only logs a
  flight when it can estimate both airports — low VFR hops with
  thin receiver coverage are often missed, and the times are
  first-seen/last-seen rather than true off/on, so the hours are
  approximate (the CSV Source column says "OpenSky" for these).
  A flight FlightAware already logged is never duplicated. The
  ICAO hex OpenSky keys on is computed from the N-number
  automatically; a non-US plane can set `"icao24": "…"` on its
  entry in config.json instead.
- **Flight data out**: every plane's row has a **Flights** link —
  its full history with dates, routes, miles and (for fetched
  flights) off/on times and per-flight hours — plus a CSV
  download; the header has "Download all flights (CSV)". The CSV
  (Date, Tail, Type, From, To, NM, FlightTime, OffUTC, OnUTC,
  Source) drops straight into a spreadsheet or a logbook import.
  Fetched flights carry their times; hand-added flights carry a
  time if you entered hours; the seed log's flights predate
  per-flight times, so their time cells are blank while the
  plane's Hobbs total still shows on the poster.
- **Rotation**: in Settings, tick "Rotate posters automatically"
  and set the minutes per poster — the panel cycles every plane
  that has flights (visual-logbook-rotate.service). Each plane's
  turn opens with its photo, held for the photo dwell, then its
  poster — the boot sequence, per plane. Manual shows and button
  presses don't fight it; the cycle resumes from whatever is up.
- **Buttons**: A/B = previous/next plane, C = photo, D = check
  flights now. The panel's built-in buttons and any remote
  buttons wired in parallel to GPIO 5 / 6 / 16 / 24 (to ground)
  are the same thing to the software.
- **Updates**: the admin's Update section checks GitHub daily-use
  style — Check now compares the clone against the repo; Update
  now pulls and restarts. `config.json`, the per-plane logs,
  photos and state are gitignored, so updates never touch them.
- **Rehome**: with Comitup installed and enabled (section 7),
  the admin's Rehome button forgets the current Wi-Fi and
  reboots into Comitup's phone-friendly setup access point.
  Without Comitup the button refuses — forgetting the Wi-Fi
  would strand the frame.

### Moving the frame to a new home

The planned path is the Rehome button above: it forgets the
current Wi-Fi, reboots into Comitup's setup access point
(`comitup-####`), and you join that access point with a phone,
pick the new network in the captive portal, and enter its
password. The frame then joins as a normal client and the
access point disappears.

**Read the new address off the panel.** On the first power-up
after the move — and at every power-up from then on — the
frame shows an address card for about 45 seconds once it has
joined: the network name and the full admin address,
http://<ip>:8080, in large type, before the photo and poster.
That card is how anyone in the new house finds the admin page
without a network scanner or a phone call to the person who
built the frame. Missed it? Reboot the frame and watch the
panel. If no card appears within a couple of minutes, the
frame hasn't joined — it's still sitting in Comitup setup or
waiting on the network.

Two things that catch people out:

- **Comitup owns the Wi-Fi radio.** Once Comitup is enabled,
  if no known network is in range it lights its setup access
  point on its own — and while it holds wlan0, manual joins
  fail: nmtui reports "The base network connection was
  interrupted". Don't fight it; join through the portal,
  which is the designed path. (`nmcli device status` shows
  wlan0 connected to `comitup-####` when the access point is
  up.)
- **Power saving is per-connection** (section 1, step 5). The
  profile the portal creates for the new network starts with
  power saving on, so apply the fix to it once the frame has
  joined:

  ```
  sudo nmcli connection modify "$(nmcli -g connection.id device show wlan0)" 802-11-wireless.powersave 2
  sudo nmcli connection up "$(nmcli -g connection.id device show wlan0)"
  ```

  If you ever address a connection by name and nmcli says
  "unknown connection", check `nmcli connection show` — the
  saved name may differ from the network name (a space in the
  SSID does it), and the UUID form always works:
  `sudo nmcli connection modify uuid <uuid> ...`.

**No working monitor? Work headless.** A dead display adapter
doesn't block a move. Plug the Pi into the new home's router
with an Ethernet cable and it comes up wired: try the admin
page at http://raspberrypi.local:8080, or find the Pi's
address with a phone network scanner (e.g. Fing) and SSH in
as the frame's user. From that shell you can install and
enable Comitup if it's missing, then join the Wi-Fi through
the portal as above — the SSH session rides the cable and
survives the Wi-Fi switchover.

**Verify before you leave:** unplug the Ethernet cable, wait
half a minute, and load the admin page over Wi-Fi — reboot the
frame and use the address its boot card shows (a manual
refresh is normal; the browser was holding the page from the
wired address). If it loads, the frame is home.
