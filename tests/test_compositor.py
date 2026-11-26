import configparser
import tempfile
import unittest
from pathlib import Path

from mavernix_greeter import compositor


def ini(text):
    c = configparser.ConfigParser(interpolation=None)
    c.read_string(text)
    return c


class Ini(unittest.TestCase):
    def build(self, theme=None, keyboard=None):
        return ini(compositor.wayfire_ini(theme or {}, keyboard or {}, "/usr/lib/mavernix-greeter/run-greeter"))

    def test_minimal_plugins_and_no_escape_hatches(self):
        c = self.build()
        self.assertEqual(c["core"]["plugins"].split(), ["autostart"])
        self.assertEqual(c["core"]["exit"], "none")
        self.assertEqual(c["core"]["xwayland"], "false")
        self.assertEqual(c["autostart"]["autostart_wf_shell"], "false")
        self.assertEqual(c["workarounds"]["discard_command_output"], "false")
        self.assertEqual(c["autostart"]["greeter"], "/usr/lib/mavernix-greeter/run-greeter")

    def test_outputs_from_theme(self):
        theme = {"display": {"outputs": [
            {"name": "DP-1", "mode": "3440x1440@180000", "position": "0,0", "scale": 1, "transform": "normal"},
            {"name": "HDMI-A-1", "mode": "1920x1080@60", "position": "5000,200", "scale": 0.75}]}}
        c = self.build(theme)
        self.assertEqual(c["output:DP-1"]["mode"], "3440x1440@180000")
        self.assertEqual(c["output:HDMI-A-1"]["scale"], "0.75")
        self.assertEqual(c["output:HDMI-A-1"]["position"], "5000,200")
        self.assertNotIn("transform", c["output:HDMI-A-1"])

    def test_bad_output_values_dropped(self):
        theme = {"display": {"outputs": [
            {"name": "DP-1]\n[core", "mode": "auto"},
            {"name": "DP-2", "mode": "1920x1080\nplugins = x", "position": "a,b", "scale": 99, "transform": "evil"},
            {"name": "DP-3", "mode": "off"}]}}
        c = self.build(theme)
        self.assertEqual(c["core"]["plugins"].split(), ["autostart"])
        self.assertNotIn("output:DP-1]", c.sections())
        self.assertEqual(dict(c["output:DP-2"]), {})
        self.assertNotIn("mode", c["output:DP-3"])

    def test_cursor_from_theme_checked(self):
        c = self.build({"cursor": {"theme": "SeaLion", "size": 48}})
        self.assertEqual((c["input"]["cursor_theme"], c["input"]["cursor_size"]), ("SeaLion", "48"))
        c = self.build({"cursor": {"theme": "../../x", "size": 100000}})
        self.assertNotIn("cursor_theme", c["input"])
        self.assertEqual(c["input"]["cursor_size"], "24")

    def test_keyboard_values_checked(self):
        c = self.build(keyboard={"layout": "no,us", "variant": ",intl", "options": "grp:alt_shift_toggle", "model": "pc105"})
        self.assertEqual(c["input"]["xkb_layout"], "no,us")
        self.assertEqual(c["input"]["xkb_options"], "grp:alt_shift_toggle")
        c = self.build(keyboard={"layout": "us\n[core]"})
        self.assertNotIn("xkb_layout", c["input"])

    def test_background_colour_is_pure_black(self):
        c = self.build({"background": {"color2": "#10203040"}})
        self.assertEqual(c["core"]["background_color"], "0.000 0.000 0.000 1.000")
        c = self.build({"background": {"color2": "nope"}})
        self.assertEqual(c["core"]["background_color"], "0.000 0.000 0.000 1.000")

    def test_idle_dpms_loads_idle_plugin_and_validates_range(self):
        c = self.build({"display": {"idle_dpms_seconds": 300}})
        self.assertEqual(c["core"]["plugins"].split(), ["autostart", "idle"])
        self.assertEqual(c["idle"]["dpms_timeout"], "300")
        self.assertEqual(c["idle"]["screensaver_timeout"], "-1")
        for bad in (0, 10, 99999, "300", True):
            c = self.build({"display": {"idle_dpms_seconds": bad}})
            self.assertEqual(c["core"]["plugins"].split(), ["autostart"])
            self.assertNotIn("idle", c.sections())

    def test_input_preferences_validated_and_bad_values_dropped(self):
        c = self.build({"input": {
            "mouse_cursor_speed": 0.4, "touchpad_cursor_speed": -0.2, "mouse_scroll_speed": 1.5,
            "mouse_accel_profile": "flat", "click_method": "clickfinger",
            "tap_to_click": True, "natural_scroll": False, "left_handed_mode": True,
            "kb_repeat_delay": 300, "kb_repeat_rate": 35,
        }})
        self.assertEqual(c["input"]["mouse_cursor_speed"], "0.4")
        self.assertEqual(c["input"]["mouse_accel_profile"], "flat")
        self.assertEqual(c["input"]["tap_to_click"], "true")
        self.assertEqual(c["input"]["natural_scroll"], "false")
        self.assertEqual(c["input"]["kb_repeat_delay"], "300")
        self.assertEqual(c["input"]["kb_repeat_rate"], "35")
        c_bad = self.build({"input": {
            "mouse_cursor_speed": 5, "mouse_accel_profile": "evil\n[core]",
            "tap_to_click": "yes", "kb_repeat_delay": 5, "kb_repeat_rate": 999,
        }})
        for key in ("mouse_cursor_speed", "mouse_accel_profile", "tap_to_click", "kb_repeat_delay", "kb_repeat_rate"):
            self.assertNotIn(key, c_bad["input"])


