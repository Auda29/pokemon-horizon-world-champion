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
const RELEASE_VERSION = "beta-3.2.0";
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

const enRomBytes = Uint8Array.from(Buffer.concat([Buffer.from(retailSources[0].subarray(0, 32)), Buffer.from("HORIZON-EN-ROM-PAYLOAD-3.2.0")]));
const deRomBytes = Uint8Array.from(Buffer.concat([Buffer.from(retailSources[0].subarray(0, 32)), Buffer.from("HORIZON-DE-ROM-PAYLOAD-3.2.0")]));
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

function createWebPatcherDom(lang) {
  const root = new MockElement("div");
  root.id = "patcher";
  const ids = [
    ["span", "rom-count"],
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
    ["code", "hosted-patch-sha256"],
    ["code", "hosted-rom-sha256"],
    ["code", "output-rom-filename"],
    ["input", "custom-hzmp-file"],
    ["button", "custom-hzmp-clear"],
    ["p", "custom-hzmp-name"],
    ["p", "custom-hzmp-status"],
  ];
  const byId = {};
  for (const [tag, id] of ids) {
    const el = new MockElement(tag);
    el.id = id;
    if (id === "patch-download" || id === "rom-language-picker" || id === "custom-hzmp-clear" || id === "patch-progress") {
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

  const doc = {
    documentElement: { lang },
    createElement: tag => new MockElement(tag),
  };
  return { root, doc, byId };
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
      assert.match(byId["patch-result"].textContent, /SHA-256 verified \(German\)/);
      const deUrl = byId["patch-download"].href;
      assert.deepEqual(Buffer.from(await createdBlobs.get(deUrl).arrayBuffer()), Buffer.from(deRomBytes));

      // Custom HZMP1 mode on Web Patcher: auto-detects DE even when EN radio was selected.
      deRadio.checked = false;
      enRadio.checked = true;
      enRadio.handlers.change();
      assert.equal(ctrl.getSelectedLang(), "en");

      byId["custom-hzmp-file"].files = [new File([customDePatchBytes], "custom-de.hzmp")];
      await byId["custom-hzmp-file"].handlers.change();
      assert.equal(byId["custom-hzmp-clear"].hidden, false);
      assert.equal(byId["custom-hzmp-status"].dataset.state, "ok");

      await byId["assemble"].handlers.click();
      assert.equal(byId["patch-download"].hidden, false);
      assert.equal(byId["patch-download"].download, deRomName, "Custom DE patch sets official -de.gba filename");
      assert.match(byId["patch-result"].textContent, /SHA-256 verified \(German\)/);
      assert.deepEqual(
        Buffer.from(await createdBlobs.get(byId["patch-download"].href).arrayBuffer()),
        Buffer.from(deRomBytes),
      );
    }

    // 2. DE page (patcher-de.html): defaults to DE when available, falls back to EN when single-language.
    {
      const { root, doc, byId } = createWebPatcherDom("de");
      const fetchCalls = [];
      const fetcher = async url => {
        fetchCalls.push(url);
        if (url === dualHostedPatches.de.url) return new Response(dePatchBytes);
        if (url === dualHostedPatches.en.url) return new Response(enPatchBytes);
        throw new Error(`Unexpected fetch URL: ${url}`);
      };

      const ctrl = hosted.startPatcher(root, {
        doc,
        pins: fixturePins,
        patches: dualHostedPatches,
        fetcher,
      });

      assert.equal(byId["rom-language-picker"].hidden, false);
      assert.equal(ctrl.getSelectedLang(), "de", "patcher-de.html must default to 'de' when configured");
      assert.equal(fetchCalls.length, 0);
      assert.equal(byId["hosted-patch-link"].textContent, dePatchName);
      assert.equal(byId["hosted-patch-size"].textContent, `${dePatchBytes.length.toLocaleString("de-DE")} Byte`);
      assert.equal(byId["output-rom-filename"].textContent, deRomName);

      for (const [i, pin] of fixturePins.sources.entries()) {
        const { slot } = ctrl.roms.get(pin.id);
        slot.input.files = [new File([retailSources[i]], `${pin.id}.${pin.platform}`)];
        await slot.input.handlers.change();
      }
      await byId["assemble"].handlers.click();
      assert.deepEqual(fetchCalls, [dualHostedPatches.de.url], "Must fetch ONLY DE patch on DE page");
      assert.equal(byId["patch-download"].download, deRomName);
      assert.match(byId["patch-result"].textContent, /SHA-256 bestätigt \(Deutsch\)/);
    }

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
    addEventListener(event, handler) {
      this.handlers[event] = handler;
    }
    focus() {
      this._focused = true;
    }
    append() {}
    removeAttribute(name) {
      if (name === "href") delete this.href;
    }
    setAttribute() {}
  }

  const page = new OfflineEl();
  const radios = ["hzmp", "bps"].map(value => Object.assign(new OfflineEl(), { value }));
  const doc = {
    querySelector: selector => page.querySelector(selector),
    querySelectorAll: selector => (selector === 'input[name="mode"]' ? radios : []),
    createElement: () => new OfflineEl(),
  };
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
  switchLanguage(lang) { language.value = lang; language.handlers.change(); },
  choosePatch(file) { patchInput.files = [file]; return patchInput.handlers.change(); },
};
`;

  runInNewContext(bootstrap, sandbox);
  const ctx = sandbox.__offlineTest;

  // Verify all 4 retail dumps once.
  for (const [i, pin] of fixturePins.sources.entries()) {
    await ctx.roms.get(pin.id).check(new File([retailSources[i]], `${pin.id}.${pin.platform}`));
  }
  assert.equal(ctx.assemble.disabled, false);

  // 1. Embedded official EN patch builds EN ROM and re-translates on EN <-> DE toggle.
  await ctx.assemble.handlers.click();
  assert.equal(ctx.download.hidden, false);
  assert.equal(ctx.download.download, enRomName);
  assert.equal(ctx.result.dataset.state, "ok");
  assert.match(ctx.result.textContent, /Verified · beta-3\.2\.0 \(English\) SHA-256 matches/);
  assert.deepEqual(Buffer.from(await blobs.get(ctx.download.href).arrayBuffer()), Buffer.from(enRomBytes));

  ctx.switchLanguage("de");
  assert.match(ctx.result.textContent, /Geprüft · SHA-256 für beta-3\.2\.0 \(Englisch\) stimmt überein/);
  ctx.switchLanguage("en");
  assert.match(ctx.result.textContent, /Verified · beta-3\.2\.0 \(English\) SHA-256 matches/);

  // 2. Dropping official DE .hzmp (without even checking Custom HZMP) matches DE official pin!
  await ctx.choosePatch(new File([dePatchBytes], dePatchName));
  assert.equal(ctx.customPatch.checked, false);
  await ctx.assemble.handlers.click();
  assert.equal(ctx.download.hidden, false);
  assert.equal(ctx.download.download, deRomName);
  assert.match(ctx.result.textContent, /Verified · beta-3\.2\.0 \(German\) SHA-256 matches/);
  assert.deepEqual(Buffer.from(await blobs.get(ctx.download.href).arrayBuffer()), Buffer.from(deRomBytes));

  ctx.switchLanguage("de");
  assert.match(ctx.result.textContent, /Geprüft · SHA-256 für beta-3\.2\.0 \(Deutsch\) stimmt überein/);

  // 3. Custom HZMP mode auto-detects DE target SHA-256 (even with custom manifest filename) and sets -de.gba!
  ctx.customPatch.checked = true;
  ctx.customPatch.handlers.change();
  await ctx.choosePatch(new File([customDePatchBytes], "my-custom-de.hzmp"));
  await ctx.assemble.handlers.click();
  assert.equal(ctx.download.hidden, false);
  assert.equal(ctx.download.download, deRomName);
  assert.match(ctx.result.textContent, /Geprüft · SHA-256 für beta-3\.2\.0 \(Deutsch\) stimmt überein/);
  assert.deepEqual(Buffer.from(await blobs.get(ctx.download.href).arrayBuffer()), Buffer.from(deRomBytes));
  ctx.switchLanguage("en");
  assert.match(ctx.result.textContent, /Verified · beta-3\.2\.0 \(German\) SHA-256 matches/);

  // 4. Custom HZMP mode auto-detects EN target SHA-256 and sets -en.gba!
  await ctx.choosePatch(new File([enPatchBytes], "repacked-en.hzmp"));
  await ctx.assemble.handlers.click();
  assert.equal(ctx.download.hidden, false);
  assert.equal(ctx.download.download, enRomName);
  assert.match(ctx.result.textContent, /Verified · beta-3\.2\.0 \(English\) SHA-256 matches/);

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
}

await testWebPatcherDualLanguageFlow();
await testOfflinePatcherDualLanguageAutoDetect();
console.log("patcher/test_patcher.mjs: all dual-language web & offline DOM tests passed.");
