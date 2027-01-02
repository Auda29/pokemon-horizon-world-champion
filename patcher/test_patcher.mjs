import assert from "node:assert/strict";
import { File } from "node:buffer";
import { createHash, webcrypto } from "node:crypto";
import { readFileSync } from "node:fs";
import { runInNewContext } from "node:vm";
import { deflateSync } from "node:zlib";

import * as hosted from "../docs/patcher-app.js";

globalThis.crypto ??= webcrypto;

const crcTable = Uint32Array.from({ length: 256 }, (_, value) => {
  for (let bit = 0; bit < 8; bit++) {
    value = (value >>> 1) ^ ((value & 1) ? 0xedb88320 : 0);
  }
  return value;
});

function crc32(bytes) {
  let crc = 0xffffffff;
  for (let i = 0; i < bytes.length; i++) crc = (crc >>> 8) ^ crcTable[(crc ^ bytes[i]) & 255];
  return (crc ^ 0xffffffff) >>> 0;
}

function sha1Hex(bytes) {
  return createHash("sha1").update(bytes).digest("hex");
}

function sha256Hex(bytes) {
  return createHash("sha256").update(bytes).digest("hex");
}

function canonical(value) {
  if (Array.isArray(value)) return "[" + value.map(canonical).join(",") + "]";
  if (value !== null && typeof value === "object") {
    return "{" + Object.keys(value).sort().map(k => JSON.stringify(k) + ":" + canonical(value[k])).join(",") + "}";
  }
  return JSON.stringify(value);
}

function encodeVarint(value) {
  const out = [];
  do {
    let byte = value & 127;
    value >>>= 7;
    if (value) byte |= 128;
    out.push(byte);
  } while (value);
  return Uint8Array.from(out);
}

function makeRetailFixture(pin) {
  const bytes = Buffer.alloc(512);
  for (let i = 0; i < bytes.length; i++) bytes[i] = (i * 37 + pin.id.charCodeAt(0)) & 0xff;
  const [codeOffset, revOffset] = pin.platform === "gba" ? [0xac, 0xbc] : [0x0c, 0x1e];
  bytes.write(pin.game_code, codeOffset, "ascii");
  bytes[revOffset] = pin.revision;
  return Uint8Array.from(bytes);
}

function buildHzmp(sources, sourcePins, targetBytes, releaseVersion, targetFilename) {
  const manifest = {
    format: "HZMP1",
    release_version: releaseVersion,
    custom_inputs: false,
    sources: sourcePins.map((pin, i) => ({
      id: pin.id,
      title: pin.title,
      platform: pin.platform,
      game_code: pin.game_code,
      revision: pin.revision,
      size_bytes: sources[i].length,
      sha1: sha1Hex(sources[i]),
      sha256: sha256Hex(sources[i]),
      crc32: crc32(sources[i]),
    })),
    target: {
      filename: targetFilename,
      size_bytes: targetBytes.length,
      sha256: sha256Hex(targetBytes),
      crc32: crc32(targetBytes),
    },
  };
  const manifestBytes = Buffer.from(canonical(manifest), "utf8");
  // One SourceCopy from slot 0 (32 bytes) followed by TargetInsert of the remainder.
  const copyLen = 32;
  const tail = targetBytes.subarray(copyLen);
  const actions = Buffer.concat([
    Buffer.from([1]),
    encodeVarint(0),
    encodeVarint(0),
    encodeVarint(copyLen),
    Buffer.from([0]),
    encodeVarint(tail.length),
    Buffer.from(tail),
  ]);
  const payload = deflateSync(actions);
  const header = Buffer.alloc(12);
  header.write("HZMP1\0", 0, "ascii");
  header.writeUInt16LE(1 | (1 << 8), 6);
  header.writeUInt32LE(manifestBytes.length, 8);
  const payloadLen = Buffer.alloc(4);
  payloadLen.writeUInt32LE(payload.length, 0);
  const body = Buffer.concat([header, manifestBytes, payloadLen, payload]);
  const crcBuf = Buffer.alloc(4);
  crcBuf.writeUInt32LE(crc32(body), 0);
  const throughCrc = Buffer.concat([body, crcBuf]);
  const sha = createHash("sha256").update(throughCrc).digest();
  return Uint8Array.from(Buffer.concat([throughCrc, sha]));
}

// Shared synthetic 4-cartridge & EN/DE ROM fixtures.
const RELEASE_VERSION = "beta-3.6.0";
const release = JSON.parse(readFileSync(`config/release-${RELEASE_VERSION}.json`, "utf8"));
assert.equal(hosted.PINS.release_version, RELEASE_VERSION);
for (const [lang, spec] of Object.entries(release.languages)) {
  const pin = hosted.HOSTED_HZMP_PATCHES[lang];
  assert.equal(pin.rom_filename, spec.rom_filename);
  assert.equal(pin.target_rom_sha256, spec.target_rom.sha256);
  assert.equal(pin.target_rom_size_bytes, spec.target_rom.size_bytes);
  for (const key of ["filename", "sha256", "size_bytes"]) assert.equal(pin[key], spec.multirom_patch[key]);
}
const retailSources = hosted.PINS.sources.map(makeRetailFixture);
const fixturePins = {
  release_version: RELEASE_VERSION,
  sources: hosted.PINS.sources.map((pin, i) => ({
    id: pin.id,
    title: pin.title,
    platform: pin.platform,
    game_code: pin.game_code,
    revision: pin.revision,
    size_bytes: retailSources[i].length,
    sha1: sha1Hex(retailSources[i]),
  })),
};

const enRomBytes = Uint8Array.from(Buffer.concat([Buffer.from(retailSources[0].subarray(0, 32)), Buffer.from("HORIZON-EN-ROM-PAYLOAD-3.3.0")]));
const deRomBytes = Uint8Array.from(Buffer.concat([Buffer.from(retailSources[0].subarray(0, 32)), Buffer.from("HORIZON-DE-ROM-PAYLOAD-3.3.0")]));
const badRomBytes = Uint8Array.from(Buffer.concat([Buffer.from(retailSources[0].subarray(0, 32)), Buffer.from("HORIZON-TAMPERED-TARGET-ROM!")]));

fixturePins.target_rom_size_bytes = enRomBytes.length;
fixturePins.target_rom_sha256 = sha256Hex(enRomBytes);

const enRomName = `pokemon-horizon-world-champion-${RELEASE_VERSION}-en.gba`;
const deRomName = `pokemon-horizon-world-champion-${RELEASE_VERSION}-de.gba`;
const enPatchName = `pokemon-horizon-world-champion-${RELEASE_VERSION}-en.hzmp`;
const dePatchName = `pokemon-horizon-world-champion-${RELEASE_VERSION}-de.hzmp`;

const enPatchBytes = buildHzmp(retailSources, fixturePins.sources, enRomBytes, RELEASE_VERSION, enRomName);
const dePatchBytes = buildHzmp(retailSources, fixturePins.sources, deRomBytes, RELEASE_VERSION, deRomName);
const customDePatchBytes = buildHzmp(retailSources, fixturePins.sources, deRomBytes, RELEASE_VERSION, "my-custom-de.gba");
const tamperedTargetPatchBytes = buildHzmp(retailSources, fixturePins.sources, badRomBytes, RELEASE_VERSION, deRomName);

const dualHostedPatches = {
  en: {
    lang: "en",
    label_en: "English ROM",
    label_de: "Englische ROM",
    rom_filename: enRomName,
    target_rom_sha256: sha256Hex(enRomBytes),
    target_rom_size_bytes: enRomBytes.length,
    url: `./patches/${enPatchName}`,
    filename: enPatchName,
    size_bytes: enPatchBytes.length,
    sha256: sha256Hex(enPatchBytes),
  },
  de: {
    lang: "de",
    label_en: "German ROM",
    label_de: "Deutsche ROM",
    rom_filename: deRomName,
    target_rom_sha256: sha256Hex(deRomBytes),
    target_rom_size_bytes: deRomBytes.length,
    url: `./patches/${dePatchName}`,
    filename: dePatchName,
    size_bytes: dePatchBytes.length,
    sha256: sha256Hex(dePatchBytes),
  },
};

// Lightweight DOM implementation for testing startPatcher and offline horizon-patcher.html.
class MockElement {
  constructor(tag = "div") {
    this.tagName = tag.toUpperCase();
    this.id = "";
    this.className = "";
    this.dataset = {};
    this.attributes = {};
    this.handlers = {};
    this.children = [];
    this.hidden = false;
    this.disabled = false;
    this.checked = false;
    this.textContent = "";
    this.value = "";
    this.files = [];
  }
  replaceChildren(...nodes) {
    this.children = nodes;
    this.textContent = nodes.map(node => node.textContent ?? node).join("");
  }
  append(...nodes) {
    for (const node of nodes) this.children.push(node);
  }
  addEventListener(event, handler) {
    this.handlers[event] = handler;
  }
  setAttribute(name, value) {
    this.attributes[name] = String(value);
  }
  removeAttribute(name) {
    delete this.attributes[name];
    if (name === "href") delete this.href;
  }
  focus() {
    this._focused = true;
  }
  contains(target) {
    return target === this || this.children.some(c => c instanceof MockElement && c.contains(target));
  }
  cloneNode() {
    // Only used on template.content.firstElementChild to create a ROM slot card.
    const card = new MockElement("div");
    card.className = "patch-file";
    const strong = new MockElement("strong");
    const detail = new MockElement("p");
    detail.className = "patch-file-detail";
    const choose = new MockElement("span");
    choose.className = "patch-file-choose";
    const drop = new MockElement("span");
    drop.className = "patch-file-drop";
    const input = new MockElement("input");
    input.type = "file";
    const name = new MockElement("p");
    name.className = "patch-file-name";
    const status = new MockElement("p");
    status.className = "patch-file-badge";
    const hashes = new MockElement("details");
    hashes.className = "slot-hashes";
    const hashesP = new MockElement("p");
    hashes.append(hashesP);
    card.append(strong, detail, choose, drop, input, name, status, hashes);
    return card;
  }
  querySelectorAll(selector) {
    const out = [];
    const visit = node => {
      if (!(node instanceof MockElement)) return;
      if (selector === 'input[name="save-rom-language"]') {
        if (node.tagName === "INPUT" && node.name === "save-rom-language") out.push(node);
      } else if (selector === 'input[name="rom-language"]') {
        if (node.tagName === "INPUT" && node.name === "rom-language") out.push(node);
      }
      for (const child of node.children) visit(child);
    };
    visit(this);
    return out;
  }
  querySelector(selector) {
    if (selector.startsWith("#")) {
      const targetId = selector.slice(1);
      if (this.id === targetId) return this;
      for (const child of this.children) {
        if (child instanceof MockElement) {
          const found = child.querySelector(selector);
          if (found) return found;
        }
      }
      return null;
    }
    if (selector === ".slot-hashes p") {
      const hashes = this.querySelector(".slot-hashes");
      return hashes?.children.find(c => c.tagName === "P") ?? null;
    }
    if (selector.startsWith(".")) {
      const cls = selector.slice(1);
      if (this.className.split(/\s+/).includes(cls)) return this;
      for (const child of this.children) {
        if (child instanceof MockElement) {
          const found = child.querySelector(selector);
          if (found) return found;
        }
      }
      return null;
    }
    const upper = selector.toUpperCase();
    if (this.tagName === upper) return this;
    for (const child of this.children) {
      if (child instanceof MockElement) {
        const found = child.querySelector(selector);
        if (found) return found;
      }
    }
    return null;
  }
}