class Keyboard(unittest.TestCase):
    def test_x11_keymap_file(self):
        p = Path(tempfile.mkdtemp()) / "00-keyboard.conf"
        p.write_text('Section "InputClass"\n  Identifier "system-keyboard"\n  Option "XkbLayout" "no"\n'
                     '  Option "XkbModel" "pc105"\n  Option "XkbOptions" "terminate:ctrl_alt_bksp"\nEndSection\n')
        self.assertEqual(compositor.system_keyboard(p), {"layout": "no", "model": "pc105", "options": "terminate:ctrl_alt_bksp"})

    def test_missing_keymap_is_empty(self):
        self.assertEqual(compositor.system_keyboard(Path("/nonexistent")), {})

    def test_theme_keyboard_wins(self):
        self.assertEqual(compositor.pick_keyboard({"keyboard": {"layout": "de"}}, {"layout": "no"})["layout"], "de")
        self.assertEqual(compositor.pick_keyboard({}, {"layout": "no"})["layout"], "no")

    def test_options_only_from_the_system(self):
        k = compositor.pick_keyboard({"keyboard": {"layout": "de", "options": "srvrkeys:none"}},
                                     {"layout": "no", "options": "terminate:ctrl_alt_bksp"})
        self.assertEqual(k["options"], "terminate:ctrl_alt_bksp")
        k = compositor.pick_keyboard({"keyboard": {"layout": "de", "options": "srvrkeys:none"}}, {"layout": "no"})
        self.assertNotIn("options", k)

    def test_allowlisted_switch_option_added_for_multiple_layouts(self):
        k = compositor.pick_keyboard({"keyboard": {"layout": "no,us", "switch_option": "grp:ctrl_space_toggle"}},
                                     {"layout": "no", "options": "terminate:ctrl_alt_bksp"})
        self.assertEqual(k["options"], "terminate:ctrl_alt_bksp,grp:ctrl_space_toggle")
        # Not allowlisted or single layout -> ignored
        k2 = compositor.pick_keyboard({"keyboard": {"layout": "no,us", "switch_option": "srvrkeys:none"}}, {"layout": "no"})
        self.assertNotIn("options", k2)
        k3 = compositor.pick_keyboard({"keyboard": {"layout": "no", "switch_option": "grp:ctrl_space_toggle"}}, {"layout": "no"})
        self.assertNotIn("options", k3)


class Fonts(unittest.TestCase):
    def test_conf_adds_theme_fonts_and_private_cache(self):
        conf = compositor.fontconfig("/var/lib/t/current/fonts", "/run/user/9/g/fc")
        self.assertIn("<include ignore_missing=\"yes\">/etc/fonts/fonts.conf</include>", conf)
        self.assertIn("<dir>/var/lib/t/current/fonts</dir>", conf)
        self.assertIn("<cachedir>/run/user/9/g/fc</cachedir>", conf)
        self.assertIn('<edit name="embolden" mode="assign"><bool>false</bool></edit>', conf)

    def test_markup_in_paths_refused(self):
        with self.assertRaises(ValueError):
            compositor.fontconfig("/x/<evil>", "/c")


class Drm(unittest.TestCase):
    def test_card_by_driver(self):
        root = Path(tempfile.mkdtemp())
        for card, driver in (("card0", "amdgpu"), ("card1", "nvidia")):
            d = root / card / "device"
            d.mkdir(parents=True)
            (root / "drivers" / driver).mkdir(parents=True)
            (d / "driver").symlink_to(root / "drivers" / driver)
        (root / "card1-DP-1").mkdir()
        (root / "card1-DP-1" / "status").write_text("connected\n")
        self.assertEqual(compositor.drm_device("nvidia", root), "/dev/dri/card1")
        (root / "card1-DP-1" / "status").write_text("disconnected\n")
        self.assertEqual(compositor.drm_device("nvidia", root), "")

    def test_without_a_driver_the_only_card_with_a_screen(self):
        root = Path(tempfile.mkdtemp())
        for card, status in (("card0", "disconnected"), ("card1", "connected")):
            (root / card).mkdir()
            (root / f"{card}-DP-1").mkdir()
            (root / f"{card}-DP-1" / "status").write_text(status + "\n")
        self.assertEqual(compositor.drm_device("", root), "/dev/dri/card1")
        (root / "card0-DP-1" / "status").write_text("connected\n")
        self.assertEqual(compositor.drm_device("", root), "")
        self.assertEqual(compositor.drm_device("i915", root), "")
        self.assertEqual(compositor.drm_device("../x", root), "")
        self.assertEqual(compositor.drm_device("../x", root), "")


if __name__ == "__main__":
    unittest.main()
