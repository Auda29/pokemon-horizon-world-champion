"""Read and write HZMP1 multi-source patches using only the standard library."""

from __future__ import annotations

import hashlib
import json
import re
import struct
import zlib
from array import array
from bisect import bisect_right
from dataclasses import dataclass
from typing import Sequence

MAGIC = b"HZMP1\x00"
VERSION = 1
RAW, ZLIB = range(2)
INSERT, SOURCE_COPY, TARGET_COPY = range(3)
HEADER = struct.Struct("<6sHI")
U32 = struct.Struct("<I")
U32_MAX = (1 << 32) - 1
TRAILER_BYTES = 36
MAX_MANIFEST_BYTES = 1 << 20
MAX_TARGET_BYTES = 32 << 20
# Limit the complete stored patch, including metadata and checksums, to 64 MiB.
MAX_PATCH_BYTES = 64 << 20
MAX_SOURCES = 256
# A one-byte SourceCopy can use one opcode, two index bytes, five offset bytes,
# and one length byte. No other command can use more bytes per byte of output.
MAX_ACTION_BYTES_PER_OUTPUT = 9
BLOCK_BYTES = 9
SOURCE_STRIDE = 8
# Any 16-byte source interval contains a complete aligned seed. Shorter
# matches rarely justify a separate donor range in the streaming decoder.
MIN_SOURCE_BYTES = BLOCK_BYTES + SOURCE_STRIDE - 1
MAX_SEED_HITS = 16
TARGET_INDEX_ENTRIES = 1 << 21
HEADER_OFFSETS = {"gba": (0xAC, 0xBC), "nds": (0x0C, 0x1E)}
SOURCE_FIELDS = {"id", "title", "platform", "game_code", "revision", "size_bytes", "sha1"}
TARGET_FIELDS = {"filename", "size_bytes", "sha256", "crc32"}


class HzmpError(ValueError):
    """Malformed or incompatible HZMP1 patch."""


@dataclass(frozen=True)
class HzmpInfo:
    manifest: dict
    compression: int
    payload_bytes: int
    action_bytes: int
    source_copy_bytes: tuple[int, ...]
    target_copy_bytes: int
    insert_bytes: int


def canonical_json(value: dict) -> bytes:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")


def valid_hex(value: object, width: int) -> bool:
    return isinstance(value, str) and re.fullmatch(rf"[0-9a-f]{{{width}}}", value) is not None


def _uint(value: object, upper: int) -> bool:
    return type(value) is int and 0 <= value <= upper


def _nonempty(value: object) -> bool:
    return isinstance(value, str) and bool(value.strip(" ")) and not re.search(r"[\x00-\x1f\x7f]", value)


def validate_source_pin(source: dict, *, bundle: bool = False) -> None:
    fields = SOURCE_FIELDS | {"sha256", "crc32"} if bundle else SOURCE_FIELDS
    if not isinstance(source, dict):
        raise HzmpError("Invalid source fields")
    keys = set(source.keys())
    if bundle:
        if keys != fields:
            raise HzmpError("Invalid source fields")
    else:
        if not fields.issubset(keys) or not keys.issubset(fields | {"alt_sha1s"}):
            raise HzmpError("Invalid source fields")
    if not isinstance(source["id"], str) or not re.fullmatch(r"[a-z0-9][a-z0-9_-]*", source["id"]):
        raise HzmpError("Invalid source ID")
    if not _nonempty(source["title"]) or source["platform"] not in ("gba", "nds"):
        raise HzmpError("Invalid source title or platform")
    if not isinstance(source["game_code"], str) or not re.fullmatch(r"[A-Z0-9]{4}", source["game_code"]):
        raise HzmpError("Invalid source game code")
    if not _uint(source["revision"], 255) or not _uint(source["size_bytes"], U32_MAX):
        raise HzmpError("Invalid source revision or size")
    if not valid_hex(source["sha1"], 40):
        raise HzmpError("Invalid source SHA-1")
    if "alt_sha1s" in source:
        alts = source["alt_sha1s"]
        if (source["platform"] != "nds" or not isinstance(alts, list) or not alts
                or not all(valid_hex(item, 40) and item != source["sha1"] for item in alts)
                or len(set(alts)) != len(alts)):
            raise HzmpError("Invalid alternate source SHA-1 list")
    if bundle and (not valid_hex(source["sha256"], 64) or not _uint(source["crc32"], U32_MAX)):
        raise HzmpError("Invalid source SHA-256 or CRC32")