function makeHorizonSave({
  group = 75, number = 0, layout = 786, x = 5, y = 5, counter = 1, rtcFooter = false,
  name, gender = 0, rotation = 0, trainerId = 0, advanced = false,
} = {}) {
  if (name) assert.equal(name.length, 8);
  const flash = new Uint8Array(131072 + (rtcFooter ? 16 : 0));
  const block1 = new Uint8Array(4 * 3968);
  const dv = new DataView(block1.buffer);
  dv.setInt16(0, x, true);
  dv.setInt16(2, y, true);
  block1[4] = group;
  block1[5] = number;
  dv.setUint16(0x32, layout, true);
  // HZSV v3 record at offset 0x3340 (length 1024).
  const rec = block1.subarray(0x3340, 0x3340 + 1024);
  rec.set([0x48, 0x5a, 0x53, 0x56], 0); // "HZSV"
  const rdv = new DataView(rec.buffer, rec.byteOffset, rec.byteLength);
  rdv.setUint16(4, 3, true); // version 3
  rdv.setUint16(6, 1024, true); // length
  rec[12] = 0; // home region Johto
  rec[13] = 0; // qualifications
  rdv.setUint16(14, 1, true); // flags
  for (let bank = 0; bank < 4; bank++) {
    const start = 16 + bank * 96;
    for (let pos = 36; pos < 68; pos += 4) rdv.setUint32(start + pos, 0xffffffff, true);
  }
  if (advanced) {
    // Match the native probe's six species, four discovered piers and title defense.
    const party = [157, 3, 257, 395, 149, 448].slice(0, counter === 1 ? 4 : 6);
    block1[0x234] = party.length;
    for (const [slot, species] of party.entries()) {
      // PID and OT ID zero give an unshuffled growth block and zero XOR key.
      const mon = 0x238 + slot * 100;
      block1[mon + 19] = 2; // hasSpecies
      dv.setUint16(mon + 32, species, true);
      dv.setUint16(mon + 28, species, true); // checksum of the otherwise empty secure data
      block1[mon + 84] = 80 + slot;
      dv.setUint16(mon + 86, 200, true);
      dv.setUint16(mon + 88, 200, true);
    }
    dv.setUint16(0x1368 + 2 * 0xfa, counter + 1, true); // VAR_HORIZON_WORLD_STATE
    dv.setUint16(0x1368 + 2 * 0xfb, 1, true); // alternate bracket
    rec[12] = 1; // Kanto
    rec[13] = 7;
    for (const [bank, pier] of [0x01000168, 0x02012304, 0x00010909, 0x04015256].entries()) {
      const start = 16 + bank * 96;
      rec[start] = 0xff;
      rec[start + 4 + 224 / 8] = 0b1011; // travel, visited, starter
      rdv.setUint32(start + 36, pier, true);
    }
    rec[20 + 96 + 248 / 8] = 1; // Travel Pass
    rec[20 + 192 + 200 / 8] = 3; // champion and first reward
    rec[20 + 192 + 208 / 8] = counter === 1 ? 3 : 5;
  }
  const covered = new Uint8Array(1020);
  covered.set(rec.subarray(0, 8), 0);
  covered.set(rec.subarray(12, 1024), 8);
  rdv.setUint32(8, crc32(covered), true);

  // Horizon FLASH1M layout: [SaveBlock2=2544, SaveBlock1=14144, PokemonStorage=34144].
  const slot = counter % 2;
  const layoutSizes = [2544, 14144, 34144];
  const checksum16 = bytes => {
    let sum = 0;
    const view = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength);
    for (let i = 0; i < bytes.byteLength; i += 4) sum = (sum + view.getUint32(i, true)) >>> 0;
    return ((sum + (sum >>> 16)) & 0xffff);
  };
  for (let id = 0; id < 14; id++) {
    const offset = (14 * slot + (id + rotation) % 14) * 4096;
    const sec = flash.subarray(offset, offset + 4096);
    const blockIdx = id === 0 ? 0 : id < 5 ? 1 : 2;
    const chunkIdx = id - [0, 1, 5][blockIdx];
    const usedLen = Math.min(3968, layoutSizes[blockIdx] - chunkIdx * 3968);
    if (id === 0) {
      sec.set(name ?? [0xbb, 0xff], 0);
      sec[8] = gender;
      new DataView(sec.buffer, sec.byteOffset).setUint32(10, trainerId, true);
    } else if (id <= 4) {
      const start = (id - 1) * 3968;
      sec.set(block1.subarray(start, start + usedLen), 0);
    }
    const sdv = new DataView(sec.buffer, sec.byteOffset, 4096);
    sdv.setUint16(4084, id, true);
    sdv.setUint16(4086, checksum16(sec.subarray(0, usedLen)), true);
    sdv.setUint32(4088, 0x08012025, true);
    sdv.setUint32(4092, counter, true);
  }
  if (rtcFooter) {
    for (let i = 0; i < 16; i++) flash[131072 + i] = 0xa0 + i;
  }
  return flash;
}

function testAdvancedCareer(api) {
  const stadium = { advanced: true, group: 83, layout: 1301 };
  const slotSize = 14 * 4096;
  const older = makeHorizonSave({ ...stadium, counter: 1, rotation: 4 });
  const flash = makeHorizonSave({ ...stadium, counter: 2, rotation: 7, rtcFooter: true });
  flash.set(older.subarray(slotSize, 2 * slotSize), slotSize);
  for (const counter of [2, 1]) {
    if (counter === 1) flash[(7 + 1) * 4096 + 0x238] ^= 1; // Rotated Gen-2 party sector.
    const before = flash.slice();
    const save = api.inspectSave(flash);
    assert.equal(save.status, "horizon");
    assert.equal(save.counter, counter);
    assert.equal(save.recovered?.counter, counter === 1 ? 2 : undefined);
    assert.equal(save.home, "Kanto");
    assert.equal(save.current, "World Stadium");
    assert.deepEqual({ ...save.badges }, { Johto: 8, Kanto: 8, Hoenn: 8, Sinnoh: 8 });
    assert.equal(save.total, 32);
    assert.equal(save.qualifications, 7);
    assert.equal(save.champion, true);
    assert.equal(save.titles, counter === 1 ? 3 : 5);
    for (const de of [false, true]) {
      const report = api.saveReport(save, de);
      assert.match(report, de ? /Orden insgesamt 32\/32/ : /Career badges 32\/32/);
      assert.match(report, de ? /Qualifikationen 3\/3/ : /Qualifications 3\/3/);
      assert.ok(report.includes((de ? "Weltmeister · Titel " : "World Champion · Titles ") + save.titles));
      assert.match(report, de ? /über WEITER \(Continue\)/ : /via Continue/);
      assert.equal(report.startsWith(de ? "Warnung:" : "Warning:"), counter === 1);
    }
    assert.deepEqual(flash, before);
  }
}

