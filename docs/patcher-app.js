// Release pins mirror config/multirom-inputs.json and config/release-beta-3.4.2.json.
export const PINS = {
  "release_version": "beta-3.4.2",
  "target_rom_sha256": "ddb14cb45bb7b79818fa027c7ff5b6a2393ce2dae2dfa07ea6bb0a52de157f7b",
  "target_rom_size_bytes": 33554432,
  "sources": [
    {
      "id": "emerald",
      "title": "Pokémon Emerald (US, Rev 0)",
      "platform": "gba",
      "game_code": "BPEE",
      "revision": 0,
      "size_bytes": 16777216,
      "sha1": "f3ae088181bf583e55daf962a92bb46f4f1d07b7"
    },
    {
      "id": "firered",
      "title": "Pokémon FireRed (US, Rev 0)",
      "platform": "gba",
      "game_code": "BPRE",
      "revision": 0,
      "size_bytes": 16777216,
      "sha1": "41cb23d8dccc8ebd7c649cd8fbb58eeace6e2fdc"
    },
    {
      "id": "heartgold",
      "title": "Pokémon HeartGold (US, Rev 0)",
      "platform": "nds",
      "game_code": "IPKE",
      "revision": 0,
      "size_bytes": 134217728,
      "sha1": "30793e274fb4c7ba070ae226edbdfe355504b1f5",
      "alt_sha1s": [
        "4fcded0e2713dc03929845de631d0932ea2b5a37"
      ]
    },
    {
      "id": "platinum",
      "title": "Pokémon Platinum (US, Rev 0)",
      "platform": "nds",
      "game_code": "CPUE",
      "revision": 0,
      "size_bytes": 134217728,
      "sha1": "c5072bf51a5ecc51ade99d3506c023f5bac3eeb3",
      "alt_sha1s": [
        "ce81046eda7d232513069519cb2085349896dec7"
      ]
    }
  ]
};
export const OUTPUT_FILENAME = "pokemon-horizon-world-champion-beta-3.4.2-en.gba";
export const HOSTED_HZMP_PATCH = {
  "url": "./patches/pokemon-horizon-world-champion-beta-3.4.2-en.hzmp",
  "filename": "pokemon-horizon-world-champion-beta-3.4.2-en.hzmp",
  "size_bytes": 9841865,
  "sha256": "cc6960b3c77751a7f20d6ea400c22fffc959bd66896d2b5fcc90315ef4190988",
};
export const HOSTED_HZMP_PATCHES = {
  "en": {
    "lang": "en",
    "label_en": "English ROM",
    "label_de": "Englische ROM",
    "rom_filename": "pokemon-horizon-world-champion-beta-3.4.2-en.gba",
    "target_rom_sha256": "ddb14cb45bb7b79818fa027c7ff5b6a2393ce2dae2dfa07ea6bb0a52de157f7b",
    "target_rom_size_bytes": 33554432,
    "url": "./patches/pokemon-horizon-world-champion-beta-3.4.2-en.hzmp",
    "filename": "pokemon-horizon-world-champion-beta-3.4.2-en.hzmp",
    "size_bytes": 9841865,
    "sha256": "cc6960b3c77751a7f20d6ea400c22fffc959bd66896d2b5fcc90315ef4190988",
  },
  "de": {
    "lang": "de",
    "label_en": "German ROM",
    "label_de": "Deutsche ROM",
    "rom_filename": "pokemon-horizon-world-champion-beta-3.4.2-de.gba",
    "target_rom_sha256": "255d49234d92411f60d324a23dd75e182a4e4d726b8d7c823b8d7c400330974a",
    "target_rom_size_bytes": 33554432,
    "url": "./patches/pokemon-horizon-world-champion-beta-3.4.2-de.hzmp",
    "filename": "pokemon-horizon-world-champion-beta-3.4.2-de.hzmp",
    "size_bytes": 10316316,
    "sha256": "c59ef49ef84b3e6724f35222c836f073be00634388d55472b6b3f3138eb6589d",
  },
};

// HZMP1 and BPS1 decoding follows the release's standalone patcher.
const maxTarget = 32 * 2 ** 20;
const MAX_PATCH_BYTES = 64 * 2 ** 20;
const uint32 = 0xffffffff;
const utf8 = new TextDecoder("utf-8", {fatal: true, ignoreBOM: true});
const encoder = new TextEncoder();
const headerOffsets = {gba: [0xac, 0xbc], nds: [0x0c, 0x1e]};
const crcTable = Uint32Array.from({length: 256}, (_, value) => {
  for (let bit = 0; bit < 8; bit++) {
    value = (value >>> 1) ^ ((value & 1) ? 0xedb88320 : 0);
  }
  return value;
});

function require(condition, message, code, pin) {
  if (!condition) throw Object.assign(new Error(message), {code, pin});
}

function checkPatchSize(size) {
  require(size <= MAX_PATCH_BYTES, "Patch exceeds the 64 MiB stored size limit.", "patchSize");
}

function crc32(bytes) {
  let crc = uint32;
  for (let i = 0; i < bytes.length; i++) crc = (crc >>> 8) ^ crcTable[(crc ^ bytes[i]) & 255];
  return (crc ^ uint32) >>> 0;
}

function hex(bytes) {
  return Array.from(bytes, byte => byte.toString(16).padStart(2, "0")).join("");
}

async function digest(algorithm, bytes) {
  require(globalThis.crypto?.subtle, "Open this file in a browser with local Web Crypto support.", "crypto");
  return hex(new Uint8Array(await globalThis.crypto.subtle.digest(algorithm, bytes)));
}

function view(bytes) {
  return new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength);
}

function hasMagic(bytes, magic) {
  return bytes.length >= magic.length && [...magic].every((char, index) => bytes[index] === char.charCodeAt(0));
}

function keys(value, fields) {
  return value !== null && typeof value === "object" && !Array.isArray(value) &&
    Object.keys(value).length === fields.length && fields.every(field => Object.hasOwn(value, field));
}

function canonical(value) {
  if (Array.isArray(value)) return "[" + value.map(canonical).join(",") + "]";
  if (value !== null && typeof value === "object") {
    return "{" + Object.keys(value).sort().map(key => JSON.stringify(key) + ":" + canonical(value[key])).join(",") + "}";
  }
  return JSON.stringify(value);
}

function uint(value, max) {
  return Number.isInteger(value) && value >= 0 && value <= max;
}

function hexPin(value, length) {
  return typeof value === "string" && value.length === length && !/[^0-9a-f]/.test(value);
}

function text(value) {
  return typeof value === "string" && /[^ ]/.test(value) && !/[\x00-\x1f\x7f\ud800-\udfff]/u.test(value);
}

function validateHzmpManifest(manifest) {
  require(keys(manifest, ["format", "release_version", "custom_inputs", "sources", "target"]),
    "Invalid HZMP1 manifest fields");
  require(manifest.format === "HZMP1" && text(manifest.release_version) &&
    typeof manifest.custom_inputs === "boolean", "Invalid HZMP1 manifest version or custom-input flag");
  const {sources, target} = manifest;
  require(Array.isArray(sources) && sources.length >= 1 && sources.length <= 256, "Invalid HZMP1 source count");
  for (const source of sources) {
    require(keys(source, ["id", "title", "platform", "game_code", "revision", "size_bytes", "sha1", "sha256", "crc32"]),
      "Invalid HZMP1 source fields");
    require(typeof source.id === "string" && /^[a-z0-9]/.test(source.id) && !/[^a-z0-9_-]/.test(source.id) &&
      text(source.title) && ["gba", "nds"].includes(source.platform), "Invalid HZMP1 source metadata");
    require(typeof source.game_code === "string" && source.game_code.length === 4 && !/[^A-Z0-9]/.test(source.game_code) &&
      uint(source.revision, 255) && uint(source.size_bytes, uint32), "Invalid HZMP1 cartridge metadata");
    require(hexPin(source.sha1, 40) && hexPin(source.sha256, 64) && uint(source.crc32, uint32),
      "Invalid HZMP1 source checksums");
  }
  require(new Set(sources.map(source => source.id)).size === sources.length, "Duplicate HZMP1 source ID");
  require(keys(target, ["filename", "size_bytes", "sha256", "crc32"]) && text(target.filename) &&
    ![".", ".."].includes(target.filename) && !/[\\/:\x00-\x1f]/.test(target.filename) &&
    uint(target.size_bytes, maxTarget) && hexPin(target.sha256, 64) && uint(target.crc32, uint32),
    "Invalid HZMP1 target metadata");
}

async function readHzmp(patch) {
  checkPatchSize(patch.length);
  require(patch.length >= 52, "Truncated HZMP1 container");
  require(hasMagic(patch, "HZMP1\0"), "Invalid HZMP1 magic");
  const header = view(patch);
  const flags = header.getUint16(6, true);
  const compression = flags >>> 8;
  require((flags & 255) === 1 && compression <= 1, "Unsupported HZMP1 version or compression");
  const manifestSize = header.getUint32(8, true);
  require(manifestSize >= 1 && manifestSize <= 2 ** 20, "Invalid HZMP1 manifest length");
  const end = patch.length - 36;
  const manifestEnd = 12 + manifestSize;
  const payloadStart = manifestEnd + 4;
  require(payloadStart <= end, "Truncated HZMP1 manifest or payload length");
  require(payloadStart + header.getUint32(manifestEnd, true) === end,
    "HZMP1 payload length mismatch (truncated or trailing data)");
  require(crc32(patch.subarray(0, end)) === header.getUint32(end, true), "Patch CRC32 mismatch");
  require(await digest("SHA-256", patch.subarray(0, -32)) === hex(patch.subarray(-32)), "Patch SHA-256 mismatch");
  const manifestText = utf8.decode(patch.subarray(12, manifestEnd));
  const manifest = JSON.parse(manifestText);
  validateHzmpManifest(manifest);
  const canonicalBytes = encoder.encode(canonical(manifest));
  require(canonicalBytes.length === manifestSize &&
    canonicalBytes.every((byte, index) => byte === patch[12 + index]), "Noncanonical HZMP1 manifest");
  return {manifest, compression, payload: patch.subarray(payloadStart, end)};
}

async function inflate(payload, limit) {
  require(typeof DecompressionStream === "function", "Update your browser to open compressed HZMP1 bundles.", "decompression");
  const stream = new Blob([payload]).stream().pipeThrough(new DecompressionStream("deflate"));
  const reader = stream.getReader();
  const chunks = [];
  let size = 0;
  try {
    while (true) {
      const {done, value} = await reader.read();
      if (done) break;
      size += value.length;
      if (size > limit) {
        await reader.cancel();
        throw new Error("HZMP1 action stream exceeds its size limit");
      }
      chunks.push(value);
    }
  } catch (error) {
    if (resourceFailure(error)) throw error;
    throw new Error("Invalid HZMP1 zlib stream: " + error.message);
  } finally {
    reader.releaseLock();
  }
  const result = new Uint8Array(size);
  let offset = 0;
  for (const chunk of chunks) {
    result.set(chunk, offset);
    offset += chunk.length;
  }
  return result;
}

function hzmpInteger(bytes, cursor) {
  let value = 0;
  for (let shift = 0; shift <= 28; shift += 7) {
    require(cursor.position < bytes.length, "Truncated HZMP1 integer");
    const byte = bytes[cursor.position++];
    value += (byte & 127) * 2 ** shift;
    if (byte < 128) {
      if (value <= uint32 && (shift === 0 || byte !== 0)) return value;
      break;
    }
  }
  throw new Error("Invalid or noncanonical HZMP1 integer");
}

function repeatOutput(output, pos, distance, length) {
  const seed = Math.min(distance, length);
  output.copyWithin(pos, pos - distance, pos - distance + seed);
  for (let written = seed; written < length;) {
    const count = Math.min(written, length - written);
    output.copyWithin(pos + written, pos, pos + count);
    written += count;
  }
}

function checkRomSize(size, pin) {
  require(size === pin.size_bytes, pin.title + " — wrong size. Expected " + pin.size_bytes + " bytes.", "romSize", pin);
}

function checkRomHeader(bytes, pin) {
  const prefix = pin.title + " — ";
  const [codeOffset, revisionOffset] = headerOffsets[pin.platform];
  require(hasMagic(bytes.subarray(codeOffset, codeOffset + 4), pin.game_code),
    prefix + "wrong game code. Expected " + pin.game_code + ".", "romCode", pin);
  require(bytes[revisionOffset] === pin.revision, prefix + "wrong revision. Expected " + pin.revision + ".", "romRevision", pin);
}

const NDS_DSI_SIGNATURE_RANGES = [[0x033c, 0x0350], [0x0378, 0x03a0], [0x0f80, 0x1000]];

function validateRetailRom(bytes, pin) {
  return verifyRetailBytes(bytes, pin, false);
}

async function verifyRetailBytes(bytes, pin, owned, current = () => true) {
  checkZip(bytes);
  checkRomSize(bytes.length, pin);
  checkRomHeader(bytes, pin);
  const actual = await digest("SHA-1", bytes);
  if (!current() || actual === pin.sha1) return bytes;
  if (pin.platform === "nds" && pin.alt_sha1s?.includes(actual)) {
    // File.arrayBuffer() is private. Never modify a caller's Uint8Array or Buffer.
    if (!owned) bytes = new Uint8Array(bytes);
    for (const [start, end] of NDS_DSI_SIGNATURE_RANGES) bytes.fill(0, start, end);
    if (await digest("SHA-1", bytes) === pin.sha1) return bytes;
  }
  require(false, pin.title + " — retail SHA-1 mismatch.", "romSha1", pin);
}

function normalizeTargetEntry(entry, fallbackFilename) {
  return {
    lang: entry.lang ?? "en",
    label_en: entry.label_en ?? (entry.lang === "de" ? "German ROM" : "English ROM"),
    label_de: entry.label_de ?? (entry.lang === "de" ? "Deutsche ROM" : "Englische ROM"),
    rom_filename: entry.rom_filename ?? entry.filename ?? fallbackFilename,
    sha256: entry.target_rom_sha256 ?? entry.sha256,
    size_bytes: entry.target_rom_size_bytes ?? entry.size_bytes,
  };
}

function officialTargets(pins, filename, patches = null) {
  const enFallback = {
    lang: "en",
    label_en: "English ROM",
    label_de: "Englische ROM",
    rom_filename: filename,
    sha256: pins.target_rom_sha256,
    size_bytes: pins.target_rom_size_bytes,
  };
  const sourceMap = (patches && typeof patches === "object" && Object.keys(patches).length > 0)
    ? patches
    : (pins?.languages && typeof pins.languages === "object" && Object.keys(pins.languages).length > 0)
      ? pins.languages
      : null;
  if (!sourceMap) return [enFallback];
  const list = [];
  for (const [lang, raw] of Object.entries(sourceMap)) {
    const entry = normalizeTargetEntry({...raw, lang: raw.lang ?? lang}, filename);
    if (entry.lang === "en" &&
        (pins.target_rom_sha256 !== entry.sha256 || pins.target_rom_size_bytes !== entry.size_bytes)) {
      list.push(enFallback);
    } else {
      list.push(entry);
    }
  }
  return list.length ? list : [enFallback];
}

function romLanguageName(target, de) {
  const lang = target?.lang ?? "en";
  if (lang === "de") return de ? "Deutsch" : "German";
  if (lang === "en") return de ? "Englisch" : "English";
  return de ? (target?.label_de ?? lang.toUpperCase()) : (target?.label_en ?? lang.toUpperCase());
}