def _validate_manifest(manifest: dict) -> None:
    if not isinstance(manifest, dict) or manifest.keys() != {
        "format", "release_version", "custom_inputs", "sources", "target"
    }:
        raise HzmpError("Invalid HZMP1 manifest fields")
    if (manifest["format"] != "HZMP1" or not _nonempty(manifest["release_version"])
            or type(manifest["custom_inputs"]) is not bool):
        raise HzmpError("Invalid HZMP1 manifest version or custom-input flag")
    sources = manifest["sources"]
    if not isinstance(sources, list) or not 1 <= len(sources) <= MAX_SOURCES:
        raise HzmpError("Invalid HZMP1 source count")
    for source in sources:
        validate_source_pin(source, bundle=True)
    if len({s["id"] for s in sources}) != len(sources):
        raise HzmpError("Duplicate HZMP1 source ID")
    target = manifest["target"]
    if not isinstance(target, dict) or target.keys() != TARGET_FIELDS:
        raise HzmpError("Invalid HZMP1 target fields")
    name = target["filename"]
    if not _nonempty(name) or name in (".", "..") or re.search(r"[\\/:]", name):
        raise HzmpError("Invalid HZMP1 target filename")
    if not _uint(target["size_bytes"], MAX_TARGET_BYTES):
        raise HzmpError("Invalid HZMP1 target size")
    if not valid_hex(target["sha256"], 64) or not _uint(target["crc32"], U32_MAX):
        raise HzmpError("Invalid target SHA-256 or CRC32")


def verify_source(data: bytes | bytearray, pin: dict) -> None:
    """Check all per-source content pins before reading any copy actions."""
    label = pin["id"]
    if len(data) != pin["size_bytes"]:
        raise HzmpError(f"{label}: size mismatch (expected {pin['size_bytes']}, got {len(data)})")
    if hashlib.sha1(data).hexdigest() != pin["sha1"]:
        raise HzmpError(f"{label}: SHA-1 mismatch")
    if hashlib.sha256(data).hexdigest() != pin["sha256"]:
        raise HzmpError(f"{label}: SHA-256 mismatch")
    if zlib.crc32(data) != pin["crc32"]:
        raise HzmpError(f"{label}: CRC32 mismatch")


def encode_varint(value: int) -> bytes:
    """Encode an unsigned 32-bit LEB128 integer with the shortest representation."""
    if not _uint(value, U32_MAX):
        raise HzmpError("HZMP1 integer exceeds uint32")
    data = bytearray()
    while value >= 128:
        data.append((value & 127) | 128)
        value >>= 7
    data.append(value)
    return bytes(data)


def _read_varint(data: memoryview, cursor: int) -> tuple[int, int]:
    value = 0
    for shift in range(0, 35, 7):
        if cursor == len(data):
            raise HzmpError("Truncated HZMP1 integer")
        byte = data[cursor]
        cursor += 1
        value |= (byte & 127) << shift
        if byte < 128:
            if value > U32_MAX or (shift and not byte):
                break
            return value, cursor
    raise HzmpError("Invalid or noncanonical HZMP1 integer")


