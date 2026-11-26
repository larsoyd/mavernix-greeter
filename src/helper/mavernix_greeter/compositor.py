import os
import re
from pathlib import Path

NAME = re.compile(r"[A-Za-z0-9_-]{1,32}")
MODE = re.compile(r"auto|highres|highrr|\d{2,5}x\d{2,5}(@\d{1,6}(\.\d{1,3})?)?")
POSITION = re.compile(r"-?\d{1,5},-?\d{1,5}")
TRANSFORMS = {"normal", "90", "180", "270", "flipped", "flipped-90", "flipped-180", "flipped-270"}
CURSOR = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_. -]{0,63}")
XKB = re.compile(r"[A-Za-z0-9_,:()+-]{0,128}")
COLOR = re.compile(r"#[0-9a-fA-F]{8}")
XKB_KEYS = {"layout": "XkbLayout", "model": "XkbModel", "variant": "XkbVariant", "options": "XkbOptions"}
ALLOWED_SWITCH_OPTIONS = {"grp:ctrl_space_toggle", "grp:alt_shift_toggle", "grp:caps_toggle"}
ACCEL_PROFILES = {"adaptive", "flat"}
CLICK_METHODS = {"clickfinger", "button-areas"}


def section(obj, key):
    v = obj.get(key) if isinstance(obj, dict) else None
    return v if isinstance(v, dict) else {}


def output_lines(o):
    lines = []
    if isinstance(o.get("mode"), str) and MODE.fullmatch(o["mode"]):
        lines.append(f"mode = {o['mode']}")
    if isinstance(o.get("position"), str) and POSITION.fullmatch(o["position"]):
        lines.append(f"position = {o['position']}")
    s = o.get("scale")
    if type(s) in (int, float) and 0.25 <= s <= 4:
        lines.append(f"scale = {s:g}")
    if o.get("transform") in TRANSFORMS:
        lines.append(f"transform = {o['transform']}")
    return lines


def input_lines(theme):
    inp = section(theme, "input")
    lines = []
    for key in ("mouse_cursor_speed", "touchpad_cursor_speed"):
        v = inp.get(key)
        if type(v) in (int, float) and -1 <= v <= 1:
            lines.append(f"{key} = {v:g}")
    ms = inp.get("mouse_scroll_speed")
    if type(ms) in (int, float) and 0 < ms <= 20:
        lines.append(f"mouse_scroll_speed = {ms:g}")
    for key in ("mouse_accel_profile", "touchpad_accel_profile"):
        v = inp.get(key)
        if v in ACCEL_PROFILES:
            lines.append(f"{key} = {v}")
    if inp.get("click_method") in CLICK_METHODS:
        lines.append(f"click_method = {inp['click_method']}")
    for key in ("tap_to_click", "natural_scroll", "mouse_natural_scroll", "left_handed_mode"):
        v = inp.get(key)
        if isinstance(v, bool):
            lines.append(f"{key} = {'true' if v else 'false'}")
    delay = inp.get("kb_repeat_delay")
    if type(delay) is int and 100 <= delay <= 2000:
        lines.append(f"kb_repeat_delay = {delay}")
    rate = inp.get("kb_repeat_rate")
    if type(rate) is int and 1 <= rate <= 100:
        lines.append(f"kb_repeat_rate = {rate}")
    return lines


def wayfire_ini(theme, keyboard, client):
    bg = section(theme, "background").get("color2")
    cursor = section(theme, "cursor")
    size = cursor.get("size")
    display = section(theme, "display")
    dpms = display.get("idle_dpms_seconds")
    has_idle = type(dpms) is int and 30 <= dpms <= 7200
    plugins = ["autostart"] + (["idle"] if has_idle else [])
    out = ["[core]", f"plugins = {' '.join(plugins)}", "xwayland = false", "exit = none", "close_top_view = none",
           "background_color = \\" + (bg if isinstance(bg, str) and COLOR.fullmatch(bg) else "#000000ff"),
           "", "[workarounds]", "discard_command_output = false",
           "", "[autostart]", "autostart_wf_shell = false", f"greeter = {client}",
           "", "[input]", f"cursor_size = {size if type(size) is int and 8 <= size <= 256 else 24}"]
    if isinstance(cursor.get("theme"), str) and CURSOR.fullmatch(cursor["theme"]):
        out.append(f"cursor_theme = {cursor['theme']}")
    for key in XKB_KEYS:
        v = keyboard.get(key)
        if isinstance(v, str) and v and XKB.fullmatch(v):
            out.append(f"xkb_{key} = {v}")
    out += input_lines(theme)
    if has_idle:
        out += ["", "[idle]", f"dpms_timeout = {dpms}", "screensaver_timeout = -1"]
    outputs = display.get("outputs")
    for o in outputs if isinstance(outputs, list) else []:
        if isinstance(o, dict) and isinstance(o.get("name"), str) and NAME.fullmatch(o["name"]):
            out += ["", f"[output:{o['name']}]"] + output_lines(o)
    return "\n".join(out) + "\n"


def system_keyboard(path):
    try:
        text = Path(path).read_text()
    except OSError:
        return {}
    found = {}
    for key, opt in XKB_KEYS.items():
        m = re.search(rf'Option\s+"{opt}"\s+"([^"]*)"', text)
        if m:
            found[key] = m.group(1)
    return found


def pick_keyboard(theme, system):
    own = section(theme, "keyboard")
    chosen = {k: v for k, v in (own if own.get("layout") else system).items() if k in ("layout", "model", "variant")}
    opts = []
    if system.get("options"):
        opts.append(system["options"])
    sw = own.get("switch_option")
    if isinstance(sw, str) and sw in ALLOWED_SWITCH_OPTIONS and "," in chosen.get("layout", ""):
        if sw not in ",".join(opts).split(","):
            opts.append(sw)
    if opts:
        chosen["options"] = ",".join(opts)
    return chosen


def drm_device(driver, root="/sys/class/drm"):
    cards = sorted(Path(root).glob("card[0-9]*"))
    if not driver:
        lit = [c for c in cards if connected(c)]
        return f"/dev/dri/{lit[0].name}" if len(lit) == 1 else ""
    if not NAME.fullmatch(driver):
        return ""
    for card in cards:
        if Path(os.path.realpath(card / "device" / "driver")).name == driver and connected(card):
            return f"/dev/dri/{card.name}"
    return ""


def connected(card):
    for status in card.parent.glob(f"{card.name}-*/status"):
        try:
            if status.read_text().strip() == "connected":
                return True
        except OSError:
            continue
    return False


def fontconfig(fonts_dir, cache_dir):
    for p in (fonts_dir, cache_dir):
        if not re.fullmatch(r"/[A-Za-z0-9_./-]*", p):
            raise ValueError(f"unsafe path {p!r}")
    return ('<?xml version="1.0"?>\n<!DOCTYPE fontconfig SYSTEM "urn:fontconfig:fonts.dtd">\n<fontconfig>\n'
            '  <include ignore_missing="yes">/etc/fonts/fonts.conf</include>\n'
            f"  <dir>{fonts_dir}</dir>\n  <cachedir>{cache_dir}</cachedir>\n"
            '  <match target="font"><edit name="embolden" mode="assign"><bool>false</bool></edit></match>\n'
            "</fontconfig>\n")
