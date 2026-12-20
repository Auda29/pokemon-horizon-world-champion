"""Public Pages and release artifact checks with the Python standard library."""

from __future__ import annotations

import base64
import hashlib
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import shutil
import stat
import struct
import subprocess
import sys
import tarfile
import tempfile
import unittest
from unittest import mock
from urllib.parse import unquote, urlsplit
import zipfile
import zlib

if __package__:
    from .test_gba_m7_multirom_patcher import PINS, SOURCES, TARGET, create, signed_bps_fixture
else:
    from test_gba_m7_multirom_patcher import PINS, SOURCES, TARGET, create, signed_bps_fixture
from tools import bps, gba_check, hzmp, release_ci

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
NODE = shutil.which("node")
PATCHER_APP = DOCS / "patcher-app.js"
PATCHER_PAGES = ("patcher.html", "patcher-de.html")
HOSTED_PATCH = "docs/patches/pokemon-horizon-world-champion-beta-3.0.0.hzmp"
SCREENSHOTS = (
    "00-horizon-title.png",
    "01-world-map.png",
    "02-world-stadium-plaza.png",
    "03-world-stadium-battle.png",
    "04-johto-goldenrod.png",
    "05-johto-ecruteak.png",
    "06-kanto-saffron.png",
    "07-kanto-magnet-train.png",
    "08-hoenn-slateport.png",
    "09-sinnoh-jubilife.png",
    "10-sinnoh-windworks.png",
    "11-sinnoh-spear-pillar.png",
    "12-sinnoh-distortion-world.png",
    "13-trainer-card-32-badges.png",
    "14-night-snowpoint.png",
    "15-oak-pikachu.png",
    "16-kanto-silver.png",
    "17-johto-elm.png",
    "18-sinnoh-lake-verity.png",
    "19-kanto-mewtwo.png",
    "20-kanto-articuno.png",
    "21-johto-silver.png",
    "22-hoenn-rayquaza.png",
    "23-johto-ho-oh.png",
    "24-johto-lugia.png",
    "25-sinnoh-regigigas.png",
    "26-sinnoh-heatran.png",
    "27-world-coronation-professors.png",
    "28-grand-final-red-aside.png",
    "29-battle-distortion-world.png",
    "30-battle-route217-snow.png",
    "31-steelix-cave-follower.png",
    "32-floaroma-berry-plot.png",
    "33-career-options-difficulty.png",
    "34-grand-final-sunset-battle.png",
    "35-hall-of-origin-arceus.png",
    "36-flower-paradise-shaymin.png",
    "37-newmoon-island-darkrai.png",
)
REQUIRED_ARCHIVE_FILES = {
    "CHANGELOG.md", "CREDITS.md", "LICENSE", "config/gba-engine.lock.json", "config/multirom-inputs.json",
    "config/release-v1.0.0.json", "config/release-v1.1.0.json", "docs/gba-m11-release-evidence.md",
    "docs/gba-m9-world-expansion-evidence.md", "docs/gba-m9-7-consistency-evidence.md",
    "docs/gba-m10-playtest-evidence.md", "docs/gba-alpha-1-2-0-release-evidence.md",
    "docs/gba-alpha-1-3-0-release-evidence.md", "docs/gba-m12-playtest-polish-evidence.md",
    "docs/gba-alpha-1-4-0-release-evidence.md", "docs/gba-beta-3-0-0-release-evidence.md",
    "docs/gba-m13-playtest-polish-evidence.md", "docs/gba-m14-donor-parity-evidence.md",
    "docs/gba-m15-donor-items-evidence.md", "docker/Dockerfile.release", "docs/build-and-release.md",
    "config/release-alpha-1.1.0.json", "config/release-alpha-1.2.0.json",
    "config/release-alpha-1.3.0.json", "config/release-alpha-1.4.0.json", "config/release-beta-3.0.0.json",
    "config/release-alpha-1.5.0.json", "docs/gba-alpha-1-5-0-release-evidence.md",
    "config/release-alpha-2.0.0.json", "docs/gba-alpha-2-0-0-release-evidence.md",
    "config/release-alpha-2.1.0.json", "docs/gba-alpha-2-1-0-release-evidence.md",
    "config/release-alpha-2.2.0.json", "docs/gba-alpha-2-2-0-release-evidence.md",
    "docs/gba-m16-parity-evidence.md",
    "docs/multirom-patcher.md", "docs/player-guide.md", "docs/save-compatibility.md",
    "docs/gba-m8-6-cohesion-signoff-evidence.md", HOSTED_PATCH,
    "patcher/horizon-patcher.html", "tools/bps.py", "tools/gba_release.py", "tools/hzmp.py",
    "tools/multirom_patcher.py",
}
FORBIDDEN_SUFFIXES = {".gba", ".elf", ".nds", ".bps", ".hzmp", ".sav", ".srm", ".xdelta"}
TAG = "beta-3.0.0"
ARCHIVE_STEM = f"pokemon-horizon-world-champion-{TAG}-tools"
OFFLINE_PATCHER_URL = (
    f"https://github.com/Auda29/pokemon-horizon-world-champion/releases/download/{TAG}/horizon-patcher.html"
)


class Page(HTMLParser):
    def __init__(self, path: Path):
        super().__init__()
        self.ids = []
        self.refs = []
        self.gallery = []
        self.tags = []
        self.lang = None
        self.feed(path.read_text(encoding="utf-8"))
        self.close()

    def handle_starttag(self, tag, raw_attrs):
        attrs = dict(raw_attrs)
        self.tags.append((tag, attrs))
        if "id" in attrs:
            self.ids.append(attrs["id"])
        for attr in ("href", "src"):
            if attr in attrs:
                self.refs.append((tag, attrs.get("rel"), attr, attrs[attr]))
        if "data-gallery" in attrs:
            self.gallery.append(attrs["href"])
        if tag == "html":
            self.lang = attrs.get("lang")


def internal_version(version):
    return version.removeprefix("v")