function verifyOfficialHzmp(manifest, pins, filename, targets = null, allowFilenameFallback = false) {
  require(!manifest.custom_inputs, "This HZMP1 bundle uses custom test inputs. Select an official retail bundle.");
  require(manifest.release_version === pins.release_version && manifest.sources.length === pins.sources.length,
    "This bundle is for a different Horizon release or input set.");
  for (const [slot, pin] of pins.sources.entries()) {
    require(["id", "platform", "game_code", "revision", "size_bytes", "sha1"]
      .every(field => manifest.sources[slot][field] === pin[field]), "Bundle input pin mismatch for " + pin.title + ".");
  }
  const candidates = targets ?? officialTargets(pins, filename);
  const exact = candidates.find(entry =>
    manifest.target.filename === entry.rom_filename &&
    manifest.target.sha256 === entry.sha256 &&
    manifest.target.size_bytes === entry.size_bytes);
  const matched = exact ?? (allowFilenameFallback
    ? candidates.find(entry =>
        manifest.target.sha256 === entry.sha256 &&
        manifest.target.size_bytes === entry.size_bytes)
    : null);
  require(matched, "The bundle target differs from the " + pins.release_version + " release pins.", "target");
  return matched;
}

// Both passes use the same decoder. Validate every operand before opening
// any cartridge, then replay from the original stream after extraction.
function walkActions(actions, manifest, ranges, output) {
  const cursor = {position: 0};
  const next = () => hzmpInteger(actions, cursor);
  let copies = 0;
  let pos = 0;
  while (cursor.position < actions.length) {
    const opcode = actions[cursor.position++];
    require(opcode <= 2, "Unknown HZMP1 opcode");
    const param = opcode === 0 ? 0 : next();
    const offset = opcode === 1 ? next() : 0;
    const length = next();
    require(length >= 1 && length <= manifest.target.size_bytes - pos, "HZMP1 action length is zero or exceeds target size");
    if (opcode === 0) {
      require(cursor.position + length <= actions.length, "Truncated HZMP1 TargetInsert data");
      if (output) output.set(actions.subarray(cursor.position, cursor.position + length), pos);
      cursor.position += length;
    } else if (opcode === 1) {
      require(param < manifest.sources.length && offset + length <= manifest.sources[param].size_bytes,
        "HZMP1 SourceCopy exceeds source bounds");
      if (output) {
        const {bytes, spans} = ranges[param];
        // Last span starting at or before offset contains the whole copy.
        let lo = 0, hi = spans.length;
        while (lo + 1 < hi) {
          const mid = (lo + hi) >>> 1;
          if (spans[mid].start <= offset) lo = mid;
          else hi = mid;
        }
        const start = spans[lo].packed + offset - spans[lo].start;
        output.set(bytes.subarray(start, start + length), pos);
      } else {
        require(++copies <= 1000000, "Too many source ranges.", "resource");
        ranges[param].spans.push({start: offset, end: offset + length});
      }
    } else {
      require(param >= 1 && param <= pos, "HZMP1 TargetCopy distance is outside reconstructed output");
      if (output) repeatOutput(output, pos, param, length);
    }
    pos += length;
  }
  require(pos === manifest.target.size_bytes, "HZMP1 target size mismatch");
}

function packRanges(store) {
  const {spans} = store;
  spans.sort((a, b) => a.start - b.start);
  let count = 0, size = 0;
  for (const span of spans) {
    const previous = spans[count - 1];
    if (previous && span.start <= previous.end) {
      size += Math.max(0, span.end - previous.end);
      previous.end = Math.max(previous.end, span.end);
    } else {
      span.packed = size;
      size += span.end - span.start;
      spans[count++] = span;
    }
  }
  spans.length = count;
  store.bytes = new Uint8Array(size);
}

// Only this call holds the full File buffer. No subarray escapes to the store.
async function extractSource(input, pin, retail, store) {
  const owned = !(input instanceof Uint8Array);
  if (owned) checkRomSize(input.size, pin);
  let source = owned ? await fileBytes(input) : input;
  require(source.length === pin.size_bytes, pin.id + ": size mismatch");
  if (retail) {
    source = await verifyRetailBytes(source, retail, owned);
  } else {
    require(await digest("SHA-1", source) === pin.sha1, pin.id + ": SHA-1 mismatch");
  }
  require(await digest("SHA-256", source) === pin.sha256, pin.id + ": SHA-256 mismatch");
  require(crc32(source) === pin.crc32, pin.id + ": CRC32 mismatch");
  for (const span of store.spans) {
    store.bytes.set(source.subarray(span.start, span.end), span.packed);
  }
}

async function applyHzmp(sources, patch, official = null) {
  const {manifest, compression, payload} = await readHzmp(patch);
  const matched = official
    ? verifyOfficialHzmp(manifest, official.pins, official.filename,
        official.targets ?? null, Boolean(official.allowFilenameFallback))
    : null;
  require(sources.length === manifest.sources.length, "HZMP1 source count mismatch");
  const {target} = manifest;
  const limit = 9 * target.size_bytes;
  const actions = compression ? await inflate(payload, limit) : payload;
  require(actions.length <= limit, "HZMP1 action stream exceeds its size limit");
  const stores = manifest.sources.map(() => ({spans: []}));
  walkActions(actions, manifest, stores, null);
  stores.forEach(packRanges);
  for (const [slot, pin] of manifest.sources.entries()) {
    await extractSource(sources[slot], pin, official?.pins.sources[slot], stores[slot]);
  }
  const output = new Uint8Array(target.size_bytes);
  walkActions(actions, manifest, stores, output);
  require(crc32(output) === target.crc32, "Target CRC32 mismatch");
  const actualSha256 = await digest("SHA-256", output);
  require(actualSha256 === target.sha256, "Target SHA-256 mismatch", "target");
  if (matched) {
    require(output.length === matched.size_bytes && actualSha256 === matched.sha256,
      "Target SHA-256 mismatch", "target");
    official.onMatch?.(matched);
  }
  return output;
}

function bpsInteger(bytes, cursor, end) {
  let value = 0n;
  for (let shift = 0n; shift < 64n; shift += 7n) {
    require(cursor.position < end, "Truncated BPS integer");
    const byte = bytes[cursor.position++];
    value += BigInt(byte & 127) << shift;
    if (byte & 128) {
      if (value <= 0xffffffffffffffffn) return value;
      break;
    }
    value += 1n << (shift + 7n);
  }
  throw new Error("BPS integer exceeds the unsigned 64-bit range");
}

function applyBps(source, patch) {
  checkPatchSize(patch.length);
  require(hasMagic(patch, "BPS1"), "Invalid BPS1 magic");
  const end = patch.length - 12;
  require(end >= 7, "Truncated BPS header or checksum trailer");
  const trailer = view(patch);
  require(crc32(patch.subarray(0, -4)) === trailer.getUint32(end + 8, true), "Patch CRC32 mismatch");
  const cursor = {position: 4};
  const next = () => bpsInteger(patch, cursor, end);
  const sourceSize = next();
  const targetSize = next();
  const metadataSize = next();
  require(sourceSize === BigInt(source.length), "BPS source size mismatch");
  require(targetSize <= BigInt(maxTarget), "BPS target exceeds the 32 MiB ROM limit");
  require(metadataSize <= BigInt(end - cursor.position), "Truncated BPS metadata");
  cursor.position += Number(metadataSize);
  require(crc32(source) === trailer.getUint32(end, true), "BPS source CRC32 mismatch");

  const output = new Uint8Array(Number(targetSize));
  let pos = 0;
  let sourceRelative = 0n;
  let targetRelative = 0n;
  while (cursor.position < end) {
    const action = next();
    const count = (action >> 2n) + 1n;
    require(count <= BigInt(output.length - pos), "BPS action exceeds target size");
    const length = Number(count);
    const opcode = Number(action & 3n);
    if (opcode === 0) {
      require(pos + length <= source.length, "BPS SourceRead exceeds source size");
      output.set(source.subarray(pos, pos + length), pos);
    } else if (opcode === 1) {
      require(cursor.position + length <= end, "Truncated BPS TargetRead data");
      output.set(patch.subarray(cursor.position, cursor.position + length), pos);
      cursor.position += length;
    } else {
      const offset = next();
      const relative = (offset >> 1n) * ((offset & 1n) ? -1n : 1n);
      if (opcode === 2) {
        sourceRelative += relative;
        require(sourceRelative >= 0n && sourceRelative + count <= sourceSize, "BPS SourceCopy exceeds source bounds");
        const start = Number(sourceRelative);
        output.set(source.subarray(start, start + length), pos);
        sourceRelative += count;
      } else {
        targetRelative += relative;
        require(targetRelative >= 0n && targetRelative < BigInt(pos), "BPS TargetCopy starts outside reconstructed output");
        repeatOutput(output, pos, pos - Number(targetRelative), length);
        targetRelative += count;
      }
    }
    pos += length;
  }
  require(pos === output.length, "BPS target size mismatch");
  require(crc32(output) === trailer.getUint32(end + 4, true), "BPS target CRC32 mismatch");
  return output;
}

function resourceFailure(error) {
  return error instanceof RangeError || ["QuotaExceededError", "OutOfMemoryError"].includes(error?.name);
}

function patchDiagnostic(error, de) {
  const pin = error?.pin;
  const prefix = pin?.title ? pin.title + " — " : "";
  const code = resourceFailure(error) ? "resource" : error?.code;
  if (code === "romZip") {
    return de ? "Entpacke zuerst die ZIP-Datei. Wähle die .gba- oder .nds-Datei." :
      "Extract the ZIP first. Choose the .gba or .nds file.";
  }
  if (code === "romSize") {
    return pin
      ? (de ? `${prefix}Falsche Größe. Erwartet: ${pin.size_bytes / 2 ** 20} MiB.` :
          `${prefix}Wrong size. Expected ${pin.size_bytes / 2 ** 20} MiB.`)
      : (de ? "Falsche ROM-Größe." : "Wrong ROM size.");
  }
  if (code === "romCode") {
    return pin
      ? (de ? `${prefix}Falscher Spielcode. Erwartet: ${pin.game_code}.` :
          `${prefix}Wrong game code. Expected ${pin.game_code}.`)
      : (de ? "Falscher Spielcode." : "Wrong game code.");
  }
  if (code === "romRevision") {
    return pin
      ? (de ? `${prefix}Falsche Revision. Erwartet: Rev. ${pin.revision}.` :
          `${prefix}Wrong revision. Expected Rev ${pin.revision}.`)
      : (de ? "Falsche Revision." : "Wrong revision.");
  }
  if (code === "romSha1") {
    return de ? `${prefix}SHA-1 stimmt nicht mit dem Originalmodul überein. Wähle die Datei erneut.` :
      `${prefix}SHA-1 does not match the original cartridge. Select the file again.`;
  }
  const messages = {
    resource: ["Insufficient memory or browser resources. Close other tabs and retry.",
      "Nicht genug Speicher oder Browserressourcen. Schließe andere Tabs und versuche es erneut."],
    readError: ["Could not read the file. Select it again.", "Lesefehler. Wähle die Datei erneut."],
    transport: ["Patch download interrupted. Check your connection and retry.",
      "Patch-Download unterbrochen. Prüfe deine Verbindung und versuche es erneut."],
    patchSize: ["Patch exceeds the 64 MiB stored size limit.", "Der Patch ist größer als 64 MiB."],
    oversized: ["The download exceeds the official patch size.", "Der Download ist größer als der offizielle Patch."],
    patchHash: ["Official bundle SHA-256 mismatch.", "Die SHA-256-Prüfsumme des offiziellen Pakets stimmt nicht."],
    crypto: ["Web Crypto is unavailable in this browser.", "Web Crypto ist in diesem Browser nicht verfügbar."],
  };
  return messages[code]?.[de ? 1 : 0];
}

async function fileBytes(file, end, start = 0) {
  try {
    return new Uint8Array(await (end === undefined && !start ? file : file.slice(start, end)).arrayBuffer());
  } catch (error) {
    if (resourceFailure(error)) throw error;
    require(false, "Could not read the file.", "readError");
  }
}

async function verifyOfficialPatch(patch, specOrPatches = HOSTED_HZMP_PATCH) {
  checkPatchSize(patch.length);
  require(hasMagic(patch, "HZMP1\0"), "Official bundle SHA-256 mismatch.", "patchHash");
  const actual = await digest("SHA-256", patch);
  const specs = typeof specOrPatches?.sha256 === "string"
    ? [specOrPatches]
    : Object.values(specOrPatches ?? {});
  const matched = specs.find(spec => patch.length === spec.size_bytes && actual === spec.sha256);
  require(matched, "Official bundle SHA-256 mismatch.", "patchHash");
  return matched;
}

async function knownPatchTarget(file, specs) {
  const candidates = Object.values(specs).filter(spec => spec.size_bytes === file.size);
  if (!candidates.length) return null;
  try {
    return await verifyOfficialPatch(await fileBytes(file), candidates);
  } catch (error) {
    if (error.code === "patchHash") return null;
    throw error;
  }
}

async function applyOfficial(mode, sources, patch, pins, filename, options = {}) {
  let nextOptions = options;
  if (mode === "hzmp") {
    const matchedPatch = await verifyOfficialPatch(patch, options.spec ?? options.patches ?? HOSTED_HZMP_PATCH);
    if (matchedPatch?.target_rom_sha256) {
      const lang = matchedPatch.lang ?? "en";
      nextOptions = {...options, patches: {[lang]: matchedPatch}, allowFilenameFallback: false};
    }
  }
  return applyCustom(mode, sources, patch, pins, filename, nextOptions);
}

// Custom bundles still have to reproduce the pinned release from verified retail inputs.
async function applyCustom(mode, sources, patch, pins, filename, options = {}) {
  require(mode === "hzmp" || mode === "bps", "Unknown patch format");
  // Switching to BPS can hide a still-running NDS picker.
  await pendingValidation;
  const targets = officialTargets(pins, filename, options.patches);
  if (mode === "hzmp") {
    return applyHzmp(sources, patch, {
      pins,
      filename,
      targets,
      allowFilenameFallback: options.allowFilenameFallback ?? Boolean(options.patches),
      onMatch: options.onMatch,
    });
  }
  require(sources.length === 1, "Select an Emerald cartridge dump.");
  const input = sources[0];
  const source = input instanceof Uint8Array ? input : await readRomFile(input, pins.sources[0]);
  await validateRetailRom(source, pins.sources[0]);
  const output = applyBps(source, patch);
  const actualSha256 = await digest("SHA-256", output);
  const matched = targets.find(entry => output.length === entry.size_bytes && actualSha256 === entry.sha256);
  require(matched, "Patched ROM does not match the " + pins.release_version + " SHA-256.", "target");
  options.onMatch?.(matched);
  return output;
}


export {applyBps, applyHzmp, applyOfficial, applyCustom, patchDiagnostic, fileBytes, knownPatchTarget, checkPatchSize, validateRetailRom, officialTargets, romLanguageName};

const patchMagic = {hzmp: "HZMP1\0", bps: "BPS1"};

export async function checkPatchFile(file, mode) {
  const fileSize = file.size;
  checkPatchSize(fileSize);
  require(Object.hasOwn(patchMagic, mode), "Unknown patch format");
  if (mode === "hzmp") {
    require(fileSize >= 53, "Truncated HZMP1 container.", "patchFormat");
    const header = await fileBytes(file, 12);
    require(header.length === 12 && hasMagic(header, "HZMP1\0") && header[6] === 1 && header[7] <= 1,
      "Invalid HZMP1 header.", "patchFormat");
    const manifestSize = view(header).getUint32(8, true);
    const manifestEnd = 12 + manifestSize;
    const payloadStart = manifestEnd + 4;
    const end = fileSize - 36;
    require(manifestSize >= 1 && manifestSize <= 2 ** 20 && payloadStart <= end,
      "Invalid HZMP1 manifest length.", "patchFormat");
    const payloadLengthBytes = await fileBytes(file, payloadStart, manifestEnd);
    require(payloadLengthBytes.length === 4 && payloadStart + view(payloadLengthBytes).getUint32(0, true) === end,
      "HZMP1 payload length mismatch (truncated or trailing data).", "patchFormat");
    return;
  }
  const magic = patchMagic[mode];
  const header = await fileBytes(file, magic.length);
  require(hasMagic(header, magic), "Invalid patch signature.", "patchFormat");
}