async function testPlayerGuard(api, saves, switchLanguage) {
  const noEnd = Array(8).fill(0xbb);
  const vectors = [
    [{ name: Array(8).fill(0) }, "eos"],
    [{ name: noEnd }, "eos"],
    [{ name: noEnd, gender: 0xff }, "eos"],
    [{ name: noEnd, trainerId: 0xff }, "eos"],
    [{ name: Array(8).fill(0xff) }, "empty"],
    [{ name: [...noEnd.slice(1), 0xff] }],
    [{ name: [0xf1, 0xf2, 0xf3, 0xf4, 0xf5, 0xf6, 0xff, 0] }],
    [{ name: [0xbb, 0, 0xbc, 0xff, 0, 0, 0, 0] }],
    [{ gender: 0 }], [{ gender: 1 }],
    [{ gender: 2 }, "gender"], [{ gender: 255 }, "gender"],
  ];
  for (let b = 0xf7; b <= 0xfe; b++) {
    vectors.push([{ name: [0xbb, b, 0xff, 0, 0, 0, 0, 0] }, "control"],
      [{ name: [0xbb, 0xff, b, 0, 0, 0, 0, 0] }]);
  }
  const slotSize = 14 * 4096;
  for (const [profile, issue] of vectors) {
    for (const [counter, other, selected] of [[2, 1, 2], [0, 0xffffffff, 0], [0, 1, 1]]) {
      const flash = makeHorizonSave({ ...profile, counter, rotation: 13, rtcFooter: true });
      const original = flash.slice();
      const check = (expected, reason, discarded) => {
        const save = api.inspectSave(flash);
        assert.equal(save.counter, expected);
        assert.equal(save.status, reason ? "invalid" : "horizon");
        assert.equal(save.issue, reason);
        if (discarded) {
          assert.deepEqual({ ...save.recovered }, { status: "invalid", issue, counter });
        } else {
          assert.equal(save.recovered, undefined);
        }
        assert.ok(!("sb2" in save));
        if (reason) assert.deepEqual({ ...save }, { status: "invalid", issue: reason, counter: expected });
      };
      check(counter, issue);
      assert.deepEqual(flash, original);
      const second = makeHorizonSave({ counter: other, rotation: 3 });
      flash.set(second.subarray(slotSize, 2 * slotSize), slotSize);
      check(issue ? other : selected, undefined, issue && selected === counter);
      if (issue) {
        const bad = makeHorizonSave({ ...profile, counter: other, rotation: 3 });
        flash.set(bad.subarray(slotSize, 2 * slotSize), slotSize);
        check(selected, issue);
      }
    }
  }

  const input = saves.querySelector("#save-file");
  const report = saves.querySelector("#save-report");
  const link = saves.querySelector("#save-download");
  const select = bytes => {
    input.files = [new File([bytes], "career.sav")];
    return input.handlers.change();
  };
  for (const [issue, en, de] of [
    ["eos", /player name has no terminator/, /Spielernamen fehlt die Endmarke/],
    ["empty", /player name is empty/, /Spielername ist leer/],
    ["control", /player name contains a control code/, /Spielername enthält ein Steuerzeichen/],
    ["gender", /player gender value is invalid/, /Geschlecht der Spielfigur ist ungültig/],
  ]) {
    await select(makeHorizonSave());
    assert.equal(report.dataset.state, "ok");
    assert.ok(!link.hidden && link.href);
    const [profile] = vectors.find(([, reason]) => reason === issue);
    const broken = makeHorizonSave({ ...profile, rotation: 5, counter: 2 });
    for (const both of [false, true]) {
      if (both) {
        const older = makeHorizonSave({ gender: issue === "gender" ? 0 : 2,
          name: issue === "gender" ? noEnd : undefined });
        broken.set(older.subarray(slotSize, 2 * slotSize), slotSize);
      }
      await select(broken);
      for (const lang of ["en", "de", "en"]) {
        switchLanguage(lang);
        assert.equal(report.dataset.state, "error");
        assert.match(report.textContent, lang === "en" ? en : de);
        assert.match(report.textContent, lang === "en" ? /Save #2.*another backup/ : /Spielstand #2.*andere Sicherung/);
        assert.doesNotMatch(report.textContent, /Compatible|Kompatibel|Warning|Warnung|layout|Layout/);
        assert.equal(link.hidden, true);
        assert.equal(link.href, undefined);
      }
    }
    broken.set(makeHorizonSave().subarray(slotSize, 2 * slotSize), slotSize);
    await select(broken);
    for (const lang of ["en", "de", "en"]) {
      switchLanguage(lang);
      assert.match(report.textContent, lang === "en" ? /Warning: .*counter 2.*counter 1/ : /Warnung: .*Speicherzähler 2.*Speicherzähler 1/);
      assert.ok(!link.hidden && link.href);
    }
  }
}

// Hold the full package read after the cheap header check has succeeded.
function delayedPatch(bytes) {
  const file = new File([bytes], "delayed.hzmp");
  let release, started;
  const reading = new Promise(resolve => { started = resolve; });
  const gate = new Promise(resolve => { release = resolve; });
  file.arrayBuffer = async () => {
    started();
    await gate;
    return bytes.slice().buffer;
  };
  return { file, reading, release };
}

const tamperedDe = Uint8Array.from(dePatchBytes);
tamperedDe[tamperedDe.length - 1] ^= 1;

function createWebPatcherDom(lang) {
  const root = new MockElement("div");
  root.id = "patcher";
  const ids = [
    ["span", "rom-count"],
    ["button", "clear-roms"],
    ["div", "rom-slots"],
    ["p", "patch-result"],
    ["progress", "patch-progress"],
    ["button", "assemble"],
    ["a", "patch-download"],
    ["fieldset", "rom-language-picker"],
    ["div", "rom-language-options"],
    ["p", "rom-language-note"],
    ["p", "hosted-patch-badge"],
    ["a", "hosted-patch-link"],
    ["span", "hosted-patch-size"],
    ["span", "hosted-patch-sha256-label"],
    ["code", "hosted-patch-sha256"],
    ["p", "custom-patch-sha256-row"],
    ["code", "custom-patch-sha256"],
    ["code", "hosted-rom-sha256"],
    ["p", "alternate-patch-detail"],
    ["span", "alternate-patch-label"],
    ["a", "alternate-patch-link"],
    ["span", "alternate-patch-size"],
    ["code", "alternate-patch-sha256"],
    ["code", "alternate-rom-sha256"],
    ["code", "output-rom-filename"],
    ["strong", "output-new-game"],
    ["strong", "output-continue"],
    ["input", "custom-hzmp-file"],
    ["button", "custom-hzmp-clear"],
    ["p", "custom-hzmp-name"],
    ["p", "custom-hzmp-status"],
  ];
  const byId = {};
  for (const [tag, id] of ids) {
    const el = new MockElement(tag);
    el.id = id;
    if (["patch-download", "rom-language-picker", "custom-hzmp-clear", "patch-progress", "custom-patch-sha256-row"].includes(id)) {
      el.hidden = true;
    }
    root.append(el);
    byId[id] = el;
  }
  const template = new MockElement("template");
  template.id = "patch-file-template";
  template.content = { firstElementChild: new MockElement("div") };
  root.append(template);
  byId["patch-file-template"] = template;

  // Save inspector DOM section (#saves)
  const saves = new MockElement("section");
  saves.id = "saves";
  const saveFile = new MockElement("input");
  saveFile.id = "save-file";
  saveFile.type = "file";
  const saveClear = new MockElement("button");
  saveClear.id = "save-clear";
  saveClear.hidden = true;
  const saveReport = new MockElement("p");
  saveReport.id = "save-report";
  saveReport.dataset.idle = "Choose a save";
  const saveDownload = new MockElement("a");
  saveDownload.id = "save-download";
  saveDownload.hidden = true;
  const saveExample = new MockElement("code");
  saveExample.id = "save-filename-example";
  const saveRadioEn = new MockElement("input");
  saveRadioEn.type = "radio";
  saveRadioEn.name = "save-rom-language";
  saveRadioEn.value = "en";
  const saveRadioDe = new MockElement("input");
  saveRadioDe.type = "radio";
  saveRadioDe.name = "save-rom-language";
  saveRadioDe.value = "de";
  saves.append(saveFile, saveClear, saveReport, saveDownload, saveExample, saveRadioEn, saveRadioDe);
  byId["saves"] = saves;
  byId["save-file"] = saveFile;
  byId["save-clear"] = saveClear;
  byId["save-report"] = saveReport;
  byId["save-download"] = saveDownload;
  byId["save-filename-example"] = saveExample;
  byId["save-radio-en"] = saveRadioEn;
  byId["save-radio-de"] = saveRadioDe;

  const doc = {
    documentElement: { lang },
    createElement: tag => new MockElement(tag),
  };
  saveReport.ownerDocument = doc;
  saveReport.before = (notice, match) => saves.append(notice, match);
  return { root, saves, doc, byId };
}

async function testSelectionReset(lang) {
  const { root, doc, saves, byId } = createWebPatcherDom(lang);
  const link = new MockElement("a");
  link.href = "https://example.test/other.html";
  link.hasAttribute = () => false;
  const page = new MockElement();
  page.documentElement = doc.documentElement;
  page.querySelector = selector => selector === "#patcher" ? root : root.querySelector(selector);
  page.querySelectorAll = () => [link];
  let prompts = 0;
  const window = { location: {hash: ""}, addEventListener() {}, confirm() { prompts++; return false; } };
  runInNewContext(readFileSync("docs/language.js", "utf8"), { document: page, window, URL });
  const ctrl = hosted.startPatcher(root, { doc, pins: fixturePins, patches: dualHostedPatches });
  hosted.bindInspector(saves, enRomName, () => lang === "de", { onSelectionChange: ctrl.setSaveSelected });
  const check = expected => {
    assert.equal(root.dataset.hasSelection, String(expected));
    prompts = 0;
    let blocked = false;
    link.handlers.click({ button: 0, preventDefault() { blocked = true; } });
    assert.equal(blocked, expected);
    assert.equal(prompts, Number(expected));
  };
  const choose = (input, file) => {
    input.files = file ? [file] : [];
    page.handlers.change({ target: input });
    return input.handlers.change();
  };
  const patch = byId["custom-hzmp-file"];
  patch.type = "file";
  const badge = byId["hosted-patch-badge"];
  const reset = byId["custom-hzmp-clear"].handlers.click;
  const initial = badge.textContent;
  check(false);
  for (const replace of [false, true]) {
    await choose(patch, new File(["bad"], "broken.hzmp"));
    check(true);
    assert.equal(badge.dataset.state, "error");
    assert.match(badge.textContent, lang === "de" ? /Eigener Patch ungültig/ : /Invalid custom patch/);
    if (replace) {
      const delayed = delayedPatch(dePatchBytes);
      const pending = choose(patch, delayed.file);
      await delayed.reading;
      check(true);
      delayed.release();
      await pending;
      check(true);
      assert.equal(badge.dataset.state, "ok");
      assert.equal(byId["custom-hzmp-status"].dataset.state, "ok");
    }
    reset();
    check(false);
    assert.equal(badge.dataset.state, "ok");
    assert.equal(badge.textContent, initial);
    assert.equal(byId["custom-hzmp-status"].textContent, "");
  }
  const cancelled = delayedPatch(enPatchBytes);
  const reading = choose(patch, cancelled.file);
  await cancelled.reading;
  check(true);
  reset();
  check(false);
  cancelled.release();
  await reading;
  check(false);
  const save = byId["save-file"];
  const clearSave = byId["save-clear"];
  const clearRoms = byId["clear-roms"];
  const report = byId["save-report"];
  const idle = report.textContent;
  assert.ok(idle && clearSave.hidden && clearRoms.hidden);
  const delayed = delayedPatch(makeHorizonSave());
  const pending = choose(save, delayed.file);
  await delayed.reading;
  check(true);
  clearSave.handlers.click();
  check(false);
  delayed.release();
  await pending;
  assert.equal(byId["save-download"].hidden, true);
  assert.equal(report.textContent, idle);

  const { slot } = ctrl.roms.get(fixturePins.sources[0].id);
  const waiting = slot.status.textContent;
  slot.card.handlers.drop({ preventDefault() {}, dataTransfer: { files: [{}, {}] } });
  assert.equal(slot.status.dataset.state, "error");
  assert.equal(clearRoms.hidden, false);
  check(true);
  clearRoms.handlers.click();
  assert.equal(slot.status.textContent, waiting);
  check(false);

  await choose(save, new File([new Uint8Array(12)], "bad.sav"));
  assert.equal(clearSave.hidden, false);
  assert.equal(report.dataset.state, "error");
  check(true);
  await choose(slot.input, new File([retailSources[0]], "emerald.gba"));
  await choose(patch, new File(["bad"], "broken.hzmp"));
  clearRoms.handlers.click();
  assert.equal(clearRoms.hidden, true);
  check(true);
  reset();
  check(true);
  clearSave.handlers.click();
  assert.equal(clearSave.hidden, true);
  assert.equal(report.dataset.state, undefined);
  assert.equal(report.textContent, idle);
  check(false);

  const validating = choose(slot.input, new File([retailSources[0]], "emerald.gba"));
  clearRoms.handlers.click();
  await validating;
  assert.equal(slot.status.textContent, waiting);
  check(false);
}

async function testWebPatcherDualLanguageFlow() {
  const createdBlobs = new Map();
  const revokedUrls = [];
  let blobSeq = 0;
  const origCreate = URL.createObjectURL;
  const origRevoke = URL.revokeObjectURL;
  URL.createObjectURL = blob => {
    const url = `blob:test/${++blobSeq}`;
    createdBlobs.set(url, blob);
    return url;
  };
  URL.revokeObjectURL = url => {
    revokedUrls.push(url);
  };

  try {
    for (const [pageLang, targetLang, bytes] of [["en", "de", dePatchBytes], ["de", "en", enPatchBytes]]) {
      const { root, saves, doc, byId } = createWebPatcherDom(pageLang);
      const original = dualHostedPatches[pageLang];
      const target = dualHostedPatches[targetLang];
      const refresh = hosted.bindInspector(saves, original.rom_filename, () => doc.documentElement.lang === "de",
        { patches: dualHostedPatches });
      if (pageLang === "en") {
        await testPlayerGuard(hosted, saves, lang => {
          doc.documentElement.lang = lang;
          refresh();
        });
      }
      const ctrl = hosted.startPatcher(root, {
        doc, pins: fixturePins, patches: dualHostedPatches, onTargetChange: refresh.setTargetFilename,
        fetcher: () => assert.fail("Local patch lookup must not fetch"),
      });
      const choose = file => {
        byId["custom-hzmp-file"].files = [file];
        return byId["custom-hzmp-file"].handlers.change();
      };
      const bytesRtc = makeHorizonSave({ rtcFooter: true });
      byId["save-file"].files = [new File([bytesRtc], "career.sav")];
      await byId["save-file"].handlers.change();
      const link = byId["save-download"];
      const href = link.href;
      const delayed = delayedPatch(bytes);
      const reading = choose(delayed.file);
      await delayed.reading;
      assert.equal(link.hidden, true);
      byId["custom-hzmp-clear"].handlers.click();
      delayed.release();
      await reading;
      assert.equal(link.download, original.rom_filename.replace(".gba", ".sav"));
      assert.equal(link.hidden, false);
      assert.equal(byId["custom-hzmp-clear"].hidden, true);
      if (pageLang === "en") {
        await choose(new File([tamperedDe], dePatchName));
        assert.equal(link.download, enRomName.replace(".gba", ".sav"));
        assert.equal(byId["output-continue"].textContent, "Continue / WEITER");
      }
      await choose(new File([bytes], "umbenannt.hzmp"));
      assert.equal(byId["patch-download"].hidden, true);
      assert.doesNotMatch(byId["hosted-patch-badge"].textContent, /ROM verified|Ziel-ROM .*bestätigt/);
      assert.equal(byId["output-rom-filename"].textContent, target.rom_filename);
      assert.equal(byId["hosted-patch-sha256"].textContent, target.sha256);
      assert.equal(byId["output-new-game"].textContent, targetLang === "de" ? "NEUES SPIEL" : "New Game");
      assert.equal(byId["output-continue"].textContent, targetLang === "de" ? "WEITER" : "Continue");
      assert.equal(ctrl.langRadios.find(r => r.value === targetLang).checked, true);
      assert.equal(byId["save-radio-" + targetLang].checked, true);
      assert.equal(link.download, target.rom_filename.replace(".gba", ".sav"));
      assert.equal(byId["save-filename-example"].textContent, link.download);
      assert.equal(link.href, href);
      assert.deepEqual(new Uint8Array(await createdBlobs.get(href).arrayBuffer()), bytesRtc);
      const manual = byId["save-radio-" + pageLang];
      manual.checked = true;
      manual.handlers.change();
      const match = saves.children.find(el => el.tagName === "BUTTON" && el !== byId["save-clear"]);
      assert.equal(link.download, original.rom_filename.replace(".gba", ".sav"));
      assert.equal(match.hidden, false);
      assert.equal(match.textContent, pageLang === "de" ? "ROM-Namen übernehmen" : "Match ROM filename");
      match.handlers.click();
      assert.equal(link.download, target.rom_filename.replace(".gba", ".sav"));
      assert.equal(link.href, href);
      byId["custom-hzmp-clear"].handlers.click();
      assert.equal(byId["output-rom-filename"].textContent, original.rom_filename);
      assert.equal(link.download, original.rom_filename.replace(".gba", ".sav"));
      byId["save-clear"].handlers.click();
      assert.ok(revokedUrls.includes(href));
      assert.ok(link.hidden && !link.href);
    }

    const events = [];
    globalThis.window = { horizonCountEvent: (...args) => events.push(args) };

    // 1. EN page (patcher.html): defaults to EN, lazy fetches ONLY selected language,
    //    preserves verified retail inputs across EN<->DE switches, clears stale blob on switch.
    {
      const { root, doc, byId } = createWebPatcherDom("en");
      const fetchCalls = [];
      const fetcher = async url => {
        fetchCalls.push(url);
        if (url === dualHostedPatches.en.url) return new Response(enPatchBytes);
        if (url === dualHostedPatches.de.url) return new Response(dePatchBytes);
        throw new Error(`Unexpected fetch URL: ${url}`);
      };

      const ctrl = hosted.startPatcher(root, {
        doc,
        pins: fixturePins,
        patches: dualHostedPatches,
        fetcher,
      });

      assert.equal(byId["rom-language-picker"].hidden, false);
      assert.equal(ctrl.getSelectedLang(), "en");
      assert.equal(ctrl.langRadios.length, 2);
      assert.equal(fetchCalls.length, 0, "Must NOT eagerly fetch any .hzmp on load");
      assert.equal(byId["hosted-patch-link"].textContent, enPatchName);
      assert.equal(byId["hosted-patch-sha256"].textContent, dualHostedPatches.en.sha256);
      assert.equal(byId["hosted-rom-sha256"].textContent, dualHostedPatches.en.target_rom_sha256);
      assert.equal(byId["output-rom-filename"].textContent, enRomName);

      // Verify all 4 retail dumps once.
      for (const [i, pin] of fixturePins.sources.entries()) {
        const { slot } = ctrl.roms.get(pin.id);
        slot.input.files = [new File([retailSources[i]], `${pin.id}.${pin.platform}`)];
        await slot.input.handlers.change();
      }
      assert.equal(byId["rom-count"].textContent, "4 of 4 verified");
      assert.equal(byId["assemble"].disabled, false);
      assert.equal(fetchCalls.length, 0, "Must NOT fetch .hzmp before Build is clicked");

      // Build EN ROM.
      await byId["assemble"].handlers.click();
      assert.deepEqual(fetchCalls, [dualHostedPatches.en.url]);
      assert.equal(byId["patch-download"].hidden, false);
      assert.equal(byId["patch-download"].download, enRomName);
      assert.deepEqual(events.splice(0), [["rom-built-en", "ROM built (EN)"]]);
      assert.match(byId["patch-result"].textContent, /SHA-256 verified \(English\)/);
      const enUrl = byId["patch-download"].href;
      assert.deepEqual(Buffer.from(await createdBlobs.get(enUrl).arrayBuffer()), Buffer.from(enRomBytes));

      // Switch EN -> DE: must NOT fetch DE patch yet, must revoke/clear EN download,
      // must update displayed patch metadata, and must preserve all 4 verified retail dumps!
      const deRadio = ctrl.langRadios.find(r => r.value === "de");
      const enRadio = ctrl.langRadios.find(r => r.value === "en");
      enRadio.checked = false;
      deRadio.checked = true;
      deRadio.handlers.change();

      assert.equal(ctrl.getSelectedLang(), "de");
      assert.deepEqual(fetchCalls, [dualHostedPatches.en.url], "Switching language must NOT eagerly fetch DE patch");
      assert.equal(byId["patch-download"].hidden, true, "Stale EN download link must be hidden on language switch");
      assert.equal(byId["patch-download"].href, undefined, "Stale EN download href must be cleared");
      assert.ok(revokedUrls.includes(enUrl), "Stale EN blob URL must be revoked");
      assert.equal(byId["rom-count"].textContent, "4 of 4 verified", "Verified retail dumps must be preserved");
      assert.equal(byId["assemble"].disabled, false, "Build button stays enabled with preserved retail dumps");
      assert.equal(byId["hosted-patch-link"].textContent, dePatchName);
      assert.equal(byId["hosted-patch-link"].href, `patches/${dePatchName}`);
      assert.equal(byId["hosted-patch-size"].textContent, `${dePatchBytes.length.toLocaleString("en-US")} bytes`);
      assert.equal(byId["hosted-patch-sha256"].textContent, dualHostedPatches.de.sha256);
      assert.equal(byId["hosted-rom-sha256"].textContent, dualHostedPatches.de.target_rom_sha256);
      assert.equal(byId["output-rom-filename"].textContent, deRomName);

      // Build DE ROM: lazy-fetches ONLY DE patch now.
      await byId["assemble"].handlers.click();
      assert.deepEqual(fetchCalls, [dualHostedPatches.en.url, dualHostedPatches.de.url]);
      assert.equal(byId["patch-download"].hidden, false);
      assert.equal(byId["patch-download"].download, deRomName);
      assert.deepEqual(events.splice(0), [["rom-built-de", "ROM built (DE)"]]);
      assert.match(byId["patch-result"].textContent, /SHA-256 verified \(German\)/);
      const deUrl = byId["patch-download"].href;
      assert.deepEqual(Buffer.from(await createdBlobs.get(deUrl).arrayBuffer()), Buffer.from(deRomBytes));

      // Custom HZMP1 mode on Web Patcher (U4 + U6): EN radio + custom DE bundle updates
      // displayed target checksums, checked radio, menu labels, deduplicates alternate row to EN,
      // distinguishes official reference hash from custom file hash, and restores EN on clear!
      deRadio.checked = false;
      enRadio.checked = true;
      enRadio.handlers.change();
      assert.equal(ctrl.getSelectedLang(), "en");
      assert.equal(byId["alternate-patch-link"].textContent, dePatchName);
      assert.equal(byId["output-new-game"].textContent, "New Game");
      assert.equal(byId["output-continue"].textContent, "Continue");

      byId["custom-hzmp-file"].files = [new File([customDePatchBytes], "custom-de.hzmp")];
      await byId["custom-hzmp-file"].handlers.change();
      assert.equal(byId["custom-hzmp-clear"].hidden, false);
      assert.equal(byId["custom-hzmp-status"].dataset.state, "ok");

      await byId["assemble"].handlers.click();
      assert.equal(byId["patch-download"].hidden, false);
      assert.equal(byId["patch-download"].download, deRomName, "Custom DE patch sets official -de.gba filename");
      assert.deepEqual(events.splice(0), [["rom-built-custom", "ROM built (Custom)"]]);
      assert.match(byId["patch-result"].textContent, /SHA-256 verified \(German\)/);
      assert.equal(byId["hosted-patch-sha256"].textContent, dualHostedPatches.de.sha256, "Official reference hash must match DE");
      assert.equal(byId["hosted-rom-sha256"].textContent, dualHostedPatches.de.target_rom_sha256, "ROM hash must match DE");
      assert.equal(byId["custom-patch-sha256-row"].hidden, false);
      assert.equal(byId["custom-patch-sha256"].textContent, sha256Hex(customDePatchBytes), "Custom file SHA-256 shown separately");
      assert.notEqual(byId["custom-patch-sha256"].textContent, byId["hosted-patch-sha256"].textContent);
      assert.match(byId["hosted-patch-badge"].textContent, /Custom HZMP1 patch/);
      assert.equal(deRadio.checked, true, "Checked radio follows matched custom language");
      assert.equal(byId["alternate-patch-link"].textContent, enPatchName, "Alternate row switches to EN (no DE duplicate)");
      assert.equal(byId["output-new-game"].textContent, "NEUES SPIEL");
      assert.equal(byId["output-continue"].textContent, "WEITER");
      assert.deepEqual(
        Buffer.from(await createdBlobs.get(byId["patch-download"].href).arrayBuffer()),
        Buffer.from(deRomBytes),
      );

      byId["custom-hzmp-file"].files = [new File([tamperedTargetPatchBytes], "wrong-target.hzmp")];
      await byId["custom-hzmp-file"].handlers.change();
      assert.equal(byId["assemble"].disabled, false);
      await byId["assemble"].handlers.click();
      assert.equal(byId["patch-result"].dataset.state, "error");
      assert.equal(byId["patch-download"].hidden, true);
      assert.deepEqual(events, []);

      // Clear custom patch -> restores coherent EN metadata & DE alternate row.
      byId["custom-hzmp-clear"].handlers.click();
      assert.equal(enRadio.checked, true);
      assert.equal(byId["hosted-patch-sha256"].textContent, dualHostedPatches.en.sha256);
      assert.equal(byId["hosted-rom-sha256"].textContent, dualHostedPatches.en.target_rom_sha256);
      assert.equal(byId["custom-patch-sha256-row"].hidden, true);
      assert.equal(byId["alternate-patch-link"].textContent, dePatchName);
      assert.equal(byId["output-new-game"].textContent, "New Game");
      assert.equal(byId["output-continue"].textContent, "Continue");

      await byId["assemble"].handlers.click();
      const built = byId["patch-download"].href;
      assert.ok(built && !byId["clear-roms"].hidden);
      byId["clear-roms"].handlers.click();
      assert.ok(revokedUrls.includes(built));
      assert.ok(byId["patch-download"].hidden && !byId["patch-download"].href);
      assert.equal(byId["rom-count"].textContent, "0 of 4 verified");
      assert.equal(byId["assemble"].disabled, true);
      assert.equal(byId["patch-result"].dataset.state, "");
      assert.equal(root.dataset.hasSelection, "false");
      for (const {entry, slot} of ctrl.roms.values()) {
        assert.ok(!entry.file && !entry.verified && !slot.name.textContent && !slot.status.dataset.state);
      }
      assert.deepEqual(events.splice(0), [["rom-built-en", "ROM built (EN)"]]);
    }

    // 2. DE page (patcher-de.html): defaults to DE, deduplicates alternate row to EN,
    //    custom EN patch on DE radio (reverse U4 direction), U6 menu labels by ROM language!
    {
      const { root, saves, doc, byId } = createWebPatcherDom("de");
      const fetchCalls = [];
      const fetcher = async url => {
        fetchCalls.push(url);
        if (url === dualHostedPatches.de.url) return new Response(dePatchBytes);
        if (url === dualHostedPatches.en.url) return new Response(enPatchBytes);
        throw new Error(`Unexpected fetch URL: ${url}`);
      };

      const inspectorApi = hosted.bindInspector(saves, deRomName, () => true, {
        patches: dualHostedPatches,
        initialLang: "de",
      });
      const ctrl = hosted.startPatcher(root, {
        doc,
        pins: fixturePins,
        patches: dualHostedPatches,
        fetcher,
        onTargetChange: inspectorApi.setTargetFilename,
      });

      assert.equal(byId["rom-language-picker"].hidden, false);
      assert.equal(ctrl.getSelectedLang(), "de", "patcher-de.html must default to 'de' when configured");
      assert.equal(fetchCalls.length, 0);
      assert.equal(byId["hosted-patch-link"].textContent, dePatchName);
      assert.equal(byId["alternate-patch-link"].textContent, enPatchName, "DE selection must show EN alternate row, never duplicate DE");
      assert.equal(byId["hosted-patch-size"].textContent, `${dePatchBytes.length.toLocaleString("de-DE")} Byte`);
      assert.equal(byId["output-rom-filename"].textContent, deRomName);
      assert.equal(byId["output-new-game"].textContent, "NEUES SPIEL");
      assert.equal(byId["output-continue"].textContent, "WEITER");
      assert.equal(byId["save-filename-example"].textContent, deRomName.replace(/\.gba$/, ".sav"));

      for (const [i, pin] of fixturePins.sources.entries()) {
        const { slot } = ctrl.roms.get(pin.id);
        slot.input.files = [new File([retailSources[i]], `${pin.id}.${pin.platform}`)];
        await slot.input.handlers.change();
      }
      await byId["assemble"].handlers.click();
      assert.deepEqual(fetchCalls, [dualHostedPatches.de.url], "Must fetch ONLY DE patch on DE page");
      assert.equal(byId["patch-download"].download, deRomName);
      assert.match(byId["patch-result"].textContent, /SHA-256 bestätigt \(Deutsch\)/);

      // Reverse U4 direction: DE radio + custom EN patch -> updates to EN reference & DE alternate, restores DE on clear!
      const customEnPatchBytes = buildHzmp(retailSources, fixturePins.sources, enRomBytes, RELEASE_VERSION, "repacked-en.gba");
      byId["custom-hzmp-file"].files = [new File([customEnPatchBytes], "repacked-en.hzmp")];
      await byId["custom-hzmp-file"].handlers.change();
      await byId["assemble"].handlers.click();
      assert.equal(byId["patch-download"].download, enRomName);
      assert.equal(byId["hosted-patch-sha256"].textContent, dualHostedPatches.en.sha256);
      assert.equal(byId["hosted-rom-sha256"].textContent, dualHostedPatches.en.target_rom_sha256);
      assert.equal(byId["custom-patch-sha256"].textContent, sha256Hex(customEnPatchBytes));
      assert.equal(byId["alternate-patch-link"].textContent, dePatchName);
      assert.equal(byId["output-new-game"].textContent, "New Game");
      assert.equal(byId["output-continue"].textContent, "Continue");
      assert.equal(byId["save-filename-example"].textContent, enRomName.replace(/\.gba$/, ".sav"));

      byId["custom-hzmp-clear"].handlers.click();
      assert.equal(byId["hosted-patch-sha256"].textContent, dualHostedPatches.de.sha256);
      assert.equal(byId["alternate-patch-link"].textContent, enPatchName);
      assert.equal(byId["output-new-game"].textContent, "NEUES SPIEL");
      assert.equal(byId["output-continue"].textContent, "WEITER");
      assert.equal(byId["save-filename-example"].textContent, deRomName.replace(/\.gba$/, ".sav"));
    }

    assert.deepEqual(events.splice(0), [["rom-built-de", "ROM built (DE)"], ["rom-built-custom", "ROM built (Custom)"]]);

    // 2b. U2: Pending custom patch read race condition (delayed success, delayed failure,
    //     ROM radio switch during pending read, cancel during pending read, 0 fetches while pending,
    //     and preservation of all 4 verified cartridge slots!).
    {
      const { root, doc, byId } = createWebPatcherDom("en");
      const fetchCalls = [];
      const fetcher = async url => {
        fetchCalls.push(url);
        return new Response(url === dualHostedPatches.de.url ? dePatchBytes : enPatchBytes);
      };
      const ctrl = hosted.startPatcher(root, {
        doc,
        pins: fixturePins,
        patches: dualHostedPatches,
        fetcher,
      });
      for (const [i, pin] of fixturePins.sources.entries()) {
        const { slot } = ctrl.roms.get(pin.id);
        slot.input.files = [new File([retailSources[i]], `${pin.id}.${pin.platform}`)];
        await slot.input.handlers.change();
      }
      assert.equal(byId["rom-count"].textContent, "4 of 4 verified");

      const makeDeferredFile = (bytes, name) => {
        let release;
        const gate = new Promise(resolve => { release = resolve; });
        return {
          file: {
            name,
            size: bytes.length,
            slice: (start, end) => ({
              async arrayBuffer() {
                await gate;
                return bytes.slice(start, end).buffer;
              },
            }),
            async arrayBuffer() {
              await gate;
              return bytes.slice().buffer;
            },
          },
          release,
        };
      };

      // Case A: Delayed success — Build disabled while pending, click causes 0 fetches, resolves cleanly.
      const d1 = makeDeferredFile(customDePatchBytes, "delayed-ok.hzmp");
      byId["custom-hzmp-file"].files = [d1.file];
      const p1 = byId["custom-hzmp-file"].handlers.change();
      assert.equal(byId["assemble"].disabled, true, "Build must be disabled while custom patch header read is pending");
      assert.match(byId["patch-result"].textContent, /Checking custom/);
      await byId["assemble"].handlers.click();
      assert.equal(fetchCalls.length, 0, "Clicking Build while pending must trigger 0 fetches");
      assert.equal(byId["rom-count"].textContent, "4 of 4 verified");
      d1.release();
      await p1;
      assert.equal(byId["assemble"].disabled, false);
      assert.equal(byId["custom-hzmp-status"].dataset.state, "ok");

      // Case B: Delayed failure — invalid header stays disabled and preserves all 4 slots.
      const d2 = makeDeferredFile(new Uint8Array(64), "delayed-bad.hzmp");
      byId["custom-hzmp-file"].files = [d2.file];
      const p2 = byId["custom-hzmp-file"].handlers.change();
      assert.equal(byId["assemble"].disabled, true);
      d2.release();
      await p2;
      assert.equal(byId["assemble"].disabled, true);
      assert.equal(byId["custom-hzmp-status"].dataset.state, "error");
      assert.equal(byId["rom-count"].textContent, "4 of 4 verified");

      // Case C: Switch ROM radio during pending custom read — invalidates old read completely!
      const d3 = makeDeferredFile(customDePatchBytes, "delayed-stale-switch.hzmp");
      byId["custom-hzmp-file"].files = [d3.file];
      const p3 = byId["custom-hzmp-file"].handlers.change();
      assert.equal(byId["assemble"].disabled, true);
      const enRadio = ctrl.langRadios.find(r => r.value === "en");
      const deRadio = ctrl.langRadios.find(r => r.value === "de");
      enRadio.checked = false;
      deRadio.checked = true;
      deRadio.handlers.change();
      assert.equal(ctrl.getSelectedLang(), "de");
      assert.equal(byId["assemble"].disabled, false, "Switching ROM radio during pending custom read restores ready state");
      assert.equal(byId["custom-hzmp-clear"].hidden, true);
      assert.equal(fetchCalls.length, 0, "Zero fetches during pending/radio switch");
      d3.release();
      await p3;
      assert.equal(byId["custom-hzmp-clear"].hidden, true, "Stale resolved read must NOT reactivate custom patch");
      assert.equal(byId["custom-hzmp-status"].textContent, "");
      assert.equal(byId["rom-count"].textContent, "4 of 4 verified");

      // Case D: Click "Use official patch" during pending custom read — invalidates old read completely!
      const d4 = makeDeferredFile(customDePatchBytes, "delayed-stale-cancel.hzmp");
      byId["custom-hzmp-file"].files = [d4.file];
      const p4 = byId["custom-hzmp-file"].handlers.change();
      assert.equal(byId["assemble"].disabled, true);
      byId["custom-hzmp-clear"].handlers.click();
      assert.equal(byId["assemble"].disabled, false);
      assert.equal(byId["custom-hzmp-clear"].hidden, true);
      d4.release();
      await p4;
      assert.equal(byId["custom-hzmp-clear"].hidden, true, "Cancelled pending read must NOT reactivate custom patch");
      assert.equal(byId["rom-count"].textContent, "4 of 4 verified");
      assert.equal(fetchCalls.length, 0);
    }

    // 2c. U3 + U5: Web Save Inspector — save-first, EN<->DE refresh without modifying bytes,
    //     16-byte RTC footer preservation, and World Stadium -> Weltstadion in DE!
    {
      const { root, saves, doc, byId } = createWebPatcherDom("de");
      const inspectorApi = hosted.bindInspector(saves, deRomName, () => doc.documentElement.lang === "de", {
        patches: dualHostedPatches,
        initialLang: "de",
      });
      const ctrl = hosted.startPatcher(root, {
        doc,
        pins: fixturePins,
        patches: dualHostedPatches,
        fetcher: async () => new Response(dePatchBytes),
        onTargetChange: inspectorApi.setTargetFilename,
      });

      const stadiumSaveRtc = makeHorizonSave({ group: 83, number: 0, layout: 1301, x: 5, y: 5, counter: 7, rtcFooter: true });
      assert.equal(hosted.inspectSave(stadiumSaveRtc).current, "World Stadium", "Internal region identifier stays World Stadium");
      assert.match(hosted.saveReport(hosted.inspectSave(stadiumSaveRtc), true), /Aktuelle Region Weltstadion/);
      assert.match(hosted.saveReport(hosted.inspectSave(stadiumSaveRtc), false), /Current region World Stadium/);

      byId["save-file"].files = [new File([new Uint8Array(131072)], "broken.sav")];
      await byId["save-file"].handlers.change();
      assert.equal(byId["save-download"].hidden, true);
      assert.deepEqual(events, []);

      // Save-first before any ROM assembly on DE page -> defaults to -de.sav!
      byId["save-file"].files = [new File([stadiumSaveRtc], "old-career.sav")];
      await byId["save-file"].handlers.change();
      assert.equal(byId["save-download"].hidden, false);
      assert.deepEqual(events.splice(0), [["save-checked", "Horizon save checked"]]);
      assert.equal(byId["save-download"].download, deRomName.replace(/\.gba$/, ".sav"));
      assert.match(byId["save-report"].textContent, /Aktuelle Region Weltstadion/);
      const originalHref = byId["save-download"].href;
      assert.deepEqual(
        Buffer.from(await createdBlobs.get(originalHref).arrayBuffer()),
        Buffer.from(stadiumSaveRtc),
        "128 KiB + 16-byte RTC footer must be preserved byte-for-byte",
      );

      // Save-only EN/DE toggle updates download filename & example without changing Blob!
      byId["save-radio-de"].checked = false;
      byId["save-radio-en"].checked = true;
      byId["save-radio-en"].handlers.change();
      assert.equal(byId["save-download"].download, enRomName.replace(/\.gba$/, ".sav"));
      assert.equal(byId["save-filename-example"].textContent, enRomName.replace(/\.gba$/, ".sav"));
      assert.equal(byId["save-download"].href, originalHref, "Save bytes / blob URL must not change on target switch");

      // Patcher ROM language switch also refreshes already-inspected save download name!
      const enRadio = ctrl.langRadios.find(r => r.value === "en");
      const deRadio = ctrl.langRadios.find(r => r.value === "de");
      enRadio.checked = false;
      deRadio.checked = true;
      deRadio.handlers.change();
      assert.equal(byId["save-download"].download, deRomName.replace(/\.gba$/, ".sav"));
      assert.equal(byId["save-download"].href, originalHref);
    }

    assert.deepEqual(events, [], "Renaming a save must not count another check");

    // 3. Single-language config on DE page: falls back cleanly to EN and hides language picker.
    {
      const { root, doc, byId } = createWebPatcherDom("de");
      const ctrl = hosted.startPatcher(root, {
        doc,
        pins: fixturePins,
        patches: { en: dualHostedPatches.en },
        fetcher: async () => assert.fail("Should not fetch"),
      });
      assert.equal(ctrl.getSelectedLang(), "en");
      assert.equal(byId["rom-language-picker"].hidden, true);
    }
  } finally {
    delete globalThis.window;
    URL.createObjectURL = origCreate;
    URL.revokeObjectURL = origRevoke;
  }
}

async function testOfflinePatcherDualLanguageAutoDetect() {
  const html = readFileSync("patcher/horizon-patcher.html", "utf8");
  const codecs = html.match(/<script id="horizon-codecs">([\s\S]*?)<\/script>/)[1];
  const ui = html.match(/<script>([\s\S]*?)<\/script>/)[1];

  class OfflineEl {
    constructor() {
      this.children = new Map();
      this.dataset = {};
      this.handlers = {};
      this.hidden = false;
      this.disabled = false;
      this.checked = false;
      this.textContent = "";
      this.value = "";
      this.files = [];
    }
    querySelector(selector) {
      if (!this.children.has(selector)) this.children.set(selector, new OfflineEl());
      return this.children.get(selector);
    }
    querySelectorAll(selector) {
      if (selector === 'input[name="save-rom-language"]') return this._saveRadios ?? [];
      return [];
    }
    addEventListener(event, handler) {
      this.handlers[event] = handler;
    }
    focus() {
      this._focused = true;
    }
    replaceChildren(...nodes) {
      this.textContent = nodes.map(node => node.textContent ?? node).join("");
    }
    append() {}
    removeAttribute(name) {
      if (name === "href") delete this.href;
    }
    setAttribute() {}
  }

  const page = new OfflineEl();
  const saveRadios = ["en", "de"].map(value => Object.assign(new OfflineEl(), { value, checked: value === "en" }));
  page.querySelector("#saves")._saveRadios = saveRadios;
  const radios = ["hzmp", "bps"].map(value => Object.assign(new OfflineEl(), { value }));
  const doc = {
    querySelector: selector => page.querySelector(selector),
    querySelectorAll: selector => (selector === 'input[name="mode"]' ? radios : []),
    createElement: () => new OfflineEl(),
  };
  page.querySelector("#saves").querySelector("#save-report").ownerDocument = doc;
  let notice, match;
  page.querySelector("#saves").querySelector("#save-report").before = (...nodes) => { [notice, match] = nodes; };
  doc.querySelector("#horizon-pins").textContent = JSON.stringify(fixturePins);
  doc.querySelector("#horizon-bundle").textContent = Buffer.from(enPatchBytes).toString("base64");

  const blobs = new Map();
  let seq = 0;
  const mockUrl = {
    createObjectURL(blob) {
      const id = `blob:offline/${++seq}`;
      blobs.set(id, blob);
      return id;
    },
    revokeObjectURL() {},
  };

  const sandbox = {
    document: doc,
    navigator: { language: "en-US" },
    crypto: globalThis.crypto,
    URL: mockUrl,
    Blob,
    File,
    TextDecoder,
    TextEncoder,
    DecompressionStream,
    atob,
    Uint8Array,
    Uint32Array,
    DataView,
    BigInt,
    DOMException,
    console,
  };

  const bootstrap = `
${codecs}
// Inject dual-language EN + DE release pins for this test.
Object.assign(HOSTED_HZMP_PATCH, ${JSON.stringify({
    url: dualHostedPatches.en.url,
    filename: dualHostedPatches.en.filename,
    size_bytes: dualHostedPatches.en.size_bytes,
    sha256: dualHostedPatches.en.sha256,
  })});
HOSTED_HZMP_PATCHES.en = ${JSON.stringify(dualHostedPatches.en)};
HOSTED_HZMP_PATCHES.de = ${JSON.stringify(dualHostedPatches.de)};
${ui}
globalThis.__offlineTest = {
  pins, roms, language, patchInput, customPatch, assemble, download, result, patchStatus, useIncluded,
  outputNewGameEl, outputContinueEl, refreshInspector, HorizonCodecs,
  saves: document.querySelector("#saves"),
  switchLanguage(lang) { language.value = lang; language.handlers.change(); },
  choosePatch(file) { patchInput.files = [file]; return patchInput.handlers.change(); },
};
`;

  runInNewContext(bootstrap, sandbox);
  const ctx = sandbox.__offlineTest;

  // U1: Verify standalone HTML visibly names DE patch & steps, and DE UI with embedded patch explicitly identifies EN!
  assert.match(html, /Interface language/);
  assert.match(html, /Sprache der Oberfläche/);
  assert.match(html, /pokemon-horizon-world-champion-beta-3\.6\.0-de\.hzmp/);
  assert.equal(ctx.patchStatus.textContent, "Included · English ROM");
  ctx.switchLanguage("de");
  assert.equal(ctx.patchStatus.textContent, "Enthalten · Englische ROM", "DE UI with embedded patch must explicitly state English ROM");
  assert.equal(ctx.outputNewGameEl.textContent, "New Game");
  assert.equal(ctx.outputContinueEl.textContent, "Continue");
  ctx.switchLanguage("en");

  const offlineRoot = doc.querySelector("#patcher");
  assert.equal(offlineRoot.dataset.hasSelection, "false");
  await ctx.choosePatch(new File(["bad"], "broken.hzmp"));
  assert.equal(ctx.patchStatus.dataset.state, "error");
  assert.equal(offlineRoot.dataset.hasSelection, "true");
  await ctx.choosePatch(new File([dePatchBytes], dePatchName));
  assert.equal(ctx.patchStatus.dataset.state, "ok");
  ctx.useIncluded.handlers.click();
  assert.equal(ctx.patchStatus.dataset.state, "ok");
  assert.equal(offlineRoot.dataset.hasSelection, "false");
  await testPlayerGuard(ctx.HorizonCodecs, ctx.saves, ctx.switchLanguage);
  assert.equal(offlineRoot.dataset.hasSelection, "true");
  await testTruncatedHzmpPrecheck(ctx.HorizonCodecs);
  for (const api of [hosted, ctx.HorizonCodecs]) {
    testAdvancedCareer(api);
    // Official patch identity must be available before selecting any cartridges.
    for (const pin of Object.values(hosted.HOSTED_HZMP_PATCHES)) {
      const file = new File([readFileSync(`docs/patches/${pin.filename}`)], "renamed.hzmp");
      await api.checkPatchFile(file, "hzmp");
      const detected = await api.knownPatchTarget(file, hosted.HOSTED_HZMP_PATCHES);
      assert.equal(detected.rom_filename, pin.rom_filename);
    }
    assert.equal(await api.knownPatchTarget({ size: 1, arrayBuffer: () => assert.fail("Wrong size read") }, dualHostedPatches), null);
    await assert.rejects(api.knownPatchTarget({
      size: dePatchBytes.length, arrayBuffer: () => { throw new Error("unreadable"); },
    }, dualHostedPatches), { code: "readError" });
  }

  const stadiumSaveRtc = makeHorizonSave({ group: 83, number: 0, layout: 1301, x: 5, y: 5, counter: 4, rtcFooter: true });
  const saveFileInput = ctx.saves.querySelector("#save-file");
  const saveDownload = ctx.saves.querySelector("#save-download");
  const saveReportEl = ctx.saves.querySelector("#save-report");
  const saveExampleEl = ctx.saves.querySelector("#save-filename-example");
  saveFileInput.files = [new File([stadiumSaveRtc], "stadium.sav")];
  await saveFileInput.handlers.change();
  const href = saveDownload.href;
  const checkSave = lang => {
    const name = dualHostedPatches[lang].rom_filename.replace(".gba", ".sav");
    assert.equal(ctx.refreshInspector.getTargetFilename(), name);
    assert.equal(saveDownload.hidden, false);
    assert.equal(saveDownload.download, name);
    assert.equal(saveExampleEl.textContent, name);
    assert.equal(saveDownload.href, href);
    for (const radio of saveRadios) assert.equal(radio.checked, radio.value === lang);
  };
  const chooseDe = () => ctx.choosePatch(new File([dePatchBytes], "umbenannt.hzmp"));
  const chooseEn = () => ctx.choosePatch(new File([enPatchBytes], dePatchName));
  const overrideEn = () => {
    saveRadios[0].checked = true;
    saveRadios[0].handlers.change();
    checkSave("en");
  };
  checkSave("en");
  await chooseDe();
  checkSave("de");
  assert.equal(ctx.assemble.disabled, true);
  assert.equal(ctx.outputNewGameEl.textContent, "NEUES SPIEL");
  assert.equal(ctx.outputContinueEl.textContent, "WEITER");
  assert.equal(blobs.get(href).size, 131088);
  assert.deepEqual(new Uint8Array(await blobs.get(href).arrayBuffer()), stadiumSaveRtc);
  overrideEn();
  assert.equal(notice.hidden, false);
  assert.ok(notice.textContent.includes(deRomName) && notice.textContent.includes(saveDownload.download));
  assert.match(notice.textContent, /does not match/);
  assert.equal(match.hidden, false);
  assert.equal(match.textContent, "Match ROM filename");
  ctx.switchLanguage("de");
  checkSave("en");
  assert.match(notice.textContent, /passt nicht/);
  assert.equal(match.textContent, "ROM-Namen übernehmen");
  match.handlers.click();
  checkSave("de");
  assert.ok(match.hidden && notice.hidden);
  ctx.switchLanguage("en");
  checkSave("de");
  await chooseEn();
  checkSave("en");
  assert.equal(ctx.outputContinueEl.textContent, "Continue");
  await chooseDe();
  ctx.useIncluded.handlers.click();
  checkSave("en");

  await ctx.choosePatch(new File([tamperedDe], dePatchName));
  checkSave("en");
  assert.match(notice.textContent, /unknown/);
  assert.equal(ctx.outputContinueEl.textContent, "Continue / WEITER");
  await chooseDe();
  await ctx.choosePatch(new File(["bad"], dePatchName));
  assert.equal(ctx.patchStatus.dataset.state, "error");
  assert.equal(ctx.outputContinueEl.textContent, "Continue / WEITER");
  assert.ok(!notice.hidden && match.hidden);
  ctx.useIncluded.handlers.click();

  for (const replace of [chooseEn, () => ctx.useIncluded.handlers.click(), () => radios[1].handlers.change()]) {
    const delayed = delayedPatch(dePatchBytes);
    const reading = ctx.choosePatch(delayed.file);
    await delayed.reading;
    assert.equal(saveDownload.hidden, true);
    await replace();
    delayed.release();
    await reading;
    checkSave("en");
    assert.notEqual(ctx.outputContinueEl.textContent, "WEITER");
  }
  assert.ok(!notice.hidden && match.hidden);
  radios[0].handlers.change();
  checkSave("en");
  assert.equal(notice.hidden, true);

  // Same File object, two reads. The first must not settle the second selection.
  const first = delayedPatch(dePatchBytes);
  const second = delayedPatch(dePatchBytes);
  const stale = ctx.choosePatch(first.file);
  await first.reading;
  first.file.arrayBuffer = second.file.arrayBuffer;
  const latest = ctx.choosePatch(first.file);
  await second.reading;
  first.release();
  await stale;
  assert.equal(saveDownload.hidden, true);
  second.release();
  await latest;
  checkSave("de");
  radios[1].handlers.change();
  assert.equal(ctx.outputContinueEl.textContent, "Continue / WEITER");
  assert.ok(!notice.hidden && match.hidden);
  radios[0].handlers.change();
  assert.equal(ctx.outputContinueEl.textContent, "WEITER");

  // A manual selection during the hash read survives recognition and ROM selection.
  const delayed = delayedPatch(dePatchBytes);
  const reading = ctx.choosePatch(delayed.file);
  await delayed.reading;
  saveRadios[0].checked = true;
  saveRadios[0].handlers.change();
  delayed.release();
  await reading;
  checkSave("en");
  assert.equal(match.hidden, false);

  // Verify all 4 retail dumps once.
  for (const [i, pin] of fixturePins.sources.entries()) {
    await ctx.roms.get(pin.id).check(new File([retailSources[i]], `${pin.id}.${pin.platform}`));
    checkSave("en");
    assert.equal(ctx.outputContinueEl.textContent, "WEITER");
  }
  await ctx.assemble.handlers.click();
  assert.equal(ctx.download.download, deRomName);
  checkSave("en");
  match.handlers.click();
  checkSave("de");
  ctx.useIncluded.handlers.click();
  checkSave("en");
  assert.equal(ctx.assemble.disabled, false);

  // 1. Embedded official EN patch builds EN ROM and re-translates on EN <-> DE toggle.
  await ctx.assemble.handlers.click();
  assert.equal(ctx.download.hidden, false);
  assert.equal(ctx.download.download, enRomName);
  assert.equal(ctx.outputNewGameEl.textContent, "New Game");
  assert.equal(ctx.outputContinueEl.textContent, "Continue");
  assert.equal(ctx.result.dataset.state, "ok");
  assert.match(ctx.result.textContent, /Verified · beta-3\.6\.0 \(English\) SHA-256 matches/);
  assert.deepEqual(Buffer.from(await blobs.get(ctx.download.href).arrayBuffer()), Buffer.from(enRomBytes));

  ctx.switchLanguage("de");
  assert.match(ctx.result.textContent, /Geprüft · SHA-256 für beta-3\.6\.0 \(Englisch\) stimmt überein/);
  assert.equal(ctx.outputNewGameEl.textContent, "New Game", "EN ROM keeps English game menu labels even in DE UI");
  assert.equal(ctx.outputContinueEl.textContent, "Continue");
  ctx.switchLanguage("en");
  assert.match(ctx.result.textContent, /Verified · beta-3\.6\.0 \(English\) SHA-256 matches/);

  // 2. Dropping official DE .hzmp (without even checking Custom HZMP) matches DE official pin,
  //    updates game menu labels to NEUES SPIEL / WEITER even in EN UI, and updates save inspector basename to -de.sav!
  await ctx.choosePatch(new File([dePatchBytes], dePatchName));
  assert.equal(ctx.customPatch.checked, false);
  await ctx.assemble.handlers.click();
  assert.equal(ctx.download.hidden, false);
  assert.equal(ctx.download.download, deRomName);
  assert.equal(ctx.outputNewGameEl.textContent, "NEUES SPIEL");
  assert.equal(ctx.outputContinueEl.textContent, "WEITER");
  assert.equal(ctx.refreshInspector.getTargetFilename(), deRomName.replace(/\.gba$/, ".sav"));
  assert.match(ctx.result.textContent, /Verified · beta-3\.6\.0 \(German\) SHA-256 matches/);
  assert.deepEqual(Buffer.from(await blobs.get(ctx.download.href).arrayBuffer()), Buffer.from(deRomBytes));

  // U3 + U5 (offline): Inspect World Stadium save with 16-byte RTC footer after DE build -> -de.sav & Weltstadion in DE!
  saveFileInput.files = [new File([stadiumSaveRtc], "stadium.sav")];
  await saveFileInput.handlers.change();
  assert.equal(saveDownload.hidden, false);
  assert.equal(saveDownload.download, deRomName.replace(/\.gba$/, ".sav"));
  assert.equal(saveExampleEl.textContent, deRomName.replace(/\.gba$/, ".sav"));
  assert.match(saveReportEl.textContent, /Current region World Stadium/);
  const saveBlobHref = saveDownload.href;
  assert.deepEqual(Buffer.from(await blobs.get(saveBlobHref).arrayBuffer()), Buffer.from(stadiumSaveRtc));

  ctx.switchLanguage("de");
  assert.match(ctx.result.textContent, /Geprüft · SHA-256 für beta-3\.6\.0 \(Deutsch\) stimmt überein/);
  assert.match(saveReportEl.textContent, /Aktuelle Region Weltstadion/);

  // Clicking "Use included patch" refreshes already-inspected save copy back to -en.sav without altering bytes!
  ctx.useIncluded.handlers.click();
  assert.equal(saveDownload.download, enRomName.replace(/\.gba$/, ".sav"));
  assert.equal(saveExampleEl.textContent, enRomName.replace(/\.gba$/, ".sav"));
  assert.equal(saveDownload.href, saveBlobHref);
  assert.equal(ctx.outputNewGameEl.textContent, "New Game");
  assert.equal(ctx.outputContinueEl.textContent, "Continue");
  await ctx.choosePatch(new File([dePatchBytes], dePatchName));

  // 3. Custom HZMP mode auto-detects DE target SHA-256 (even with custom manifest filename) and sets -de.gba!
  ctx.customPatch.checked = true;
  ctx.customPatch.handlers.change();
  await ctx.choosePatch(new File([customDePatchBytes], "my-custom-de.hzmp"));
  await ctx.assemble.handlers.click();
  assert.equal(ctx.download.hidden, false);
  assert.equal(ctx.download.download, deRomName);
  assert.equal(saveDownload.download, deRomName.replace(/\.gba$/, ".sav"));
  assert.match(ctx.result.textContent, /Geprüft · SHA-256 für beta-3\.6\.0 \(Deutsch\) stimmt überein/);
  assert.deepEqual(Buffer.from(await blobs.get(ctx.download.href).arrayBuffer()), Buffer.from(deRomBytes));
  ctx.switchLanguage("en");
  assert.match(ctx.result.textContent, /Verified · beta-3\.6\.0 \(German\) SHA-256 matches/);

  // 4. Custom HZMP mode auto-detects EN target SHA-256 and sets -en.gba!
  await ctx.choosePatch(new File([enPatchBytes], "repacked-en.hzmp"));
  await ctx.assemble.handlers.click();
  assert.equal(ctx.download.hidden, false);
  assert.equal(ctx.download.download, enRomName);
  assert.equal(saveDownload.download, enRomName.replace(/\.gba$/, ".sav"));
  assert.match(ctx.result.textContent, /Verified · beta-3\.6\.0 \(English\) SHA-256 matches/);

  // 5. Tampered / mismatched target SHA-256 is rejected and re-translates cleanly on EN <-> DE toggle!
  await ctx.choosePatch(new File([tamperedTargetPatchBytes], "tampered.hzmp"));
  await ctx.assemble.handlers.click();
  assert.equal(ctx.download.hidden, true);
  assert.equal(ctx.result.dataset.state, "error");
  assert.match(ctx.result.textContent, /target does not match/);

  ctx.switchLanguage("de");
  assert.equal(ctx.result.dataset.state, "error");
  assert.match(ctx.result.textContent, /Patch-Ziel stimmt nicht/);

  ctx.switchLanguage("en");
  assert.match(ctx.result.textContent, /target does not match/);

  // 6. U5: Changed retail cartridge on second read during Build produces localized diagnostics across EN -> DE -> EN!
  await ctx.choosePatch(new File([dePatchBytes], dePatchName));
  ctx.customPatch.checked = false;
  ctx.customPatch.handlers.change();
  const mutatedEmerald = Uint8Array.from(retailSources[0]);
  mutatedEmerald[mutatedEmerald.length - 1] ^= 0xff;
  let emeraldReads = 0;
  const mutatingFile = {
    name: "emerald.gba",
    size: retailSources[0].length,
    slice(start, end) {
      return { async arrayBuffer() { return retailSources[0].slice(start, end).buffer; } };
    },
    async arrayBuffer() {
      emeraldReads++;
      return (emeraldReads === 1 ? retailSources[0] : mutatedEmerald).slice().buffer;
    },
  };
  await ctx.roms.get("emerald").check(mutatingFile);
  assert.equal(ctx.roms.get("emerald").verified, true);
  await ctx.assemble.handlers.click();
  assert.equal(ctx.result.dataset.state, "error");
  assert.match(ctx.result.textContent, /SHA-1 does not match the original cartridge/);
  ctx.switchLanguage("de");
  assert.match(ctx.result.textContent, /SHA-1 stimmt nicht mit dem Originalmodul überein/);
  assert.doesNotMatch(ctx.result.textContent, /retail SHA-1 mismatch/);
  ctx.switchLanguage("en");
  assert.match(ctx.result.textContent, /SHA-1 does not match the original cartridge/);

  // Verify all other U5 offline diagnostic codes localize cleanly in DE & EN.
  const pin = fixturePins.sources[0];
  for (const [code, enRe, deRe] of [
    ["romZip", /Extract the ZIP/, /ZIP-Datei/],
    ["romSize", /Wrong size/, /Falsche Größe/],
    ["romCode", /Wrong game code/, /Falscher Spielcode/],
    ["romRevision", /Wrong revision/, /Falsche Revision/],
    ["embeddedBundle", /included patch bundle is damaged/, /mitgelieferte Patch ist beschädigt/],
  ]) {
    assert.match(ctx.HorizonCodecs.patchDiagnostic({ code, pin }, false), enRe);
    assert.match(ctx.HorizonCodecs.patchDiagnostic({ code, pin }, true), deRe);
  }
}

async function testOfflinePatcherTemplateGuidanceStates() {
  const html = readFileSync("patcher/horizon-patcher.html", "utf8");
  const codecs = html.match(/<script id="horizon-codecs">([\s\S]*?)<\/script>/)[1];
  const ui = html.match(/<script>([\s\S]*?)<\/script>/)[1];

  function extractGuide(id) {
    const m = html.match(new RegExp(`<p[^>]*id="${id}"[^>]*data-de="([^"]+)"[^>]*>([\\s\\S]*?)</p>`));
    assert.ok(m, `Missing localized element #${id} in patcher/horizon-patcher.html`);
    return { de: m[1], en: m[2] };
  }

  const guides = {
    "included-patch-guide": extractGuide("included-patch-guide"),
    "separate-patch-guide": extractGuide("separate-patch-guide"),
    "bps-hint": extractGuide("bps-hint"),
  };

  function bootOffline(bundleBase64) {
    class El {
      constructor() {
        this.children = new Map();
        this.dataset = {};
        this.handlers = {};
        this.hidden = false;
        this.disabled = false;
        this.checked = false;
        this.textContent = "";
        this.value = "";
        this.files = [];
      }
      querySelector(selector) {
        if (!this.children.has(selector)) this.children.set(selector, new El());
        return this.children.get(selector);
      }
      querySelectorAll(selector) {
        if (selector === 'input[name="save-rom-language"]') return this._saveRadios ?? [];
        return [];
      }
      addEventListener(event, handler) { this.handlers[event] = handler; }
      focus() {}
      append() {}
      removeAttribute() {}
      setAttribute() {}
    }

    const page = new El();
    const saveRadios = ["en", "de"].map(value => Object.assign(new El(), { value, checked: value === "en" }));
    page.querySelector("#saves")._saveRadios = saveRadios;
    const radios = ["hzmp", "bps"].map(value => Object.assign(new El(), { value, checked: value === "hzmp" }));
    const dataDeEls = [];
    for (const [id, copy] of Object.entries(guides)) {
      const el = page.querySelector(`#${id}`);
      el.textContent = copy.en;
      el.dataset.de = copy.de;
      el.hidden = true;
      dataDeEls.push(el);
    }
    const doc = {
      querySelector: selector => page.querySelector(selector),
      querySelectorAll: selector => {
        if (selector === 'input[name="mode"]') return radios;
        if (selector === "[data-de]") return dataDeEls;
        return [];
      },
      createElement: () => new El(),
    };
    page.querySelector("#saves").querySelector("#save-report").ownerDocument = doc;
    page.querySelector("#saves").querySelector("#save-report").before = () => {};
    doc.querySelector("#horizon-pins").textContent = JSON.stringify(fixturePins);
    doc.querySelector("#horizon-bundle").textContent = bundleBase64;

    const sandbox = {
      document: doc,
      navigator: { language: "en-US" },
      crypto: globalThis.crypto,
      URL: { createObjectURL: () => "blob:test/1", revokeObjectURL() {} },
      Blob, File, TextDecoder, TextEncoder, DecompressionStream,
      atob, Uint8Array, Uint32Array, DataView, BigInt, DOMException, console,
    };

    runInNewContext(`
${codecs}
${ui}
globalThis.__state = {
  language, patchStatus, useIncluded,
  includedGuide: document.querySelector("#included-patch-guide"),
  separateGuide: document.querySelector("#separate-patch-guide"),
  bpsHint: document.querySelector("#bps-hint"),
  switchLanguage(lang) { language.value = lang; language.handlers.change(); },
  setMode(m) {
    for (const r of document.querySelectorAll('input[name="mode"]')) {
      r.checked = r.value === m;
      if (r.checked) r.handlers.change();
    }
  },
};
`, sandbox);
    return sandbox.__state;
  }

  // 1. Empty template (checkout / tools archives): shows separate-patch guidance, hides included-patch guidance.
  {
    const st = bootOffline("");
    assert.equal(st.includedGuide.hidden, true, "Empty template must not show included-patch guidance");
    assert.equal(st.separateGuide.hidden, false, "Empty template must show separate-patch guidance");
    assert.equal(st.useIncluded.hidden, true);
    assert.match(st.separateGuide.textContent, /docs\/patches\//);
    assert.match(st.separateGuide.textContent, /beta-3\.6\.0-en\.hzmp/);
    assert.match(st.separateGuide.textContent, /beta-3\.6\.0-de\.hzmp/);
    assert.match(st.separateGuide.textContent, /Use a separate patch.*Choose patch/);
    assert.match(st.separateGuide.textContent, /Custom HZMP/);
    assert.doesNotMatch(st.patchStatus.textContent, /Included/);

    st.switchLanguage("de");
    assert.equal(st.includedGuide.hidden, true);
    assert.equal(st.separateGuide.hidden, false);
    assert.match(st.separateGuide.textContent, /keinen eingebetteten Patch/);
    assert.match(st.separateGuide.textContent, /docs\/patches\//);
    assert.match(st.separateGuide.textContent, /Separate Patchdatei verwenden.*Patch wählen/);
    assert.match(st.separateGuide.textContent, /Eigener HZMP-Patch/);

    // BPS mode suppresses both HZMP guides cleanly.
    st.setMode("bps");
    assert.equal(st.includedGuide.hidden, true);
    assert.equal(st.separateGuide.hidden, true);
    assert.equal(st.bpsHint.hidden, false);
    assert.doesNotMatch(st.bpsHint.textContent, /mitgelieferte/);
    st.switchLanguage("en");
    assert.equal(st.includedGuide.hidden, true);
    assert.equal(st.separateGuide.hidden, true);
    assert.equal(st.bpsHint.hidden, false);
  }

  // 2. Filled standalone release asset: shows included-patch guidance, hides separate-patch guidance.
  {
    const st = bootOffline(Buffer.from(enPatchBytes).toString("base64"));
    assert.equal(st.includedGuide.hidden, false, "Filled standalone must show included-patch guidance");
    assert.equal(st.separateGuide.hidden, true, "Filled standalone must hide empty-template guidance");
    assert.match(st.includedGuide.textContent, /The included patch builds the English ROM/);
    assert.match(st.includedGuide.textContent, /beta-3\.6\.0-de\.hzmp/);
    assert.equal(st.patchStatus.textContent, "Included · English ROM");

    st.switchLanguage("de");
    assert.equal(st.includedGuide.hidden, false);
    assert.equal(st.separateGuide.hidden, true);
    assert.match(st.includedGuide.textContent, /Der mitgelieferte Patch erstellt die englische ROM/);
    assert.match(st.includedGuide.textContent, /beta-3\.6\.0-de\.hzmp/);
    assert.equal(st.patchStatus.textContent, "Enthalten · Englische ROM");

    // BPS mode suppresses HZMP guidance cleanly even when an embedded patch exists.
    st.setMode("bps");
    assert.equal(st.includedGuide.hidden, true);
    assert.equal(st.separateGuide.hidden, true);
    assert.equal(st.bpsHint.hidden, false);
    st.setMode("hzmp");
    assert.equal(st.includedGuide.hidden, false);
    assert.equal(st.separateGuide.hidden, true);
  }

  // 3. Damaged/corrupt embedded bundle: shows localized error, hides both normal guidance paragraphs.
  {
    const st = bootOffline("%%%NOT-VALID-BASE64%%%");
    assert.equal(st.includedGuide.hidden, true, "Damaged bundle must not claim a valid included patch");
    assert.equal(st.separateGuide.hidden, true, "Damaged bundle must not claim empty template");
    assert.equal(st.patchStatus.dataset.state, "error");
    assert.match(st.patchStatus.textContent, /included patch bundle is damaged/);

    st.switchLanguage("de");
    assert.equal(st.includedGuide.hidden, true);
    assert.equal(st.separateGuide.hidden, true);
    assert.equal(st.patchStatus.dataset.state, "error");
    assert.match(st.patchStatus.textContent, /mitgelieferte Patch ist beschädigt/);
  }
}

async function testTruncatedHzmpPrecheck(offline) {
  const bundle = Buffer.from(enPatchBytes);
  const manifestSize = bundle.readUInt32LE(8);
  const payloadStart = 16 + manifestSize;
  const badVersion = Buffer.from(bundle);
  badVersion[6] = 2;
  const badCompression = Buffer.from(bundle);
  badCompression[7] = 2;
  const rejectedSamples = [
    ...[6, 12, 52, 53].map(n => [`truncated-${n}b.hzmp`, bundle.subarray(0, n)]),
    ["mid-manifest.hzmp", bundle.subarray(0, 12 + Math.floor(manifestSize / 2))],
    ["mid-payload.hzmp", bundle.subarray(0, payloadStart + Math.floor((bundle.length - 36 - payloadStart) / 2))],
    ["one-byte-short.hzmp", bundle.subarray(0, -1)],
    ["trailing-byte.hzmp", Buffer.concat([bundle, Buffer.alloc(1)])],
    ["bad-version.hzmp", badVersion],
    ["bad-compression.hzmp", badCompression],
  ];
  for (const [api, code] of [[hosted, "patchFormat"], [offline, "invalidHzmp"]]) {
    const reads = [];
    await api.checkPatchFile({
      size: bundle.length,
      slice(start, end) {
        reads.push([start, end]);
        return new Blob([bundle.subarray(start, end)]);
      },
    }, "hzmp");
    assert.deepEqual(reads, [[0, 12], [payloadStart - 4, payloadStart]]);
    for (const [name, bytes] of rejectedSamples) {
      await assert.rejects(api.checkPatchFile(new File([bytes], name), "hzmp"), {code}, name);
    }
  }

  // Verify Web Patcher UI immediately marks both status and main badge as error in EN & DE.
  for (const lang of ["en", "de"]) {
    const { root, doc, byId } = createWebPatcherDom(lang);
    hosted.startPatcher(root, { doc });

    for (const [name, bytes] of rejectedSamples) {
      byId["custom-hzmp-file"].files = [new File([bytes], name)];
      await byId["custom-hzmp-file"].handlers.change();
      assert.equal(byId["custom-hzmp-status"].dataset.state, "error", `${lang} ${name} must set detail error`);
      assert.equal(byId["hosted-patch-badge"].dataset.state, "error", `${lang} ${name} must set badge error`);
      assert.equal(byId["assemble"].disabled, true, `${lang} ${name} must keep build disabled`);
      assert.equal(root.dataset.hasSelection, "true", `${lang} ${name} must preserve selection warning`);
    }

    // Resetting back to official patch restores clean state and clears selection flag.
    byId["custom-hzmp-clear"].handlers.click();
    assert.equal(byId["custom-hzmp-status"].dataset.state, "");
    assert.equal(byId["hosted-patch-badge"].dataset.state, "ok");
    assert.equal(root.dataset.hasSelection, "false");
  }
}

for (const lang of ["en", "de"]) await testSelectionReset(lang);
await testWebPatcherDualLanguageFlow();
await testOfflinePatcherDualLanguageAutoDetect();
await testOfflinePatcherTemplateGuidanceStates();
console.log("patcher/test_patcher.mjs: all dual-language web & offline DOM tests passed.");
