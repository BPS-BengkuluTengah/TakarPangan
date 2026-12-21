import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";

const baca = (p) => readFileSync(new URL(p, import.meta.url), "utf-8");
const halaman = baca("../site/pantau-pangan.html");
const modul = baca("../site/assets/pantau-publik.js");

test("halaman dan modulnya tidak memuat kata atau bagian dapur", () => {
  const larangan = /sinyal|model|kebijakan|sumber|videotron|peramalan|tindak lanjut|pasangKerangka/i;
  assert.doesNotMatch(halaman, larangan);
  assert.doesNotMatch(modul, larangan);
});

test("halaman tidak diindeks mesin pencari", () => {
  assert.match(halaman, /<meta name="robots" content="noindex">/);
  assert.match(baca("../site/robots.txt"), /Disallow: \/pantau-pangan\.html/);
});

test("satu-satunya berkas data yang dimuat adalah publik.json", () => {
  const panggilan = [...halaman.matchAll(/muatJSON\(([^)]*)\)/g)].map((m) => m[1]);
  assert.deepEqual(panggilan, ['"publik.json"']);
  assert.doesNotMatch(halaman, /muatTeks\(|fetch\(/);
});