function sourcesFor(mode, pins = PINS) {
  return mode === "hzmp" ? pins.sources : pins.sources.slice(0, 1);
}

export async function loadHostedHzmpPatch(fetcher = globalThis.fetch, spec = HOSTED_HZMP_PATCH) {
  require(typeof fetcher === "function", "Fetch API is unavailable.", "hostedPatchError");
  require(typeof spec.url === "string" && spec.url.startsWith("./patches/") && !spec.url.includes(".."),
    "Hosted patch URL must stay on the same origin.", "hostedPatchError");
  require(uint(spec.size_bytes, MAX_PATCH_BYTES), "Invalid patch size.", "patchSize");
  const patch = new Uint8Array(spec.size_bytes);
  let reader, used = 0;
  try {
    const response = await fetcher(spec.url);
    require(response?.ok && response.body?.getReader, "Cannot stream patch.", "transport");
    reader = response.body.getReader();
    const length = Number(response.headers?.get?.("content-length"));
    require(!Number.isFinite(length) || length <= patch.length, "Oversized patch response.", "oversized");
    while (true) {
      const {done, value} = await reader.read();
      if (done) break;
      require(value.byteLength <= patch.length - used, "Oversized patch response.", "oversized");
      patch.set(value, used);
      used += value.byteLength;
    }
    require(used === patch.length, "Incomplete patch response.", "transport");
  } catch (error) {
    reader?.cancel().catch(() => {});
    if (resourceFailure(error) || error.code === "oversized") throw error;
    require(false, "Could not download the official Multi-ROM patch.", "transport");
  } finally {
    reader?.releaseLock();
  }
  await verifyOfficialPatch(patch, spec);
  return patch;
}

export async function applyPatchFiles(mode, romFiles, patchFile, onAssemble = () => {}, options = {}) {
  const isRawPatch = patchFile instanceof Uint8Array;
  if (isRawPatch) {
    checkPatchSize(patchFile.length);
    require(Object.hasOwn(patchMagic, mode) && hasMagic(patchFile, patchMagic[mode]),
      "Invalid patch signature.", "patchFormat");
  } else {
    await checkPatchFile(patchFile, mode);
  }
  const activePins = options.pins ?? PINS;
  const pins = sourcesFor(mode, activePins);
  require(romFiles.length === pins.length, "Incorrect number of cartridge dumps");
  let patch;
  if (isRawPatch) {
    patch = patchFile;
  } else {
    checkPatchSize(patchFile.size);
    patch = await fileBytes(patchFile);
  }
  onAssemble();
  const targetFilename = options.spec?.rom_filename ?? options.filename ?? OUTPUT_FILENAME;
  const apply = options.custom ? applyCustom : applyOfficial;
  return apply(mode, romFiles, patch, activePins, targetFilename, options);
}

// Shared with the offline patcher. Keep selection diagnostics separate from the
// strict codec so malformed files can never be used for assembly.
function zipMessage(bytes, de = false) {
  if (bytes.length >= 4 && bytes[0] === 0x50 && bytes[1] === 0x4b &&
      [0x0304, 0x0506, 0x0708].includes(bytes[2] * 256 + bytes[3])) {
    return de ? "Entpacke zuerst die ZIP-Datei. Wähle die .gba- oder .nds-Datei." :
      "Extract the ZIP first. Choose the .gba or .nds file.";
  }
}

function checkZip(bytes) {
  const message = zipMessage(bytes);
  require(!message, message, "romZip");
}

async function readRomFile(file, pin, current = () => true) {
  const header = await fileBytes(file, 0xbd);
  if (!current()) return;
  checkZip(header);
  checkRomSize(file.size, pin);
  checkRomHeader(header, pin);
  return fileBytes(file);
}

async function validateRomFile(file, pin, current = () => true) {
  const bytes = await readRomFile(file, pin, current);
  if (!current()) return;
  await verifyRetailBytes(bytes, pin, true, current);
}

// One queue across slots, including diagnostics and hidden offline modes.
let pendingValidation = Promise.resolve();
function validateSelection(file, pin, de, current) {
  const task = pendingValidation.then(async () => {
    if (!current()) return;
    try {
      await validateRomFile(file, pin, current);
    } catch (error) {
      if (!current()) return;
      if (typeof error.code === "string" && error.code.startsWith("rom")) error.diagnostic = await diagnoseFile(file, pin, de, current);
      throw error;
    }
  });
  pendingValidation = task.catch(() => {});
  return task;
}

function dumpSpec(pin) {
  const size = pin.size_bytes / 2 ** 20;
  const lines = [pin.game_code + " · US Rev " + pin.revision + " · " + size + " MiB",
    (pin.alt_sha1s ? "NTR " : "") + "SHA-1 " + pin.sha1];
  for (const hash of pin.alt_sha1s ?? []) lines.push("DSi / No-Intro SHA-1 " + hash);
  return lines.join("\n");
}

function slotHint(bytes, pin, de) {
  for (const [platform, games] of [["gba", {BPEE: "Emerald", BPRE: "FireRed"}],
                                   ["nds", {IPKE: "HeartGold", CPUE: "Platinum"}]]) {
    const header = bytes.subarray(headerOffsets[platform][0]);
    for (const [code, title] of Object.entries(games)) {
      if (code !== pin.game_code && hasMagic(header, code)) {
        return de ? `${code} gehört in den Steckplatz für Pokémon ${title}.` :
          `${code} belongs in the Pokémon ${title} slot.`;
      }
    }
  }
}

function formatDiagnosis(bytes, pin, de, size, {sha1, crc}) {
  const [offset, rev] = headerOffsets[pin.platform];
  const raw = String.fromCharCode(...bytes.subarray(offset, offset + 4));
  const code = /^[ -~]{4}$/.test(raw) ? raw : "????";
  const revision = bytes[rev] ?? "?";
  const reasons = [];
  if (size < pin.size_bytes && pin.platform === "nds") {
    reasons.push(de ? "Zu klein. Lies das Modul erneut als vollständige, ungekürzte 128-MiB-Datei aus." :
      "Too small. Redump the full untrimmed 128 MiB image.");
  } else if (size < pin.size_bytes) {
    reasons.push(de ? "Zu klein. Möglicherweise gekürzt." : "Too small. Possibly trimmed.");
  }
  if (size > pin.size_bytes) reasons.push(de ? "Zu groß. Prüfe auf zusätzliche Daten oder einen Overdump." :
    "Too large. Check for extra data or an overdump.");
  if (code !== pin.game_code) {
    if (code.slice(0, 3) === pin.game_code.slice(0, 3)) {
      const region = ({D: "DE", P: "EU", J: "JP", F: "FR", I: "IT", S: "ES"})[code[3]] ?? code[3];
      reasons.push(de ? "Falsche Region (" + region + "). Verwende die US-Ausgabe." :
        "Wrong region (" + region + "). Use the US edition.");
    } else {
      reasons.push(de ? "Falsches Spiel oder unlesbarer Header. Prüfe Dateiformat und Steckplatz." :
        "Wrong game or unreadable header. Check the file format and slot.");
    }
  } else if (revision !== pin.revision) {
    reasons.push(de ? "Falsche Revision. Verwende Rev 0." : "Wrong revision. Use Rev 0.");
  }
  if (!reasons.length && ![pin.sha1, ...(pin.alt_sha1s ?? [])].includes(sha1)) {
    reasons.push(de ? "SHA-1 stimmt nicht. Das Abbild wurde geändert oder ist beschädigt. Lies das Modul erneut aus." :
      "SHA-1 mismatch. The dump may be modified or corrupt. Dump the cartridge again.");
  }
  return [...reasons, size + (de ? " Byte · " : " bytes · ") + code + " · Rev " + revision,
    "SHA-1 " + sha1, "CRC32 " + crc.toString(16).padStart(8, "0")].join("\n");
}

async function diagnoseRom(bytes, pin, de = false, current = () => true) {
  const hint = zipMessage(bytes, de) ?? slotHint(bytes, pin, de);
  if (hint) return hint;
  const sha1 = await digest("SHA-1", bytes);
  if (current()) return formatDiagnosis(bytes, pin, de, bytes.length, {sha1, crc: crc32(bytes)});
}

// Web Crypto takes a whole buffer. For an oversized selection, hash slices
// for the error report only. Patch verification always uses Web Crypto.
async function overdumpHashes(file, current) {
  const state = new Uint32Array([0x67452301, 0xefcdab89, 0x98badcfe, 0x10325476, 0xc3d2e1f0]);
  const words = new Uint32Array(80);
  const rotate = (n, bits) => (n << bits) | (n >>> (32 - bits));
  function compress(data) {
    for (let pos = 0; pos < data.byteLength; pos += 64) {
      for (let i = 0; i < 16; i++) words[i] = data.getUint32(pos + i * 4);
      for (let i = 16; i < 80; i++) {
        words[i] = rotate(words[i-3] ^ words[i-8] ^ words[i-14] ^ words[i-16], 1);
      }
      let [a, b, c, d, e] = state;
      for (let i = 0; i < 80; i++) {
        const f = i < 20 ? ((b & c) | (~b & d)) + 0x5a827999 :
          i < 40 ? (b ^ c ^ d) + 0x6ed9eba1 :
          i < 60 ? ((b & c) | (b & d) | (c & d)) + 0x8f1bbcdc : (b ^ c ^ d) + 0xca62c1d6;
        const next = (rotate(a, 5) + f + e + words[i]) >>> 0;
        e = d;
        d = c;
        c = rotate(b, 30);
        b = a;
        a = next;
      }
      state[0] += a;
      state[1] += b;
      state[2] += c;
      state[3] += d;
      state[4] += e;
    }
  }

  let crc = uint32;
  const step = 2 ** 20;
  for (let pos = 0; pos < file.size; pos += step) {
    const bytes = new Uint8Array(await file.slice(pos, pos + step).arrayBuffer());
    if (!current()) return;
    for (let i = 0; i < bytes.length; i++) crc = (crc >>> 8) ^ crcTable[(crc ^ bytes[i]) & 255];
    const end = bytes.length - bytes.length % 64;
    compress(view(bytes.subarray(0, end)));
    if (pos + step >= file.size) {
      const remaining = bytes.subarray(end);
      const tail = new Uint8Array(remaining.length < 56 ? 64 : 128);
      tail.set(remaining);
      tail[remaining.length] = 128;
      view(tail).setBigUint64(tail.length - 8, BigInt(file.size) * 8n);
      compress(view(tail));
    }
  }
  return {sha1: Array.from(state, n => n.toString(16).padStart(8, "0")).join(""), crc: (crc ^ uint32) >>> 0};
}

async function diagnoseFile(file, pin, de, current = () => true) {
  try {
    const header = await fileBytes(file, 0xbd);
    if (!current()) return;
    const hint = zipMessage(header, de) ?? slotHint(header, pin, de);
    if (hint) return hint;
    if (file.size > pin.size_bytes) {
      const hashes = await overdumpHashes(file, current);
      if (current()) return formatDiagnosis(header, pin, de, file.size, hashes);
    } else {
      const bytes = await fileBytes(file);
      if (current()) return await diagnoseRom(bytes, pin, de, current);
    }
  } catch (error) {
    return patchDiagnostic(error, de) ?? patchDiagnostic({code: "readError"}, de);
  }
}

// FLASH1M sectors rotate inside each 14-sector slot. Only the used portion
// of each chunk enters Emerald's folded little-endian word checksum.
const chunkSize = 3968;
const flashSize = 128 * 1024;
const regions = ["Johto", "Kanto", "Hoenn", "Sinnoh"];
const layouts = {
  horizon: [2544, 14144, 34144],
  emerald: [0xf2c, 0x3d88, 0x83d0],
};

function readSlot(flash, slot) {
  const chunks = [];
  let counter;
  let candidates = Object.keys(layouts);
  for (let i = 0; i < 14; i++) {
    const start = (14 * slot + i) * 4096;
    const sector = flash.subarray(start, start + 4096);
    const data = view(sector);
    const id = data.getUint16(4084, true);
    const generation = data.getUint32(4092, true);
    if (data.getUint32(4088, true) !== 0x08012025 || id > 13 || chunks[id] ||
        (counter !== undefined && generation !== counter) || generation % 2 !== slot) return damagedSlot(flash, slot);
    counter = generation;
    const block = id === 0 ? 0 : id < 5 ? 1 : 2;
    const index = id - [0, 1, 5][block];
    candidates = candidates.filter(name => {
      const size = Math.min(chunkSize, layouts[name][block] - index * chunkSize);
      let sum = 0;
      for (let pos = 0; pos < size; pos += 4) sum = (sum + data.getUint32(pos, true)) >>> 0;
      return ((sum + (sum >>> 16)) & 65535) === data.getUint16(4086, true);
    });
    if (!candidates.length) return damagedSlot(flash, slot);
    chunks[id] = sector.subarray(0, chunkSize);
  }
  const block = new Uint8Array(4 * chunkSize);
  for (let id = 1; id <= 4; id++) block.set(chunks[id], (id - 1) * chunkSize);
  return {counter, block, candidates, sb2: chunks[0].subarray(0, layouts.horizon[0])};
}

// Damaged sectors are never eligible for Continue. Use their signed footers
// only for a warning, and claim an order only for a consistent generation.
function damagedSlot(flash, slot) {
  const data = view(flash);
  const counters = new Set();
  for (let i = 0; i < 14; i++) {
    const footer = (14 * slot + i) * 4096 + 4084;
    if (data.getUint32(footer + 4, true) === 0x08012025 && data.getUint16(footer, true) < 14) {
      counters.add(data.getUint32(footer + 8, true));
    }
  }
  if (!counters.size) return null; // Empty or erased slot.
  const [counter] = counters;
  return {status: "invalid", counter: counters.size === 1 && counter % 2 === slot ? counter : undefined};
}

