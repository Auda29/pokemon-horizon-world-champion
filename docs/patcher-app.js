// Release pins mirror config/multirom-inputs.json and config/release-beta-3.0.0.json.
export const PINS = {
  "release_version": "beta-3.0.0",
  "target_rom_sha256": "891bfcf8b0da69a90e9c72dc7ae2e19d4452be3f058a2fb9cb555fa101bb4eb7",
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
export const OUTPUT_FILENAME = "pokemon-horizon-world-champion-beta-3.0.0.gba";
export const HOSTED_HZMP_PATCH = {
  "url": "./patches/pokemon-horizon-world-champion-beta-3.0.0.hzmp",
  "filename": "pokemon-horizon-world-champion-beta-3.0.0.hzmp",
  "size_bytes": 9323173,
  "sha256": "487870159cc52ffb70eea3b3d39a47ac1471b6386ecd8fb078e1afa5b3e26de2",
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

function verifyOfficialHzmp(manifest, pins, filename) {
  require(!manifest.custom_inputs, "This HZMP1 bundle uses custom test inputs. Select an official retail bundle.");
  require(manifest.release_version === pins.release_version && manifest.sources.length === pins.sources.length,
    "This bundle is for a different Horizon release or input set.");
  for (const [slot, pin] of pins.sources.entries()) {
    require(["id", "platform", "game_code", "revision", "size_bytes", "sha1"]
      .every(field => manifest.sources[slot][field] === pin[field]), "Bundle input pin mismatch for " + pin.title + ".");
  }
  require(manifest.target.filename === filename && manifest.target.sha256 === pins.target_rom_sha256 &&
    manifest.target.size_bytes === pins.target_rom_size_bytes, "The bundle target differs from the beta-3.0.0 release pins.", "target");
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
  if (official) verifyOfficialHzmp(manifest, official.pins, official.filename);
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
  require(await digest("SHA-256", output) === target.sha256, "Target SHA-256 mismatch", "target");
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
  return messages[resourceFailure(error) ? "resource" : error.code]?.[de ? 1 : 0];
}

async function fileBytes(file, end) {
  try {
    return new Uint8Array(await (end === undefined ? file : file.slice(0, end)).arrayBuffer());
  } catch (error) {
    if (resourceFailure(error)) throw error;
    require(false, "Could not read the file.", "readError");
  }
}

async function verifyOfficialPatch(patch, spec = HOSTED_HZMP_PATCH) {
  checkPatchSize(patch.length);
  require(patch.length === spec.size_bytes && hasMagic(patch, "HZMP1\0") &&
    await digest("SHA-256", patch) === spec.sha256, "Official bundle SHA-256 mismatch.", "patchHash");
}

async function applyOfficial(mode, sources, patch, pins, filename) {
  if (mode === "hzmp") await verifyOfficialPatch(patch);
  return applyCustom(mode, sources, patch, pins, filename);
}

// Custom bundles still have to reproduce the pinned release from verified retail inputs.
async function applyCustom(mode, sources, patch, pins, filename) {
  require(mode === "hzmp" || mode === "bps", "Unknown patch format");
  // Switching to BPS can hide a still-running NDS picker.
  await pendingValidation;
  if (mode === "hzmp") return applyHzmp(sources, patch, {pins, filename});
  require(sources.length === 1, "Select an Emerald cartridge dump.");
  const input = sources[0];
  const source = input instanceof Uint8Array ? input : await readRomFile(input, pins.sources[0]);
  await validateRetailRom(source, pins.sources[0]);
  const output = applyBps(source, patch);
  require(output.length === pins.target_rom_size_bytes &&
    await digest("SHA-256", output) === pins.target_rom_sha256, "Patched ROM does not match the beta-3.0.0 SHA-256.", "target");
  return output;
}


export {applyBps, applyHzmp, applyOfficial, applyCustom, patchDiagnostic, fileBytes, checkPatchSize, validateRetailRom};

const patchMagic = {hzmp: "HZMP1\0", bps: "BPS1"};

export async function checkPatchFile(file, mode) {
  checkPatchSize(file.size);
  require(Object.hasOwn(patchMagic, mode), "Unknown patch format");
  const magic = patchMagic[mode];
  const header = await fileBytes(file, magic.length);
  require(hasMagic(header, magic), "Invalid patch signature.", "patchFormat");
}

function sourcesFor(mode) {
  return mode === "hzmp" ? PINS.sources : PINS.sources.slice(0, 1);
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

export async function applyPatchFiles(mode, romFiles, patchFile, onAssemble = () => {}) {
  const isRawPatch = patchFile instanceof Uint8Array;
  if (isRawPatch) {
    checkPatchSize(patchFile.length);
    require(Object.hasOwn(patchMagic, mode) && hasMagic(patchFile, patchMagic[mode]),
      "Invalid patch signature.", "patchFormat");
  } else {
    await checkPatchFile(patchFile, mode);
  }
  const pins = sourcesFor(mode);
  require(romFiles.length === pins.length, "Incorrect number of cartridge dumps");
  let patch;
  if (isRawPatch) {
    patch = patchFile;
  } else {
    checkPatchSize(patchFile.size);
    patch = await fileBytes(patchFile);
  }
  onAssemble();
  return applyOfficial(mode, romFiles, patch, PINS, OUTPUT_FILENAME);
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
        (counter !== undefined && generation !== counter) || generation % 2 !== slot) return null;
    counter = generation;
    const block = id === 0 ? 0 : id < 5 ? 1 : 2;
    const index = id - [0, 1, 5][block];
    candidates = candidates.filter(name => {
      const size = Math.min(chunkSize, layouts[name][block] - index * chunkSize);
      let sum = 0;
      for (let pos = 0; pos < size; pos += 4) sum = (sum + data.getUint32(pos, true)) >>> 0;
      return ((sum + (sum >>> 16)) & 65535) === data.getUint16(4086, true);
    });
    if (!candidates.length) return null;
    chunks[id] = sector.subarray(0, chunkSize);
  }
  const block = new Uint8Array(4 * chunkSize);
  for (let id = 1; id <= 4; id++) block.set(chunks[id], (id - 1) * chunkSize);
  return {counter, block, candidates};
}

// Map groups in the linked M5 world. Location is the saved warp at +4,
// independent of the home bank. Stadium is outside all four regional banks.
// Generated by gba_m182_verify.py --write-tables from the linked M5 ROM.
const mapCounts = [57,5,5,6,7,8,9,7,7,14,8,17,10,23,13,15,15,2,2,2,3,1,1,1,108,61,89,2,1,13,1,1,3,1,5,123,60,62,4,6,8,10,6,8,20,10,8,2,10,4,2,2,1,1,1,2,2,3,2,3,2,1,1,6,5,5,8,8,5,5,1,1,1,2,1,127,2,14,90,6,127,127,87,7,62];
const retiredMaps = [[8704,8708],[8967,8970],[8972,8989],[8999,9001],[9019,9031],[9035,9040],[9048,9054],[9056,9082],[9216,9275],[9481,9481],[9484,9490],[9517,9533],[11279,11279],[11776,11780],[12032,12033],[15616,15616],[16128,16133],[16384,16388],[16640,16644],[16896,16903],[17152,17159],[17408,17412],[17664,17668],[17920,17920],[18176,18176],[18432,18432],[18688,18689],[18944,18944],[20225,20225]];
const validLayouts = [[1,450],[452,454],[457,462],[465,465],[467,467],[473,473],[481,489],[491,523],[527,527],[531,545],[554,563],[571,572],[574,578],[581,590],[592,599],[602,604],[609,613],[621,623],[625,631],[665,665],[668,668],[675,678],[680,681],[710,710],[786,1435]];
const hoennGroups = mapCounts.slice(0, 34);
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
  // CheckSaveSlot validates HZSV before GetSaveValidStatus compares counters.
  // A newer unsupported version blocks Continue, a bad CRC permits fallback.
  let warning;
  const [a, b] = [0, 1].map(index => {
    const slot = readSlot(flash, index);
    if (!slot) return null;
    const save = inspectSlot(slot);
    if (save.nativeInvalid) warning = save;
    return save.status === "invalid" ? null : save;
  });
  const selected = !a || (b && ((b.counter - a.counter) >>> 0) < 0x80000000) ? b : a;
  if (selected?.status === "horizon" && warning && ((warning.counter - selected.counter) >>> 0) < 0x80000000) {
    return {...selected, recovered: warning};
  }
  return selected ?? warning ?? {status: "invalid"};
}

