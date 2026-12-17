# M6 release verification

This milestone packages the M5.9 Gold Master as v1.0.0. The release manifest pins the build inputs, output digests, and size measurements. [Release manifest](../config/release-v1.0.0.json) · [M5.9 Gold-Master evidence](gba-m5-9-gold-master-evidence.md)

## Release gate disposition

| Gate | Status | Disposition |
| --- | --- | --- |
| Two byte-identical clean source builds | **Verified** | Native Clean A, Native Clean B, and offline Docker build matched Gold-Master ROM `61cf5049…` and ELF `13676b46…` byte-for-byte. |
| Exact SHA-256 BPS reconstruction | **Verified (synthetic & strict retail `BPEE` Rev 0)** | Full-scale `16 MiB → 32 MiB` BPS1 encode/decode + Flips/RomPatcher.js/mGBA interop reconstructed exact Gold-Master SHA-256 `61cf5049…` on a deterministic synthetic base, and strict retail `BPEE` Rev 0 (`SHA-1 f3ae0881…`, no `--allow-custom-base`) subsequently passed `create`/`apply` (`11,484,408` bytes, `SHA-256 9ea45dc7…`, Python decode `0.647 s`, browser JS decode `0.467 s`, 1-bit mutation rejected). No `.bps` or ROM binary is committed to Git; the public website uses the 4-ROM `.hzmp` bundle instead. |
| Wrong-base rejection | **Verified** | Default `patch` and `apply` rejected both non-`BPEE` headers and a `BPEE` rev 0 wrong-SHA-1 fixture; custom-base `apply` rejected a 1-bit mutation; default `apply` rejected a wrong target SHA-256 before writing output. |
| Fresh-start smoke test on reconstructed ROM | **Verified** | Two-process libmGBA 0.10.2 New Game → Oak intro → New Bark 2F → Save → cold Continue passed on the BPS-reconstructed ROM. |
| Public CI (`make check`) | **Passed** | Passed locally under default Python (`359`), stdlib-only (`257`), and asset-free checkout (`225`). The original CI run passed at `3d060e7`. |
| Annotated `v1.0.0` tag | **Complete** | The pushed annotated tag resolves to `3d060e7`. |

## Reproducible source build

```sh
python3 tools/gba_release.py fetch-donors --check-only
python3 tools/gba_release.py build --verify-reproducible \
  --work-root dist/m6-work --out-dir dist/v1.0.0
(cd dist/v1.0.0 && sha256sum -c SHA256SUMS.txt)
```

The native run checked all six Git pins and built `--profile m5` twice from separately staged source trees. The two ROMs and the two ELFs passed a byte-for-byte comparison and matched the Gold-Master SHA-256 values.

| Artifact | Clean builds A and B |
| --- | --- |
| ROM | `61cf5049f4b09bfeb37127d2d72461998d776f7f03d49507428798173753c509` |
| ELF | `13676b4661eb9272092d48e5274d1fbc3564598361b7504ecee59ea2d08eecd5` |

Both receipts report 20,879,408 linked ROM bytes, 33,554,432 padded ROM bytes, 223,782 EWRAM bytes, and 28,400 IWRAM bytes. The 1,024-byte HZSV v3 record leaves 1,728 bytes of headroom in SaveBlock1. The manifest also records the frozen M4 reference of 20,597,820 linked bytes with ROM SHA-256 `d4a399fdb9ab133496b041dc6205de79963f24dabfcd3e9b3e4de975c167b4f1`. The stage runner, engine, converters, patch stack, and legacy verifiers are identical to the M5.9 source.

The pinned Ubuntu Docker image also completed a clean build with the repository mounted read-only and networking disabled. Its ROM and ELF matched both native builds. [Container recipe](../docker/Dockerfile.release)

## BPS reconstruction and wrong-base rejection