// Generated by gba_m182_verify.py --write-tables. Index by group and map number.
// A live entry holds [default layout, warp count, width, height, ...alternate layouts].
// A null entry is a retired map. The home region is independent of the current map.
const continueMaps = [
  [[1,6,30,30],[2,11,40,60],[3,7,40,20],[4,12,40,60],[5,9,40,20],[6,14,80,40],[7,10,80,40],[8,13,60,60,357],[9,4,40,80],[10,3,20,20],[11,4,20,20],[12,5,20,20],[13,6,20,20],[14,5,20,20],[15,7,20,20],[16,6,20,40],[17,0,20,20],[18,0,50,20],[19,1,80,22],[20,8,40,80],[21,1,40,80],[22,1,80,20],[23,0,60,20],[24,1,60,20],[25,1,40,63],[26,6,40,100],[27,5,40,140,392],[28,6,40,60],[29,3,100,20],[30,5,40,80],[31,3,40,80],[32,5,100,20],[33,1,60,20],[34,2,80,20],[35,2,40,140],[36,2,40,100],[37,1,80,20],[38,1,40,40],[39,1,140,20],[40,1,80,80],[41,1,80,40],[42,0,80,80],[43,0,80,80],[44,0,120,40],[45,0,80,40],[263,0,80,40,46],[47,1,60,40,319],[48,0,80,40],[49,0,80,40],[50,0,80,40],[274,0,80,80],[51,1,80,80],[52,2,80,80],[53,1,120,40],[412,2,80,40],[410,2,40,80],[411,2,80,40]],
  [[54,3,11,9],[55,1,9,8],[56,3,11,9],[57,1,9,8],[58,2,13,13,432]],
  [[59,2,10,9],[60,2,11,8],[61,3,14,9],[62,3,14,10],[63,2,11,8]],
  [[64,2,10,8],[61,3,14,9],[62,3,14,10],[65,2,18,28],[66,2,17,9],[67,2,10,9]],
  [[68,2,11,8],[69,26,17,19],[70,24,17,19],[64,2,10,8],[63,2,11,8],[71,4,14,9],[62,3,14,10]],
  [[63,2,11,8],[384,2,13,10],[385,0,5,8],[386,0,10,9],[61,3,14,9],[62,3,14,10],[59,2,10,9],[60,2,11,8]],
  [[384,2,13,10],[385,0,5,8],[387,0,13,9],[63,2,11,8],[61,3,14,9],[62,3,14,10],[76,2,17,8],[60,2,11,8],[59,2,10,9]],
  [[61,3,14,9],[62,3,14,10],[77,2,10,9],[78,2,10,9],[77,2,10,9],[78,2,10,9],[77,2,10,9]],
  [[60,2,11,8],[79,38,9,112],[59,2,10,9],[80,2,10,8],[61,3,14,9],[62,3,14,10],[63,2,11,8]],
  [[81,3,21,15],[82,1,17,15],[384,2,13,10],[385,0,5,8],[386,0,10,9],[80,2,10,8],[85,2,14,11],[86,3,20,9],[87,1,20,9],[88,4,24,15],[60,2,11,8],[61,3,14,9],[62,3,14,10],[63,2,11,8]],
  [[89,2,10,21],[90,2,12,9],[60,2,11,8],[91,2,22,11],[59,2,10,9],[61,3,14,9],[62,3,14,10],[63,2,11,8]],
  [[92,3,19,9],[93,2,19,9],[269,1,19,9],[94,2,11,20],[95,2,12,11],[61,3,14,9],[62,3,14,10],[63,2,11,8],[313,3,14,8],[314,1,14,8],[97,2,13,8],[98,2,11,9],[96,2,12,9],[294,3,14,9],[295,2,14,9],[296,1,14,9],[96,2,12,9]],
  [[99,2,8,6],[100,2,20,25],[61,3,14,9],[62,3,14,10],[63,2,11,8],[101,2,8,6],[99,2,8,6],[101,2,8,6],[99,2,8,6],[255,2,8,6]],
  [[299,3,12,9],[300,1,12,9],[103,3,21,14],[104,1,22,13],[105,4,31,12],[106,4,51,33],[61,3,14,9],[62,3,14,10],[63,2,11,8],[107,2,12,14],[88,2,24,15],[60,2,11,8],[59,2,10,9],[74,2,8,8],[60,2,11,8],[59,2,10,9],[257,4,18,8],[258,3,18,8],[259,3,18,8],[260,3,18,8],[261,3,18,8],[262,1,18,12],[273,2,5,6]],
  [[108,14,26,36],[60,2,11,8],[59,2,10,9],[61,3,14,9],[62,3,14,10],[63,2,11,8],[60,2,11,8],[327,2,11,8],[80,2,10,8],[275,3,16,10],[276,1,16,10],[305,3,12,10],[306,1,12,9]],
  [[109,3,17,26],[110,1,17,26],[61,3,14,9],[62,3,14,10],[63,2,11,8],[307,2,8,7],[308,2,8,7],[309,2,8,7],[307,2,8,7],[308,2,8,7],[309,2,8,7],[307,2,8,7],[297,2,8,7],[439,3,11,8,441],[440,1,12,9]],
  [[111,2,13,14],[112,2,13,14],[113,2,13,14],[114,2,13,14],[115,2,13,13],[116,4,11,13],[116,4,11,13],[116,4,11,13],[315,2,11,34],[116,4,11,13],[270,5,19,12],[298,1,15,17],[61,3,14,9],[62,3,14,10],[62,3,14,10]],
  [[102,2,12,9],[117,2,15,9]],
  [[60,2,11,8],[64,2,10,8]],
  [[118,2,13,12],[118,2,13,12]],
  [[119,3,10,8],[120,3,13,26],[121,2,11,8]],
  [[122,2,10,9]],
  [[123,2,12,9]],
  [[124,4,18,14]],
  [[125,6,30,42],[126,4,30,32],[127,6,29,38],[128,1,11,18],[129,3,36,24],[130,2,20,10],[131,3,17,33],[132,4,42,15],[133,7,32,26],[134,5,32,26],[288,1,15,14],[135,6,48,44],[136,4,40,47],[292,5,30,46],[293,2,35,38],[137,6,22,19],[138,5,13,13],[139,6,13,13],[140,6,13,13],[141,5,13,13],[142,2,13,13],[302,3,38,51],[303,3,50,37],[143,3,28,30],[144,25,51,24],[145,10,34,24],[146,1,14,9],[147,2,20,20],[148,3,20,21],[149,4,18,12],[150,3,16,17],[151,4,18,19],[152,3,20,20],[153,3,24,23],[154,2,23,25],[155,2,11,14],[156,1,27,46],[157,2,19,26],[158,2,23,23],[159,2,23,23],[160,2,21,21],[161,2,19,21],[162,1,19,19],[163,5,46,45],[285,7,46,31],[286,4,46,31],[164,4,35,35,168],[165,8,46,38,169],[166,2,21,15],[167,4,31,14],[168,0,35,35],[169,0,46,38],[184,2,9,9],[185,1,41,41],[186,5,23,21],[187,12,18,12],[188,6,18,17],[189,8,13,10],[190,3,27,8],[191,4,18,8],[192,2,8,8],[193,2,9,8],[194,3,9,17],[195,2,9,7],[196,1,21,7],[289,6,13,11],[310,9,44,15],[280,3,17,33],[281,3,17,33],[282,1,18,10],[283,1,22,48],[284,1,21,23],[304,1,21,23],[311,1,15,20],[316,0,28,30],[317,0,62,24],[318,0,34,24],[320,2,18,18],[321,2,28,23],[322,3,14,14,433],[323,2,14,14,434],[324,3,14,14,435],[325,3,14,14,436],[328,1,20,30],[330,2,14,14,437],[331,1,27,24,438],[336,4,37,38],[337,3,33,39],[338,2,49,28],[339,3,28,24],[340,1,24,17],[341,2,59,28],[379,2,33,24],[380,2,60,19],[381,2,21,17],[382,2,21,17],[383,2,21,17],[388,1,13,10],[389,1,139,23],[400,2,46,54],[401,2,21,22],[406,1,20,10],[407,1,20,20],[413,1,27,30],[408,2,20,20],[409,1,27,30],[420,1,32,24],[431,1,30,32]],
  [[197,1,11,9],[198,1,11,9],[199,1,11,9],[200,1,11,9],[201,1,11,9],[202,1,11,9],[203,1,7,16],[204,1,14,9],[205,1,15,7],[206,1,14,9],[207,1,7,16],[208,1,15,7],[209,1,15,8],[210,1,15,11],[211,1,10,17],[212,1,12,11],[213,1,17,8],[214,1,13,11],[215,1,9,15],[216,1,14,12],[217,1,9,17],[218,1,13,14],[219,1,14,14],[220,1,14,11],[221,2,14,9],[222,2,12,9],[223,4,20,10],[224,4,14,9],[225,0,15,11],[226,0,1,1],[227,0,1,1],[228,0,1,1],[229,0,1,1],[230,0,1,1],[231,0,1,1],[232,0,15,11],[233,0,15,11],[234,0,15,11],[235,0,15,11],[236,0,15,11],[237,3,5,5],[277,9,18,13],[278,1,17,13],[279,12,36,18],[362,0,8,8],[363,0,8,8],[364,0,8,8],[365,0,8,8],[366,0,8,8],[367,0,8,8],[368,0,8,8],[369,0,8,8],[370,0,8,8],[371,0,8,8],[372,0,8,8],[373,0,8,8],[374,0,8,8],[375,0,8,8],[376,0,8,8],[377,0,8,8],[393,2,15,12]],
  [[238,0,40,40],[239,0,40,40],[240,1,40,40],[241,1,40,40],[265,11,56,72],[264,3,25,10],[266,0,5,7],[267,0,17,5],[268,2,10,9],[290,2,33,30],[291,2,27,24],[329,2,10,9],[394,0,40,40],[395,0,40,40],[345,14,72,72],[390,0,21,15],[391,0,17,5],[268,0,10,9],[332,2,23,17],[333,2,48,7],[334,2,9,8],[335,0,20,10],[342,3,25,12],[343,4,17,14],[344,2,15,10],[360,1,15,18],[361,0,8,8],[378,0,34,23],[354,1,16,13],[355,0,18,14],[356,0,16,11],[346,2,19,12],[347,0,17,14],[348,0,13,12],[349,3,11,13],[350,0,14,8],[351,0,13,11],[352,0,9,8],[353,0,5,8],[358,0,9,20],[396,2,53,15],[429,1,9,10],[398,3,15,11],[397,2,13,8],[429,1,9,10],[429,1,9,10],[430,2,6,8],[397,2,13,8],[429,1,9,10],[429,1,9,10],[399,2,9,14],[429,1,9,10],[429,2,9,10],[61,3,14,9],[62,3,14,10],[63,2,11,8],[402,2,34,46],[403,2,29,26],[404,1,30,30],[405,1,17,13],[414,3,19,17],[415,2,16,21],[416,2,16,21],[417,2,16,21],[418,2,16,21],[419,2,25,16],[421,2,21,24],[405,1,17,13],[422,2,21,32],[427,2,23,11],[428,3,27,86],[425,2,9,8],[426,2,9,8],[425,2,9,8],[426,2,9,8],[423,1,25,28],[425,2,9,8],[426,2,9,8],[425,2,9,8],[426,2,9,8],[425,2,9,8],[426,2,9,8],[425,2,9,8],[426,2,9,8],[425,2,9,8],[426,2,9,8],[425,2,9,8],[424,1,22,22],[266,2,5,7]],
  [[287,0,1,1],[117,0,15,9]],
  [[243,2,15,10]],
  [[244,3,12,8],[245,2,12,8],[246,4,15,24],[247,3,15,22],[248,3,15,22],[249,3,15,22],[250,3,15,22],[251,3,15,22],[252,3,15,22],[253,13,15,22],[254,3,15,22],[256,4,15,6],[256,4,15,6]],
  [[67,2,10,9]],
  [[60,2,11,8]],
  [[271,3,20,13],[272,1,20,11],[59,2,10,9]],
  [[301,2,10,9]],
  [null,null,null,null,null],
  [[520,6,54,69],[517,4,48,40],[518,8,49,40],[519,4,48,40],[521,5,70,32],[522,3,31,21],[523,8,34,16],null,null,null,null,[574,1,9,10],null,null,null,null,null,null,null,null,null,null,null,null,null,null,null,null,null,null,[575,4,13,10],[577,2,8,63],[575,4,13,10],[575,4,13,10],[576,2,80,7],[575,4,13,10],[612,2,10,8],[527,2,85,80],[613,2,10,8],null,null,null,[531,6,28,34],[532,5,32,22],[533,2,22,27],[534,3,24,26],[627,2,5,7],[535,5,36,22],[536,7,36,22],[537,10,36,22],[538,7,36,22],[539,7,36,22],[540,5,31,19],[541,6,31,19],[542,7,31,19],[543,5,31,19],[544,6,17,19],[545,3,17,20],[631,1,5,7],null,null,null,null,null,null,null,null,null,null,null,null,null,[554,8,40,23],[555,6,40,23],[556,1,40,23],null,null,null,null,null,null,[557,6,48,40],[558,4,48,40],[559,7,38,24],[560,11,38,23],[561,11,38,24],[562,9,38,24,680],[563,4,38,24,681],null,null,null,null,null,null,null,[571,5,49,40],null,null,null,null,null,null,null,null,null,null,null,null,null,null,null,null,null,null,null,null,null,null,null,null,null,null,null],
  [null,null,null,null,null,null,null,null,null,null,null,null,null,null,null,null,null,null,null,null,null,null,null,null,null,null,null,null,null,null,null,null,null,null,null,null,null,null,null,null,null,null,null,null,null,null,null,null,null,null,null,null,null,null,null,null,null,null,null,null],
  [[481,4,24,20],[482,5,48,40],[483,7,48,40],[484,14,48,40],[485,6,24,20],[486,10,48,40],[487,12,60,40],[488,11,48,40],[489,2,24,20],null,[609,16,66,55],[491,0,48,40],null,null,null,null,null,null,null,[492,0,24,40],[493,10,24,80],[494,0,84,20],[495,3,108,20],[496,4,48,40],[497,3,24,40],[498,2,24,20],[499,2,72,20],[500,0,72,20],[501,5,24,80],[502,3,72,20],[503,4,24,120],[504,0,72,20],[505,0,24,60],[506,2,72,20],[507,5,48,20],[508,0,24,160],[509,2,60,20],[510,0,24,60],[511,2,120,20],[512,0,24,50],[621,0,24,50],[513,2,48,24],[514,5,24,160],[515,0,24,40],[516,1,72,20],null,null,null,null,null,null,null,null,null,null,null,null,null,null,null,null,null],
  [[442,4,13,10],[443,1,12,9],[444,3,13,10],[445,3,13,14]],
  [[678,3,11,9],[467,3,20,24],[668,3,10,9],[450,3,11,9],[448,4,15,10],[449,1,15,10]],
  [[582,6,28,11],[583,1,19,10],[462,3,13,16],[450,3,11,9],[447,3,11,9],[448,4,15,10],[449,1,15,10],[447,3,11,9]],
  [[585,4,10,10],[584,4,10,9],[446,3,11,9],[448,4,15,10],[449,1,15,10],[452,3,17,20],[460,3,11,10],[450,3,11,9],[446,1,11,9],[710,1,11,9]],
  [[448,4,15,10],[449,1,15,10],[676,3,12,9],[458,3,11,9],[458,3,11,9],[450,3,11,9]],
  [[446,3,11,9],[448,4,15,10],[449,1,15,10],[675,3,12,12],[446,3,11,9],[450,3,11,9],[459,3,11,21],[446,3,11,9]],
  [[594,8,13,16],[595,3,13,15],[596,3,13,15],[597,3,13,15],[598,3,13,15],[599,1,19,14],[581,2,5,7],[586,6,15,20],[587,4,15,20],[588,4,15,20],[589,3,14,23],[590,3,10,9],[448,4,15,10],[449,1,15,10],[461,4,18,15],null,[454,3,13,20],[592,3,15,11],[458,3,11,9],[593,3,17,11]],
  [[473,3,9,9],[450,3,11,9],[602,3,20,11],[457,3,15,23],[446,3,11,9],[448,4,15,10],[449,1,15,10],[603,3,13,11],[604,4,10,10],[446,1,11,9]],
  [null,null,null,null,null,[448,4,15,10],[449,1,15,10],[450,3,11,9]],
  [null,null],
  [[628,4,13,10],[629,1,12,9],[630,3,13,16],[465,33,29,25],[458,3,11,9],[450,3,11,9],[448,4,15,10],[449,1,15,10],[458,3,11,9],[665,1,11,17]],
  [[623,4,15,12],[447,3,11,9],[623,4,15,12],[623,4,15,12]],
  [[448,4,15,10],[449,1,15,10]],
  [[677,3,12,9],[610,4,9,11]],
  [[610,4,9,11]],
  [[611,4,13,9]],
  [[611,4,13,9]],
  [[448,4,15,10],[449,1,15,10]],
  [[626,5,13,12],[622,1,13,11]],
  [[578,5,11,13],[622,1,13,11],[453,3,11,9]],
  [[626,5,13,12],[622,1,13,11]],
  [[446,3,11,9],[625,5,13,18],[622,1,13,11]],
  [[626,3,13,12],[622,1,13,11]],
  [null],
  [[572,3,15,11]],
  [null,null,null,null,null,null],
  [null,null,null,null,null],
  [null,null,null,null,null],
  [null,null,null,null,null,null,null,null],
  [null,null,null,null,null,null,null,null],
  [null,null,null,null,null],
  [null,null,null,null,null],
  [null],
  [null],
  [null],
  [null,null],
  [null],
  [[786,1,11,9],[787,4,30,39],[788,2,70,32],[789,4,65,42],[790,2,58,58],[791,2,60,23],[792,7,54,55],[793,2,17,10],[794,1,13,14],[795,1,13,10],[796,1,13,10],[797,2,16,10],[798,1,32,32],[799,1,14,9],[800,1,13,10],[801,1,13,10],[802,1,13,10],[803,1,11,10],[804,2,13,9],[805,2,16,10],[806,1,32,32],[807,1,14,9],[808,1,10,21],[809,1,13,10],[810,1,19,21],[811,4,25,25],[812,4,25,25],[813,1,25,25],[830,3,42,103],[831,1,44,40],[832,5,60,90],[833,4,40,49],[834,4,66,30],[835,2,44,41],[836,1,52,50],[837,3,40,54],[838,9,34,71],[839,13,74,89],[840,5,94,26],[841,5,34,53],[842,1,78,36],[843,1,46,100],[844,3,27,46],[845,2,160,40],[846,3,39,81],[847,6,62,36],[848,12,58,46],[849,10,66,61],[850,5,60,72],[851,3,37,61],[852,4,44,28],[853,6,59,60],[854,2,64,47],[855,4,24,20],[856,2,16,10],[857,1,32,32],[858,1,14,9],[859,1,24,60],[860,2,19,11],[861,1,32,32],[862,1,34,27],[863,2,16,10],[864,1,32,32],[865,1,14,9],[866,107,17,48],[867,2,16,10],[868,1,32,32],[869,1,14,9],[870,1,17,22],[871,2,16,10],[872,1,32,32],[873,1,21,17],[874,2,16,10],[875,1,32,32],[876,1,25,30],[877,2,16,10],[878,1,32,32],[879,1,14,9],[880,1,41,60],[881,4,48,60],[882,2,32,32],[883,2,34,30],[884,1,25,10],[885,1,24,60],[886,3,82,73],[887,2,13,9],[888,2,15,12],[889,1,14,11],[890,3,32,16],[891,1,33,28],[892,2,15,12],[893,5,48,56],[894,2,16,15],[895,2,17,15],[896,2,13,9],[897,2,15,12],[898,2,13,9],[899,2,13,9],[900,2,27,25],[901,1,28,19],[902,1,21,19],[903,1,27,20],[904,3,27,20],[905,1,18,28],[906,1,32,23],[907,1,16,15],[908,11,88,50],[909,2,10,12],[910,1,25,30],[911,1,25,30],[912,2,15,12],[913,2,15,12],[914,4,10,18],[915,2,60,54],[916,1,14,18],[917,1,13,10],[918,2,78,30],[919,6,22,21],[920,2,35,18],[921,2,32,16],[922,2,32,16],[923,3,32,16],[924,4,32,16],[925,3,34,16],[926,4,24,20],[956,0,16,16],[957,1,21,27]],
  [[814,1,12,9],[815,3,13,10]],
  [[816,1,9,8],[817,0,36,30],[818,4,24,30],[819,3,11,9],[820,3,11,9],[821,1,9,8],[822,0,64,22],[823,2,20,20],[824,3,48,46],[825,5,34,32],[826,2,13,13],[958,3,14,9,827],[959,1,14,10,828],[829,2,11,8]],
  [[927,6,23,20],[928,9,23,20],[929,10,24,20],[930,7,24,20],[931,3,66,33],[932,5,38,30],[933,4,36,22],[934,4,53,35],[935,8,35,50],[936,6,34,28],[937,2,26,28],[938,3,40,50],[939,11,60,30],[940,10,50,30],[941,2,13,13],[942,2,13,13],[943,2,13,13],[944,2,13,13],[945,2,13,20],[946,1,11,13],[947,2,16,10],[948,1,32,32],[949,1,32,19],[950,1,13,11],[1308,2,57,44],[1309,3,78,50],[1310,7,74,66],[1311,2,56,40],[1312,2,58,58],[1313,1,34,30],[1314,5,48,48],[1315,1,40,50],[1316,5,44,36],[1317,1,16,10],[1318,7,60,50],[1319,1,20,20],[1320,7,51,51],[1321,2,55,25],[1322,3,55,61],[1323,7,55,64],[1324,1,35,35],[1325,1,11,10],[1326,4,28,10],[1327,3,16,36],[1328,2,60,18],[1329,2,30,19],[1330,2,13,9],[1331,2,15,12],[1332,10,46,48],[1333,1,10,9],[1334,1,29,32],[1335,2,10,17],[1336,4,70,69],[1337,2,21,19],[1338,2,22,19],[1339,2,21,18],[1340,4,22,18],[1341,4,22,18],[1342,2,22,18],[1343,5,22,18],[1344,7,22,18],[1345,6,21,18],[1346,1,23,21],[1347,10,60,60],[1348,13,86,80],[1349,6,30,30],[1350,2,70,27],[1351,2,70,27],[1352,4,70,101],[1353,1,59,40],[1410,3,32,19],[1411,3,33,16],[1412,3,32,19],[1413,3,33,16],[1414,2,32,19],[1415,2,30,24],[1416,1,5,7],[1417,1,8,10],[1418,1,8,10],[1419,1,8,11],[1420,1,8,11],[1421,1,8,11],[1422,1,8,11],[1423,1,13,10],[1424,2,17,22],[1425,1,13,10],[1426,1,8,10],[1427,1,13,10],[1428,1,13,10],[1429,12,26,68],[1436,1,50,32],[1437,1,37,35]],
  [[951,2,15,10],null,[953,4,15,10],[954,2,15,10],[955,4,67,36],[195,0,9,7]],
  [[960,10,70,64],[961,2,11,8],[962,3,14,9],[963,1,14,10],[964,5,19,9],[965,2,19,9],[966,1,19,9],[967,4,16,12],[968,4,16,12],[969,3,16,12],[970,2,16,12],[971,1,16,12],[972,1,5,8],[973,3,14,9],[974,1,14,9],[975,3,14,9],[976,1,14,9],[977,2,12,11],[978,3,14,9],[979,11,38,64],[980,2,11,8],[981,1,20,24],[982,3,14,9],[983,1,14,10],[984,3,14,12],[985,2,14,13],[986,1,14,13],[987,2,10,9],[988,2,10,9],[989,2,10,9],[990,16,70,59],[991,2,11,8],[992,1,13,16],[993,3,14,9],[994,1,14,10],[995,3,14,8],[996,1,14,8],[997,3,14,8],[998,1,14,8],[999,2,10,9],[1000,5,28,11],[1001,2,10,9],[1002,3,14,8],[1003,1,14,8],[1004,2,10,9],[1005,12,60,55],[1006,2,11,8],[1007,1,13,20],[1008,3,14,9],[1009,1,14,10],[1010,2,12,9],[1011,3,16,12],[1012,2,16,12],[1013,2,16,12],[1014,1,16,12],[1015,3,14,8],[1016,2,14,8],[1017,1,14,8],[1018,2,9,11],[1019,2,11,8],[1020,2,11,8],[1021,2,11,8],[1022,2,11,8],[1023,13,58,52],[1024,2,11,8],[1025,4,11,9],[1026,4,11,9],[1027,4,11,9],[1028,1,11,9],[1029,3,14,9],[1030,1,14,10],[1031,4,14,8],[1032,2,14,8],[1033,1,5,8],[1034,2,14,11],[1035,2,13,9],[1036,2,13,9],[1037,2,9,11],[1038,4,14,8],[1039,2,14,8],[1040,1,5,8],[1041,2,10,9],[1042,2,31,12],[1043,1,23,20],[1044,10,68,60],[1045,2,11,8],[1046,1,17,20],[1047,3,14,9],[1048,1,14,10],[1049,2,9,11],[1050,1,9,11],[1051,2,10,9],[1052,2,10,9],[1053,2,10,9],[1054,2,10,9],[1055,2,10,9],[1056,14,66,68],[1057,2,18,28],[1058,3,14,9],[1059,1,14,10],[1060,4,13,16],[1061,3,13,15],[1062,3,13,15],[1063,3,13,15],[1064,2,13,15],[1065,1,5,8],[1066,3,20,15],[1067,2,10,9],[1068,2,10,9],[1069,2,10,9],[1070,2,10,9],[1071,2,13,9],[1072,10,70,64],[1073,3,14,9],[1074,1,14,10],[1075,2,11,8],[1076,3,10,21],[1077,3,10,21],[1078,2,10,21],[1079,2,12,16],[1080,2,10,9],[1081,2,10,9],[1082,2,10,9],[1083,2,10,9],[1084,1,14,9],[1085,7,34,68],[1086,2,11,8]],
  [[1087,2,17,26],[1088,3,14,9],[1089,1,14,10],[1090,2,10,9],[1091,2,10,9],[1092,4,33,69],[1093,3,14,9],[1094,1,14,10],[1095,5,19,12],[1096,2,32,32],[1097,2,13,14],[1098,2,32,32],[1099,2,13,14],[1100,2,32,32],[1101,2,13,14],[1102,2,32,32],[1103,2,13,14],[1104,2,32,32],[1105,2,13,13],[1106,2,32,32],[1107,1,15,17],[1108,6,24,26],[1109,1,32,28],[1110,1,32,99],[1111,2,22,16],[1112,0,44,60],[1113,5,82,84],[1114,5,32,32],[1115,2,56,30],[1116,3,42,32],[1117,6,33,66],[1118,3,24,23],[1119,3,66,42],[1120,3,73,45],[1121,5,65,32],[1122,2,29,14],[1123,2,23,26],[1124,2,13,27],[1125,2,31,60],[1126,2,19,16],[1127,4,36,51],[1128,2,32,65],[1129,1,29,58],[1130,2,29,58],[1131,4,9,16],[1132,1,10,9],[1133,1,10,9],[1134,4,9,16],[1135,1,10,9],[1136,4,9,16],[1137,1,10,9],[1138,1,10,9],[1139,1,11,9],[1140,1,10,9],[1141,1,10,9],[1142,3,9,16],[1143,4,9,16],[1144,4,11,16],[1145,1,13,16],[1146,1,10,9],[1147,1,10,9],[1148,13,48,82],[1149,3,61,42],[1150,3,39,51],[1151,2,32,45],[1152,5,60,60],[1153,2,10,9],[1154,3,29,27],[1155,1,60,30],[1156,3,48,56],[1157,4,98,60],[1158,2,46,45],[1159,2,20,26],[1160,3,32,32],[1161,3,15,13],[1162,1,20,20],[1163,3,26,32],[1164,1,23,27],[1165,2,44,55],[1166,2,21,22],[1167,7,19,17],[1168,2,40,10],[1169,2,10,10],[1170,7,38,6],[1171,2,7,8],[1172,2,7,8],[1173,2,11,8],[1174,2,7,8],[1175,2,6,8],[1176,18,57,26],[1177,15,57,26],[1178,9,57,26],[1179,4,27,22],[1180,2,18,12],[1181,3,88,23],[1182,2,48,46],[1183,1,31,34],[1184,3,50,52],[1185,3,48,52],[1186,1,31,34],[1187,2,48,52],[1188,3,48,52],[1189,1,31,34],[1190,5,56,66],[1191,2,15,9],[1192,2,10,9],[1193,2,10,9],[1194,2,64,66],[1195,2,64,64],[1196,0,30,34],[1197,1,64,30],[1198,1,32,34],[1199,1,32,31],[1200,3,32,96],[1201,2,10,9],[1202,2,36,60],[1203,7,28,120],[1204,2,9,11],[1205,2,64,32],[1206,3,68,38],[1207,2,10,9],[1208,2,68,72],[1209,4,13,13],[1210,5,13,13],[1211,6,13,13],[1212,6,13,13],[1213,3,13,13]],
  [[1214,1,42,94],[1215,1,99,29],[1216,2,10,9],[1217,1,36,28],[1218,1,32,32],[1219,3,34,100],[1220,8,61,21],[1221,6,27,13],[1222,2,19,14],[1223,1,130,34],[1224,2,10,9],[1225,7,100,60],[1226,2,13,9],[1227,2,10,9],[1228,2,15,12],[1229,2,10,9],[1230,2,10,9],[1231,2,10,9],[1232,3,44,91],[1233,2,9,11],[1234,1,100,42],[1235,2,96,40],[1236,2,10,9],[1237,2,36,118],[1238,2,10,9],[1239,2,10,9],[1240,2,64,32],[1241,2,13,9],[1242,2,13,9],[1243,1,96,40],[1244,2,10,9],[1245,3,92,32],[1246,2,10,9],[1247,2,10,9],[1248,2,13,9],[1249,2,11,8],[1250,2,11,8],[1251,3,11,9],[1252,1,9,8],[1253,2,10,9],[1254,7,34,36],[1255,2,11,8],[1256,3,14,9],[1257,1,14,10],[1258,2,15,9],[1259,2,10,9],[1260,2,10,9],[1261,8,66,44],[1262,2,11,8],[1263,3,14,9],[1264,1,14,10],[1265,2,12,9],[1266,2,10,9],[1267,2,10,9],[1268,2,10,9],[1269,2,10,9],[1270,6,38,35],[1271,3,14,9],[1272,1,14,10],[1273,2,16,9],[1274,2,10,9],[1275,2,10,9],[1276,2,10,9],[1277,1,19,24],[1278,0,62,30],[1279,0,34,124],[1280,2,10,9],[1281,2,12,9],[1282,2,20,17],[1283,1,14,10],[1284,2,44,19],[1285,2,10,9],[1286,1,10,9],[1287,1,5,8],[1288,1,14,9],[1289,2,13,16],[1290,3,30,21],[1291,2,25,25],[1292,2,25,25],[1293,4,25,25],[1294,2,25,25],[1295,2,25,25],[1296,2,25,25],[1297,2,25,25],[1298,2,25,25],[1299,2,25,25],[1300,1,40,32]],
  [[1301,3,17,12],[1302,2,15,14],[1303,2,15,14],[1304,2,15,14],[1305,2,15,13],[1306,1,15,13],[1307,1,29,28]],
  [[1354,2,19,18],[1355,2,19,18],[1356,2,19,18],[1357,2,19,18],[1358,2,19,23],[1359,1,23,25],[1360,5,25,25],[1361,4,25,25],[1362,4,25,25],[1363,4,25,25],[1364,4,25,25],[1365,4,25,25],[1366,4,25,25],[1367,4,25,25],[1368,2,32,32],[1369,2,18,18],[1370,10,70,37],[1371,3,14,9],[1372,1,14,10],[1373,2,11,8],[1374,2,10,9],[1375,2,10,9],[1376,1,9,11],[1377,8,32,32],[1378,3,14,9],[1379,1,14,10],[1380,2,11,8],[1381,2,10,9],[1382,2,10,9],[1383,2,14,9],[1384,6,36,30],[1385,3,14,9],[1386,1,14,10],[1387,2,10,9],[1388,3,14,8],[1389,1,14,8],[1390,2,14,9],[1391,4,32,94],[1392,2,9,11],[1393,2,10,9],[1394,3,100,32],[1395,2,13,9],[1396,2,10,9],[1397,1,48,60],[1398,2,10,9],[1399,3,32,94],[1400,2,10,9],[1401,2,10,9],[1402,0,64,30],[1403,0,96,34],[1404,1,48,32],[1405,2,35,34],[1406,0,48,91],[1407,2,48,91],[1408,1,13,19],[1409,1,64,94],[1430,2,10,10],[1431,2,10,9],[1432,1,97,15],[1433,0,18,18],[1434,0,32,32],[1435,0,17,35]]
];
const hoennGroups = continueMaps.slice(0, 34).map(group => group.length);
// Generated [group, map, event] triples whose landing tiles are outside the layout.
const offMapWarpEvents = [[0,1,9],[9,9,2],[9,9,3],[26,19,0],[26,19,1],[26,20,0],[26,20,1]];
const alternateSizes = {"827":[20,20],"828":[20,20]};