def _read_container(patch: bytes) -> tuple[dict, int, memoryview]:
    if len(patch) > MAX_PATCH_BYTES:
        raise HzmpError("Patch exceeds the 64 MiB stored size limit")
    if len(patch) < HEADER.size + U32.size + TRAILER_BYTES:
        raise HzmpError("Truncated HZMP1 container")
    magic, flags, manifest_size = HEADER.unpack_from(patch)
    if magic != MAGIC:
        raise HzmpError("Invalid HZMP1 magic")
    compression = flags >> 8
    if flags & 0xFF != VERSION or compression not in (RAW, ZLIB):
        raise HzmpError("Unsupported HZMP1 version or compression")
    if not 1 <= manifest_size <= MAX_MANIFEST_BYTES:
        raise HzmpError("Invalid HZMP1 manifest length")
    manifest_end = HEADER.size + manifest_size
    payload_start = manifest_end + U32.size
    end = len(patch) - TRAILER_BYTES
    if payload_start > end:
        raise HzmpError("Truncated HZMP1 manifest or payload length")
    payload_size, = U32.unpack_from(patch, manifest_end)
    if payload_start + payload_size != end:
        raise HzmpError("HZMP1 payload length mismatch (truncated or trailing data)")
    view = memoryview(patch)
    if zlib.crc32(view[:end]) != U32.unpack_from(patch, end)[0]:
        raise HzmpError("Patch CRC32 mismatch")
    if hashlib.sha256(view[:-32]).digest() != view[-32:]:
        raise HzmpError("Patch SHA-256 mismatch")
    manifest_bytes = patch[HEADER.size:manifest_end]
    try:
        manifest = json.loads(manifest_bytes.decode("utf-8"))
        _validate_manifest(manifest)
        if canonical_json(manifest) != manifest_bytes:
            raise HzmpError("Noncanonical HZMP1 manifest")
    except (UnicodeError, RecursionError, ValueError) as exc:
        if isinstance(exc, HzmpError):
            raise
        raise HzmpError("Invalid HZMP1 manifest JSON") from exc
    return manifest, compression, view[payload_start:end]


def read_hzmp_manifest(patch: bytes) -> dict:
    """Read checksummed metadata without inflating or interpreting the action stream."""
    return _read_container(patch)[0]


def _actions(payload: memoryview, compression: int, target_size: int) -> memoryview:
    limit = target_size * MAX_ACTION_BYTES_PER_OUTPUT
    if compression == RAW:
        if len(payload) > limit:
            raise HzmpError("HZMP1 action stream exceeds its size limit")
        return payload
    decoder = zlib.decompressobj()
    try:
        data = decoder.decompress(payload, limit + 1)
    except zlib.error as exc:
        raise HzmpError("Invalid HZMP1 zlib stream") from exc
    if len(data) > limit:
        raise HzmpError("HZMP1 action stream exceeds its size limit")
    if not decoder.eof or decoder.unused_data or decoder.unconsumed_tail:
        raise HzmpError("Truncated or trailing HZMP1 zlib data")
    return memoryview(data)


def _walk(manifest: dict, actions: memoryview, sources: Sequence[bytes] | None = None):
    sizes = [s["size_bytes"] for s in manifest["sources"]]
    size = manifest["target"]["size_bytes"]
    output = bytearray(size) if sources is not None else None
    copied = [0] * len(sizes)
    inserted = repeated = cursor = position = 0
    while cursor < len(actions):
        opcode = actions[cursor]
        cursor += 1
        if opcode == SOURCE_COPY:
            slot, cursor = _read_varint(actions, cursor)
            offset, cursor = _read_varint(actions, cursor)
        elif opcode == TARGET_COPY:
            distance, cursor = _read_varint(actions, cursor)
        elif opcode != INSERT:
            raise HzmpError(f"Unknown HZMP1 opcode 0x{opcode:02x}")
        length, cursor = _read_varint(actions, cursor)
        if not 1 <= length <= size - position:
            raise HzmpError("HZMP1 action length is zero or exceeds target size")
        end = position + length
        if opcode == INSERT:
            if cursor + length > len(actions):
                raise HzmpError("Truncated HZMP1 TargetInsert data")
            if output is not None:
                output[position:end] = actions[cursor:cursor + length]
            cursor += length
            inserted += length
        elif opcode == SOURCE_COPY:
            if slot >= len(sizes) or offset + length > sizes[slot]:
                raise HzmpError("HZMP1 SourceCopy exceeds source bounds")
            if output is not None:
                output[position:end] = memoryview(sources[slot])[offset:offset + length]
            copied[slot] += length
        else:
            if not 1 <= distance <= position:
                raise HzmpError("HZMP1 TargetCopy distance is outside reconstructed output")
            if output is not None:
                start = position - distance
                seed_size = min(distance, length)
                output[position:position + seed_size] = memoryview(output)[start:start + seed_size]
                written = seed_size
                while written < length:
                    count = min(written, length - written)
                    output[position + written:position + written + count] = memoryview(output)[position:position + count]
                    written += count
            repeated += length
        position = end
    if position != size:
        raise HzmpError(f"HZMP1 target size mismatch (expected {size}, got {position})")
    return output, tuple(copied), repeated, inserted


