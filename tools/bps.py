"""Beat Patch Specification (BPS1) encoder and decoder."""

from __future__ import annotations

import struct
import zlib
from dataclasses import dataclass

MAGIC = b"BPS1"
SOURCE_READ, TARGET_READ, SOURCE_COPY, TARGET_COPY = range(4)
TRAILER = struct.Struct("<III")
MAX_VLU = (1 << 64) - 1
BLOCK_BYTES = 8


class BpsError(ValueError):
    """Invalid or incompatible BPS patch."""


@dataclass(frozen=True)
class BpsInfo:
    source_size: int
    target_size: int
    metadata: bytes
    source_crc32: int
    target_crc32: int
    patch_crc32: int


def encode_vlu(value: int) -> bytes:
    """Encode an unsigned 64-bit BPS integer."""
    if not 0 <= value <= MAX_VLU:
        raise BpsError("BPS integer is outside the unsigned 64-bit range")
    encoded = bytearray()
    while value >= 0x80:
        encoded.append(value & 0x7F)
        value = (value >> 7) - 1
    encoded.append(value | 0x80)
    return bytes(encoded)


def decode_vlu(data: bytes, offset: int = 0, end: int | None = None) -> tuple[int, int]:
    """Return a BPS integer and the cursor immediately after it."""
    if end is None:
        end = len(data)
    if not 0 <= offset <= end <= len(data):
        raise BpsError("Invalid BPS integer bounds")
    value = 0
    for shift in range(0, 64, 7):
        if offset == end:
            raise BpsError("Truncated BPS integer")
        byte = data[offset]
        offset += 1
        value += (byte & 0x7F) << shift
        if byte & 0x80:
            if value <= MAX_VLU:
                return value, offset
            break
        value += 1 << (shift + 7)
    raise BpsError("BPS integer exceeds the unsigned 64-bit range")


def _header(patch: bytes) -> tuple[BpsInfo, int, int]:
    if not patch.startswith(MAGIC):
        raise BpsError("Invalid BPS1 magic header")
    end = len(patch) - TRAILER.size
    if end < len(MAGIC) + 3:
        raise BpsError("Truncated BPS header or checksum trailer")
    source_crc, target_crc, patch_crc = TRAILER.unpack_from(patch, end)
    if zlib.crc32(memoryview(patch)[:-4]) != patch_crc:
        raise BpsError("Patch CRC32 mismatch")

    source_size, offset = decode_vlu(patch, len(MAGIC), end)
    target_size, offset = decode_vlu(patch, offset, end)
    metadata_size, offset = decode_vlu(patch, offset, end)
    actions = offset + metadata_size
    if actions > end:
        raise BpsError("Truncated BPS metadata")
    info = BpsInfo(source_size, target_size, patch[offset:actions], source_crc, target_crc, patch_crc)
    return info, actions, end


def inspect_bps(patch: bytes) -> BpsInfo:
    """Read the checksummed header and trailer, retaining metadata as bytes."""
    info, _, _ = _header(patch)
    return info


def _decode_relative(value: int) -> int:
    magnitude = value >> 1
    return -magnitude if value & 1 else magnitude


def apply_bps(source: bytes, patch: bytes) -> bytes:
    """Verify all checksums and reconstruct a BPS target."""
    info, cursor, end = _header(patch)
    if len(source) != info.source_size:
        raise BpsError(f"Source size mismatch: expected {info.source_size}, got {len(source)}")
    if zlib.crc32(source) != info.source_crc32:
        raise BpsError("Source CRC32 mismatch")

    target = bytearray()
    source_relative = target_relative = 0
    while cursor < end:
        command, cursor = decode_vlu(patch, cursor, end)
        action = command & 3
        length = (command >> 2) + 1
        position = len(target)
        if length > info.target_size - position:
            raise BpsError("BPS action exceeds target size")
        if action == SOURCE_READ:
            if position + length > len(source):
                raise BpsError("SourceRead exceeds source size")
            target.extend(source[position:position + length])
        elif action == TARGET_READ:
            if cursor + length > end:
                raise BpsError("Truncated BPS TargetRead data")
            target.extend(patch[cursor:cursor + length])
            cursor += length
        else:
            value, cursor = decode_vlu(patch, cursor, end)
            relative = _decode_relative(value)
            if action == SOURCE_COPY:
                source_relative += relative
                if source_relative < 0 or source_relative + length > len(source):
                    raise BpsError("SourceCopy exceeds source bounds")
                target.extend(source[source_relative:source_relative + length])
                source_relative += length
            else:
                target_relative += relative
                if not 0 <= target_relative < position:
                    raise BpsError("TargetCopy starts outside the reconstructed target")
                distance = position - target_relative
                seed = target[target_relative:target_relative + min(distance, length)]
                repeats, remainder = divmod(length, len(seed))
                target.extend(seed * repeats)
                target.extend(seed[:remainder])
                target_relative += length

    if len(target) != info.target_size:
        raise BpsError(f"Target size mismatch: expected {info.target_size}, got {len(target)}")
    if zlib.crc32(target) != info.target_crc32:
        raise BpsError("Target CRC32 mismatch")
    return bytes(target)