// HorizonM5_ValidateSavedMusic repairs unsupported overrides after slot selection.
// Zero selects the map cue, 0x7fff selects Route 118 and 0xffff requests silence.
const savedBgm = [[350,366],[373,375],[377,377],[379,386],[392,458],[461,465],[467,487],[489,528],[533,549],[551,558],[610,777]];

function validSavedMusic(music) {
  return music === 0 || music === 0x7fff || music === 0xffff || inRanges(music, savedBgm);
}

function validContinue(block) {
  const data = view(block);
  const group = block[4], number = block[5], layout = data.getUint16(0x32, true);
  const map = continueMaps[group]?.[number];
  if (!map || (layout !== map[0] && !map.includes(layout, 4)) || block[0x234] > 6) return false;
  const x = data.getInt16(0, true), y = data.getInt16(2, true);
  const [width, height] = alternateSizes[layout] ?? [map[2], map[3]];
  if (x < 0 || y < 0 || x >= width || y >= height) {
    // Exactly the positions repaired by HorizonM5_RepairPalletPosition.
    const pier = group === 37 && number === 0 && (x === 10 || x === 11) && y >= 20 && y <= 24;
    const house = group === 76 && x >= 1 && x <= 14 && y >= 3 && y <= 12 &&
      (number === 1 || (number === 0 && !(y === 4 && x === 14) && !(y === 9 && (x === 7 || x === 8))));
    if (!pier && !house) return false;
  }
  return [0x0c, 0x14, 0x1c, 0x24].every(offset => validSecondaryWarp(block, offset));
}