function inspectSlot({counter, block, candidates}) {
  const invalid = {status: "invalid"};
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
  if (!(number < mapCounts[group]) || inRanges(group * 256 + number, retiredMaps) ||
      !inRanges(layout, validLayouts) || block[0x234] > 6) {
    return {...invalid, nativeInvalid: true, counter, group, number, layout, party: block[0x234]};
  }
  const extended = Boolean(record[406] || record.subarray(479, 483).some(Boolean));
  const flags = 16 + 2 * 96 + 4; // Hoenn story flags 200 and 208..215.
  return {status: "horizon", extended, counter, crc, home: regions[record[12]], current: mapRegion(block[4], block[5]),
    badges, total, qualifications: record[13], champion: Boolean(record[flags + 25] & 1), titles: record[flags + 26]};
}

function saveReport(save, de = false) {
  if (save.size !== undefined) {
    const size = save.size.toLocaleString(de ? "de-DE" : "en-US");
    return de ? `${size} Byte. Erwartet werden 131.072 oder 131.088 Byte. Exportiere den im Spiel gespeicherten Spielstand (.sav/.srm) aus mGBA, Delta oder RetroArch. Emulator-Savestates sind ungeeignet.` :
      `${size} bytes. Expected 131,072 or 131,088 bytes. Export a raw battery save (.sav/.srm) from mGBA, Delta or RetroArch. Emulator save states are unsupported.`;
  }
  if (save.recovered) {
    const prefix = de ? "Älterer gültiger Speicherstand" : "Older valid save";
    return saveReport(save.recovered, de) + "\n" + prefix + "\n" + saveReport({...save, recovered: null}, de);
  }
  if (save.nativeInvalid) {
    const details = `${save.group}:${save.number} · Layout ${save.layout} · Team ${save.party}`;
    return (de ? "HZSV v3 intakt. Continue nicht bestätigt. Ungültige Karte, Layout-ID oder Teamgröße. " :
      "HZSV v3 integrity passed. Continue unverified. Invalid map, layout ID or party size. ") + details;
  }
  if (save.status === "invalid") return de ? "Ungültiger oder beschädigter Spielstand. Prüfe deine Sicherung." :
    "Invalid or corrupt save. Check your backup.";
  const counter = (de ? "Speicherzähler " : "Save counter ") + save.counter;
  if (save.status === "unsupported") return de ? "Nicht unterstützte HZSV-Version. Original sichern." :
    "Unsupported HZSV version. Keep the original file.";
  if (save.status === "emerald") return (de ? "Smaragd-Spielstand ohne Horizon. Kein Upgrade möglich." :
    "Non-Horizon Emerald save. Incompatible with Horizon.") + "\n" + counter;
  const qualifications = ["Red", "Hoenn", "Sinnoh"].filter((_, bit) => save.qualifications & (1 << bit));
  const progress = save.champion ? (de ? "Weltmeister" : "World Champion") :
    save.qualifications === 7 ? (de ? "Qualifiziert" : "Qualified") : (de ? "Noch nicht qualifiziert" : "Not yet qualified");
  return [de ? "Gültiger Horizon-Spielstand · HZSV v3" : "Valid Horizon HZSV v3", counter + " · CRC32 " +
    save.crc.toString(16).padStart(8, "0"),
    (de ? "Heimatregion " : "Home region ") + save.home + (de ? " · Aktuelle Region " : " · Current region ") +
      (save.current ?? (de ? "Unbekannt" : "Unknown")),
    (de ? "Orden insgesamt " : "Career badges ") + save.total + "/32",
    ["Kanto", "Johto", "Hoenn", "Sinnoh"].map(name => name + " " + save.badges[name] + "/8").join(" · "),
    (de ? "Qualifikationen " : "Qualifications ") + qualifications.length + "/3 " + qualifications.join(", "),
    (de ? "Weltmeisterschaft · " : "World Championship · ") + progress + (de ? " · Titel " : " · Titles ") + save.titles,
    de ? "Continue-Ort geprüft" : "Verified Continue location",
    de ? "Kompatibel mit beta-3.0.0 über Continue" : "Compatible with beta-3.0.0 via Continue",
    ...(save.extended ? [de ? "Enthält Beta-Daten. Bewahre die Sicherung für ältere Versionen auf." :
      "Contains beta data. Keep your backup for older versions."] : [])].join("\n");
}