def _command(action: int, length: int) -> bytes:
    return encode_vlu(((length - 1) << 2) | action)


def _encode_relative(offset: int) -> bytes:
    return encode_vlu((abs(offset) << 1) | (offset < 0))


def _match_length(left: bytes, start: int, right: bytes, position: int, known: int) -> int:
    """Extend a known match with exponentially growing slice comparisons."""
    limit = min(len(left) - start, len(right) - position)
    step = BLOCK_BYTES
    while known < limit:
        upper = min(known + step, limit)
        if left[start + known:start + upper] != right[position + known:position + upper]:
            while upper - known > 1:
                middle = (known + upper) // 2
                if left[start + known:start + middle] == right[position + known:position + middle]:
                    known = middle
                else:
                    upper = middle
            return known
        known = upper
        step *= 2
    return known


def create_bps(source: bytes, target: bytes, metadata: bytes = b"") -> bytes:
    """Create a deterministic BPS patch using bounded, sampled match indexes."""
    patch = bytearray(MAGIC)
    for value in (len(source), len(target), len(metadata)):
        patch.extend(encode_vlu(value))
    patch.extend(metadata)

    # Read the common prefix directly, including short identical or shrinking inputs.
    position = _match_length(source, 0, target, 0, 0)
    if position:
        patch.extend(_command(SOURCE_READ, position))
    if position < len(target):
        _encode_actions(source, target, patch, position)

    patch.extend(struct.pack("<II", zlib.crc32(source), zlib.crc32(target)))
    patch.extend(struct.pack("<I", zlib.crc32(patch)))
    return bytes(patch)


def _encode_actions(source: bytes, target: bytes, patch: bytearray, position: int) -> None:
    # Coprime sampling intervals allow a long match at any byte alignment. One
    # candidate per key bounds work on repetitive data. Use dense indexes on
    # small files where short, unaligned moves are common.
    stride, scan = (1, 1) if max(len(source), len(target)) <= 65536 else (17, 4)
    source_index = {source[i:i + BLOCK_BYTES]: i for i in range(0, len(source) - BLOCK_BYTES + 1, stride)}
    target_index: dict[bytes, int] = {}
    literal_start = position
    next_index = source_relative = target_relative = 0

    while position + BLOCK_BYTES <= len(target):
        for i in range(next_index, position, stride):
            target_index[target[i:i + BLOCK_BYTES]] = i
        if next_index < position:
            next_index += ((position - next_index + stride - 1) // stride) * stride

        key = target[position:position + BLOCK_BYTES]
        best_length = 0
        best_action, best_offset = SOURCE_READ, position
        if source[position:position + BLOCK_BYTES] == key:
            best_length = _match_length(source, position, target, position, BLOCK_BYTES)
        source_offset = source_index.get(key)
        if source_offset is not None and source_offset != position:
            length = _match_length(source, source_offset, target, position, BLOCK_BYTES)
            if length > best_length:
                best_length, best_action, best_offset = length, SOURCE_COPY, source_offset

        target_offset = target_index.get(key)
        if position and key == target[position - 1:position] * BLOCK_BYTES:
            target_offset = position - 1
        if target_offset is not None:
            length = _match_length(target, target_offset, target, position, BLOCK_BYTES)
            if length > best_length:
                best_length, best_action, best_offset = length, TARGET_COPY, target_offset

        if not best_length:
            position += scan
            continue
        if literal_start < position:
            patch.extend(_command(TARGET_READ, position - literal_start))
            patch.extend(target[literal_start:position])
        patch.extend(_command(best_action, best_length))
        if best_action == SOURCE_COPY:
            patch.extend(_encode_relative(best_offset - source_relative))
            source_relative = best_offset + best_length
        elif best_action == TARGET_COPY:
            patch.extend(_encode_relative(best_offset - target_relative))
            target_relative = best_offset + best_length
        position += best_length
        literal_start = position

    if literal_start < len(target):
        patch.extend(_command(TARGET_READ, len(target) - literal_start))
        patch.extend(target[literal_start:])