function validSecondaryWarp(block, offset) {
  const group = block[offset], number = block[offset + 1], id = block[offset + 2];
  const data = view(block);
  let x = data.getInt16(offset + 4, true), y = data.getInt16(offset + 6, true);
  const recovery = offset === 0x1c || offset === 0x24;
  if (!group && !number && !id && !x && !y) return true;
  // Only erased heal and escape targets have a native repair path.
  if (recovery && group === 255 && number === 255 && id === 255 && x === -1 && y === -1) return true;
  // Exact legacy heal points for Sandgem and Indigo have native migrations.
  if (offset === 0x1c && id === 255 && ((group === 77 && number === 11 && x === 8 && y === 9) ||
      (group === 37 && number === 9 && x === 11 && y === 7))) return true;
  const map = continueMaps[group]?.[number];
  if (!map) return false;
  if (id !== 255) {
    return !recovery && id < 128 && id < map[1] &&
      !offMapWarpEvents.some(([g, n, event]) => group === g && number === n && id === event);
  }
  if (offset === 0x24 && x >= -128 && x < 0) x += 256;
  if (offset === 0x24 && y >= -128 && y < 0) y += 256;
  return x >= 0 && y >= 0 && x < map[2] && y < map[3];
}

function mapRegion(group, number) {
  if (number < hoennGroups[group]) return "Hoenn";
  if ((group >= 35 && group <= 62) || group === 76 || group === 79) return "Kanto";
  if (group === 75 || group === 78) return "Johto";
  if (group === 77 || (group >= 80 && group <= 82) || group === 84) return "Sinnoh";
  if (group === 83) return "World Stadium";
  return null;
}

// Frozen stable transfer IDs and heal indices from horizon_gba_world.c,
// sBindings and sHealLocations. Keep native Hoenn's packed IDs distinct.
const transferRanges = [
  [[1,3], [0x102,0x194], [0x24e18,0x24e59]],
  [[1,17], [0x100,0x104], [0x12300,0x12306], [0x1230b,0x1230b], [0x1231e,0x12326],
   [0x1232a,0x1233a], [0x12348,0x1234a], [0x12351,0x12357], [0x1235f,0x1235f],
   [0x12501,0x12508], [0x1250a,0x1250b], [0x12513,0x12528], [0x12700,0x12705],
   [0x12800,0x12807], [0x12900,0x12909], [0x12a00,0x12a05], [0x12b00,0x12b07],
   [0x12c00,0x12c0e], [0x12c10,0x12c13], [0x12d00,0x12d09], [0x12e05,0x12e07],
   [0x13000,0x13009], [0x13100,0x13103], [0x13200,0x13201], [0x13300,0x13301],
   [0x13400,0x13400], [0x13500,0x13500], [0x13600,0x13600], [0x13700,0x13701],
   [0x13800,0x13801], [0x13900,0x13902], [0x13a00,0x13a01], [0x13b00,0x13b02],
   [0x13c00,0x13c01], [0x14f00,0x14f00], [0x14f02,0x14f03], [0x14f05,0x14f05]],
  [[1,2]],
  [[1,2], [0x102,0x10d], [0x15000,0x1507e], [0x15100,0x1517e], [0x15200,0x15256], [0x25400,0x2543d]],
];
const healRanges = [[[43,45], [49,70], [124,124], [128,128]], [[23,35], [46,46], [71,93]],
  [[1,22]], [[47,48], [94,122], [125,127], [129,132]]];
function inRanges(value, ranges) {
  return ranges.some(([first, last]) => value >= first && value <= last);
}

function validTransfer(value, bank) {
  if (bank === 2 && value >>> 16 === 1) {
    return value !== 0x10013 && value !== 0x11928 && (value & 255) < hoennGroups[(value >> 8) & 255];
  }
  return value >>> 24 === bank + 1 && inRanges(value & 0xffffff, transferRanges[bank]);
}

function inspectSave(flash) {
  if (flash.length !== flashSize && flash.length !== flashSize + 16) return {status: "invalid", size: flash.length};
  const slots = [0, 1].map(index => readSlot(flash, index)).filter(Boolean).map(inspectSlot);
  // GetSaveValidStatus compares only eligible Horizon generations. A
  // checksum-valid retail slot must never displace one, even at rollover.
  const newer = (a, b) => ((a.counter - b.counter) >>> 0) < 0x80000000;
  const newest = predicate => slots.filter(predicate).reduce((a, b) => !a || newer(b, a) ? b : a, null);
  const eligible = save => save.status === "horizon" || save.status === "unsupported";
  const selected = newest(eligible);
  if (!selected) return newest(save => save.status === "emerald") ??
    newest(save => save.issue || save.nativeInvalid) ?? {status: "invalid"};
  if (selected.status !== "horizon") return selected;
  const result = {...selected};
  const damaged = slots.find(save => save.status === "invalid");
  if (damaged && (damaged.counter === undefined || newer(damaged, selected))) result.recovered = damaged;
  const music = selected.savedMusic;
  if (!validSavedMusic(music)) result.musicRepair = music;
  return result;
}

function playerIssue(sb2) {
  const name = sb2.subarray(0, 8);
  const end = name.indexOf(0xff);
  if (end < 0) return "eos";
  if (end === 0) return "empty";
  if (name.subarray(0, end).some(b => b >= 0xf7)) return "control";
  if (sb2[8] > 1) return "gender";
}

function inspectSlot({counter, block, candidates, sb2}) {
  const invalid = {status: "invalid", counter};
  if (!block) return invalid;
  const record = block.subarray(0x3340, 0x3340 + 1024);
  if (!hasMagic(record, "HZSV")) return candidates.includes("emerald") ? {status: "emerald", counter} : invalid;
  const data = view(record);
  // HorizonSave_ValidateBuffer omits the four CRC bytes entirely.
  const length = data.getUint16(6, true);
  if (!candidates.includes("horizon") || length < 16 || length > 1024 || length % 4) return invalid;
  const covered = new Uint8Array(length - 4);
  covered.set(record.subarray(0, 8));
  covered.set(record.subarray(12, length), 8);
  const crc = data.getUint32(8, true);
  if (crc !== crc32(covered)) return invalid;
  if (data.getUint16(4, true) !== 3) return {status: "unsupported", counter};
  if (length !== 1024 || record[12] >= 4 || record[13] >= 8 || data.getUint16(14, true) !== 1 ||
      record[400] > 1 || data.getUint16(404, true) >= 2048 ||
      (record[406] & 0xf8) || record[407] || record.subarray(483, 512).some(Boolean)) return invalid;
  const badges = {};
  let total = 0;
  for (const [bank, region] of regions.entries()) {
    const start = 16 + bank * 96;
    const row = record.subarray(start, start + 96);
    if (row[1] || (bank === 2 && row.subarray(69).some(Boolean)) || (row[68] && !inRanges(row[68], healRanges[bank]))) return invalid;
    const transfers = new Set();
    for (let pos = 36; pos < 68; pos += 4) {
      const id = data.getUint32(start + pos, true);
      if (id === uint32) continue;
      if (transfers.has(id) || !validTransfer(id, bank)) return invalid;
      transfers.add(id);
    }
    badges[region] = row[0].toString(2).split("1").length - 1;
    total += badges[region];
  }
  const group = block[4], number = block[5], layout = view(block).getUint16(0x32, true);
  if (!validContinue(block)) {
    return {...invalid, nativeInvalid: true, counter, group, number, layout, party: block[0x234]};
  }
  // CheckSaveSlot excludes damaged player data before comparing counters.
  const issue = playerIssue(sb2);
  if (issue) return {...invalid, issue};
  const extended = Boolean(record[406] || record.subarray(479, 483).some(Boolean));
  const flags = 16 + 2 * 96 + 4; // Hoenn story flags 200 and 208..215.
  return {status: "horizon", extended, counter, crc,
    savedMusic: view(block).getUint16(0x2c, true),
    home: regions[record[12]], current: mapRegion(block[4], block[5]),
    badges, total, qualifications: record[13], champion: Boolean(record[flags + 25] & 1), titles: record[flags + 26]};
}

function saveWarning({recovered, counter}, de) {
  if (!recovered) return "";
  const discarded = recovered.counter;
  const reason = discarded === undefined ?
    (de ? `Der andere Speicherplatz ist beschädigt. Die Reihenfolge ist unklar. Gewählt wurde Speicherzähler ${counter}.` :
      `The other slot is damaged. Its age is unknown. Selected save counter ${counter}.`) :
    (de ? `Der neuere Spielstand (Speicherzähler ${discarded}) ist beschädigt und wurde verworfen. Gewählt wurde der ältere Spielstand (Speicherzähler ${counter}).` :
      `Discarded the damaged newer save (counter ${discarded}). Selected the older save (counter ${counter}).`);
  return de ? `Warnung: ${reason} Vergleiche den Fortschritt mit deiner Sicherung, bevor du im Spiel speicherst.` :
    `Warning: ${reason} Compare your progress with your backup before saving in-game.`;
}

function saveReport(save, de = false) {
  return [saveWarning(save, de), saveDetails(save, de)].filter(Boolean).join("\n");
}

function saveDetails(save, de) {
  if (save.size !== undefined) {
    const size = save.size.toLocaleString(de ? "de-DE" : "en-US");
    return de ? `${size} Byte. Erwartet werden 131.072 oder 131.088 Byte. Exportiere den im Spiel gespeicherten Spielstand (.sav/.srm) aus mGBA, Delta oder RetroArch. Emulator-Savestates sind ungeeignet.` :
      `${size} bytes. Expected 131,072 or 131,088 bytes. Export a raw battery save (.sav/.srm) from mGBA, Delta or RetroArch. Emulator save states are unsupported.`;
  }
  if (save.issue) {
    const reason = {
      eos: de ? "Im Spielernamen fehlt die Endmarke." : "The player name has no terminator.",
      empty: de ? "Der Spielername ist leer." : "The player name is empty.",
      control: de ? "Der Spielername enthält ein Steuerzeichen." : "The player name contains a control code.",
      gender: de ? "Das Geschlecht der Spielfigur ist ungültig." : "The player gender value is invalid.",
    }[save.issue];
    return de ?
      `Spielstand #${save.counter} · ${reason} Beim Fortsetzen kann Fortschritt verloren gehen. Bewahre das Original auf und prüfe eine andere Sicherung.` :
      `Save #${save.counter} · ${reason} Continuing may corrupt progress. Keep the original and check another backup.`;
  }
  if (save.recovered?.nativeInvalid) {
    return saveDetails(save.recovered, de) + "\n" + saveDetails({...save, recovered: null}, de);
  }
  if (save.nativeInvalid) {
    const details = (de ? "Speicherzähler " : "Save counter ") +
      `${save.counter} · ${save.group}:${save.number} · Layout ${save.layout} · Team ${save.party}`;
    return (de ? "HZSV v3 intakt. Continue nicht bestätigt. Ungültige Karte, Layout-ID, Spielerposition, Zielposition oder Teamgröße. " :
      "HZSV v3 integrity passed. Continue unverified. Invalid map, layout ID, player position, warp destination or party size. ") + details;
  }
  if (save.status === "invalid") return de ? "Ungültiger oder beschädigter Spielstand. Prüfe deine Sicherung." :
    "Invalid or corrupt save. Check your backup.";
  const counter = (de ? "Speicherzähler " : "Save counter ") + save.counter;
  if (save.status === "unsupported") return de ? "Nicht unterstützte HZSV-Version. Original sichern." :
    "Unsupported HZSV version. Keep the original file.";
  if (save.status === "emerald") return (de ? "Smaragd-Spielstand ohne Horizon. Kein Upgrade möglich." :
    "Non-Horizon Emerald save. Incompatible with Horizon.") + "\n" + counter;
  const qualifications = ["Kanto/Johto", "Hoenn", "Sinnoh"].filter((_, bit) => save.qualifications & (1 << bit));
  const progress = save.champion ? (de ? "Weltmeister" : "World Champion") :
    save.qualifications === 7 ? (de ? "Qualifiziert" : "Qualified") : (de ? "Noch nicht qualifiziert" : "Not yet qualified");
  const currentRegion = save.current === "World Stadium"
    ? (de ? "Weltstadion" : "World Stadium")
    : (save.current ?? (de ? "Unbekannt" : "Unknown"));
  return [de ? "Gültiger Horizon-Spielstand · HZSV v3" : "Valid Horizon HZSV v3", counter + " · CRC32 " +
    save.crc.toString(16).padStart(8, "0"),
    (de ? "Heimatregion " : "Home region ") + save.home + (de ? " · Aktuelle Region " : " · Current region ") +
      currentRegion,
    (de ? "Orden insgesamt " : "Career badges ") + save.total + "/32",
    ["Kanto", "Johto", "Hoenn", "Sinnoh"].map(name => name + " " + save.badges[name] + "/8").join(" · "),
    (de ? "Qualifikationen " : "Qualifications ") + qualifications.length + "/3 " + qualifications.join(", "),
    (de ? "Weltmeisterschaft · " : "World Championship · ") + progress + (de ? " · Titel " : " · Titles ") + save.titles,
    de ? "Karte, Layout, Positionsgrenzen, Warp-Ziele und Teamgröße geprüft." :
      "Checked map, layout, position bounds, warp destinations and party size.",
    ...(save.musicRepair ? [de ?
      `Continue ersetzt die Musik-ID ${save.musicRepair} im Arbeitsspeicher durch die Kartenmusik. Die Kopie bleibt unverändert.` :
      `Continue replaces saved music ID ${save.musicRepair} with the map theme in memory. The copy stays unchanged.`] : []),
    de ? "Spielername und Geschlecht geprüft. Die Einschätzung gilt nur für die geprüften Felder." :
      "Checked player name and gender. Compatibility applies only to the fields checked.",
    de ? "Kompatibel mit beta-3.4.2 über WEITER (Continue)" : "Compatible with beta-3.4.2 via Continue",
    ...(save.extended ? [de ? "Enthält Beta-Daten. Bewahre die Sicherung für ältere Versionen auf." :
      "Contains beta data. Keep your backup for older versions."] : [])].join("\n");
}