The real Gold-Master ROM was the 32 MiB target. The test base was 16 MiB of deterministic SHAKE-256 output seeded with the ASCII text `Pokemon Horizon M6 deterministic synthetic base v1`. Its SHA-256 was `3cea2272bd192a2f8edd1b28577b4e40b7c09c5dc0b9ae1712a3ce202a2d735e`. A retail ROM was unavailable for this run.

```sh
python3 -B -S tools/gba_release.py patch --allow-custom-base \
  --base-rom dist/synthetic-base.gba --out dist/non-official-test.bps
python3 -B -S tools/gba_release.py apply --allow-custom-base \
  --base-rom dist/synthetic-base.gba --patch dist/non-official-test.bps \
  --out dist/reconstructed.gba
python3 -B -S tools/gba_release.py verify-manifest --rom dist/reconstructed.gba
```

| Check | Result |
| --- | --- |
| BPS encode | 5.980 s in the codec, 7.18 s for the full CLI including reconstruction and rejection checks |
| BPS size | 14,578,260 bytes |
| BPS decode | 0.879 s in the codec, 1.08 s for the full CLI including verification and writing |
| Reconstructed ROM | 33,554,432 bytes, identical to the target by `cmp` and Gold-Master SHA-256 |
| Default `patch` and `apply` | Both rejected the synthetic base's game code and exited 1 without writing an output |
| Default mode with a valid GBA header | Both rejected a separate synthetic `BPEE` revision 0 fixture at the SHA-1 check |
| Custom-base `apply` with one bit flipped | Rejected the source CRC32 and exited 1 without writing an output |
| Floating IPS interoperability | Floating IPS applied the Python-generated patch to the exact target. The Python CLI also applied a Floating IPS-generated patch to the same target. |
| Rom Patcher JS interoperability | Applied the Python-generated patch with checksum validation and produced the exact Gold-Master SHA-256. |
| mGBA soft patching | libmGBA 0.10.2 auto-loaded a BPS generated against the synthetic GBA-header fixture and matched sampled target bytes on both sides of the 16 MiB boundary. |
| Strict retail `BPEE` Rev 0 addendum | Against an exact US Rev 0 Emerald base (`SHA-1 f3ae0881…`, `CRC32 1f1c08fb`), strict `gba_release.py patch` (no `--allow-custom-base`) produced an `11,484,408`-byte BPS (`SHA-256 9ea45dc7ae594a7c928bcb9f6fa88184d9c0cf028385df0f1a1ea2d1e5a0ff31`) in `4.574 s`, rejected a 1-bit base mutation, and reconstructed exact Gold-Master SHA-256 `61cf5049…` in `0.647 s` (Python CLI) and `0.467 s` (Node.js browser codec). |

## libmGBA fresh-start smoke test

On the exact BPS-reconstructed ROM, libmGBA 0.10.2 completed Professor Oak's New Game intro, selected Johto, and entered the New Bark Town player's house 2F at `(5, 6)`. The driver used controller input through the in-game Save command and closed the core after the success message. A second process used Continue and returned to the same map, tile, trainer, and save generation. The 131,072-byte FLASH1M battery contained the same HZSV v3 record with a valid CRC32.

The private evidence bundle retains the two worker reports and `m6_reconstructed_smoke.png`, a 480×320 RGB capture of the continued field before any movement.

## Host checks

| Check | Passed | Failed | Skipped |
| --- | ---: | ---: | ---: |
| `make check` with default Python | 359 | 0 | 5 |
| `make check` with `python3 -B -S` | 257 | 0 | 107 |
| Asset-free checkout without `.local/`, with `python3 -B -S` | 225 | 0 | 133 |
| Targeted M6 tests with `python3 -B -S` | 20 | 0 | 0 |

The standalone repository checker validated 33 Markdown files, 258 local links, and 223 tracked paths in the working checkout. The asset-free checkout indexed all 234 intended files and passed the same validation.

[Build and release guide](build-and-release.md)