function bindInspector(root, filename, isGerman) {
  const input = root.querySelector("#save-file");
  const report = root.querySelector("#save-report");
  const link = root.querySelector("#save-download");
  let selection = 0;
  let lastSave;
  input.addEventListener("change", async () => {
    const index = ++selection;
    const file = input.files[0];
    input.value = "";
    lastSave = undefined;
    if (!link.hidden) URL.revokeObjectURL(link.href);
    link.hidden = true;
    link.removeAttribute("href");
    report.textContent = "";
    if (!file) return;
    try {
      const bytes = file.size === flashSize || file.size === flashSize + 16 ?
        await fileBytes(file) : null;
      if (index !== selection) return;
      const save = bytes ? inspectSave(bytes) : {status: "invalid", size: file.size};
      lastSave = save;
      report.textContent = saveReport(save, isGerman());
      report.dataset.state = save.status === "horizon" ? "ok" : "error";
      if (save.status === "horizon") {
        link.href = URL.createObjectURL(new Blob([bytes], {type: "application/octet-stream"}));
        link.download = filename.replace(/\.gba$/, ".sav");
        link.hidden = false;
      }
    } catch (error) {
      if (index === selection) report.textContent = patchDiagnostic(error, isGerman()) ??
        patchDiagnostic({code: "readError"}, isGerman());
    }
  });
  return () => {
    if (lastSave) report.textContent = saveReport(lastSave, isGerman());
  };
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
    hostedPatchError: "Der offizielle beta-3.0.0-Patch konnte nicht geladen oder verifiziert werden. Lade die Seite neu und versuche es erneut.",
    patchError: "Die ROM konnte nicht erstellt werden. Prüfe, ob dein Patch zu beta-3.0.0 gehört und unbeschädigt ist.",
    target: "Das Ergebnis stimmt nicht mit der Prüfsumme der veröffentlichten ROM überein.",
    decompression: "Aktualisiere deinen Browser, um komprimierte HZMP-Pakete zu öffnen.",
    count: (verified, total) => `${verified} von ${total} bestätigt`,
    needFiles: "Wähle alle vier benötigten Original-ROMs (US, Rev. 0).",
    ready: "Alle 4 Original-ROMs bestätigt — bereit zum Erstellen.",
    loadHostedPatch: "Offizieller beta-3.0.0-Multi-ROM-Patch wird geladen und geprüft …",
    readFiles: "ROMs werden gelesen …",
    assemble: "ROM wird erstellt und per SHA-256 geprüft …",
    done: "SHA-256 bestätigt. Deine ROM ist bereit.",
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
    hostedPatchError: "Could not load or verify the official beta-3.0.0 patch. Reload the page and try again.",
    patchError: "The ROM could not be built. Check that the patch is for beta-3.0.0 and is intact.",
    target: "The output does not match the published ROM checksum.",
    decompression: "Update your browser to open compressed HZMP bundles.",
    count: (verified, total) => `${verified} of ${total} verified`,
    needFiles: "Choose all four required original ROMs (US, Rev 0).",
    ready: "All 4 original ROMs verified — ready to build.",
    loadHostedPatch: "Loading and verifying official beta-3.0.0 Multi-ROM patch…",
    readFiles: "Reading ROMs…",
    assemble: "Building the ROM and verifying SHA-256…",
    done: "SHA-256 verified. Your ROM is ready.",
    download: "Download verified .gba",
    action: "Build my GBA game",
  },
};