function countEvent(eventName, title) {
  try {
    if (typeof window !== "undefined" && typeof window.horizonCountEvent === "function") {
      window.horizonCountEvent(eventName, title);
    }
  } catch { /* Analytics must never affect ROM building or save inspection. */ }
}

function bindInspector(root, filename, isGerman, options = {}) {
  const input = root.querySelector("#save-file");
  const report = root.querySelector("#save-report");
  const clear = root.querySelector("#save-clear");
  const idle = report.dataset.idle ?? "";
  const link = root.querySelector("#save-download");
  const exampleEl = root.querySelector("#save-filename-example");
  const saveRadios = Array.from(root.querySelectorAll?.('input[name="save-rom-language"]') ?? []);
  const patchesMap = options.patches ?? HOSTED_HZMP_PATCHES;
  let currentRomFilename = typeof filename === "function" ? filename() : filename;
  let selection = 0;
  let lastSave, errorCode, source;

  function saveCopyName() {
    return currentRomFilename.replace(/\.gba$/i, ".sav");
  }

  let targetFilename, targetLang;
  let pendingTarget = false;
  let manualTarget = false;
  let notice, match;
  if (saveRadios.length) {
    notice = report.ownerDocument.createElement("p");
    notice.className = "verification patch-file-badge";
    notice.setAttribute("role", "status");
    match = report.ownerDocument.createElement("button");
    match.type = "button";
    match.className = "patch-file-clear";
    match.addEventListener("click", () => setTargetFilename(targetFilename, targetLang));
    report.before(notice, match);
  }

  function renderTarget() {
    if (!notice) return;
    const de = isGerman();
    const mismatch = targetFilename && currentRomFilename !== targetFilename;
    notice.hidden = Boolean(targetFilename && !mismatch);
    match.hidden = !mismatch;
    if (notice.hidden) return;
    if (mismatch) {
      notice.textContent = de ?
        `Warnung · Der Name der Kopie ${saveCopyName()} passt nicht zur ROM ${targetFilename}.` :
        `Warning · The save name ${saveCopyName()} does not match the ROM ${targetFilename}.`;
      match.textContent = de ? "ROM-Namen übernehmen" : "Match ROM filename";
    } else if (pendingTarget) {
      notice.textContent = de ? "Ziel-ROM wird ermittelt …" : "Checking the patch for a known ROM…";
    } else {
      notice.textContent = de ? "Ziel-ROM unbekannt. Wähle die Sprache deiner ROM für die Kopie." :
        "ROM target unknown. Choose your ROM language for the save copy.";
    }
  }

  function setTargetFilename(romFilename, lang = null, {preserveOverride = false, pending = false} = {}) {
    targetFilename = romFilename;
    targetLang = lang;
    pendingTarget = pending;
    if (!preserveOverride) manualTarget = false;
    if (romFilename && !manualTarget) updateCopyName(romFilename, lang);
    if (lastSave?.status === "horizon") link.hidden = pending;
    renderTarget();
  }

  function updateCopyName(romFilename, lang) {
    currentRomFilename = romFilename;
    const copyName = saveCopyName();
    if (exampleEl) exampleEl.textContent = copyName;
    const inferredLang = lang ?? (/-de\.gba$/i.test(romFilename) ? "de" : "en");
    for (const radio of saveRadios) radio.checked = radio.value === inferredLang;
    if (lastSave?.status === "horizon") link.download = copyName;
  }

  for (const radio of saveRadios) {
    radio.addEventListener("change", () => {
      if (!radio.checked) return;
      const spec = patchesMap[radio.value];
      if (!spec?.rom_filename) return;
      manualTarget = true;
      updateCopyName(spec.rom_filename, radio.value);
      renderTarget();
    });
  }

  function render() {
    renderTarget();
    if (!lastSave && !errorCode) return;
    const de = isGerman();
    const size = source.size.toLocaleString(de ? "de-DE" : "en-US") + (de ? " Byte" : " bytes");
    const label = source.name + " · " + (lastSave?.size === undefined ? size + "\n" : "");
    const message = lastSave ? saveDetails(lastSave, de) : patchDiagnostic({code: errorCode}, de) ??
      patchDiagnostic({code: "readError"}, de);
    if (lastSave?.recovered) {
      const banner = report.ownerDocument.createElement("strong");
      banner.textContent = saveWarning(lastSave, de);
      report.replaceChildren(banner, "\n" + label + message);
    } else {
      report.textContent = label + message;
    }
  }

  function reset(file) {
    selection++;
    input.value = "";
    source = lastSave = errorCode = undefined;
    if (link.href) URL.revokeObjectURL(link.href);
    link.hidden = true;
    link.removeAttribute("href");
    delete report.dataset.state;
    report.textContent = file ? "" : idle;
    if (clear) clear.hidden = !file;
    options.onSelectionChange?.(Boolean(file));
  }

  clear?.addEventListener("click", () => {
    reset();
    input.focus();
  });
  input.addEventListener("change", async () => {
    const file = input.files[0];
    reset(file);
    if (!file) return;
    const index = selection;
    source = {name: (file.name || "FLASH1M").split(/[\\/]/).pop(), size: file.size};
    try {
      const bytes = file.size === flashSize || file.size === flashSize + 16 ?
        await fileBytes(file) : null;
      if (index !== selection) return;
      const save = bytes ? inspectSave(bytes) : {status: "invalid", size: file.size};
      lastSave = save;
      report.dataset.state = save.recovered ? "warning" : save.status === "horizon" ? "ok" : "error";
      if (save.status === "horizon") {
        link.href = URL.createObjectURL(new Blob([bytes], {type: "application/octet-stream"}));
        link.download = saveCopyName();
        link.hidden = pendingTarget;
        countEvent("save-checked", "Horizon save checked");
      }
    } catch (error) {
      if (index !== selection) return;
      lastSave = undefined;
      errorCode = resourceFailure(error) ? "resource" : error?.code || "readError";
      report.dataset.state = "error";
      link.hidden = true;
    }
    render();
  });
  setTargetFilename(currentRomFilename, options.initialLang ?? null);
  report.textContent = idle;
  input.disabled = false;
  return Object.assign(render, {
    setTargetFilename,
    getTargetFilename: saveCopyName,
    saveRadios,
  });
}

export {validateRomFile, validateSelection, dumpSpec, diagnoseRom, diagnoseFile, inspectSave, saveReport, bindInspector};

const messages = {
  de: {
    choose: "Datei wählen",
    chooseFor: name => `Datei wählen: ${name}`,
    drop: "oder hier ablegen",
    waiting: "Datei fehlt",
    checking: "Wird geprüft …",
    romVerified: "Header und SHA-1 bestätigt",
    patchSelected: "Patchformat erkannt",
    oneFile: "Wähle genau eine Datei.",
    patchSize: "Der Patch ist größer als 64 MiB.",
    patchFormat: "Die Datei passt nicht zum gewählten Patchformat.",
    romZip: "Entpacke zuerst die ZIP-Datei. Wähle die .gba- oder .nds-Datei.",
    romSize: pin => `Die ROM muss ${pin.size_bytes / 2 ** 20} MiB groß sein.`,
    romCode: pin => `Falscher Spielcode. Erwartet: ${pin.game_code}.`,
    romRevision: pin => `Falsche Revision. Erwartet: Rev. ${pin.revision}.`,
    romSha1: "SHA-1 stimmt nicht mit dem Originalmodul überein.",
    readError: "Die Datei konnte nicht gelesen werden.",
    hostedPatchError: "Der offizielle beta-3.4.2-Patch konnte nicht geladen oder verifiziert werden. Lade die Seite neu und versuche es erneut.",
    patchError: "Die ROM konnte nicht erstellt werden. Prüfe, ob dein Patch zu beta-3.4.2 gehört und unbeschädigt ist.",
    target: "Das Ergebnis stimmt nicht mit der Prüfsumme der veröffentlichten ROM überein.",
    decompression: "Aktualisiere deinen Browser, um komprimierte HZMP-Pakete zu öffnen.",
    count: (verified, total) => `${verified} von ${total} bestätigt`,
    needFiles: "Wähle alle vier benötigten Original-ROMs (US, Rev. 0).",
    checkingPatch: "Eigener HZMP1-Patch wird geprüft …",
    checkPatch: "Prüfe den ausgewählten Patch.",
    ready: "Alle 4 Original-ROMs bestätigt — bereit zum Erstellen.",
    patchBadgeIncluded: "Patch enthalten · wird beim Erstellen geladen",
    patchBadgeInvalid: "Eigener Patch ungültig · Korrigiere ihn oder verwende den offiziellen Patch",
    patchBadgeChecking: "Eigener HZMP1-Patch wird geprüft …",
    patchBadgeCustom: "Eigener HZMP1-Patch aktiv · ROM-Prüfsumme wird geprüft",
    patchBadgeCustomVerified: lang => `Eigener HZMP1-Patch aktiv · Ziel-ROM (${lang}) bestätigt`,
    loadHostedPatch: "Offizieller beta-3.4.2-Multi-ROM-Patch wird geladen und geprüft …",
    loadHostedPatchFor: label => `Offizieller Multi-ROM-Patch (${label}) wird geladen und geprüft …`,
    readFiles: "ROMs werden gelesen …",
    assemble: "ROM wird erstellt und per SHA-256 geprüft …",
    done: "SHA-256 bestätigt. Deine ROM ist bereit.",
    doneFor: lang => `SHA-256 bestätigt (${lang}). Deine ROM ist bereit.`,
    download: "Geprüfte .gba herunterladen",
    action: "GBA-Spiel erstellen",
  },
  en: {
    choose: "Choose file",
    chooseFor: name => `Choose file for ${name}`,
    drop: "or drop it here",
    waiting: "Waiting for file",
    checking: "Checking file…",
    romVerified: "Header and SHA-1 verified",
    patchSelected: "Patch format recognized",
    oneFile: "Choose exactly one file.",
    patchSize: "The patch exceeds the 64 MiB stored size limit.",
    patchFormat: "This file does not match the selected patch format.",
    romZip: "Extract the ZIP first. Choose the .gba or .nds file.",
    romSize: pin => `The ROM must be ${pin.size_bytes / 2 ** 20} MiB.`,
    romCode: pin => `Wrong game code. Expected ${pin.game_code}.`,
    romRevision: pin => `Wrong revision. Expected Rev ${pin.revision}.`,
    romSha1: "SHA-1 does not match the original cartridge.",
    readError: "The file could not be read.",
    hostedPatchError: "Could not load or verify the official beta-3.4.2 patch. Reload the page and try again.",
    patchError: "The ROM could not be built. Check that the patch is for beta-3.4.2 and is intact.",
    target: "The output does not match the published ROM checksum.",
    decompression: "Update your browser to open compressed HZMP bundles.",
    count: (verified, total) => `${verified} of ${total} verified`,
    needFiles: "Choose all four required original ROMs (US, Rev 0).",
    checkingPatch: "Checking custom HZMP1 patch…",
    checkPatch: "Check the selected custom patch.",
    ready: "All 4 original ROMs verified — ready to build.",
    patchBadgeIncluded: "Patch included · downloads when you build",
    patchBadgeInvalid: "Invalid custom patch · Fix it or use the official patch",
    patchBadgeChecking: "Checking custom HZMP1 patch…",
    patchBadgeCustom: "Custom HZMP1 patch selected · ROM SHA-256 will be verified",
    patchBadgeCustomVerified: lang => `Custom HZMP1 patch active · ${lang} ROM verified`,
    loadHostedPatch: "Loading and verifying official beta-3.4.2 Multi-ROM patch…",
    loadHostedPatchFor: label => `Loading and verifying official Multi-ROM patch (${label})…`,
    readFiles: "Reading ROMs…",
    assemble: "Building the ROM and verifying SHA-256…",
    done: "SHA-256 verified. Your ROM is ready.",
    doneFor: lang => `SHA-256 verified (${lang}). Your ROM is ready.`,
    download: "Download verified .gba",
    action: "Build my GBA game",
  },
};

function bindPicker(zone, input, select) {
  input.addEventListener("change", () => {
    const file = !input.disabled && input.files.length === 1 ? input.files[0] : null;
    input.value = "";
    if (file) return select(file);
  });
  zone.addEventListener("dragover", event => {
    event.preventDefault();
    event.dataTransfer.dropEffect = input.disabled ? "none" : "copy";
    if (!input.disabled) zone.dataset.dragging = "";
  });
  zone.addEventListener("dragleave", event => {
    if (!zone.contains(event.relatedTarget)) delete zone.dataset.dragging;
  });
  zone.addEventListener("drop", event => {
    event.preventDefault();
    delete zone.dataset.dragging;
    if (input.disabled) return;
    const {files} = event.dataTransfer;
    select(files.length === 1 ? files[0] : null);
  });
}

