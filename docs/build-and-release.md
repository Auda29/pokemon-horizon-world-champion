# Build and release beta-3.0.0

The **beta-3.0.0 Public Beta** includes the [M18.9 regional music](player-guide.md#regional-music) and M18.10 patch refresh. The [player guide](player-guide.md#completing-the-pokédex) covers 493/493 National and 211/211 Hoenn entries, including nine Mythicals. Use the `beta-3.0.0` tag to reproduce the published files. Later development builds have different hashes.

Only pushes of `v[0-9]*` tags trigger automatic release runs. The manual
workflow for alpha and beta releases defaults to a dry run.
Publishing requires an existing tag and an explicit publish selection.
The workflow marks alpha and beta releases as prereleases. The packager requires
an exact match to the active manifest in both local and CI runs.

## Build on Ubuntu 24.04

Install the native build dependencies. Python 3.11 or newer is required for the release tools. The source converters use Pillow.

```sh
sudo apt-get update
sudo apt-get install build-essential gcc-arm-none-eabi=15:13.2.rel1-2 \
  libnewlib-arm-none-eabi libpng-dev pkg-config python3 python3-pil git make
arm-none-eabi-gcc --version
```

The expected compiler line is `arm-none-eabi-gcc (15:13.2.rel1-2) 13.2.1 20231009`. Run the following from the repository root:

```sh
python3 tools/gba_release.py fetch-donors
make release-repro
(cd dist/beta-3.0.0 && sha256sum -c SHA256SUMS.txt)
python3 -B -S tools/gba_release.py verify-manifest \
  --rom dist/beta-3.0.0/pokemon-horizon-world-champion-beta-3.0.0.gba
```

`fetch-donors` fetches the exact engine and five donor revisions into ignored `.local/` checkouts when missing and verifies existing checkouts. Add `--check-only` for a read-only check. If a checkout has local edits or a different HEAD, save your work and use a clean checkout at the lockfile revision.

`make release-repro` builds twice from independent clean source trees and compares the ROM and ELF byte for byte. `make release` performs one clean build with the same release checks. Add `--work-root PATH` to the direct `gba_release.py build` command to retain both audited build bundles and their ELF files. Use `--out-dir PATH` to change the package destination.

The local build package contains the ROM, `SHA256SUMS.txt` and `release-receipt.json`. The release manifest pins the following SHA-256 values. [beta-3.0.0 release manifest](../config/release-beta-3.0.0.json)

| Artifact | SHA-256 |
| --- | --- |
| ROM | `ef50c55889c0e26194f0ae9315bd76702a105ad19140d2b09ca1d13a9b141e1a` |
| ELF | `14646729cd1f2c5830d66282a94058d5d5692afa1fbdcad0bfee321eeed883ff` |
| HZMP1 (9,438,252 bytes) | `30dd532b09e344e3131fd9f57e6181eb3413315db2998670aec6d82aef0342e9` |

The linked ROM occupies 22,392,128 bytes. Padding brings the playable file to
33,554,432 bytes. SaveBlock1 retains 1,728 bytes after HZSV v3.

## Build offline with Docker

Run these commands from the full source checkout. Stage the engine and donor
checkouts in advance. Reuse the local `horizon-release:v1.1.0` toolchain
image for this beta. The first two commands below provision missing inputs
online and can be skipped on a prepared host. The build container
uses the local image and read-only checkout, including the donors under
`.local/`. A separate mount holds the build workspace and audited outputs.

```sh
python3 tools/gba_release.py fetch-donors
docker build --platform linux/amd64 -t horizon-release:v1.1.0 - < docker/Dockerfile.release
docker image inspect --format '{{.Id}}' horizon-release:v1.1.0
# Compare the local image ID with docker_image.id in the release manifest.
mkdir -p .local/artifacts/beta_3_0_0/release
build_root=$(mktemp -d "$PWD/.local/artifacts/beta_3_0_0/release/docker.XXXXXX")
docker run --rm --pull=never --platform linux/amd64 --network=none \
  --user "$(id -u):$(id -g)" \
  --mount "type=bind,source=$PWD,target=/workspace,readonly" \
  --mount "type=bind,source=$build_root,target=/horizon-build" \
  -e HORIZON_GBA_WORK_ROOT=/horizon-build horizon-release:v1.1.0 \
  python3 tools/gba_build.py build --clean --profile m5
bundle=$(python3 -c 'import json, sys; print(json.load(open(sys.argv[1]))["path"])' \
  "$build_root/artifacts/gba/latest.json")
sha256sum "$build_root/artifacts/gba/$bundle"/pokeemerald-release.gba \
  "$build_root/artifacts/gba/$bundle"/pokeemerald-release.elf
```

Compare both digests with the release manifest. The same directory contains
`receipt.json` with the linked ROM, RAM and save-block measurements.
[Container recipe](../docker/Dockerfile.release) · [Pinned engine and donor inputs](../config/gba-engine.lock.json)

## Generate and apply a local BPS patch

Use a legally obtained dump of your own **Pokémon Emerald (US, Rev 0)** cartridge. The release CLI checks the full **16,777,216-byte** length, GBA game code **BPEE**, header revision **0**, and SHA-1 **`f3ae088181bf583e55daf962a92bb46f4f1d07b7`**. Keep the original dump intact and use a separate output filename.

After building the verified target, generate and test a patch locally:

```sh
python3 -B -S tools/gba_release.py patch --base-rom emerald-us-rev0.gba
python3 -B -S tools/gba_release.py apply \
  --base-rom emerald-us-rev0.gba \
  --patch dist/beta-3.0.0/pokemon-horizon-world-champion-beta-3.0.0.bps \
  --out dist/beta-3.0.0/patched.gba
sha256sum dist/beta-3.0.0/patched.gba
```

The patch command verifies its reconstruction against the target SHA-256 and tests that a one-bit change in the base is rejected. The apply command verifies the resulting ROM against the release manifest. Both commands also work with explicit file paths. `--allow-custom-base` is a test-only mode that labels the output non-official and permits synthetic fixtures.

The BPS file can also be applied with a compatible local patcher such as Floating IPS, Rom Patcher JS, or MultiPatch. For mGBA soft patching, use the original ROM and a BPS file with the same basename in the same folder, then open the original ROM. Prefer a separately reconstructed ROM when migrating a Horizon battery save so the emulator uses a distinct save basename.

[Floating IPS](https://github.com/Sir-Walrus/Flips) · [Rom Patcher JS](https://github.com/marcrobledo/RomPatcher.js) · [MultiPatch](https://projects.sappharad.com/multipatch/) · [mGBA](https://github.com/mgba-emu/mgba)

## Web Patcher and standalone offline patching

Supply your US Rev 0 dumps of Emerald, FireRed, HeartGold and Platinum.

- In the [Web Patcher](https://auda29.github.io/pokemon-horizon-world-champion/patcher.html),
  choose **Build my GBA game**, then **Download verified .gba**. It fetches and verifies the official beta-3.0.0 HZMP1 bundle.
- The published [beta-3.0.0 offline download](https://github.com/Auda29/pokemon-horizon-world-champion/releases/download/beta-3.0.0/horizon-patcher.html)
  embeds the patch. Choose **Assemble ROM**, then **Download pokemon-horizon-world-champion-beta-3.0.0.gba**.
  The German setting translates diagnostics only. The tagged source and tools archives use these same buttons.
- The development branch’s updated [standalone template](../patcher/horizon-patcher.html)
  uses the Web Patcher’s English and German controls. In any source checkout or tools archive,
  select the [separate patch](patches/pokemon-horizon-world-champion-beta-3.0.0.hzmp).
  Packaging embeds it in the standalone download. Running the packager on this
  branch with `--tag beta-3.0.0` still uses this branch’s template.

For the latest safety checks, use the [Web Patcher’s save inspector](https://auda29.github.io/pokemon-horizon-world-champion/patcher.html#saves)
even if you patched offline. The [patcher guide](multirom-patcher.md) lists the cartridge pins, patch size and checksum.

## Verify the playtest kit

Run the same packaging commands used by release CI. These commands create local
downloads for inspection. Both commands require the exact tag pinned by the
manifest, patch, input configuration and release notes. A stable tag such as
`v3.0.0` or `v2.0.0` fails against this beta kit.

```sh
python3 -B -S tools/release_ci.py prepare --tag beta-3.0.0
python3 -B -S tools/release_ci.py package --tag beta-3.0.0 --out-dir dist/beta-3.0.0-kit
(cd dist/beta-3.0.0-kit && sha256sum -c SHA256SUMS.txt)
```

The ZIP and TAR.GZ archives contain the offline patcher, official HZMP1 bundle,
Python tools, guides, release manifests, `LICENSE` and `CREDITS.md`. The patch bundle and standalone
patcher are also available as separate files in the kit. The other four assets
are `multirom-inputs.json`, `release-beta-3.0.0.json`, `RELEASE_NOTES.md` and
`SHA256SUMS.txt`. Verify all seven listed hashes before distribution.

The current publish job attaches all eight assets to a new draft. It compares
GitHub's asset names, upload states and SHA-256 digests with the package, then
downloads and hashes every file again. The package job supplies the separate
digest for `SHA256SUMS.txt`. The publish job rechecks the tag and draft inventory
immediately before publication.

If a pre-publication check fails, the workflow stops before sending the publish request. If the request or the final response check fails, the release may already be public. Check the release by its original ID, the tag and all eight assets before retrying.

## Development checks after beta-3.0.0

Run `python3 tools/gba_m182_verify.py --bundle PATH` against an audited M5
build directory containing its receipt, ROM and ELF. The verifier needs a host
C compiler, Node.js, Pillow and Linux x86-64 libmGBA 0.10.2. It checks both
save inspectors against linked map data and tests slot selection with
checksummed battery fixtures. If map geometry, warp events or scripted layouts change,
review the output of `--write-tables` and rerun without that flag.

Each measured path must leave at least 1,024 bytes between static IWRAM and
the system stack. The verifier samples the stack pointer after each instruction
and checks a byte pattern installed at boot. It measures selected controller
sequences, including staged late-game battles and saves. Each phase also
checks the lowest observed IRQ and supervisor stack pointers against their
separate reserved ranges in mGBA. Hardware interrupt timing can differ.

The M5 overlay reuses the aligned PC item buffer to reserve three blank sprite
sheets. This removes a 392-byte IWRAM array that the old loader treated as
compressed data. The Move Items probe checks the sheet ranges, blank tiles
and removal of a held item.

For M5 release builds, check the LTO log for declaration mismatches and
out-of-bounds copies. The Mew movement declaration now matches its enum return
type. The intro uses the shared 16-bit Colosseum multiboot declaration.
With `FREE_MYSTERY_GIFT`, even an old enable flag must leave the wireless
client hidden. Its initial copy now uses the size of the two commands
(16 bytes) and checks that they fit the 1,024-byte buffer at compile time.

## Asset policy

Keep ROMs, local patches, saves, donor checkouts and extracted third-party
assets out of Git and public CI. Store private inputs and build outputs in ignored directories.
The beta-3.0.0 [HZMP1 stream](multirom-patcher.md#hzmp1-wire-format) uses
zlib compression without XOR obfuscation. `SourceCopy` references donor data
and `TargetCopy` repeats reconstructed output. `TargetInsert` stores literal
bytes, including compiled changes and adapted third-party content. The
[M17.4 audit](multirom-patcher.md#audit-patch-literals-in-a-development-checkout)
found no retail match of 16 bytes or more within an individual insert.
Shorter matches may remain. Review distribution rights
for the patch, both archives and the embedded copy in the standalone HTML.
Successful reconstruction and matching hashes establish byte integrity only.
Public checks use repository files and synthetic ROM fixtures.

```sh
make check
make release-check
```

[Credits](../CREDITS.md) · [Changelog](../CHANGELOG.md) · [beta-3.0.0 release verification](gba-beta-3-0-0-release-evidence.md)
