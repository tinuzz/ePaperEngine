"""The panel's orientation for the photo view has to survive every link.

Chain: panel select -> ``display.orientation`` in the store -> render document ->
``_render_photos`` (crop, template, screenshot size, pick) and ``_deliver`` ->
``delivery.push`` -> ``push.mjs`` (MDC write). It is a *display* setting: it says
how the panel hangs on the wall, so every view pushes it, not only the photos. A key renamed in one place fails silently: the add-on
would read its default and keep showing landscape. Source-level, like
``test_push_switch.py``, because ``server.py`` needs aiohttp and Pillow.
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


class TestOrientationChain(unittest.TestCase):
    def test_a_fresh_installation_is_landscape(self) -> None:
        store = _read(COMPONENT / "store.py")
        display = store.split('"display": {', 1)[1].split("},", 1)[0]
        self.assertIn('"orientation": "landscape"', display)

    def test_it_is_not_a_photos_setting(self) -> None:
        store = _read(COMPONENT / "store.py")
        photos = store.split('"photos": {', 1)[1].split("},", 1)[0]
        self.assertNotIn("orientation", photos)
        coordinator = _read(COMPONENT / "coordinator.py")
        self.assertNotIn('cfg["photos"].get("orientation")', coordinator)

    def test_the_render_document_carries_it_and_defaults_to_landscape(self) -> None:
        source = _read(COMPONENT / "coordinator.py")
        self.assertIn('cfg["display"].get("orientation") == "portrait"', source)

    def test_saving_a_new_orientation_triggers_a_run(self) -> None:
        """The rest of the display section does not; this one has to, or turning
        the panel would wait for the next timed run."""
        source = _read(COMPONENT / "coordinator.py")
        self.assertIn("orientation_changed", source)
        self.assertIn("RENDER_RELEVANT & set(patch) or orientation_changed", source)

    def test_the_addon_reads_it_and_sizes_everything_from_it(self) -> None:
        source = _read(ADDON / "server.py")
        self.assertIn('(document.get("display") or {}).get("orientation")', source)
        self.assertIn("orientation = _panel_orientation(document)", source)
        self.assertIn("by_orientation=True", source)
        self.assertIn("imaging.canvas_for(orientation)", source)
        self.assertIn("renderer.screenshot(html, WORK_DIR / \"shot.png\", WORK_DIR, size)", source)

    def test_every_push_carries_the_orientation(self) -> None:
        """It describes the wall, not a view; a calendar run sends it too."""
        source = _read(ADDON / "server.py")
        deliver = source.split("def _deliver", 1)[1]
        self.assertIn("orientation=orientation", deliver)
        self.assertNotIn("VIEW_PHOTOS", deliver)

    def test_turning_the_panel_defeats_the_hash_gate(self) -> None:
        """A calendar looks the same in both orientations: without this the
        hash would match, nothing would be pushed and the panel would never be
        told."""
        source = _read(ADDON / "server.py")
        deliver = source.split("def _deliver", 1)[1]
        self.assertIn("same_orientation", deliver)
        self.assertEqual(deliver.count('"orientation": orientation'), 3)
        # An old state without the key is read as landscape, so upgrading
        # does not cause a spurious push.
        self.assertIn('state.get("orientation", imaging.ORIENTATION_LANDSCAPE)', deliver)

    def test_the_guest_backgrounds_stay_landscape(self) -> None:
        """They are cropped by the same class but are not drawn for a tall panel."""
        source = _read(ADDON / "server.py")
        body = source.split("def _background_cache", 1)[1].split("def _render_guests", 1)[0]
        self.assertNotIn("by_orientation", body)

    def test_the_push_passes_it_to_node_and_node_only_writes_a_difference(self) -> None:
        delivery = _read(ADDON / "delivery.py")
        self.assertIn("command.append(orientation)", delivery)
        push = _read(ADDON / "push.mjs")
        self.assertIn("ensureOrientation", push)
        self.assertIn("orientation already", push)  # read first, write only a change
        self.assertIn("0xc8", push)
        self.assertIn("0x81", push)

    def test_a_refused_orientation_does_not_cost_the_picture(self) -> None:
        push = _read(ADDON / "push.mjs")
        body = push.split("async function ensureOrientation", 1)[1].split("const device", 1)[0]
        self.assertIn("catch", body)
        self.assertNotIn("process.exit", body)

    def test_the_template_takes_its_size_from_the_context(self) -> None:
        template = _read(ADDON / "templates" / "photos.html.j2")
        self.assertIn("{{ width }}px", template)
        self.assertIn("{{ height }}px", template)
        self.assertNotIn("2560px", template)

    def test_the_selector_is_on_the_settings_page_next_to_the_connection(self) -> None:
        panel = _read(COMPONENT / "panel" / "epaperengine-panel.js")
        self.assertIn('id="display-orientation"', panel)
        self.assertIn("this._draft.display.orientation", panel)
        self.assertNotIn('id="photo-orientation"', panel)

    def test_the_photo_picker_follows_the_display_setting(self) -> None:
        panel = _read(COMPONENT / "panel" / "epaperengine-panel.js")
        self.assertIn('(this._draft.display || {}).orientation === "portrait"', panel)

    def test_both_front_end_catalogs_name_it(self) -> None:
        keys = (
            "panel.display.orientation",
            "panel.display.orientation.label",
            "panel.display.orientation.landscape",
            "panel.display.orientation.portrait",
            "panel.display.orientation.hint",
        )
        for language in ("en", "de"):
            catalog = json.loads(_read(COMPONENT / "frontend_i18n" / f"{language}.json"))
            for key in keys:
                self.assertIn(key, catalog, f"{language}: {key}")
            self.assertNotIn("panel.photos.orientation", catalog, language)


if __name__ == "__main__":
    unittest.main()
