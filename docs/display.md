# The display

ePaperEngine talks to a **Samsung EM32DX** over Samsung's **MDC** protocol —
TLS on TCP port **1515**, authenticated with the panel's six-digit PIN. No
cloud account, no Samsung certificate, no Tizen app on the device.

## What to fill in

Sidebar panel → **Settings → Connection to the panel**:

| Field | What it is |
|---|---|
| **Host** | the panel's IP address on your network |
| **MDC PIN** | the six-digit PIN configured on the panel itself |
| **MAC** | the panel's MAC address, used for wake-on-LAN |

Then press **Test connection**. It does not ping and it does not check whether
a port is open — it opens TLS:1515, authenticates with the PIN and asks the
panel a real question. A green answer means the whole chain works. Model,
firmware, serial number and battery state appear further down the same page.

!!! tip "Give the panel a fixed address"
    Set a **DHCP reservation** for the display in your router. If it picks up a
    new address, every push fails until somebody notices and edits the field —
    and this has happened.

## How a picture gets there

The panel has no browser. It is *told* to fetch:

1. the add-on writes the rendered PNG and a small `content.json` manifest into
   its own storage, and serves both on port 8099
2. over MDC, the add-on sends `set_content_download` with the manifest URL
3. the panel fetches the manifest, then the image, over plain HTTP on the LAN
4. the panel refreshes

The address in the manifest is the add-on's **address as seen from the panel**,
worked out from the network route towards it — not the one you typed into the
settings page, which is only how Home Assistant reaches the add-on. The image is
served from the add-on's own storage rather than from the media tree, so a NAS
that reboots mid-fetch cannot leave the display reaching into thin air.

## Only one instance may push

There is exactly **one** display. If two Home Assistant instances — a test one
and a production one, say — both render and push, they overwrite each other
every quarter of an hour, and the wall flickers between two truths.

**Settings → Push safety** carries the switch:

- **on** — this instance serves the wall (the default for a fresh install)
- **off** — everything is still rendered, the image and preview are still
  written, the panel stays fully usable, and the run reports **`push_off`**.
  Only the MDC push is skipped.

Switching it back on does not push by itself. The next scheduled run will, or
press **Update the wall** on the overview page.

## Landscape or portrait

The panel can hang either way up. **Settings → Orientation** says which. It
describes where the panel physically is, so it is one setting for the whole
wall, not one per view.

**Turn the panel by hand first, then set it here and save.** Nothing in the
add-on can turn the frame; what it does is tell the panel which way it hangs.
Every push carries the setting. The add-on first asks the panel what it is set
to and only writes the value when it differs, so a run that changes nothing
does not make the panel redraw. Saving a new orientation starts a run straight
away.

- **Photos** are drawn for the orientation: a portrait panel gets 1440×2560
  pictures, filling the screen. The rotation uses **only photos of that
  shape** — in portrait, the landscape photos in the folder are skipped, and
  the other way round. A photo's shape is its shape as it looks, not as it was
  stored: a phone's portrait shot that is saved wide with a rotate flag counts
  as portrait. Square photos count as landscape. Adding a portrait photo does
  not reshuffle the landscape rotation.
- **The calendar, recipes and guests** are still drawn for a wide screen. On a
  portrait panel they appear scaled down to the width of the screen, not
  rotated. Portrait layouts for them do not exist yet.
- **No photo of the chosen shape** — say, portrait with only landscape photos in
  the folder — is a failed run. After the second one in a row the error page
  goes up, drawn landscape, so it too is small on a portrait panel.

!!! note "Two orientations only"
    On the one panel this was measured on (a Samsung EMDX 316T), the setting
    accepts exactly two values: landscape and portrait. The two upside-down
    variants are refused. So the portrait direction is whichever one the panel
    chooses, and you cannot flip landscape over. If your panel is mounted the
    other way, the setting cannot compensate for it.

The setting is MDC command `0xC8`/`0x81`, which Samsung's specification calls
the *menu* orientation. On this panel it is the one that turns the whole screen:
it was the only value that changed when the vendor app switched between
landscape and portrait. If a push cannot set it (the panel answers with a
refusal), the picture is still sent and the log says so.

## Anti-ghosting

Colour e-paper keeps a faint memory of what it showed before. The panel has its
own **screen protection** routine, scheduled on the device (03:00 by default).
Its effect over months of a mostly-static calendar has not been measured here —
if you see ghosting, that setting is the first place to look.

## Battery and wake-on-LAN

The EM32DX runs on mains or on its internal battery. The MAC address field
exists so a sleeping panel can be woken with a magic packet before a push.
**Whether wake-on-LAN reaches it reliably over WiFi is untested** — on mains
power the question does not arise.