def inspect_hzmp(patch: bytes) -> HzmpInfo:
    """Verify container, manifest and action bounds and report copy attribution."""
    manifest, compression, payload = _read_container(patch)
    actions = _actions(payload, compression, manifest["target"]["size_bytes"])
    _, copied, repeated, inserted = _walk(manifest, actions)
    return HzmpInfo(manifest, compression, len(payload), len(actions), copied, repeated, inserted)


def apply_hzmp(sources: Sequence[bytes], patch: bytes) -> bytes:
    """Validate all inputs and reconstruct and verify a target."""
    manifest, compression, payload = _read_container(patch)
    pins = manifest["sources"]
    if len(sources) != len(pins):
        raise HzmpError(f"HZMP1 source count mismatch (expected {len(pins)}, got {len(sources)})")
    for source, pin in zip(sources, pins):
        verify_source(source, pin)
    target = manifest["target"]
    actions = _actions(payload, compression, target["size_bytes"])
    output, _, _, _ = _walk(manifest, actions, sources)
    if zlib.crc32(output) != target["crc32"]:
        raise HzmpError("Target CRC32 mismatch")
    if hashlib.sha256(output).hexdigest() != target["sha256"]:
        raise HzmpError("Target SHA-256 mismatch")
    return bytes(output)


def _match_length(left: bytes, start: int, target: bytes, pos: int, width: int = BLOCK_BYTES) -> int:
    """Extend a known block with C-level slice comparisons and a binary search."""
    limit = min(len(left) - start, len(target) - pos)
    length = step = width
    while length < limit:
        end = min(length + step, limit)
        if left[start + length:start + end] != target[pos + length:pos + end]:
            while end - length > 1:
                middle = (length + end) // 2
                if left[start + length:start + middle] == target[pos + length:pos + middle]:
                    length = middle
                else:
                    end = middle
            break
        length = end
        step *= 2
    return length