class SiteTests(unittest.TestCase):
    def test_internal_version_preserves_prerelease_channels(self):
        self.assertEqual(internal_version("v2.0.0"), "2.0.0")
        self.assertEqual(internal_version("alpha-2.2.0"), "alpha-2.2.0")
        self.assertEqual(internal_version("beta-3.0.0"), "beta-3.0.0")

    def test_public_links_survive_history_cleanup(self):
        for path in (ROOT / "README.md", *DOCS.glob("*.md"), *DOCS.glob("*.html")):
            with self.subTest(path=path):
                text = path.read_text(encoding="utf-8")
                self.assertNotIn("/actions/runs/", text)
                self.assertNotIn("/releases/latest", text)
                for tag in re.findall(r"/releases/(?:tag|download)/([\w.-]+)", text):
                    self.assertEqual(tag, TAG)

    def test_required_site_files(self):
        for name in (".nojekyll", "index.html", "de.html", "guide.html", "guide-de.html",
                     *PATCHER_PAGES, "patcher-app.js", "site.css", "site.js", "language.js"):
            with self.subTest(name=name):
                self.assertTrue((DOCS / name).is_file())
        self.assertEqual((DOCS / ".nojekyll").read_bytes(), b"")

    def test_local_references_and_offline_resources(self):
        pages = {path: Page(path) for path in DOCS.glob("*.html")}
        blocked = re.compile(
            r"(?:https?:)?//(?:[^\s/'\"]*\.)?"
            r"(?:fonts\.|cdn\.|unpkg\.|jsdelivr\.|cdnjs\.|google-analytics\.|googletagmanager\.)",
            re.IGNORECASE,
        )
        for path, page in pages.items():
            with self.subTest(page=path.name):
                self.assertEqual(len(page.ids), len(set(page.ids)))
                self.assertNotRegex(path.read_text(encoding="utf-8"), blocked)
            for tag, rel, attr, value in page.refs:
                with self.subTest(page=path.name, reference=value):
                    parts = urlsplit(value)
                    if parts.scheme or parts.netloc:
                        self.assertEqual(parts.scheme, "https")
                        self.assertEqual(attr, "href")
                        self.assertTrue(tag == "a" or (tag == "link" and rel in {"alternate", "canonical"}))
                        if tag == "a":
                            project = urlsplit(release_ci.REPOSITORY)
                            self.assertEqual(parts.netloc, project.netloc)
                            relative = parts.path.removeprefix(project.path)
                            self.assertTrue(parts.path.startswith(project.path))
                            self.assertTrue(relative in {"", "/issues/new", "/releases", f"/releases/tag/{TAG}"} or
                                            relative.startswith("/blob/") or value == OFFLINE_PATCHER_URL)
                        continue
                    self.assertFalse(parts.path.startswith("/"))
                    target = (path.parent / unquote(parts.path)).resolve() if parts.path else path
                    self.assertTrue(target.is_relative_to(DOCS))
                    self.assertTrue(target.is_file())
                    if parts.fragment and target in pages:
                        self.assertIn(unquote(parts.fragment), pages[target].ids)

        for en, de in (("index.html", "de.html"), ("guide.html", "guide-de.html"), PATCHER_PAGES):
            english, german = pages[DOCS / en], pages[DOCS / de]
            self.assertEqual((english.lang, german.lang), ("en", "de"))
            self.assertEqual(set(english.ids), set(german.ids))
        for name in ("index.html", "de.html"):
            gallery = pages[DOCS / name].gallery
            self.assertCountEqual(gallery, [f"images/screenshots/{file}" for file in SCREENSHOTS])
            self.assertEqual(gallery[:6], [f"images/screenshots/{SCREENSHOTS[i]}" for i in (0, 1, 33, 13, 29, 30)])
            html = (DOCS / name).read_text(encoding="utf-8")
            self.assertLess(html.index('id="play"'), html.index('id="showcase"'))
            before, spoilers = html.split('<details class="spoilers">')
            inside, after = spoilers.split("</details>", 1)
            for i in (2, 3, 21, 27, 28, 34, 35, 36, 37):
                self.assertIn(SCREENSHOTS[i], inside)
                self.assertNotIn(SCREENSHOTS[i], before + after)

    def test_endgame_content_requires_opt_in(self):
        for name in ("index.html", "de.html", "guide.html", "guide-de.html"):
            with self.subTest(page=name):
                html = (DOCS / name).read_text(encoding="utf-8")
                visible = re.sub(r"<details(?![^>]*\bopen\b)[^>]*>.*?</details>", "", html, flags=re.S)
                self.assertIn(SCREENSHOTS[33], visible)
                self.assertNotRegex(visible, r"\b(Red|Rot|Arceus|coronation|Krönung)\b")
                for index in (34, 35):
                    self.assertIn(SCREENSHOTS[index], html)
                    self.assertNotIn(SCREENSHOTS[index], visible)

    def test_public_markdown_links_and_fragments(self):
        files = [*ROOT.glob("*.md"), *DOCS.rglob("*.md")]
        self.assertIn(ROOT / "CONTRIBUTING.md", files)
        self.assertGreater(gba_check.check_markdown_files(ROOT, files)[1], 0)

    def test_share_metadata_icons_and_issue_links(self):
        site = "https://auda29.github.io/pokemon-horizon-world-champion/"
        image = (DOCS / "images/social-preview.png").read_bytes()
        self.assertEqual(image[:16], b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR")
        self.assertEqual(struct.unpack_from(">II", image, 16), (1200, 630))
        for name in ("index.html", "de.html", "guide.html", "guide-de.html", *PATCHER_PAGES):
            with self.subTest(page=name):
                page = Page(DOCS / name)
                meta = {attrs.get("property", attrs.get("name")): attrs["content"]
                        for tag, attrs in page.tags if tag == "meta" and "content" in attrs}
                for field in ("og:title", "og:description"):
                    self.assertIn(TAG, meta[field])
                self.assertEqual(meta["og:type"], "website")
                self.assertIn(("link", "canonical", "href", meta["og:url"]), page.refs)
                self.assertEqual(meta["og:url"], site + ("" if name == "index.html" else name))
                self.assertEqual((meta["og:locale"], meta["og:locale:alternate"]),
                                 ("de_DE", "en_US") if page.lang == "de" else ("en_US", "de_DE"))
                self.assertEqual(meta["twitter:card"], "summary_large_image")
                self.assertEqual(meta["og:image"], site + "images/social-preview.png")
                self.assertEqual((meta["og:image:width"], meta["og:image:height"]), ("1200", "630"))
                for field in ("title", "description", "image", "image:alt"):
                    self.assertTrue(meta[f"og:{field}"])
                    self.assertEqual(meta[f"og:{field}"], meta[f"twitter:{field}"])
                self.assertEqual({value for _, rel, _, value in page.refs if rel == "icon"},
                                 {"favicon.ico", "favicon.svg"})
                self.assertIn(("a", None, "href", release_ci.REPOSITORY + "/issues/new?template=bug_report.yml"),
                              page.refs)

    def test_offline_patcher_downloads_follow_pinned_release(self):
        for name in ("index.html", "de.html", *PATCHER_PAGES):
            with self.subTest(page=name):
                links = [attrs["href"] for tag, attrs in Page(DOCS / name).tags
                         if tag == "a" and attrs.get("href", "").endswith("/horizon-patcher.html")]
                self.assertEqual(links, [OFFLINE_PATCHER_URL])
                self.assertIn(f'href="{Path(HOSTED_PATCH).relative_to("docs").as_posix()}" download',
                              (DOCS / name).read_text(encoding="utf-8"))
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        links = re.findall(r"\]\((https://[^)]+/releases/[^)]+/horizon-patcher\.html)\)", readme)
        self.assertEqual(links, [OFFLINE_PATCHER_URL])

    def test_patcher_routes_and_local_only_processing(self):
        project_site = "https://auda29.github.io/pokemon-horizon-world-champion/"
        readme = (ROOT / "README.md").read_text(encoding="utf-8").split("## Getting started")[0]
        for name, lang, routes in zip(PATCHER_PAGES, ("en", "de"),
                                      (("index.html", "guide.html"), ("de.html", "guide-de.html"))):
            with self.subTest(page=name):
                page = Page(DOCS / name)
                self.assertIn(f"]({project_site}{name})", readme)
                for route in routes:
                    links = [attrs["href"] for tag, attrs in Page(DOCS / route).tags
                             if tag == "a" and "patch-link" in attrs.get("class", "").split()]
                    self.assertEqual(links, [name])

                self.assertEqual([attrs.get("src") for tag, attrs in page.tags if tag == "script"],
                                 ["language.js", "patcher-app.js"])
                self.assertIn(("link", "stylesheet", "href", "site.css"), page.refs)
                switches = {attrs["hreflang"]: (attrs["href"], attrs.get("aria-current"))
                            for tag, attrs in page.tags if tag == "a" and "data-language-link" in attrs}
                self.assertEqual(switches, {code: (path, "page" if code == lang else None)
                                            for code, path in zip(("en", "de"), PATCHER_PAGES)})
                self.assertIn("hzmp-panel", page.ids)
                self.assertIn("hosted-patch-card", page.ids)
                self.assertNotIn("bps-panel", page.ids)
                [csp] = [attrs["content"] for tag, attrs in page.tags if tag == "meta" and
                         attrs.get("http-equiv") == "Content-Security-Policy"]
                rules = dict(directive.strip().split(maxsplit=1) for directive in csp.split(";"))
                for directive in ("default-src", "form-action"):
                    self.assertEqual(rules[directive], "'none'")
                for directive in ("script-src", "style-src", "connect-src", "img-src"):
                    self.assertEqual(rules[directive], "'self'")
                self.assertFalse(any(tag == "form" for tag, _ in page.tags))

        app = PATCHER_APP.read_text(encoding="utf-8")
        self.assertNotRegex(app, r"https?://|\b(?:XMLHttpRequest|sendBeacon|WebSocket|EventSource)\s*\(")
        self.assertNotRegex((DOCS / "site.css").read_text(encoding="utf-8"),
                            r"https?://|@import\b|url\(\s*['\"]?//")

    def test_web_patcher_pins_match_both_manifests(self):
        app = PATCHER_APP.read_text(encoding="utf-8")
        pins = json.loads(re.search(r"^export const PINS = (\{.*?^\});$", app, re.M | re.S)[1])
        filename = json.loads(re.search(r'^export const OUTPUT_FILENAME = (.*);$', app, re.M)[1])
        hosted_raw = re.search(r"^export const HOSTED_HZMP_PATCH = (\{.*?^\});$", app, re.M | re.S)[1]
        hosted = json.loads(re.sub(r",(\s*\})", r"\1", hosted_raw))
        manifest = json.loads((ROOT / "config/release-beta-3.0.0.json").read_text(encoding="utf-8"))
        self.assertEqual(pins, PINS)
        self.assertEqual(pins["release_version"], internal_version(manifest["version"]))
        self.assertEqual(pins["target_rom_sha256"], manifest["rom"]["sha256"])
        self.assertEqual(pins["target_rom_size_bytes"], manifest["measured"]["rom_file_bytes"])
        self.assertEqual(filename, manifest["rom"]["filename"])
        self.assertEqual(hosted["url"], "./" + Path(HOSTED_PATCH).relative_to("docs").as_posix())
        patch_path = ROOT / HOSTED_PATCH
        self.assertEqual(hosted["filename"], patch_path.name)
        self.assertEqual(manifest["patch"], {k: hosted[k] for k in ("filename", "size_bytes", "sha256")})
        self.assertTrue(patch_path.is_file())
        patch_bytes = patch_path.read_bytes()
        self.assertEqual(len(patch_bytes), hosted["size_bytes"])
        self.assertEqual(hashlib.sha256(patch_bytes).hexdigest(), hosted["sha256"])
        info = hzmp.inspect_hzmp(patch_bytes)
        self.assertFalse(info.manifest["custom_inputs"])
        self.assertEqual(info.manifest["release_version"], pins["release_version"])
        self.assertEqual(info.manifest["target"]["sha256"], pins["target_rom_sha256"])
        self.assertEqual(info.manifest["target"]["filename"], filename)
        self.assertEqual(info.manifest["target"]["size_bytes"], pins["target_rom_size_bytes"])
        self.assertEqual([source["id"] for source in info.manifest["sources"]],
                         [source["id"] for source in pins["sources"]])
        self.assertTrue(all(info.source_copy_bytes))
        for page_name, separator in zip(PATCHER_PAGES, (",", ".")):
            page = (DOCS / page_name).read_text(encoding="utf-8")
            self.assertIn(f'href="{hosted["url"].removeprefix("./")}" download', page)
            self.assertIn(f'{len(patch_bytes):,}'.replace(",", separator), page)
            self.assertIn(hosted["sha256"], page)
            self.assertIn(pins["target_rom_sha256"], page)

    def test_playtest_features_and_all_prior_saves_in_both_languages(self):
        for name in ("index.html", "de.html", "guide.html", "guide-de.html", *PATCHER_PAGES):
            with self.subTest(page=name):
                page = (DOCS / name).read_text(encoding="utf-8")
                for term in (TAG, "Public Beta", "493/493", "Career Options", "Story", "Normal", "Hard", "Expert",
                             "M17.3", "M17.4", "SourceCopy", "16 Byte"):
                    self.assertIn(term.lower(), page.lower())
                if name in PATCHER_PAGES:
                    for term in ("Desktop", "RAM", "Python", "offline", "mGBA", "Delta", "RetroArch",
                                 "New Game", f"pokemon-horizon-world-champion-{TAG}.gba"):
                        self.assertIn(term.lower(), page.lower())
                self.assertRegex(page, r"v1\.0\.0, v1\.1\.0, alpha-1\.1\.0, alpha-1\.2\.0, "
                                       r"alpha-1\.3\.0, alpha-1\.4\.0, alpha-1\.5\.0, alpha-2\.0\.0, alpha-2\.1\.0 (?:or|oder) alpha-2\.2\.0")
                self.assertNotRegex(page, r"alpha-2\.[012]\.0\.(?:gba|sav|hzmp)|/download/alpha-2\.[012]\.0/")
                if name not in PATCHER_PAGES:
                    for term in ("M14", "767", "M15", "itemfinder", "211/211", "Exp. Share All",
                                 "M17", "Ho-Oh", "Lugia", "Lv. 45", "Lv. 70", "Lv. 76", "Lv. 85"):
                        self.assertIn(term, page)
                if name.startswith("guide"):
                    for term in ("581", "492", "386", "498", "Route 11,", "Route 207", "Route 110"):
                        self.assertIn(term, page)

    def test_playtest_navigation_and_inspector_controls(self):
        for suffix, home in (("", "index.html"), ("-de", "de.html")):
            guide = Page(DOCS / f"guide{suffix}.html")
            self.assertTrue({"walkthrough", "legendaries", "actions", "itemfinder", "faq"} <= set(guide.ids))
            for page in (Page(DOCS / home), guide):
                self.assertIn(f"patcher{suffix}.html#saves", [ref[3] for ref in page.refs])
        for path in (DOCS / "patcher.html", DOCS / "patcher-de.html", ROOT / release_ci.PATCHER):
            page = Page(path)
            tags = {attrs["id"]: (tag, attrs) for tag, attrs in page.tags if "id" in attrs}
            self.assertEqual(tags["save-file"][1]["accept"], ".sav,.srm")
            self.assertEqual(tags["save-report"][1]["role"], "status")
            self.assertEqual(tags["save-download"][0], "a")
            self.assertIn("hidden", tags["save-download"][1])
            self.assertNotIn("href", tags["save-download"][1])

    def test_all_pngs_have_native_3x_dimensions(self):
        images = DOCS / "images/screenshots"
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        notes = (images / "README.md").read_text(encoding="utf-8")
        for name in SCREENSHOTS[27:]:
            self.assertIn(f"docs/images/screenshots/{name}", readme)
            self.assertIn(name, notes)
        self.assertEqual(sorted(path.name for path in images.glob("*.png")), list(SCREENSHOTS))
        for name in SCREENSHOTS:
            with self.subTest(name=name):
                data = (images / name).read_bytes()
                self.assertEqual(data[:16], b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR")
                self.assertEqual(struct.unpack_from(">II", data, 16), (720, 480))
                self.assertEqual(struct.unpack_from(">I", data, 29)[0], zlib.crc32(data[12:29]))
                self.assertTrue(data.endswith(b"\0\0\0\0IEND\xaeB\x60\x82"))


@unittest.skipUnless(NODE, "Node.js is unavailable")
class WebPatcherNodeTests(unittest.TestCase):
    def run_node(self, script, fixture=None):
        result = subprocess.run(
            [NODE, "--input-type=module", "--eval", script],
            input=json.dumps(fixture), cwd=ROOT, capture_output=True, text=True, timeout=30,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_hzmp_and_bps_parity_with_python_and_release_validation(self):
        source, target, signed = signed_bps_fixture()
        raw = create(hzmp.RAW)
        compressed = create()
        bps_patch = bps.create_bps(SOURCES[0], TARGET, b"website parity")
        for bundle in (raw, compressed):
            self.assertEqual(hzmp.apply_hzmp(SOURCES, bundle), TARGET)
        self.assertEqual(bps.apply_bps(SOURCES[0], bps_patch), TARGET)
        self.assertEqual(bps.apply_bps(source, signed), target)
        fixture = {
            "sources": [rom.hex() for rom in SOURCES],
            "target": TARGET.hex(),
            "raw": raw.hex(),
            "compressed": compressed.hex(),
            "policy": create(custom=False).hex(),
            "bps": bps_patch.hex(),
            "signedSource": source.hex(),
            "signedTarget": target.hex(),
            "signedPatch": signed.hex(),
        }
        self.run_node(r"""
import assert from "node:assert/strict";
import { createHash, webcrypto } from "node:crypto";
import { readFileSync } from "node:fs";
import { PINS, applyBps, applyHzmp, applyCustom, validateRomFile } from "./docs/patcher-app.js";

globalThis.crypto ??= webcrypto;
const fixture = JSON.parse(readFileSync(0, "utf8"));
const bytes = value => Buffer.from(value, "hex");
const roms = fixture.sources.map(bytes);
const target = bytes(fixture.target);
const digest = (algorithm, value) => createHash(algorithm).update(value).digest("hex");
const fixturePins = {
    ...PINS,
    target_rom_size_bytes: target.length,
    target_rom_sha256: digest("sha256", target),
    sources: PINS.sources.map((pin, index) => ({
        ...pin, sha1: digest("sha1", roms[index]), size_bytes: roms[index].length,
    })),
};
for (const name of ["raw", "compressed"]) {
    assert.deepEqual(Buffer.from(await applyHzmp(roms, bytes(fixture[name]))), target);
}
assert.deepEqual(Buffer.from(applyBps(roms[0], bytes(fixture.bps))), target);
assert.deepEqual(Buffer.from(applyBps(bytes(fixture.signedSource), bytes(fixture.signedPatch))),
    bytes(fixture.signedTarget));

for (const [index, pin] of fixturePins.sources.entries()) {
    await validateRomFile(new Blob([roms[index]]), pin);
    const wrong = Buffer.from(roms[index]);
    wrong[wrong.length - 1] ^= 1;
    await assert.rejects(validateRomFile(new Blob([wrong]), pin), {code: "romSha1"});
}
await assert.rejects(applyCustom("hzmp", roms, bytes(fixture.compressed), fixturePins, "fixture.gba"),
    /custom test inputs/);
await assert.rejects(applyCustom("bps", [roms[0]], bytes(fixture.bps), PINS, "fixture.gba"), {code: "romSize"});
for (const [mode, sources, patch] of [["hzmp", roms, fixture.policy], ["bps", [roms[0]], fixture.bps]]) {
    assert.deepEqual(Buffer.from(await applyCustom(mode, sources, bytes(patch), fixturePins, "fixture.gba")), target);
    const wrongTarget = {...fixturePins, target_rom_sha256: "0".repeat(64)};
    await assert.rejects(applyCustom(mode, sources, bytes(patch), wrongTarget, "fixture.gba"), {code: "target"});
}
""", fixture)

    def test_inspector_and_diagnostics_are_offline_and_in_sync(self):
        self.run_node(r"""
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { runInThisContext } from "node:vm";
import * as hosted from "./docs/patcher-app.js";
const html = readFileSync("patcher/horizon-patcher.html", "utf8");
const script = html.match(/<script id="horizon-codecs">([\s\S]*?)<\/script>/)[1];
const offline = runInThisContext(script + "\nHorizonCodecs");
for (const name of ["dumpSpec", "diagnoseRom", "inspectSave", "saveReport", "bindInspector"]) {
    assert.equal(String(offline[name]).replace(/^  /gm, ""), String(hosted[name]));
}
globalThis.fetch = () => assert.fail("unexpected network request");
for (const api of [hosted, offline]) {
    const listeners = {};
    const input = {addEventListener: (event, fn) => { listeners[event] = fn; }};
    const link = {hidden: true, removeAttribute: key => delete link[key]};
    const report = {dataset: {}};
    const elements = {"#save-file": input, "#save-report": report, "#save-download": link};
    api.bindInspector({querySelector: id => elements[id]}, hosted.OUTPUT_FILENAME, () => true);
    let resolve;
    input.files = [{size: 131072, arrayBuffer: () => new Promise(done => { resolve = done; })}];
    const pending = listeners.change();
    input.files = [{size: 12, arrayBuffer: () => assert.fail("oversized or truncated file read")}];
    await listeners.change();
    assert.match(report.textContent, /12 Byte.*131.072.*131.088/);
    report.textContent = "latest";
    resolve(new ArrayBuffer(131072));
    await pending;
    assert.equal(report.textContent, "latest");
    assert.equal(link.hidden, true);
}
""")

    def test_load_hosted_hzmp_patch_verifies_url_size_and_sha256(self):
        self.run_node(r"""
import assert from "node:assert/strict";
import { createHash, webcrypto } from "node:crypto";
import { HOSTED_HZMP_PATCH, loadHostedHzmpPatch } from "./docs/patcher-app.js";

globalThis.crypto ??= webcrypto;
const fakePatch = Buffer.from("HZMP1\0testpayload");
const spec = {
    url: "./patches/test.hzmp",
    filename: "test.hzmp",
    size_bytes: fakePatch.length,
    sha256: createHash("sha256").update(fakePatch).digest("hex"),
};
assert.ok(HOSTED_HZMP_PATCH.url.startsWith("./patches/"));
const okFetch = async url => {
    assert.equal(url, spec.url);
    return new Response(fakePatch);
};
assert.deepEqual(Buffer.from(await loadHostedHzmpPatch(okFetch, spec)), fakePatch);

const badBytes = Buffer.from(fakePatch);
badBytes[badBytes.length - 1] ^= 1;
const badFetch = async () => new Response(badBytes);
await assert.rejects(loadHostedHzmpPatch(badFetch, spec), {code: "patchHash"});
await assert.rejects(loadHostedHzmpPatch(async () => ({ok: false}), spec), {code: "transport"});
await assert.rejects(loadHostedHzmpPatch(okFetch, {...spec, url: "https://example.com/evil.hzmp"}), {code: "hostedPatchError"});
""")

    def test_hzmp_and_bps_reject_oversized_files_before_reading(self):
        self.run_node(r"""
import assert from "node:assert/strict";
import { PINS, applyBps, applyHzmp, applyPatchFiles, checkPatchFile, validateRomFile } from "./docs/patcher-app.js";

const limit = 64 * 2 ** 20;
const noRead = () => assert.fail("Unexpected file or ROM read");
const tooBig = {size: limit + 1, arrayBuffer: noRead, slice: noRead};
const sizeError = {code: "patchSize"};
for (const [mode, magic] of [["hzmp", "HZMP1\0"], ["bps", "BPS1"]]) {
    const file = {size: limit, slice: () => new Blob([magic]), arrayBuffer: noRead};
    await checkPatchFile(file, mode);
    await assert.rejects(checkPatchFile(tooBig, mode), sizeError);
    await assert.rejects(applyPatchFiles(mode, tooBig, tooBig), sizeError);
    const pins = mode === "hzmp" ? PINS.sources : PINS.sources.slice(0, 1);
    const roms = pins.map(pin => ({size: pin.size_bytes, arrayBuffer: noRead, slice: noRead}));
    // Size may change between patch header preflight and the full read.
    file.slice = () => {
        file.size = limit + 1;
        return new Blob([magic]);
    };
    await assert.rejects(applyPatchFiles(mode, roms, file), sizeError);
}
await assert.rejects(applyHzmp([], {length: limit + 1}), sizeError);
assert.throws(() => applyBps(new Uint8Array(), {length: limit + 1}), sizeError);
for (const pin of PINS.sources) {
    const wrongSize = {size: pin.size_bytes + 1, arrayBuffer: noRead, slice: () => new Blob(["data"])};
    await assert.rejects(validateRomFile(wrongSize, pin), {code: "romSize"});
    const header = Buffer.alloc(512);
    const file = {size: pin.size_bytes, slice: () => new Blob([header]), arrayBuffer: noRead};
    await assert.rejects(validateRomFile(file, pin), {code: "romCode"});
    header.write(pin.game_code, pin.platform === "gba" ? 0xac : 0x0c);
    header[pin.platform === "gba" ? 0xbc : 0x1e] = pin.revision + 1;
    await assert.rejects(validateRomFile(file, pin), {code: "romRevision"});
}
""")


class ReleaseKitTests(unittest.TestCase):
    def release(self, *args, check=True):
        return subprocess.run(
            [sys.executable, "-B", "-S", str(ROOT / "tools/release_ci.py"), *args],
            cwd=ROOT, text=True, capture_output=True, check=check,
        )

    def test_prepare_pins_and_tag_validation(self):
        manifest = json.loads((ROOT / "config/release-beta-3.0.0.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["rom"]["sha256"],
                         "ef50c55889c0e26194f0ae9315bd76702a105ad19140d2b09ca1d13a9b141e1a")
        data = json.loads(self.release("prepare", "--tag", TAG).stdout)
        self.assertEqual(data["release_tag"], TAG)
        self.assertEqual(data["rom_version"], manifest["version"].removeprefix("v"))
        self.assertEqual(data["rom_release_date"], manifest["release_date"])
        self.assertEqual(data["rom_sha256"], manifest["rom"]["sha256"])
        self.assertEqual(data["elf_sha256"], manifest["elf"]["sha256"])
        for tag in ("v1.0.0-rc.1", "v01.0.1", "alpha-1.01.0", "alpha-1.1", "alpha-1.1.0-rc", "beta-03.0.0", "beta-3.0", "beta-3.0.0-rc"):
            with self.subTest(tag=tag):
                result = self.release("prepare", "--tag", tag, check=False)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("vX.Y.Z format", result.stderr)

    def test_release_commands_refuse_stable_or_unrelated_tags_over_beta(self):
        with tempfile.TemporaryDirectory() as work:
            out = Path(work) / "kit"
            for tag in ("v3.0.0", "beta-3.0.1", "alpha-2.2.0", "v2.0.0", "v1.0.0", "v2.4.0", "alpha-2.0.1", "alpha-2.0.0", "alpha-2.1.0", "v2.1.0"):
                for command in ("prepare", "package"):
                    with self.subTest(tag=tag, command=command):
                        args = ("--out-dir", str(out)) if command == "package" else ()
                        result = self.release(command, "--tag", tag, *args, check=False)
                        self.assertEqual(result.returncode, 1)
                        self.assertIn(f"Tag {tag} does not match release manifest {TAG}", result.stderr)
                        self.assertNotIn("Traceback", result.stderr)
                        self.assertFalse(out.exists())

    def test_prepare_requires_matching_release_notes_and_bundle_name(self):
        with mock.patch.object(release_ci, "RELEASE_NOTES_TAG", "alpha-1.5.0"):
            with self.assertRaisesRegex(ValueError, "Release notes target"):
                release_ci.prepare(TAG)
        with mock.patch.object(release_ci, "HOSTED_PATCH", HOSTED_PATCH.replace(TAG, "v2.0.0")):
            with self.assertRaisesRegex(ValueError, "filenames do not match"):
                release_ci.prepare(TAG)

    def test_prepare_rejects_missing_web_assets_and_stale_pins(self):
        with tempfile.TemporaryDirectory() as work, mock.patch.object(release_ci, "ROOT", Path(work)):
            docs = Path(work) / "docs"
            docs.mkdir()
            app = PATCHER_APP.read_text(encoding="utf-8")
            for name in PATCHER_PAGES:
                shutil.copyfile(DOCS / name, docs / name)
            hosted_patch = ROOT / HOSTED_PATCH
            (docs / "patches").mkdir()
            shutil.copyfile(hosted_patch, docs / "patches" / hosted_patch.name)
            with self.assertRaises(FileNotFoundError):
                release_ci.prepare(TAG)
            (docs / PATCHER_APP.name).write_text(
                app.replace(PINS["sources"][0]["sha1"], "0" * 40, 1), encoding="utf-8",
            )
            with self.assertRaisesRegex(ValueError, "input and target pins differ"):
                release_ci.prepare(TAG)
            (docs / PATCHER_APP.name).write_text(app, encoding="utf-8")
            staged_patch = Path(work) / HOSTED_PATCH
            with staged_patch.open("r+b") as stream:
                first = stream.read(1)
                stream.seek(0)
                stream.write(bytes([first[0] ^ 1]))
            with self.assertRaisesRegex(ValueError, "does not match HOSTED_HZMP_PATCH pins"):
                release_ci.prepare(TAG)
            shutil.copyfile(hosted_patch, staged_patch)
            for name in PATCHER_PAGES:
                page = (docs / name).read_text(encoding="utf-8")
                (docs / name).write_text(page.replace("patcher-app.js", "old-patcher.js"), encoding="utf-8")
                with self.assertRaisesRegex(ValueError, f"{re.escape(name)} does not load"):
                    release_ci.prepare(TAG)
                (docs / name).unlink()
                with self.assertRaises(FileNotFoundError):
                    release_ci.prepare(TAG)
                (docs / name).write_text(page, encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "Missing standalone patcher"):
                release_ci.prepare(TAG)
            standalone = Path(work) / release_ci.PATCHER
            standalone.parent.mkdir()
            shutil.copyfile(ROOT / release_ci.PATCHER, standalone)
            self.assertEqual(release_ci.prepare(TAG)["release_tag"], TAG)
            original = standalone.read_text(encoding="utf-8")
            for pin in (PINS["target_rom_sha256"], hosted_patch.name, PINS["sources"][0]["sha1"]):
                standalone.write_text(original.replace(pin, "stale"), encoding="utf-8")
                with self.assertRaisesRegex(ValueError, "release pins differ"):
                    release_ci.prepare(TAG)

    def test_package_refuses_contaminated_output_without_explicit_clean(self):
        with tempfile.TemporaryDirectory() as work:
            out = Path(work) / "release"
            out.mkdir()
            marker = out / "unrelated.txt"
            marker.write_text("keep me", encoding="utf-8")
            args = ("package", "--tag", TAG, "--out-dir", str(out))

            result = self.release(*args, check=False)
            self.assertEqual(result.returncode, 1)
            self.assertIn("Output directory is not empty", result.stderr)
            self.assertIn("--clean", result.stderr)
            self.assertEqual(list(out.iterdir()), [marker])
            self.assertEqual(marker.read_text(encoding="utf-8"), "keep me")

            self.release(*args, "--clean")
            checksums = (out / "SHA256SUMS.txt").read_text(encoding="ascii").splitlines()
            self.assertFalse(marker.exists())
            self.assertEqual({path.name for path in out.iterdir()},
                             {line.split("  ", 1)[1] for line in checksums} | {"SHA256SUMS.txt"})

    def test_package_is_reproducible_and_has_only_public_files(self):
        with tempfile.TemporaryDirectory() as work:
            first, second = Path(work) / "first", Path(work) / "second"
            for out in first, second:
                self.release("package", "--tag", TAG, "--out-dir", str(out))
            expected = {
                f"{ARCHIVE_STEM}.tar.gz", f"{ARCHIVE_STEM}.zip", "horizon-patcher.html",
                "release-beta-3.0.0.json", "multirom-inputs.json", "SHA256SUMS.txt", "RELEASE_NOTES.md",
                Path(HOSTED_PATCH).name,
            }
            self.assertEqual({path.name for path in first.iterdir()}, expected)
            self.assertEqual({path.name for path in second.iterdir()}, expected)
            for name in expected:
                with self.subTest(name=name):
                    self.assertEqual((first / name).read_bytes(), (second / name).read_bytes())

            checksums = (first / "SHA256SUMS.txt").read_text(encoding="ascii").splitlines()
            self.assertEqual(checksums, [
                f"{hashlib.sha256((first / name).read_bytes()).hexdigest()}  {name}"
                for name in sorted(expected - {"SHA256SUMS.txt"})
            ])
            notes = (first / "RELEASE_NOTES.md").read_text(encoding="utf-8")
            self.assertIn("31 authentic Johto and Sinnoh signature tracks", notes)
            standalone = (first / "horizon-patcher.html").read_bytes()
            embedded = re.search(rb'<script id="horizon-bundle" [^>]+>([^<]+)</script>', standalone)[1]
            self.assertEqual(base64.b64decode(embedded, validate=True), (ROOT / HOSTED_PATCH).read_bytes())
            self.assertEqual(standalone.replace(embedded, b""), (ROOT / release_ci.PATCHER).read_bytes())
            for member in ("config/multirom-inputs.json",
                           "config/release-beta-3.0.0.json", HOSTED_PATCH):
                self.assertEqual((first / Path(member).name).read_bytes(), (ROOT / member).read_bytes())

            extracted = Path(work) / "extracted"
            with zipfile.ZipFile(first / f"{ARCHIVE_STEM}.zip") as archive:
                names = archive.namelist()
                self.assertLessEqual(REQUIRED_ARCHIVE_FILES, set(names))
                self.assertEqual(names, sorted(set(names)))
                for member in archive.infolist():
                    if member.filename != HOSTED_PATCH:
                        self.assertFalse(set(Path(member.filename.lower()).suffixes) & FORBIDDEN_SUFFIXES)
                    self.assertEqual(member.date_time, (1980, 1, 1, 0, 0, 0))
                    self.assertEqual(member.external_attr >> 16, stat.S_IFREG | 0o644)
                    self.assertEqual(archive.read(member), (ROOT / member.filename).read_bytes())
                archive.extractall(extracted)

            with tarfile.open(first / f"{ARCHIVE_STEM}.tar.gz", "r:gz") as archive:
                self.assertEqual(archive.getnames(), names)
                for member in archive.getmembers():
                    if member.name != HOSTED_PATCH:
                        self.assertFalse(set(Path(member.name.lower()).suffixes) & FORBIDDEN_SUFFIXES)
                    self.assertTrue(member.isfile())
                    self.assertEqual((member.uid, member.gid, member.mtime, member.mode), (0, 0, 0, 0o644))
                    with archive.extractfile(member) as content:
                        self.assertEqual(content.read(), (ROOT / member.name).read_bytes())

            subprocess.run(
                [sys.executable, "-B", "-S", "tools/gba_release.py", "verify-manifest"],
                cwd=extracted, text=True, capture_output=True, check=True,
            )
            metadata = json.loads(self.release("prepare", "--tag", TAG).stdout)
            notes = (first / "RELEASE_NOTES.md").read_text(encoding="utf-8")
            self.assertIn(f"ROM version `{TAG}`", notes)
            self.assertIn(f"]({release_ci.REPOSITORY}/blob/{TAG}/config/release-{TAG}.json)", notes)
            self.assertNotRegex(notes, r"\]\((?:\./)?release-(?:alpha|beta)-[^)]+\.json\)")
            self.assertNotIn("# Pokémon Horizon", notes)
            self.assertLess(notes.index("## How to play"), notes.index("## What’s new"))
            for name in expected:
                self.assertIn(name, notes)
            gba_check.check_markdown_files(first, [first / "RELEASE_NOTES.md"])
            self.assertIn(metadata["rom_sha256"], notes)
            self.assertIn(metadata["elf_sha256"], notes)
            self.assertIn(metadata["patch_sha256"], notes)
            self.assertIn("Public Beta", notes)
            for term in ("New Game", "Continue", "M18.1", "M18.2", "M18.3", "M18.4", "M18.5", "M18.6",
                         "M17.4", "SourceCopy", "493/493", "211/211", "Career Options", "Expert", "Phione"):
                self.assertIn(term, notes)
            self.assertIn(OFFLINE_PATCHER_URL, notes)
            self.assertIn("https://auda29.github.io/pokemon-horizon-world-champion/patcher.html", notes)
            for path in ("docs/multirom-patcher.md", "docs/build-and-release.md",
                         "docs/player-guide.md", "docs/save-compatibility.md", "CREDITS.md"):
                self.assertIn(f"{release_ci.REPOSITORY}/blob/{TAG}/{path}", notes)
                self.assertIn(path, names)

    def test_archive_markdown_links_resolve_after_extraction(self):
        with tempfile.TemporaryDirectory() as work:
            root = Path(work).resolve()
            out = root / "release"
            self.release("package", "--tag", TAG, "--out-dir", str(out))
            with zipfile.ZipFile(out / f"{ARCHIVE_STEM}.zip") as archive:
                archive.extractall(root / "zip")
            with tarfile.open(out / f"{ARCHIVE_STEM}.tar.gz", "r:gz") as archive:
                archive.extractall(root / "tar", filter="data")

            for kind in ("zip", "tar"):
                with self.subTest(archive=kind):
                    extracted = root / kind
                    md_files = sorted(extracted.rglob("*.md"))
                    for guide in ("build-and-release.md", "multirom-patcher.md", "gba-m6-release-evidence.md"):
                        self.assertIn(extracted / "docs" / guide, md_files)
                    _, links = gba_check.check_markdown_files(extracted, md_files)
                    self.assertGreater(links, 0)

    def test_workflow_requires_checksums_and_explicit_publication(self):
        text = (ROOT / ".github/workflows/release.yml").read_text(encoding="utf-8")
        self.assertRegex(text, r"(?m)^on:\n  push:\n    tags: \['v\[0-9\]\*'\]\n  workflow_dispatch:")
        self.assertRegex(text, r"(?m)^      publish:\n[^\n]*\n        default: false\n        type: boolean$")
        package, publish = text.split("\n  publish:\n", 1)
        check = (ROOT / ".github/workflows/check.yml").read_text(encoding="utf-8")
        for workflow in (check, package):
            self.assertIn("persist-credentials: false", workflow)
            self.assertIn("node-version: '22'", workflow)
            self.assertIn("Pillow==11.1.0", workflow)
        for command in ("python-version: '3.12'", "python3 tools/gba_check.py",
                        "python3 -B -m unittest discover -s tests -v", "make patcher-check",
                        "python3 tools/gba_release.py verify-manifest", "tools/release_ci.py package",
                        "sha256sum -c SHA256SUMS.txt", "actions/upload-artifact@"):
            self.assertIn(command, package)
        self.assertIn('if [[ ! "$RELEASE_TAG" =~ ^(v|alpha-|beta-)', package)
        self.assertIn('if [[ "$RELEASE_TAG" == alpha-* || "$RELEASE_TAG" == beta-* ]]; then', publish)
        self.assertIn("flags+=(--prerelease)", publish)
        self.assertIn("git rev-parse HEAD", package)
        self.assertIn("needs.package.outputs.commit", publish)
        self.assertIn("needs.package.outputs.sums", publish)
        self.assertIn("git ls-remote --exit-code", publish)
        self.assertIn('"$ref^{}"', publish)
        self.assertNotIn("--clobber", publish)
        self.assertNotIn("./*", publish)
        self.assertIn("needs: package", publish)
        self.assertIn("if: github.event_name == 'push' || inputs.publish == true", publish)
        self.assertNotIn("contents: write", package)
        self.assertIn("contents: write", publish)
        self.assertIn("sha256sum -c --strict SHA256SUMS.txt", publish)
        self.assertRegex(publish, r'gh release create "\$RELEASE_TAG" --verify-tag')
        self.assertNotIn("gh release upload", publish)
        self.assertRegex(publish, r'gh release create [^\n]*--draft [^\n]*"\$\{assets\[@\]\}"')
        self.assertLess(publish.index("gh release create"), publish.rindex("verify_tag"))
        self.assertLess(publish.rindex("verify_tag"), publish.index("--draft=false"))


if __name__ == "__main__":
    unittest.main()
