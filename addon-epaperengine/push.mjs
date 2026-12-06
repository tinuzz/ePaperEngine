#!/usr/bin/env node
/**
 * One MDC transaction: connect over TLS:1515 with the PIN, hand the display the
 * URL of our manifest, disconnect.
 *
 * This is the *only* reason Node is in the image. Rendering needs none of it —
 * `chromium-headless-shell` is driven straight from Python (renderer.py).
 *
 * `@weejewel/samsung-mdc` is the protocol layer underneath the command-line tool
 * that proved the path on 2026-08-19. The tool itself is not used, because it
 * serves the image from a throwaway server that dies as soon as the display has
 * fetched it once; see the docstring of delivery.py.
 *
 * Usage: node push.mjs <host> <pin> <content-json-url> [mac] [orientation]
 *
 * ``orientation`` is ``landscape`` or ``portrait``. When given, the panel's
 * orientation setting (MDC 0xC8/0x81) is read first and written **only if it
 * differs**: every write may make the panel redraw, and a run that changes
 * nothing must stay silent. The panel accepts exactly two values, 0 = landscape
 * and 1 = portrait [measured 2026-12-06, EMDX 316T: 2 and 3 are refused]. Setting
 * it is best effort — a panel that refuses must not cost the picture.
 * Pass ``-`` as ``mac`` to give an orientation without a MAC address.
 */

import { Device } from '@weejewel/samsung-mdc';

const [host, pin, url, macArg, orientation] = process.argv.slice(2);
const mac = macArg && macArg !== '-' ? macArg : undefined;

if (!host || !pin || !url) {
  console.error('usage: push.mjs <host> <pin> <content-json-url> [mac|-] [landscape|portrait]');
  process.exit(2);
}

const ORIENTATION_CMD = 0xc8;
const ORIENTATION_SUB = 0x81;
const ORIENTATION_VALUE = { landscape: 0, portrait: 1 };

async function ensureOrientation(device, wanted) {
  const value = ORIENTATION_VALUE[wanted];
  if (value === undefined) {
    console.error(`unknown orientation "${wanted}", left alone`);
    return;
  }
  try {
    const answer = await device.sendCommand({ commandId: ORIENTATION_CMD, data: [ORIENTATION_SUB] });
    if (answer[answer[0] === ORIENTATION_SUB ? 1 : 0] === value) {
      console.log(`orientation already ${wanted}`);
      return;
    }
    await device.sendCommand({ commandId: ORIENTATION_CMD, data: [ORIENTATION_SUB, value] });
    console.log(`orientation set to ${wanted}`);
  } catch (err) {
    // Plain text, and not fatal: the picture is still pushed.
    console.error(`could not set orientation to ${wanted}: ${err?.message ?? err}`);
  }
}

const device = new Device({ host, pin, ...(mac ? { mac } : {}) });

try {
  if (mac) {
    // Wake-on-LAN before talking. Harmless while the panel is on mains power,
    // and it is the flow that was proven; phase 7 leans on it properly.
    await device.wakeup();
    await new Promise(resolve => setTimeout(resolve, 1000));
  }

  await device.connect();
  if (orientation) await ensureOrientation(device, orientation);
  await device.setContentDownload({ url });
  await device.disconnect();
  console.log(`set_content_download -> ${url}`);
} catch (err) {
  // Plain text on stderr: it travels through delivery.py into
  // sensor.epaperengine_status, where somebody has to read it without a log.
  console.error(err?.message ?? String(err));
  process.exit(1);
}