class _SourceIndex:
    """Hash chains of aligned seeds. Only the links and bucket heads cost RAM."""

    def __init__(self, sources: Sequence[bytes], width: int, stride: int):
        self.sources = sources
        self.stride = stride
        self.starts = []
        count = 0
        for data in sources:
            self.starts.append(count + 1)
            count += max(0, (len(data) - width) // stride + 1)
        # Zero terminates a chain. A one-based sample number maps to a
        # source via starts, so each link needs only four bytes.
        self.mask = (1 << max(0, count.bit_length() - 1)) - 1
        self.heads = array("I", [0]) * (self.mask + 1)
        self.links = array("I", [0]) * (count + 1)
        heads, links, mask = self.heads, self.links, self.mask
        for start, data in reversed(list(zip(self.starts, sources))):
            for i, offset in enumerate(range(0, len(data) - width + 1, stride), start):
                bucket = hash(data[offset:offset + width]) & mask
                links[i] = heads[bucket]
                heads[bucket] = i

    def matches(self, key: bytes):
        # The hash is process-specific. Only exact hits count, in source order.
        i = self.heads[hash(key) & self.mask]
        while i:
            slot = bisect_right(self.starts, i) - 1
            offset = (i - self.starts[slot]) * self.stride
            if self.sources[slot].startswith(key, offset):
                yield slot, offset
            i = self.links[i]


@dataclass(frozen=True)
class LiteralMatch:
    """One maximal matching target interval and a witness in a supplied ROM."""

    slot: int
    source_offset: int
    target_offset: int
    length: int


def _literal_blocks(actions: memoryview):
    """Read only insert positions and bytes from a previously validated stream."""
    cursor = position = 0
    while cursor < len(actions):
        opcode = actions[cursor]
        cursor += 1
        if opcode == SOURCE_COPY:
            _, cursor = _read_varint(actions, cursor)
        if opcode != INSERT:
            _, cursor = _read_varint(actions, cursor)
        length, cursor = _read_varint(actions, cursor)
        if opcode == INSERT:
            yield position, bytes(actions[cursor:cursor + length])
            cursor += length
        position += length


def audit_literals(patch: bytes, sources: Sequence[bytes], min_bytes: int = 24) -> list[LiteralMatch]:
    """Find maximal exact matches per ROM within each TargetInsert.

    Offsets are zero-based. Overlaps count separately unless one interval is
    contained in another on the same ROM. No match crosses an action boundary.
    The supplied comparison ROMs need not be the patch's reconstruction inputs.
    """
    if not 1 <= min_bytes <= MAX_TARGET_BYTES:
        raise ValueError("Invalid literal match threshold")
    manifest, compression, payload = _read_container(patch)
    actions = _actions(payload, compression, manifest["target"]["size_bytes"])
    _walk(manifest, actions)
    # Longer seeds avoid enormous chains for the common 9–11 byte padding
    # runs in older patches. Use a different alignment from the encoder.
    width = min(12, min_bytes)
    stride = min_bytes - width + 1
    index = _SourceIndex(sources, width, stride)
    results = []
    for position, block in _literal_blocks(actions):
        if len(block) < min_bytes:
            continue
        # Every qualifying interval contains an aligned seed within its
        # first stride bytes. Unlike the encoder, exhaust all occurrences.
        intervals = {}
        for pos in range(len(block) - width + 1):
            key = block[pos:pos + width]
            for slot, offset in index.matches(key):
                data = sources[slot]
                back = 0
                limit = min(pos, offset, stride)
                while back < limit and data[offset - back - 1] == block[pos - back - 1]:
                    back += 1
                if back == stride:
                    continue  # already covered by the preceding aligned seed
                end = pos + _match_length(data, offset, block, pos, width)
                start = pos - back
                if end - start >= min_bytes:
                    k = slot, start
                    if k not in intervals or end > intervals[k][0]:
                        intervals[k] = end, offset - back
        covered = {}
        for (slot, start), (end, offset) in sorted(intervals.items()):
            if end > covered.get(slot, 0):
                results.append(LiteralMatch(slot, offset, position + start, end - start))
                covered[slot] = end
    return results


def _encode_actions(sources: Sequence[bytes], target: bytes) -> bytearray:
    index = _SourceIndex(sources, BLOCK_BYTES, SOURCE_STRIDE)
    previous: dict[bytes, int] = {}
    short_copies: dict[bytes, int] = {}
    stride = max(1, (len(target) + TARGET_INDEX_ENTRIES - 1) // TARGET_INDEX_ENTRIES)
    runs = {bytes((value,)) * BLOCK_BYTES for value in range(256)}
    actions = bytearray()
    pos = literal_start = 0

    def insert(end: int) -> None:
        if end > literal_start:
            actions.append(INSERT)
            actions.extend(encode_varint(end - literal_start))
            actions.extend(memoryview(target)[literal_start:end])

    while pos <= len(target) - BLOCK_BYTES:
        key = target[pos:pos + BLOCK_BYTES]
        distance = 0
        if pos and key in runs and target[pos - 1] == key[0]:
            distance = 1
        elif key in previous:
            distance = pos - previous[key]
        if pos % stride == 0:
            previous[key] = pos
        repeated = _match_length(target, pos - distance, target, pos) if distance else 0
        best = best_offset = rewind = 0
        best_slot = None
        for hit, (slot, offset) in enumerate(index.matches(key), 1):
            data = sources[slot]
            length = _match_length(data, offset, target, pos)
            # Recover bytes before a sampled source block out of the pending literal run.
            back = 0
            limit = min(pos - literal_start, offset)
            while back < limit and data[offset - back - 1] == target[pos - back - 1]:
                back += 1
            if length + back > best:
                best, best_slot, best_offset, rewind = length + back, slot, offset - back, back
            # Bound work on padding and common prefixes. Keep even a short
            # exact hit at the cap: a later occurrence could extend to 16.
            if hit == MAX_SEED_HITS:
                break
        else:
            if best < MIN_SOURCE_BYTES:
                best = 0
        if repeated > best:
            best, best_slot, rewind = repeated, None, 0
        if not best:
            pos += 1
            continue
        start = pos - rewind
        insert(start)
        # Reuse a short range only after sourcing it from a ROM. This saves
        # a range object per repetition in the mobile decoder's first pass.
        if best_slot is not None and best <= 32:
            first = short_copies.setdefault(target[start:start + best], start)
            if first < start:
                best_slot = None
                distance = start - first
        if best_slot is None:
            actions.append(TARGET_COPY)
            actions.extend(encode_varint(distance))
        else:
            actions.append(SOURCE_COPY)
            actions.extend(encode_varint(best_slot))
            actions.extend(encode_varint(best_offset))
        actions.extend(encode_varint(best))
        pos += best - rewind
        literal_start = pos
    insert(len(target))
    return actions


def _digest_fields(data: bytes) -> dict:
    return {"size_bytes": len(data), "sha256": hashlib.sha256(data).hexdigest(), "crc32": zlib.crc32(data)}


def create_hzmp(
    sources: Sequence[bytes], target: bytes, source_metadata: Sequence[dict], *,
    release_version: str, target_filename: str, custom_inputs: bool = False, compression: int = ZLIB,
) -> bytes:
    """Create a deterministic patch, computing binary pins from the supplied data."""
    if not 1 <= len(sources) == len(source_metadata) <= MAX_SOURCES:
        raise HzmpError("Invalid HZMP1 source count or metadata count")
    if compression not in (RAW, ZLIB):
        raise HzmpError("Unsupported HZMP1 compression")
    manifest = {
        "format": "HZMP1",
        "release_version": release_version,
        "custom_inputs": custom_inputs,
        "sources": [
            {**{k: v for k, v in meta.items() if k != "alt_sha1s"}, **_digest_fields(data),
             "sha1": hashlib.sha1(data).hexdigest()}
            for data, meta in zip(sources, source_metadata)
        ],
        "target": dict(filename=target_filename, **_digest_fields(target)),
    }
    _validate_manifest(manifest)
    try:
        manifest_bytes = canonical_json(manifest)
    except UnicodeError as exc:
        raise HzmpError("Invalid HZMP1 manifest text") from exc
    if len(manifest_bytes) > MAX_MANIFEST_BYTES:
        raise HzmpError("HZMP1 manifest exceeds its size limit")
    actions = _encode_actions(sources, target)
    payload = zlib.compress(actions, level=6) if compression == ZLIB else actions
    if HEADER.size + len(manifest_bytes) + U32.size + len(payload) + TRAILER_BYTES > MAX_PATCH_BYTES:
        raise HzmpError("Patch exceeds the 64 MiB stored size limit")
    content = b"".join((
        HEADER.pack(MAGIC, VERSION | compression << 8, len(manifest_bytes)),
        manifest_bytes, U32.pack(len(payload)), payload,
    ))
    with_crc = content + U32.pack(zlib.crc32(content))
    return with_crc + hashlib.sha256(with_crc).digest()
