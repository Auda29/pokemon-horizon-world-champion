# Build and release beta-3.6.0

The **beta-3.6.0 Public Beta** includes a complete **German in-game translation alongside English** (`33,906` strings, `85` localized GBA UI graphics, German Pokédex A–Z, and 100% shared `.sav` files from the same four US Rev 0 cartridges), while keeping [168 regional tracks](player-guide.md#regional-music) and save recovery warnings. The [player guide](player-guide.md#completing-the-pokédex) covers 493/493 National and 211/211 Hoenn entries, including nine Mythicals. Compare your results with the [technical verification (late-game spoilers)](gba-beta-3-6-0-release-evidence.md).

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
(cd dist/beta-3.6.0 && sha256sum -c SHA256SUMS.txt)
python3 -B -S tools/gba_release.py verify-manifest \
  --rom dist/beta-3.6.0/pokemon-horizon-world-champion-beta-3.6.0-en.gba
```

`fetch-donors` fetches the exact engine and five donor revisions into ignored `.local/` checkouts when missing and verifies existing checkouts. Add `--check-only` for a read-only check. If a checkout has local edits or a different HEAD, save your work and use a clean checkout at the lockfile revision.

`make release-repro` builds twice from independent clean source trees and compares the ROM and ELF byte for byte. `make release` performs one clean build with the same release checks. Add `--work-root PATH` to the direct `gba_release.py build` command to retain both audited build bundles and their ELF files. Use `--out-dir PATH` to change the package destination.

The local build package contains the ROM, `SHA256SUMS.txt` and `release-receipt.json`. The release manifest pins the following SHA-256 values. [beta-3.6.0 release manifest](../config/release-beta-3.6.0.json)

| Artifact | SHA-256 |
| --- | --- |
| EN ROM (`33,554,432` bytes) | `b7a3d6aecdacce8c1c01cbf74e4b0375e45c647f15800971a7d6353858c18e5e` |
| EN ELF (`35,286,540` bytes) | `2fbbae147bd5dc1c5f2a58cd043a20de47f91152108a8aa431c0fcca4ab3f012` |
| EN HZMP1 (`9,888,949` bytes) | `8f08e1b3eab931c676d06d16572217773c572bb5815b4f99c2c9d3213c360a4b` |
| DE ROM (`33,554,432` bytes) | `fbb2a6c0089239f98d28dc58377a4178bdebc3775a67d618063252635646be5f` |
| DE ELF (`35,380,492` bytes) | `c4c6f17179c126bd7f0283f39de2e39615b06b94df450b42a4178449441fb47b` |
| DE HZMP1 (`10,359,383` bytes) | `17126121305617f3096a008df23a44a6b7fbff9957e2b20cfc561ffb67d849b5` |

The linked ROM occupies 23,334,648 bytes for EN and 23,429,504 bytes for DE (27,240 bytes of static IWRAM and 224,534 bytes of EWRAM in both builds). Padding brings each playable file to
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
mkdir -p .local/artifacts/beta_3_6_0/release
build_root=$(mktemp -d "$PWD/.local/artifacts/beta_3_6_0/release/docker.XXXXXX")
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
  --patch dist/beta-3.6.0/pokemon-horizon-world-champion-beta-3.6.0-en.bps \
  --out dist/beta-3.6.0/patched.gba
sha256sum dist/beta-3.6.0/patched.gba
```

The patch command verifies its reconstruction against the target SHA-256 and tests that a one-bit change in the base is rejected. The apply command verifies the resulting ROM against the release manifest. Both commands also work with explicit file paths. `--allow-custom-base` is a test-only mode that labels the output non-official and permits synthetic fixtures.

The BPS file can also be applied with a compatible local patcher such as Floating IPS, Rom Patcher JS, or MultiPatch. For mGBA soft patching, use the original ROM and a BPS file with the same basename in the same folder, then open the original ROM. Prefer a separately reconstructed ROM when migrating a Horizon battery save so the emulator uses a distinct save basename.

[Floating IPS](https://github.com/Sir-Walrus/Flips) · [Rom Patcher JS](https://github.com/marcrobledo/RomPatcher.js) · [MultiPatch](https://projects.sappharad.com/multipatch/) · [mGBA](https://github.com/mgba-emu/mgba)

## Web Patcher and standalone offline patching

Supply your US Rev 0 dumps of Emerald, FireRed, HeartGold and Platinum.

- In the [Web Patcher](https://auda29.github.io/pokemon-horizon-world-champion/patcher.html),
  select English or German ROM, choose **Build my GBA game**, then **Download verified .gba**. It fetches and verifies the official beta-3.6.0 HZMP1 bundle.
- The [beta-3.6.0 offline download](https://github.com/Auda29/pokemon-horizon-world-champion/releases/download/beta-3.6.0/horizon-patcher.html)
  embeds the English ROM patch. For the German ROM offline, also download [pokemon-horizon-world-champion-beta-3.6.0-de.hzmp](patches/pokemon-horizon-world-champion-beta-3.6.0-de.hzmp), open **Use a separate patch** → **Choose patch** (leave **Custom HZMP** unchecked), then choose **Build my GBA game** and **Download verified .gba**.
- The [standalone template](../patcher/horizon-patcher.html) in the checkout and tools
  archives uses the same bilingual controls. Select the separate [EN](patches/pokemon-horizon-world-champion-beta-3.6.0-en.hzmp) or [DE](patches/pokemon-horizon-world-champion-beta-3.6.0-de.hzmp) patch.

Use the [Web Patcher’s save inspector](https://auda29.github.io/pokemon-horizon-world-champion/patcher.html#saves)
or the offline inspector. The [patcher guide](multirom-patcher.md) lists the cartridge pins, patch size and checksum.

## Archived verification paths

In earlier test reports, `$EVIDENCE_DIR` stands for the private directory that held captures, logs and build receipts. `$RAM_WORK_DIR` stands for a temporary RAM-backed workspace. These are local placeholders. Set them to your own scratch directories when following an archived command. Those files are excluded from release downloads.

## Verify the playtest kit

Run the same packaging commands used by release CI. These commands create local
downloads for inspection. Both commands require the exact tag pinned by the
manifest, patch, input configuration and release notes. Both the stable tag `v3.6.0` and the previous beta tag `beta-3.5.0` fail against this kit.

```sh
python3 -B -S tools/release_ci.py prepare --tag beta-3.6.0
python3 -B -S tools/release_ci.py package --tag beta-3.6.0 --out-dir dist/beta-3.6.0-kit
(cd dist/beta-3.6.0-kit && sha256sum -c SHA256SUMS.txt)
```

The ZIP and TAR.GZ archives contain the offline patcher, official EN and DE HZMP1 bundles,
Python tools, guides, release manifests, `LICENSE` and `CREDITS.md`. Both patch bundles and the standalone
patcher are also available as separate files in the kit, along with
`multirom-inputs.json`, `release-beta-3.6.0.json`, `VERIFICATION.txt`, `RELEASE_NOTES.md` and
`SHA256SUMS.txt`. Verify all nine listed hashes before distribution.

Both archives include the same `verification-summary.json`. Its `source_sha` identifies the package checkout and is null outside Git. In the release manifest, `source_sha` and `source_commit` both pin the game source. Each language also records the ELF size in `elf_size_bytes`. The `native_checks` section names the game source revision used for the private measurements. Before packaging a release, update the [recorded native checks (spoilers)](gba-beta-3-6-0-release-evidence.md#recorded-native-checks) from the verified ROM, ELF and patch. The packager checks those hashes against the manifest and verifies that static IWRAM, maximum sampled stack depth and minimum untouched margin fit below the initial stack pointer. A margin below the recorded guard fails packaging. The summary also records the native ARM test count, ROM reconstructions, rejected mutations, legacy and advanced cold Continues, recoveries, ferry departures, Sinjoh language swaps, 24 Sinnoh postgame checks per language, 20 Sinnoh cold Continues with follower checks and 72 save inspections. The public job cannot repeat a private cartridge test.

CI passes `--test-log` with the successful unittest log. Only the total, passed and skipped counts go into `public_tests`. A local package without a log records null. No test names, logs or private build paths are included in the summary.

The pinned GitHub Actions use Node 24. Project tests run on Node 22. Both workflows install the approved Python 3.12 Linux wheels with `python3 -m pip install --only-binary=:all: --require-hashes -r config/ci-requirements.txt`.

Before creating a draft, a read-only job verifies that the remote tag still points to the packaged commit, that the commit is an ancestor of `main` and that [check.yml](../.github/workflows/check.yml) succeeded on a push of that exact commit to `main`. Wait for that check to finish before publishing. Dry runs skip publication.

Before the first publication, create the `release` environment in GitHub and [configure deployment protection](https://docs.github.com/en/actions/reference/workflows-and-actions/deployments-and-environments). The read-only job requires a `required_reviewers` rule with at least one user or team before the write job requests that environment. A deployment branch policy alone fails this check. Restrict who can create release tags in repository settings.

The publish job keeps the ID returned when it creates the draft and attaches
all ten files (nine assets covered by `SHA256SUMS.txt` plus `SHA256SUMS.txt` itself) to that draft. It compares
GitHub's asset names, upload states and SHA-256 digests with the package, then
downloads and hashes every file again. The package job supplies the separate
digest for `SHA256SUMS.txt`. The publish job rechecks the tag and draft inventory
immediately before publication.

If a pre-publication check fails, the workflow stops before sending the publish request. If the request or the final response check fails, the release may already be public. Check the release by its original ID, the tag and all ten files (nine covered by `SHA256SUMS.txt` plus `SHA256SUMS.txt` itself) before retrying.

## Regional music checks

Run `python3 tools/gba_m189_music_verify.py --bundle PATH` on the same M5 build directory. The decoder resolves key splits and drum kits before counting Direct Sound attacks with nonzero velocity and track volume. The limit is six per tick. The full run checks two playback loops for each of the 168 tracks in libmGBA. Use `--audit-only` for the linked score checks alone.

## Continue and stack checks for beta-3.6.0

Run `python3 tools/gba_m182_verify.py --bundle PATH` against an audited M5
build directory containing its receipt, ROM and ELF. The verifier needs a host
C compiler, Node.js, Pillow and Linux x86-64 libmGBA 0.10.2. It checks both
save inspectors against linked map data and tests slot selection with
checksummed battery fixtures. If map geometry, warp events or scripted layouts change,
review the output of `--write-tables` and rerun without that flag.

Each measured path must leave at least 1,024 bytes between static IWRAM and
the system stack. The static ceiling is 28,224 bytes, reserving 4,096 bytes below the initial stack pointer at offset 32,320. The candidate left at least 2,196 bytes across 24 probes per language. The verifier samples the stack pointer after each instruction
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
The beta-3.6.0 [HZMP1 stream](multirom-patcher.md#hzmp1-wire-format) uses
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

[Credits](../CREDITS.md) · [Changelog](../CHANGELOG.md) · [beta-3.6.0 release verification (late-game spoilers)](gba-beta-3-6-0-release-evidence.md)