function bindPicker(zone, input, select) {
  input.addEventListener("change", () => {
    if (!input.disabled && input.files.length === 1) select(input.files[0]);
    input.value = "";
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

function startPatcher(root) {
  const de = document.documentElement.lang === "de";
  const ui = messages[de ? "de" : "en"];
  const find = id => root.querySelector("#" + id);
  const count = find("rom-count");
  const romSlots = find("rom-slots");
  const result = find("patch-result");
  const progress = find("patch-progress");
  const assemble = find("assemble");
  const download = find("patch-download");
  const template = find("patch-file-template");
  let working = false;
  let downloadUrl;
  let cachedHostedHzmp = null;

  function errorMessage(error, fallback) {
    const diagnostic = patchDiagnostic(error, de);
    if (diagnostic) return diagnostic;
    const message = ui[error.code];
    return typeof message === "function" ? message(error.pin) : (message ?? ui[fallback]);
  }

  function state() {
    return {file: null, verified: false, selection: 0, message: ui.waiting, status: ""};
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
    slot.detail.textContent = detail;
    slot.input.accept = accept;
    slot.input.setAttribute("aria-label", ui.chooseFor(title));
  }

  function clearDownload() {
    if (downloadUrl) URL.revokeObjectURL(downloadUrl);
    downloadUrl = undefined;
    download.removeAttribute("href");
    download.hidden = true;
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

  const roms = new Map(PINS.sources.map(pin => {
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
    const required = PINS.sources;
    const verified = required.filter(pin => roms.get(pin.id).entry.verified).length;
    const message = ui.count(verified, required.length);
    if (count.textContent !== message) count.textContent = message;
    return verified === required.length;
  }

  function setResult(message, state = "") {
    if (result.textContent !== message) result.textContent = message;
    result.dataset.state = state;
  }

  function updateAction() {
    clearDownload();
    const canAssemble = ready();
    assemble.disabled = working || !canAssemble;
    setResult(canAssemble ? ui.ready : ui.needFiles);
  }

  function setWorking(value) {
    working = value;
    for (const control of Array.from(roms.values(), ({slot}) => slot.input)) {
      control.disabled = value;
    }
    progress.hidden = !value;
    assemble.disabled = value || !ready();
  }

  assemble.addEventListener("click", async () => {
    if (working || !ready()) return;
    clearDownload();
    setWorking(true);
    try {
      const files = PINS.sources.map(pin => roms.get(pin.id).entry.file);
      if (!cachedHostedHzmp) {
        setResult(ui.loadHostedPatch);
        cachedHostedHzmp = await loadHostedHzmpPatch();
      }
      setResult(ui.readFiles);
      const output = await applyPatchFiles("hzmp", files, cachedHostedHzmp, () => setResult(ui.assemble));
      downloadUrl = URL.createObjectURL(new Blob([output], {type: "application/octet-stream"}));
      download.href = downloadUrl;
      download.download = OUTPUT_FILENAME;
      download.hidden = false;
      setResult(ui.done, "ok");
      download.focus();
    } catch (error) {
      setResult(errorMessage(error, "patchError"), "error");
      result.focus();
    } finally {
      setWorking(false);
    }
  });

  assemble.textContent = ui.action;
  download.textContent = ui.download;
  updateAction();
  root.hidden = false;
}

if (typeof document !== "undefined") {
  const inspector = document.querySelector("#saves");
  if (inspector) bindInspector(inspector, OUTPUT_FILENAME, () => document.documentElement.lang === "de");
  const root = document.querySelector("#patcher");
  if (root && globalThis.crypto?.subtle) startPatcher(root);
  else if (root) document.querySelector("#patcher-unsupported").hidden = false;
}