export function startPatcher(root, options = {}) {
  const doc = options.doc ?? document;
  const de = doc.documentElement.lang === "de";
  const ui = messages[de ? "de" : "en"];
  const activePins = options.pins ?? PINS;
  const hostedPatches = options.patches ?? HOSTED_HZMP_PATCHES;
  const fetcher = options.fetcher ?? globalThis.fetch;
  const langKeys = Object.keys(hostedPatches);
  let selectedLang = (de && Object.hasOwn(hostedPatches, "de"))
    ? "de"
    : (Object.hasOwn(hostedPatches, "en") ? "en" : langKeys[0]);
  const find = id => root.querySelector("#" + id);
  const count = find("rom-count");
  const romSlots = find("rom-slots");
  const clearRoms = find("clear-roms");
  const result = find("patch-result");
  const progress = find("patch-progress");
  const assemble = find("assemble");
  const download = find("patch-download");
  const template = find("patch-file-template");
  const langPicker = find("rom-language-picker");
  const langOptions = find("rom-language-options");
  const patchBadge = find("hosted-patch-badge");
  const patchLink = find("hosted-patch-link");
  const patchSize = find("hosted-patch-size");
  const patchSha = find("hosted-patch-sha256");
  const customPatchShaRow = find("custom-patch-sha256-row");
  const customPatchSha = find("custom-patch-sha256");
  const romSha = find("hosted-rom-sha256");
  const alternateDetail = find("alternate-patch-detail");
  const alternateLabel = find("alternate-patch-label");
  const alternateLink = find("alternate-patch-link");
  const alternateSize = find("alternate-patch-size");
  const alternatePatchSha = find("alternate-patch-sha256");
  const alternateRomSha = find("alternate-rom-sha256");
  const outputFilenameEl = find("output-rom-filename");
  const outputNewGameEl = find("output-new-game");
  const outputContinueEl = find("output-continue");
  const customInput = find("custom-hzmp-file");
  const customClear = find("custom-hzmp-clear");
  const customName = find("custom-hzmp-name");
  const customStatus = find("custom-hzmp-status");
  const langRadios = [];
  let working = false;
  let downloadUrl;
  let customPatchFile = null;
  let customPatchError = false;
  let pendingCustomRead = false;
  let customSelection = 0;
  let selectedPackageTarget = null;
  let lastCustomMatchedSpec = null;
  let lastCustomPatchHash = null;
  const cachedHostedHzmp = new Map();

  function currentSpec() {
    return hostedPatches[selectedLang] ?? HOSTED_HZMP_PATCH;
  }

  function displaySpec() {
    return lastCustomMatchedSpec ?? selectedPackageTarget ?? currentSpec();
  }

  function errorMessage(error, fallback) {
    const diagnostic = patchDiagnostic(error, de);
    if (diagnostic) return diagnostic;
    const message = ui[error.code];
    return typeof message === "function" ? message(error.pin) : (message ?? ui[fallback]);
  }

  function state(selection = 0) {
    return {file: null, verified: false, selection, message: ui.waiting, status: ""};
  }

  function drawFile(slot, entry) {
    slot.name.textContent = entry.file?.name ?? "";
    slot.status.textContent = entry.message;
    slot.status.dataset.state = entry.status;
  }

  function createSlot(id) {
    const card = template.content.firstElementChild.cloneNode(true);
    const input = card.querySelector("input");
    const detail = card.querySelector(".patch-file-detail");
    const status = card.querySelector(".patch-file-badge");
    detail.id = id + "-detail";
    status.id = id + "-status";
    input.setAttribute("aria-describedby", detail.id + " " + status.id);
    card.querySelector(".patch-file-choose").textContent = ui.choose;
    card.querySelector(".patch-file-drop").textContent = ui.drop;
    return {
      card, input, detail, status,
      title: card.querySelector("strong"),
      name: card.querySelector(".patch-file-name"),
    };
  }

  function labelSlot(slot, title, detail, accept) {
    slot.title.textContent = title;
    const [spec, ...hashes] = detail.split("\n");
    slot.detail.textContent = spec;
    slot.card.querySelector(".slot-hashes p").textContent = hashes.join("\n");
    slot.input.accept = accept;
    slot.input.setAttribute("aria-label", ui.chooseFor(title));
  }

  function clearDownload() {
    if (downloadUrl) URL.revokeObjectURL(downloadUrl);
    downloadUrl = undefined;
    download.removeAttribute("href");
    download.hidden = true;
  }

  function syncHostedPatchUi(preserveOverride = false) {
    const spec = displaySpec();
    const unknown = pendingCustomRead || customPatchError || (customPatchFile && !selectedPackageTarget && !lastCustomMatchedSpec);
    const activeLang = spec.lang ?? selectedLang;
    const referenceSpec = hostedPatches[activeLang] ?? spec;
    if (patchLink && referenceSpec.url) {
      patchLink.href = referenceSpec.url.replace(/^\.\//, "");
      patchLink.textContent = referenceSpec.filename;
    }
    if (patchSize && referenceSpec.size_bytes !== undefined) {
      patchSize.textContent = referenceSpec.size_bytes.toLocaleString(de ? "de-DE" : "en-US") + (de ? " Byte" : " bytes");
    }
    if (patchSha && referenceSpec.sha256) patchSha.textContent = referenceSpec.sha256;
    const targetSha = spec.target_rom_sha256 ?? spec.sha256 ?? referenceSpec.target_rom_sha256;
    if (romSha && targetSha) romSha.textContent = targetSha;
    if (customPatchShaRow) {
      const showCustomHash = Boolean(customPatchFile && lastCustomPatchHash);
      customPatchShaRow.hidden = !showCustomHash;
      if (customPatchSha) customPatchSha.textContent = showCustomHash ? lastCustomPatchHash : "";
    }
    if (alternateDetail) {
      const otherKey = langKeys.find(code => code !== activeLang);
      if (otherKey) {
        const other = hostedPatches[otherKey];
        alternateDetail.hidden = false;
        if (alternateLabel) alternateLabel.textContent = de ? (other.label_de ?? otherKey.toUpperCase()) : (other.label_en ?? otherKey.toUpperCase());
        if (alternateLink) {
          alternateLink.href = other.url.replace(/^\.\//, "");
          alternateLink.textContent = other.filename;
        }
        if (alternateSize) {
          alternateSize.textContent = other.size_bytes.toLocaleString(de ? "de-DE" : "en-US") + (de ? " Byte" : " bytes");
        }
        if (alternatePatchSha) alternatePatchSha.textContent = other.sha256;
        if (alternateRomSha && other.target_rom_sha256) alternateRomSha.textContent = other.target_rom_sha256;
      } else {
        alternateDetail.hidden = true;
      }
    }
    const activeFilename = spec.rom_filename ?? referenceSpec.rom_filename ?? options.outputFilename ?? OUTPUT_FILENAME;
    if (outputFilenameEl) outputFilenameEl.textContent = unknown
      ? (de ? "die erstellte .gba-Datei" : "the downloaded .gba file") : activeFilename;
    const isDeRom = activeLang === "de";
    if (outputNewGameEl) outputNewGameEl.textContent = unknown ? "New Game / NEUES SPIEL" : isDeRom ? "NEUES SPIEL" : "New Game";
    if (outputContinueEl) outputContinueEl.textContent = unknown ? "Continue / WEITER" : isDeRom ? "WEITER" : "Continue";
    if (patchBadge) {
      if (pendingCustomRead) {
        patchBadge.textContent = ui.patchBadgeChecking;
        patchBadge.dataset.state = "";
      } else if (customPatchError) {
        patchBadge.textContent = ui.patchBadgeInvalid;
        patchBadge.dataset.state = "error";
      } else if (customPatchFile && lastCustomMatchedSpec) {
        patchBadge.textContent = ui.patchBadgeCustomVerified(romLanguageName(lastCustomMatchedSpec, de));
        patchBadge.dataset.state = "ok";
      } else {
        patchBadge.textContent = customPatchFile ? ui.patchBadgeCustom : ui.patchBadgeIncluded;
        patchBadge.dataset.state = "ok";
      }
    }
    for (const radio of langRadios) radio.checked = radio.value === activeLang;
    options.onTargetChange?.(unknown ? null : activeFilename, activeLang, {preserveOverride, pending: pendingCustomRead});
  }

  function clearCustomPatch() {
    customSelection++;
    pendingCustomRead = false;
    customPatchFile = null;
    customPatchError = false;
    selectedPackageTarget = null;
    lastCustomMatchedSpec = null;
    lastCustomPatchHash = null;
    if (customName) customName.textContent = "";
    if (customStatus) {
      customStatus.textContent = "";
      customStatus.dataset.state = "";
    }
    if (customClear) customClear.hidden = true;
  }

  if (langPicker && langOptions) {
    if (langKeys.length > 1) {
      langPicker.hidden = false;
      for (const code of langKeys) {
        const spec = hostedPatches[code];
        const label = doc.createElement("label");
        label.className = "rom-language-option";
        const radio = doc.createElement("input");
        radio.type = "radio";
        radio.name = "rom-language";
        radio.value = code;
        radio.checked = code === selectedLang;
        radio.addEventListener("change", () => {
          if (working || !radio.checked) return;
          selectedLang = code;
          clearCustomPatch();
          syncHostedPatchUi();
          updateAction();
        });
        const text = doc.createElement("span");
        text.textContent = de ? (spec.label_de ?? code.toUpperCase()) : (spec.label_en ?? code.toUpperCase());
        label.append(radio, text);
        langOptions.append(label);
        langRadios.push(radio);
      }
    } else {
      langPicker.hidden = true;
    }
  }

  if (customInput) {
    customInput.addEventListener("change", async () => {
      const file = customInput.files[0];
      customInput.value = "";
      if (working || !file) return;
      const selection = ++customSelection;
      pendingCustomRead = true;
      customPatchFile = null;
      customPatchError = false;
      selectedPackageTarget = null;
      lastCustomMatchedSpec = null;
      lastCustomPatchHash = null;
      if (customName) customName.textContent = file.name;
      if (customStatus) {
        customStatus.textContent = ui.checking;
        customStatus.dataset.state = "";
      }
      if (customClear) customClear.hidden = false;
      syncHostedPatchUi();
      updateAction();
      try {
        await checkPatchFile(file, "hzmp");
        if (selection !== customSelection) return;
        const spec = await knownPatchTarget(file, hostedPatches);
        if (selection !== customSelection) return;
        selectedPackageTarget = spec;
        pendingCustomRead = false;
        customPatchFile = file;
        customPatchError = false;
        if (customStatus) {
          customStatus.textContent = spec
            ? (de ? "Offizieller Patch erkannt · " : "Official patch recognized · ") + romLanguageName(spec, de)
            : ui.patchSelected;
          customStatus.dataset.state = "ok";
        }
      } catch (error) {
        if (selection !== customSelection) return;
        pendingCustomRead = false;
        customPatchFile = null;
        customPatchError = true;
        if (customStatus) {
          customStatus.textContent = errorMessage(error, "patchFormat");
          customStatus.dataset.state = "error";
        }
      }
      syncHostedPatchUi(true);
      updateAction();
    });
  }

  if (customClear) {
    customClear.addEventListener("click", () => {
      if (working) return;
      clearCustomPatch();
      syncHostedPatchUi();
      updateAction();
    });
  }

  async function selectFile(slot, entry, file, validate, verifiedMessage) {
    const selection = ++entry.selection;
    entry.file = file;
    entry.verified = false;
    entry.message = file ? ui.checking : ui.oneFile;
    entry.status = file ? "" : "error";
    drawFile(slot, entry);
    updateAction();
    if (!file) return;
    try {
      await validate(file, () => selection === entry.selection);
      if (selection !== entry.selection) return;
      entry.verified = true;
      entry.message = verifiedMessage;
      entry.status = "ok";
    } catch (error) {
      if (selection !== entry.selection) return;
      entry.message = error.diagnostic ?? errorMessage(error, "readError");
      entry.status = "error";
    }
    drawFile(slot, entry);
    updateAction();
  }

  const roms = new Map(activePins.sources.map(pin => {
    const entry = state();
    const slot = createSlot(pin.id);
    const accept = pin.platform === "gba" ? ".gba" : ".nds,.srl";
    labelSlot(slot, pin.title.split(" (")[0],
      dumpSpec(pin), accept);
    drawFile(slot, entry);
    bindPicker(slot.card, slot.input, file => selectFile(slot, entry, file,
      (chosen, current) => validateSelection(chosen, pin, de, current), ui.romVerified));
    romSlots.append(slot.card);
    return [pin.id, {entry, slot}];
  }));

  function ready() {
    const required = activePins.sources;
    const verified = required.filter(pin => roms.get(pin.id).entry.verified).length;
    const message = ui.count(verified, required.length);
    if (count.textContent !== message) count.textContent = message;
    return verified === required.length && !pendingCustomRead && !customPatchError;
  }

  function setResult(message, state = "") {
    if (result.textContent !== message) result.textContent = message;
    result.dataset.state = state;
  }

  let saveSelected = false;
  function syncSelection() {
    const hasRoms = Boolean(downloadUrl) ||
      Array.from(roms.values()).some(({entry}) => entry.file || entry.status === "error");
    clearRoms.hidden = !hasRoms;
    root.dataset.hasSelection = String(Boolean(hasRoms || saveSelected || pendingCustomRead ||
      customPatchFile || customPatchError));
  }

  clearRoms.addEventListener("click", () => {
    if (working) return;
    for (const {entry, slot} of roms.values()) {
      // Invalidate any outstanding file read before the next selection.
      Object.assign(entry, state(entry.selection + 1));
      slot.input.value = "";
      drawFile(slot, entry);
    }
    updateAction();
    romSlots.querySelector("input").focus();
  });

  function updateAction() {
    clearDownload();
    syncSelection();
    const canAssemble = ready();
    assemble.disabled = working || !canAssemble;
    if (pendingCustomRead) setResult(ui.checkingPatch);
    else if (customPatchError) setResult(ui.checkPatch);
    else setResult(canAssemble ? ui.ready : ui.needFiles);
  }

  function setWorking(value) {
    working = value;
    clearRoms.disabled = value;
    for (const control of Array.from(roms.values(), ({slot}) => slot.input)) {
      control.disabled = value;
    }
    for (const radio of langRadios) radio.disabled = value;
    if (customInput) customInput.disabled = value;
    if (customClear) customClear.disabled = value;
    progress.hidden = !value;
    assemble.disabled = value || !ready();
  }

  assemble.addEventListener("click", async () => {
    if (working || !ready()) return;
    clearDownload();
    setWorking(true);
    try {
      const files = activePins.sources.map(pin => roms.get(pin.id).entry.file);
      let matched = null;
      let output;
      let customHash = null;
      if (customPatchFile) {
        setResult(ui.readFiles);
        const customBytes = await fileBytes(customPatchFile);
        customHash = await digest("SHA-256", customBytes);
        output = await applyPatchFiles("hzmp", files, customBytes, () => setResult(ui.assemble), {
          custom: true,
          pins: activePins,
          patches: hostedPatches,
          onMatch: target => { matched = target; },
        });
      } else {
        const spec = currentSpec();
        if (!cachedHostedHzmp.has(selectedLang)) {
          const label = de ? (spec.label_de ?? selectedLang.toUpperCase()) : (spec.label_en ?? selectedLang.toUpperCase());
          setResult(langKeys.length > 1 ? ui.loadHostedPatchFor(label) : ui.loadHostedPatch);
          cachedHostedHzmp.set(selectedLang, await loadHostedHzmpPatch(fetcher, spec));
        }
        setResult(ui.readFiles);
        output = await applyPatchFiles("hzmp", files, cachedHostedHzmp.get(selectedLang),
          () => setResult(ui.assemble), {
            spec,
            pins: activePins,
            patches: hostedPatches,
            onMatch: target => { matched = target; },
          });
      }
      const targetSpec = matched ?? currentSpec();
      if (customPatchFile) {
        lastCustomMatchedSpec = targetSpec;
        lastCustomPatchHash = customHash;
        syncHostedPatchUi(true);
      } else {
        options.onTargetChange?.(targetSpec.rom_filename ?? options.outputFilename ?? OUTPUT_FILENAME,
          targetSpec.lang ?? selectedLang, {preserveOverride: true});
      }
      const targetName = targetSpec.rom_filename ?? options.outputFilename ?? OUTPUT_FILENAME;
      downloadUrl = URL.createObjectURL(new Blob([output], {type: "application/octet-stream"}));
      download.href = downloadUrl;
      download.download = targetName;
      download.hidden = false;
      if (outputFilenameEl) outputFilenameEl.textContent = targetName;
      setResult(langKeys.length > 1 || customPatchFile
        ? ui.doneFor(romLanguageName(targetSpec, de))
        : ui.done, "ok");
      download.focus();
      if (customPatchFile) countEvent("rom-built-custom", "ROM built (Custom)");
      else if (selectedLang === "de") countEvent("rom-built-de", "ROM built (DE)");
      else if (selectedLang === "en") countEvent("rom-built-en", "ROM built (EN)");
    } catch (error) {
      setResult(errorMessage(error, "patchError"), "error");
      result.focus();
    } finally {
      setWorking(false);
    }
  });

  assemble.textContent = ui.action;
  download.textContent = ui.download;
  syncHostedPatchUi();
  updateAction();
  root.hidden = false;
  return {
    roms,
    langRadios,
    setSaveSelected(selected) {
      saveSelected = selected;
      syncSelection();
    },
    getSelectedLang: () => selectedLang,
    getCachedLangs: () => Array.from(cachedHostedHzmp.keys()),
  };
}

if (typeof document !== "undefined") {
  const isGermanPage = () => document.documentElement.lang === "de";
  const defaultLang = isGermanPage() && Object.hasOwn(HOSTED_HZMP_PATCHES, "de") ? "de" : "en";
  const defaultRomFilename = HOSTED_HZMP_PATCHES[defaultLang]?.rom_filename ?? OUTPUT_FILENAME;
  const inspector = document.querySelector("#saves");
  const root = document.querySelector("#patcher");
  let patcher;
  const inspectorApi = inspector
    ? bindInspector(inspector, defaultRomFilename, isGermanPage, {
        initialLang: defaultLang,
        onSelectionChange(selected) {
          if (patcher) patcher.setSaveSelected(selected);
          else if (root) root.dataset.hasSelection = String(selected);
        },
      })
    : null;
  if (root && globalThis.crypto?.subtle) {
    patcher = startPatcher(root, {
      onTargetChange: inspectorApi?.setTargetFilename,
    });
  } else if (root) {
    document.querySelector("#patcher-unsupported").hidden = false;
  }
}
