"""Pinning one photo by hand has to survive every link of the chain.

The pin travels: panel click -> ``set_view`` WebSocket command -> manual override
in the coordinator -> ``photos.pinned`` in the render document -> ``cache.find``
in the add-on. A key renamed in one place fails silently (the rotation would
simply carry on), so the contract is held by reading the sources, like
``test_push_switch.py``. ``server.py`` needs aiohttp and Pillow, which this suite
does not assume.
"""

from __future__ import annotations

import json
import pathlib
import unittest

REPO_ROOT = pathlib.Path(__file__).resolve().parents[1]
COMPONENT = REPO_ROOT / "custom_components" / "epaperengine"
ADDON = REPO_ROOT / "addon-epaperengine"


def _read(path: pathlib.Path) -> str:
    return path.read_text("utf-8")


class TestPhotoPinChain(unittest.TestCase):
    def test_the_websocket_command_accepts_and_forwards_a_photo(self) -> None:
        source = _read(COMPONENT / "websocket_api.py")
        self.assertIn('vol.Optional("photo")', source)
        self.assertIn('async_set_view(msg["view"], msg.get("photo"))', source)

    def test_the_pin_is_part_of_the_manual_override(self) -> None:
        """Same deadline, same timer, same "Automatic" chip — no second timeout."""
        source = _read(COMPONENT / "coordinator.py")
        self.assertIn('self.state["manual"]["photo"] = str(photo)', source)
        self.assertIn("if view == VIEW_PHOTOS and photo:", source)

    def test_the_pin_only_counts_while_the_manual_override_shows_photos(self) -> None:
        source = _read(COMPONENT / "coordinator.py")
        body = source.split("def pinned_photo", 1)[1].split("def photo_slot", 1)[0]
        for needle in ("CANDIDATE_MANUAL", "VIEW_PHOTOS", 'manual.get("photo")'):
            self.assertIn(needle, body)

    def test_the_render_document_carries_it(self) -> None:
        source = _read(COMPONENT / "coordinator.py")
        self.assertIn('"pinned": self.pinned_photo()', source)

    def test_the_addon_prefers_the_pin_and_falls_back_to_the_rotation(self) -> None:
        source = _read(ADDON / "server.py")
        self.assertIn('photos_cfg.get("pinned")', source)
        self.assertIn("cache.find(str(pinned))", source)
        # The rotation is still there for a missing or absent pin.
        self.assertIn('cache.pick(int(photos_cfg.get("slot") or 0), orientation)', source)

    def test_the_panel_sends_the_hash_of_the_clicked_photo(self) -> None:
        panel = _read(COMPONENT / "panel" / "epaperengine-panel.js")
        self.assertIn("data-show-photo", panel)
        self.assertIn('view: "photos", photo: digest', panel)

    def test_both_front_end_catalogs_name_it(self) -> None:
        for language in ("en", "de"):
            catalog = json.loads(_read(COMPONENT / "frontend_i18n" / f"{language}.json"))
            for key in ("panel.photos.show", "panel.photos.show.hint"):
                self.assertIn(key, catalog, f"{language}: {key}")


if __name__ == "__main__":
    unittest.main()
