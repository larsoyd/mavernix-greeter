import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";

const src = readFileSync(new URL("../src/greeter/Theme.js", import.meta.url), "utf8");
const T = new Function(src + "\nreturn { defaults, merge, color, load, resolveForTime, isNight, SCHEMA, VERSION };")();

test("colours are rrggbbaa and become qt aarrggbb", () => {
  assert.equal(T.color("#11223344"), "#44112233");
  assert.equal(T.color("#112233"), "#112233");
  assert.equal(T.color("red"), null);
  assert.equal(T.color("#12345"), null);
  assert.equal(T.color(7), null);
});

test("merge keeps defaults for missing and mistyped keys", () => {
  const d = { a: 1, b: { c: "x", d: [1, 2] }, e: true };
  assert.deepEqual(T.merge(d, { a: 2, b: { c: 3, d: [5] }, e: "no", z: 9 }), { a: 2, b: { c: "x", d: [5] }, e: true });
});

test("merge refuses arrays where objects belong and vice versa", () => {
  const d = { b: { c: 1 }, l: [1] };
  assert.deepEqual(T.merge(d, { b: [1], l: { x: 1 } }), d);
});

test("merge does not change the defaults object", () => {
  const d = T.defaults();
  T.merge(d, { avatar: { size: 3 } });
  assert.notEqual(d.avatar.size, 3);
});

test("load accepts the current schema only", () => {
  const ok = { schema: T.SCHEMA, version: T.VERSION, id: "x", avatar: { size: 100 } };
  assert.equal(T.load(JSON.stringify(ok)).theme.avatar.size, 100);
  for (const bad of [{ ...ok, schema: "other" }, { ...ok, version: T.VERSION + 1 }, { ...ok, version: "1" }]) {
    const r = T.load(JSON.stringify(bad));
    assert.equal(r.theme.id, "neutral");
    assert.match(r.problem, /schema|version/);
  }
});

test("older versions are read with defaults filling the gaps", () => {
  const r = T.load(JSON.stringify({ schema: T.SCHEMA, version: 1, id: "old" }));
  assert.equal(r.theme.id, "old");
  assert.equal(r.problem, "");
});

test("broken json falls back to the neutral theme with a reason", () => {
  for (const text of ["{", "", "[]", "null"]) {
    const r = T.load(text);
    assert.equal(r.theme.id, "neutral");
    assert.notEqual(r.problem, "");
  }
});

test("colour strings in a loaded theme are checked", () => {
  const r = T.load(JSON.stringify({ schema: T.SCHEMA, version: T.VERSION, colors: { text: "javascript:1" } }));
  assert.equal(r.theme.colors.text, T.defaults().colors.text);
});

test("asset paths must stay inside the theme folder", () => {
  const r = T.load(JSON.stringify({ schema: T.SCHEMA, version: T.VERSION,
    background: { image: "../../etc/shadow" }, accounts: { a: { avatar: "/etc/x" }, b: { avatar: "people/b.png" } } }));
  assert.equal(r.theme.background.image, "");
  assert.equal(r.theme.accounts.a, undefined);
  assert.equal(r.theme.accounts.b.avatar, "people/b.png");
});

test("numbers are clamped to sane ranges", () => {
  const r = T.load(JSON.stringify({ schema: T.SCHEMA, version: T.VERSION, avatar: { size: 100000 },
    animation: { fade_ms: -5, shake: { swings: [1e9, 3], swing_ms: 0, amplitude: 1e6 } } }));
  assert.ok(r.theme.avatar.size <= 512);
  assert.ok(r.theme.animation.fade_ms >= 0);
  assert.deepEqual(r.theme.animation.shake.swings, [200, 3]);
  assert.ok(r.theme.animation.shake.swing_ms >= 10);
  assert.ok(r.theme.animation.shake.amplitude <= 200);
});

test("blur, handoff style and dark menu defaults are checked", () => {
  const r = T.load(JSON.stringify({
    schema: T.SCHEMA, version: T.VERSION, appearance: "dark",
    background: { blur: 999 }, handoff: { style: "bogus" }
  }));
  assert.equal(r.theme.background.blur, 64);
  assert.equal(r.theme.handoff.style, "choreographed");
  assert.equal(r.theme.colors.menu_bg, "#2c2c2ef0");
  assert.equal(r.theme.colors.menu_text, "#f2f2f2ff");
});

test("schedule resolves day and night variants across midnight", () => {
  const r = T.load(JSON.stringify({
    schema: T.SCHEMA, version: T.VERSION, id: "sea-lion",
    background: { image: "background.jpg", veil: "#00000026" },
    schedule: {
      enabled: true, day_from: "07:00", night_from: "19:00",
      day: { id: "sea-lion", appearance: "light", background: { image: "background_day.jpg", veil: "#00000026" } },
      night: { id: "sea-lion-dark", appearance: "dark", background: { image: "background_night.jpg", veil: "#00000040" } }
    }
  }));
  assert.equal(T.resolveForTime(r.theme, 10 * 60).id, "sea-lion");
  assert.equal(T.resolveForTime(r.theme, 10 * 60).background.image, "background_day.jpg");
  assert.equal(T.resolveForTime(r.theme, 22 * 60).id, "sea-lion-dark");
  assert.equal(T.resolveForTime(r.theme, 22 * 60).background.image, "background_night.jpg");
  assert.equal(T.resolveForTime(r.theme, 3 * 60).id, "sea-lion-dark");
});
