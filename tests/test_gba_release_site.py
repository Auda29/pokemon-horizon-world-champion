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
from xml.etree import ElementTree
import zipfile
import zlib

if __package__:
    from .test_gba_m7_multirom_patcher import PINS, SOURCES, TARGET, create, signed_bps_fixture
else:
    from test_gba_m7_multirom_patcher import PINS, SOURCES, TARGET, create, signed_bps_fixture
from tools import bps, gba_check, gba_release, hzmp, release_ci

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
NODE = shutil.which("node")
PATCHER_APP = DOCS / "patcher-app.js"
PATCHER_PAGES = ("patcher.html", "patcher-de.html")
WIKI_PAGES = ("wiki.html", "wiki-de.html")
PAGE_PAIRS = (("index.html", "de.html"), ("guide.html", "guide-de.html"), PATCHER_PAGES, WIKI_PAGES)
PUBLIC_PAGES = tuple(name for pair in PAGE_PAIRS for name in pair)
SITE = "https://auda29.github.io/pokemon-horizon-world-champion/"
EMULATOR_URLS = {"https://mgba.io/", "https://faq.deltaemulator.com/", "https://www.retroarch.com/"}
INTERNAL_TERMS = re.compile(r"\bM1[4-8](?:\.\d+)?\b|Model B")
BUILD_LABELS = ("Build my GBA game", "GBA-Spiel erstellen")
DOWNLOAD_LABELS = ("Download verified .gba", "Geprüfte .gba herunterladen")
HOSTED_PATCH = "docs/patches/pokemon-horizon-world-champion-beta-3.6.0-en.hzmp"
HOSTED_PATCH_DE = "docs/patches/pokemon-horizon-world-champion-beta-3.6.0-de.hzmp"
HOSTED_PATCHES = (HOSTED_PATCH, HOSTED_PATCH_DE)
SCREENSHOT_FILES = (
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
    "39-de-title.png",
    "40-de-world-map.png",
    "41-de-battle.png",
    "42-de-pokedex-az.png",
    "43-sunset-main-menu.png",
    "44-world-map-journal.png",
    "45-de-trainer-card-32-badges.png",
    "46-de-sunset-main-menu.png",
    "47-de-world-map-journal.png",
    "48-seals-guide.png",
    "49-de-seals-guide.png",
    "50-intro-stadium-panorama.png",
    "51-intro-four-regions-flight.png",
    "52-de-career-options-difficulty.png",
    "53-de-battle-route217-snow.png",
    "54-de-oak-pikachu.png",
    "55-de-johto-elm.png",
    "56-de-sinnoh-lake-verity.png",
    "57-de-johto-goldenrod.png",
    "58-de-kanto-saffron.png",
    "59-de-hoenn-slateport.png",
    "60-de-sinnoh-jubilife.png",
    "61-de-night-snowpoint.png",
    "62-de-kanto-silver.png",
    "63-de-battle-distortion-world.png",
    "64-de-world-stadium-plaza.png",
    "65-de-world-stadium-battle.png",
    "66-de-grand-final-sunset-battle.png",
    "67-de-grand-final-red-aside.png",
)
# Use the number in the filename, since frame 38 was retired.
SCREENSHOTS = {int(name[:2]): name for name in SCREENSHOT_FILES}
GERMAN_FRAMES = {
    0: 39, 1: 40, 13: 45, 43: 46, 44: 47, 48: 49,
    33: 52, 30: 53, 15: 54, 17: 55, 18: 56, 4: 57, 6: 58, 8: 59,
    9: 60, 14: 61, 16: 62, 29: 63, 2: 64, 3: 65, 34: 66, 28: 67,
}
GERMAN_ONLY = {41, 42}
HOME_FRAMES = {
    "en": {i for i, name in SCREENSHOTS.items() if "-de-" not in name},
    "de": SCREENSHOTS.keys() - GERMAN_FRAMES.keys(),
}
GUIDE_FRAMES = {1, 7, 33, 35, 13, 2, 34}
SPOILER_FRAMES = {2, 3, 11, 12, 13, 16, *range(19, 30), *range(34, 38), 45, 48, 49, *range(62, 68)}
SPOILER_TERMS = re.compile(
    r"\b(?:Red(?! Seal\b)|Rot(?!-Siegel\b)|Cynthia|Wallace|Wassili|Lance|coronation|Krönung|Spear Pillar|Speersäule|"
    r"Distortion World|Zerrwelt|Giratina|Mewtwo|Mewtu|Articuno|Arktos|Rayquaza|Ho-Oh|Lugia|"
    r"Regigigas|Heatran|Dialga|Palkia|Zapdos|Moltres|Lavados|Raikou|Entei|Suicune|Siegfried|"
    r"Kyogre|Groudon|Latias|Latios|Mew|Celebi|Jirachi|Deoxys|Manaphy|Phione|Ditto|"
    r"Darkrai|Shaymin|Arceus|Hall of Origin|Halle des Beginns|Flower Paradise|Newmoon Island|"
    r"Neumondinsel|Blumenparadies|Mt\. Silver|Silberberg|Battle Zone|Kampfzone|"
    r"Survival and Resort Areas|Erholungsareal|Kampfgebiet|Kampfareal|Überlebensareal|"
    r"Giovanni|Sinjoh|Mystri Stage|Trysteriumaltar|Spiky-eared Pichu|Strubbelohr-Pichu|"
    r"Fight Area|Survival Area|Stark Mountain|Battleground|Kahlberg|Duellareal|Barry|Flint|Ignaz|Volkner|"
    r"Buck|Mars|Jupiter|Charon|Looker|LeBelle|Cheryl|Riley|Mira|Marley|Raissa|Urs|Orisa|Charlie|Avenaro|"
    r"Erholungsgebiet|LIGA NORD|LIGA SÜD|Halle der Champs)\b",
    re.IGNORECASE,
)
REQUIRED_ARCHIVE_FILES = {
    "config/ci-requirements.txt", "verification-summary.json",
    "CHANGELOG.md", "CREDITS.md", "LICENSE", "config/gba-engine.lock.json", "config/multirom-inputs.json",
    "config/release-v1.0.0.json", "config/release-v1.1.0.json", "docs/gba-m11-release-evidence.md",
    "docs/gba-m9-world-expansion-evidence.md", "docs/gba-m9-7-consistency-evidence.md",
    "docs/gba-m10-playtest-evidence.md", "docs/gba-alpha-1-2-0-release-evidence.md",
    "docs/gba-alpha-1-3-0-release-evidence.md", "docs/gba-m12-playtest-polish-evidence.md",
    "docs/gba-alpha-1-4-0-release-evidence.md", "docs/gba-beta-3-1-1-release-evidence.md",
    "docs/gba-beta-3-2-0-release-evidence.md", "docs/gba-beta-3-3-0-release-evidence.md",
    "docs/gba-beta-3-4-0-release-evidence.md", "docs/gba-beta-3-4-1-release-evidence.md",
    "docs/gba-beta-3-4-2-release-evidence.md", "docs/gba-beta-3-5-0-release-evidence.md",
    "docs/gba-beta-3-6-0-release-evidence.md",
    "docs/gba-m13-playtest-polish-evidence.md", "docs/gba-m14-donor-parity-evidence.md",
    "docs/gba-m15-donor-items-evidence.md", "docker/Dockerfile.release", "docs/build-and-release.md",
    "config/release-alpha-1.1.0.json", "config/release-alpha-1.2.0.json",
    "config/release-alpha-1.3.0.json", "config/release-alpha-1.4.0.json", "config/release-beta-3.1.1.json",
    "config/release-beta-3.2.0.json", "config/release-beta-3.3.0.json",
    "config/release-beta-3.4.0.json", "config/release-beta-3.4.1.json",
    "config/release-beta-3.4.2.json", "config/release-beta-3.5.0.json",
    "config/release-beta-3.6.0.json",
    "config/release-alpha-1.5.0.json", "docs/gba-alpha-1-5-0-release-evidence.md",
    "config/release-alpha-2.0.0.json", "docs/gba-alpha-2-0-0-release-evidence.md",
    "config/release-alpha-2.1.0.json", "docs/gba-alpha-2-1-0-release-evidence.md",
    "config/release-alpha-2.2.0.json", "docs/gba-alpha-2-2-0-release-evidence.md",
    "config/release-beta-3.0.0.json", "docs/gba-beta-3-0-0-release-evidence.md",
    "config/release-beta-3.1.0.json", "docs/gba-beta-3-1-0-release-evidence.md",
    "docs/gba-m16-parity-evidence.md",
    "docs/multirom-patcher.md", "docs/player-guide.md", "docs/save-compatibility.md",
    "docs/gba-m8-6-cohesion-signoff-evidence.md", HOSTED_PATCH, HOSTED_PATCH_DE,
    "patcher/horizon-patcher.html", "tools/bps.py", "tools/gba_release.py", "tools/hzmp.py",
    "tools/ds_to_gba/nitro_m189.py", "tools/ds_to_gba/paradise_m186.py",
    "tools/ds_to_gba/regional_bgm_m5.py", "tools/ds_to_gba/regional_music_m189.py",
    "tools/multirom_patcher.py",
}
FORBIDDEN_SUFFIXES = {".gba", ".elf", ".nds", ".bps", ".hzmp", ".sav", ".srm", ".xdelta"}
TAG = "beta-3.6.0"
TRAILER_TAG = "beta-3.4.0"
ARCHIVE_STEM = f"pokemon-horizon-world-champion-{TAG}-tools"
OFFLINE_PATCHER_URL = (
    f"https://github.com/Auda29/pokemon-horizon-world-champion/releases/download/{TAG}/horizon-patcher.html"
)


def canonical_url(name):
    return SITE + ("" if name == "index.html" else name)


def alternate_urls(name):
    en, de = next(pair for pair in PAGE_PAIRS if name in pair)
    return [("en", canonical_url(en)), ("de", canonical_url(de)), ("x-default", canonical_url(en))]


def localized_frame(number, lang):
    return GERMAN_FRAMES.get(number, number) if lang == "de" else number


def screenshot_url(number):
    return f"images/screenshots/{SCREENSHOTS[number]}"


class Page(HTMLParser):
    def __init__(self, path: Path):
        super().__init__()
        self.markdown = path.suffix == ".md"
        self.ids = []
        self.refs = []
        self.gallery = []
        self.spoiler_gallery = []
        self.ungated = []
        self.disclosures = []
        self._details = []
        self._summary = False
        self.tags = []
        self.lang = None
        self.feed(path.read_text(encoding="utf-8"))
        self.close()
        if self._details:
            raise ValueError(f"{path.name}: unclosed details")

    def handle_data(self, data):
        if self._summary:
            self._details[-1]["summary"] += data
        # A summary is always visible. Only a closed, explicitly marked
        # spoiler disclosure may conceal sensitive copy, even in a FAQ.
        if not any(item["gated"] for item in self._details):
            self.ungated.append(data)

    def handle_starttag(self, tag, raw_attrs):
        attrs = dict(raw_attrs)
        self.tags.append((tag, attrs))
        if tag == "details":
            detail = {"attrs": attrs, "summary": "", "gated": False}
            self._details.append(detail)
            self.disclosures.append(detail)
        if tag == "summary":
            self._summary = True
        if not any(item["gated"] for item in self._details):
            for key in ("src", "href", "alt", "aria-label", "title", "content", "data-de", "data-caption", "poster", "srcset"):
                if attrs.get(key):
                    self.ungated.append(attrs[key])
        if "id" in attrs:
            self.ids.append(attrs["id"])
        for attr in ("href", "src", "poster"):
            if attr in attrs:
                self.refs.append((tag, attrs.get("rel"), attr, attrs[attr]))
        if "data-gallery" in attrs:
            self.gallery.append(attrs["href"])
            if any(item["gated"] for item in self._details):
                self.spoiler_gallery.append(attrs["href"])
        if tag == "html":
            self.lang = attrs.get("lang")

    def handle_endtag(self, tag):
        if tag == "summary":
            self._summary = False
            item = self._details[-1]
            attrs = item["attrs"]
            marked = self.markdown or "spoilers" in attrs.get("class", "").split()
            item["gated"] = marked and "open" not in attrs and "spoiler" in item["summary"].lower()
        if tag == "details":
            self._details.pop()


def html_text(fragment):
    """Read text across inline language spans and optional word breaks."""
    data = []
    parser = HTMLParser()
    parser.handle_data = data.append
    parser.feed(fragment)
    parser.close()
    return " ".join("".join(data).split())


def table_rows(html, table_class):
    table = html.split(f'<table class="{table_class}">', 1)[1].split("</table>", 1)[0]
    return [
        tuple(html_text(cell) for cell in re.findall(r"<t[hd]\b[^>]*>(.*?)</t[hd]>", row, re.S))
        for row in re.findall(r"<tr>(.*?)</tr>", table, re.S)
    ]


def internal_version(version):
    return version.removeprefix("v")


def check_project_links(test, text):
    """Resolve absolute Pages and project file URLs against the checkout, including fragments."""
    for url in set(re.findall(r'(?:\]\(|href=")(https://[^)"\s]+)', text)):
        if url.startswith(SITE):
            root = DOCS
            relative = url[len(SITE):]
        elif url.startswith(release_ci.REPOSITORY + "/blob/"):
            root = ROOT
            ref, _, relative = url.removeprefix(release_ci.REPOSITORY + "/blob/").partition("/")
            if ref != TAG and ref in {"beta-3.0.0", "beta-3.1.0", "beta-3.1.1", "beta-3.2.0", "beta-3.3.0", "beta-3.4.0", "beta-3.4.1", "beta-3.4.2", "beta-3.5.0"}:
                archive = json.loads((ROOT / f"config/release-{ref}.json").read_text())
                if relative in gba_release.hosted_patches_for_manifest(archive).values():
                    # Shallow CI checkouts and the tools archive contain only the current bundle.
                    continue
                if relative == "docs/images/screenshots/README.md":
                    continue
                test.assertIn(relative, {f"config/release-{ref}.json", "config/multirom-inputs.json"})
            else:
                test.assertIn(ref, {"main", TAG}, url)
        else:
            continue
        parts = urlsplit(relative)
        target = (root / unquote(parts.path or "index.html")).resolve()
        test.assertTrue(target.is_relative_to(root) and target.is_file(), url)
        if parts.fragment:
            anchors = Page(target).ids if target.suffix == ".html" else gba_check.collect_anchors(target)
            test.assertIn(unquote(parts.fragment), anchors, url)


class SiteTests(unittest.TestCase):
    def test_internal_version_preserves_prerelease_channels(self):
        self.assertEqual(internal_version("v2.0.0"), "2.0.0")
        self.assertEqual(internal_version("alpha-2.2.0"), "alpha-2.2.0")
        self.assertEqual(internal_version("beta-3.6.0"), "beta-3.6.0")

    def test_public_links_survive_history_cleanup(self):
        for path in (ROOT / "README.md", *DOCS.glob("*.md"), *DOCS.glob("*.html")):
            with self.subTest(path=path):
                text = path.read_text(encoding="utf-8")
                self.assertNotIn("/actions/runs/", text)
                self.assertNotIn("/releases/latest", text)
                for method, tag in re.findall(r"/releases/(tag|download)/([\w.-]+)", text):
                    if method == "tag" and tag in {"beta-3.0.0", "beta-3.1.0", "beta-3.1.1", "beta-3.2.0", "beta-3.3.0", "beta-3.4.0", "beta-3.4.1", "beta-3.4.2", "beta-3.5.0"}:
                        if path == DOCS / f"gba-{tag.replace('.', '-')}-release-evidence.md":
                            continue
                    self.assertEqual(tag, TAG)

    def test_required_site_files(self):
        self.assertCountEqual([path.name for path in DOCS.glob("*.html")], PUBLIC_PAGES)
        for name in (".nojekyll", "sitemap.xml", "robots.txt", *PUBLIC_PAGES,
                     "patcher-app.js", "site.css", "site.js", "language.js", "analytics.js"):
            with self.subTest(name=name):
                self.assertTrue((DOCS / name).is_file())
        self.assertEqual((DOCS / ".nojekyll").read_bytes(), b"")

    def test_sitemap_covers_public_pages_and_language_alternates(self):
        sm = "{http://www.sitemaps.org/schemas/sitemap/0.9}"
        xhtml = "{http://www.w3.org/1999/xhtml}"
        root = ElementTree.parse(DOCS / "sitemap.xml").getroot()
        self.assertEqual(root.tag, sm + "urlset")
        pages = {canonical_url(name): name for name in PUBLIC_PAGES}
        self.assertCountEqual([entry.findtext(sm + "loc") for entry in root], pages.keys())
        for entry in root:
            loc = entry.findtext(sm + "loc")
            with self.subTest(url=loc):
                self.assertEqual(entry.tag, sm + "url")
                self.assertEqual(len(entry.findall(sm + "loc")), 1)
                self.assertTrue((DOCS / pages[loc]).is_file())
                self.assertEqual([date.text for date in entry.findall(sm + "lastmod")], ["2027-01-02"])
                links = entry.findall(xhtml + "link")
                for link in links:
                    self.assertEqual(link.get("rel"), "alternate")
                self.assertCountEqual([(link.get("hreflang"), link.get("href")) for link in links],
                                      alternate_urls(pages[loc]))

    def test_robots_allows_crawling_and_advertises_sitemap(self):
        lines = (DOCS / "robots.txt").read_text(encoding="utf-8").splitlines()
        self.assertEqual([line for line in lines if line], [
            "User-agent: *", "Allow: /", f"Sitemap: {SITE}sitemap.xml",
        ])

    def test_first_party_scripts_and_hosted_content_security_policy(self):
        counter = "https://pokemon-horizon.goatcounter.com"
        source = (DOCS / "analytics.js").read_text(encoding="utf-8")
        self.assertCountEqual(re.findall(r"""https?://[^\s'"]+""", source),
                              [counter + "/count", counter + "/counter/"])
        self.assertNotIn("gc.zgo.at", source)
        for name in PUBLIC_PAGES:
            with self.subTest(page=name):
                page = Page(DOCS / name)
                scripts = [attrs for tag, attrs in page.tags if tag == "script"]
                self.assertEqual(scripts, [
                    {"defer": None, "src": "language.js"},
                    {"defer": None, "src": "analytics.js"},
                    {"type": "module", "src": "patcher-app.js"} if name in PATCHER_PAGES
                    else {"defer": None, "src": "site.js"},
                ])
                [csp] = [attrs["content"] for tag, attrs in page.tags if tag == "meta"
                         and attrs.get("http-equiv") == "Content-Security-Policy"]
                expected = {
                    "default-src": "'none'", "base-uri": "'none'", "form-action": "'none'",
                    "script-src": "'self'", "style-src": "'self'", "img-src": f"'self' {counter}",
                }
                if name in PATCHER_PAGES:
                    expected["connect-src"] = "'self'"
                if name in PAGE_PAIRS[0]:
                    expected["connect-src"] = counter
                    expected["media-src"] = "'self'"
                self.assertCountEqual(csp.split("; "), [f"{key} {value}" for key, value in expected.items()])

    def test_build_count_starts_hidden_only_on_homepages(self):
        for name in PUBLIC_PAGES:
            with self.subTest(page=name):
                slots = [(tag, attrs) for tag, attrs in Page(DOCS / name).tags if attrs.get("id") == "build-count"]
                expected = [("li", {"id": "build-count", "hidden": None})] if name in PAGE_PAIRS[0] else []
                self.assertEqual(slots, expected)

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
                source = path.read_text(encoding="utf-8")
                self.assertNotRegex(source, blocked)
                check_project_links(self, source)
            for tag, rel, attr, value in page.refs:
                with self.subTest(page=path.name, reference=value):
                    parts = urlsplit(value)
                    if parts.scheme or parts.netloc:
                        self.assertEqual(parts.scheme, "https")
                        self.assertEqual(attr, "href")
                        self.assertTrue(tag == "a" or (tag == "link" and rel in {"alternate", "canonical"}))
                        if tag == "a" and value in EMULATOR_URLS:
                            self.assertEqual(rel, "noopener noreferrer")
                            continue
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
                    if parts.fragment:
                        self.assertIn(target, pages)
                        self.assertIn(unquote(parts.fragment), pages[target].ids)

    def test_bilingual_structure_and_navigation(self):
        extras = {screenshot_url(i) for i in GERMAN_ONLY}

        def outline(page):
            # Inline emphasis and language annotations can differ in translation.
            structural = {"main", "nav", "section", "h1", "h2", "h3", "figure", "table", "tr", "th", "td",
                          "ol", "li", "details", "summary", "dialog", "button", "input", "fieldset", "output"}
            for index, (tag, attrs) in enumerate(page.tags):
                if tag == "figure" and page.tags[index + 1][1].get("href") in extras:
                    continue
                if tag in structural:
                    yield tag, attrs.get("class"), attrs.get("type"), attrs.get("value")

        def links(page, localized):
            routes = {de: en for en, de in PAGE_PAIRS}
            for tag, attrs in page.tags:
                if tag == "a" and "href" in attrs and "data-language-link" not in attrs:
                    path, _, fragment = attrs["href"].partition("#")
                    if path in extras:
                        continue
                    if attrs.get("id") in ("hosted-patch-link", "alternate-patch-link"):
                        # Check each language's primary and alternate hrefs against the manifest separately.
                        yield attrs["id"], fragment
                    else:
                        yield routes.get(path, localized.get(path, path)), fragment

        for en, de in PAGE_PAIRS:
            with self.subTest(pair=en):
                english, german = Page(DOCS / en), Page(DOCS / de)
                self.assertEqual((english.lang, german.lang), ("en", "de"))
                self.assertEqual(english.ids, german.ids)
                self.assertEqual(list(outline(english)), list(outline(german)))
                localized = {screenshot_url(dst): screenshot_url(src) for src, dst in GERMAN_FRAMES.items()}
                if en == "index.html":
                    localized[f"media/pokemon-horizon-world-champion-{TRAILER_TAG}-trailer-de.mp4"] = f"media/pokemon-horizon-world-champion-{TRAILER_TAG}-trailer-en.mp4"
                self.assertEqual(list(links(english, {})), list(links(german, localized)))
                self.assertEqual(english.gallery, [localized.get(src, src) for src in german.gallery if src not in extras])
                self.assertEqual(english.spoiler_gallery, [localized.get(src, src) for src in german.spoiler_gallery])
                for page in (english, german):
                    switches = [(attrs["hreflang"], attrs["href"], attrs.get("aria-current"))
                                for tag, attrs in page.tags if tag == "a" and "data-language-link" in attrs]
                    self.assertEqual(switches, [(lang, path, "page" if lang == page.lang else None)
                                                for lang, path in (("en", en), ("de", de))])

    def test_accessible_navigation_and_gallery_controls(self):
        for path in DOCS.glob("*.html"):
            with self.subTest(page=path.name):
                page = Page(path)
                self.assertEqual(sum(tag == "h1" for tag, _ in page.tags), 1)
                first = next(attrs for tag, attrs in page.tags if tag == "a")
                self.assertEqual((first["class"], first["href"]), ("skip", "#main"))
                self.assertIn(("main", {"id": "main", "tabindex": "-1"}), page.tags)
                for tag, attrs in page.tags:
                    for key in ("aria-labelledby", "aria-describedby", "aria-controls", "for"):
                        for target in attrs.get(key, "").split():
                            self.assertIn(target, page.ids)
                    self.assertLessEqual(int(attrs.get("tabindex", 0)), 0)
                    if tag == "img" and "src" in attrs:
                        self.assertIn("alt", attrs)
                        if "screenshots/" in attrs["src"]:
                            self.assertTrue(attrs["alt"].strip())
                            self.assertEqual((attrs["width"], attrs["height"]), ("720", "480"))
                    if "data-gallery" in attrs or "data-gallery-open" in attrs:
                        self.assertTrue(attrs["aria-label"].strip())
                        self.assertIn(attrs["href"], page.gallery)
                if page.gallery:
                    [dialog] = [attrs for tag, attrs in page.tags if tag == "dialog"]
                    self.assertTrue(dialog["aria-label"])
                    self.assertIn("lightbox-caption", dialog["aria-describedby"].split())
                    controls = [a for t, a in page.tags if t == "button"]
                    self.assertEqual([a["aria-keyshortcuts"] for a in controls if a.get("aria-label")],
                                     ["ArrowLeft", "ArrowRight"])
                    self.assertTrue(any("autofocus" in a and "data-close" in a for a in controls))
                    [zoom] = [a for a in controls if "data-zoom" in a]
                    self.assertEqual((zoom["aria-pressed"], zoom["aria-controls"]), ("false", "lightbox-view"))
                    [caption] = [a for _, a in page.tags if a.get("id") == "lightbox-caption"]
                    self.assertEqual((caption["aria-live"], caption["aria-atomic"]), ("polite", "true"))

    def test_homepage_trailers(self):
        self.assertIn(f"]({SITE}#trailer)", (ROOT / "README.md").read_text(encoding="utf-8"))
        for name, lang in zip(PAGE_PAIRS[0], ("en", "de")):
            with self.subTest(page=name):
                page = Page(DOCS / name)
                self.assertTrue(any(t == "section" and a.get("id") == "trailer" for t, a in page.tags))
                self.assertTrue(any(t == "a" and a.get("href") == "#trailer" for t, a in page.tags))
                trailer = (DOCS / name).read_text().split('id="trailer"')[1].split("</section>")[0]
                note = "Captured on" if lang == "en" else "Aufgenommen mit"
                self.assertIn(f"{note} {TRAILER_TAG}", trailer)
                self.assertRegex(trailer, r"<details>\s*<summary>[^<]+</summary>\s*<p>[^<]+</p>")
                [video] = [a for t, a in page.tags if t == "video"]
                self.assertIn("controls", video)
                self.assertIn("playsinline", video)
                self.assertNotIn("autoplay", video)
                self.assertEqual(video["preload"], "none")
                self.assertEqual((video["width"], video["height"]), ("1920", "1080"))
                self.assertTrue(video["aria-label"].strip())
                poster = f"media/trailer-poster-{lang}.jpg"
                self.assertEqual(video["poster"], poster)
                jpeg = (DOCS / poster).read_bytes()
                self.assertTrue(jpeg.startswith(b"\xff\xd8") and jpeg.endswith(b"\xff\xd9"))
                self.assertLess(len(jpeg), 250_000)

                mp4 = f"media/pokemon-horizon-world-champion-{TRAILER_TAG}-trailer-{lang}.mp4"
                self.assertIn(("source", {"src": mp4, "type": "video/mp4"}), page.tags)
                self.assertTrue(any(t == "a" and a.get("href") == mp4 for t, a in page.tags))
                # Fast-start MP4s put movie metadata ahead of the media payload.
                with (DOCS / mp4).open("rb") as stream:
                    size, kind = struct.unpack(">I4s", stream.read(8))
                    self.assertEqual(kind, b"ftyp")
                    self.assertLess(size, 4096)
                    stream.seek(size)
                    self.assertEqual(stream.read(8)[4:], b"moov")

    def test_primary_text_colors_meet_aaa_contrast(self):
        css = (DOCS / "site.css").read_text(encoding="utf-8")
        colors = dict(re.findall(r"--([\w-]+): #([0-9a-f]{6});", css))

        def luminance(name):
            channels = (value / 255 for value in bytes.fromhex(colors[name]))
            linear = (c / 12.92 if c <= .04045 else ((c + .055) / 1.055) ** 2.4 for c in channels)
            return sum(c * weight for c, weight in zip(linear, (.2126, .7152, .0722)))

        for foregrounds, backgrounds in ((("ink", "forest"), ("paper", "paper-shade")),
                                          (("light", "muted", "gold"), ("night", "emerald", "deep-emerald"))):
            for foreground in foregrounds:
                for background in backgrounds:
                    with self.subTest(foreground=foreground, background=background):
                        dark, light = sorted(map(luminance, (foreground, background)))
                        self.assertGreaterEqual((light + .05) / (dark + .05), 7)

    def test_screenshot_languages(self):
        for english, german in PAGE_PAIRS:
            for name, lang in ((english, "en"), (german, "de")):
                with self.subTest(page=name):
                    html = (DOCS / name).read_text(encoding="utf-8")
                    # Check all references, including thumbnails, srcset and lightbox links.
                    frames = re.findall(r"[\w.-]+\.png", unquote(html))
                    if lang == "en":
                        self.assertFalse([file for file in frames if "-de-" in file])
                    else:
                        forbidden = tuple(f"{i:02}-" for i in GERMAN_FRAMES)
                        self.assertFalse([file for file in frames if file.startswith(forbidden)])
                    page = Page(DOCS / name)
                    if name in PAGE_PAIRS[0]:
                        expected = HOME_FRAMES[lang]
                    elif name in PAGE_PAIRS[1]:
                        expected = {localized_frame(i, lang) for i in GUIDE_FRAMES}
                    else:
                        continue
                    self.assertCountEqual(page.gallery, [screenshot_url(i) for i in expected])
                    thumbnails = [a["src"] for tag, a in page.tags
                                  if tag == "img" and "screenshots/" in a.get("src", "")]
                    self.assertEqual(thumbnails, page.gallery)

    def test_endgame_content_requires_opt_in(self):
        for path in (*DOCS.glob("*.html"), ROOT / release_ci.PATCHER, ROOT / "README.md",
                     DOCS / "player-guide.md", DOCS / "save-compatibility.md", DOCS / "multirom-patcher.md"):
            with self.subTest(page=path.name):
                page = Page(path)
                public = " ".join(page.ungated)
                self.assertNotRegex(public, SPOILER_TERMS)
                for i in SPOILER_FRAMES:
                    self.assertNotIn(SCREENSHOTS[i], public)
                for item in page.disclosures:
                    if "spoilers" in item["attrs"].get("class", "").split():
                        self.assertTrue(item["gated"], item["summary"])
                if not page.gallery:
                    continue
                self.assertIn(SCREENSHOTS[localized_frame(33, page.lang)], public)
                if path.name in PAGE_PAIRS[0]:
                    [warning] = [item for item in page.disclosures if item["gated"]]
                    self.assertEqual(page.gallery[0], screenshot_url(localized_frame(0, page.lang)))
                    self.assertLess(page.ids.index("play"), page.ids.index("showcase"))
                    self.assertEqual(len(page.gallery), 45 if page.lang == "de" else 43)
                    self.assertEqual(len(page.spoiler_gallery), 22)
                    self.assertRegex(warning["summary"], r"\b22\b")
                    html = path.read_text(encoding="utf-8")
                    self.assertIn(f'href="#showcase">{len(page.gallery)} ', html)
                    self.assertIn('href="#legends">22 ', html)
                    expected = HOME_FRAMES[page.lang] & SPOILER_FRAMES
                else:
                    expected = {localized_frame(i, page.lang) for i in GUIDE_FRAMES} & SPOILER_FRAMES
                self.assertCountEqual(page.spoiler_gallery, [screenshot_url(i) for i in expected])
                [hero] = [a for t, a in page.tags if t == "img" and a.get("fetchpriority") == "high"]
                self.assertIn(hero["src"], page.gallery)
                self.assertNotIn(hero["src"], page.spoiler_gallery)

    def test_world_map_count_on_homepages_and_guides(self):
        for name in (*PAGE_PAIRS[0], *PAGE_PAIRS[1], "player-guide.md"):
            with self.subTest(page=name):
                page = Page(DOCS / name)
                self.assertIn("1.360 Karten" if page.lang == "de" else "1,360 maps", " ".join(page.ungated))

    def test_johto_postgame_guide_is_complete_and_collapsed(self):
        for name in (*PAGE_PAIRS[1], "player-guide.md"):
            with self.subTest(page=name):
                path = DOCS / name
                page = Page(path)
                [story] = [item for item in page.disclosures if "HGSS" in item["summary"]]
                self.assertTrue(story["gated"])
                body = path.read_text(encoding="utf-8").split(story["summary"], 1)[1].split("</details>", 1)[0]
                terms = (("Drachenhöhle", "Silber", "Siegfried", "Sandra", "Indigo-Plateau", "Tohjo-Fälle",
                          "Steineichenwald", "Trysteriumaltar", "Strubbelohr-Pichu", "Level 1")
                         if page.lang == "de" else
                         ("Dragon’s Den", "Silver", "Lance", "Clair", "Indigo Plateau", "Tohjo Falls",
                          "Ilex Forest", "Mystri Stage", "Spiky-eared Pichu", "Lv. 1"))
                for term in (*terms, "Giovanni", "Celebi", "Sinjoh", "Arceus", "Cynthia", "Dialga", "Palkia", "Giratina"):
                    self.assertIn(term, body)

    def test_sinnoh_postgame_guide_is_complete_and_collapsed(self):
        for name in (*PAGE_PAIRS[1], "player-guide.md", "progression-rules.md"):
            with self.subTest(page=name):
                path = DOCS / name
                page = Page(path)
                [story] = [item for item in page.disclosures
                           if "Sinnoh" in item["summary"] and "Platin" in item["summary"]]
                self.assertTrue(story["gated"])
                body = path.read_text(encoding="utf-8").split(story["summary"], 1)[1].split("</details>", 1)[0]
                terms = (("Kampfareal", "Überlebensareal", "Kahlberg", "Duellareal", "Team Galaktik",
                          "Ignaz", "LeBelle", "Raissa", "Urs", "Orisa", "Charlie", "Avenaro", "Magmastein")
                         if page.lang == "de" else
                         ("Fight Area", "Survival Area", "Stark Mountain", "Battleground", "Team Galactic",
                          "Flint", "Looker", "Cheryl", "Riley", "Mira", "Marley", "Buck", "Magma Stone"))
                for term in (*terms, "Barry", "Volkner", "Mars", "Jupiter", "Charon", "Heatran"):
                    self.assertIn(term, body)
                # The music guide and campaign scaling rules also mention the team and rivals.
                self.assertNotRegex(" ".join(page.ungated),
                                    r"\b(Fight Area|Survival Area|Stark Mountain|Battleground|Magma Stone|"
                                    r"Kampfareal|Überlebensareal|Kahlberg|Duellareal|Magmastein|Charon|Looker|LeBelle)\b")

    def test_beta_music_and_gym_levels_in_both_languages(self):
        for name in PAGE_PAIRS[1]:
            with self.subTest(page=name):
                page = Page(DOCS / name)
                public = " ".join(page.ungated)
                self.assertIn(TAG, public)
                self.assertNotRegex(public, r"development build|Entwicklungsversion|31 regional")
                music = next(line for line in page.ungated if "168" in line and "636" in line)
                self.assertRegex(music, r"636 (?:maps|Karten).*168 .*63 (?:for|für) Johto .*105 (?:for|für) Sinnoh")
                self.assertIn("auf allen 636 Karten in Johto und Sinnoh" if page.lang == "de"
                              else "all 636 maps in Johto and Sinnoh", music)
                self.assertIn("20–24", public)
                self.assertRegex(public, r"20–24 [^.]*Lv\. 63, 65, 66, 67 (?:and|und) 68")
        for path in (ROOT / "README.md", DOCS / "player-guide.md"):
            with self.subTest(page=path.name):
                public = " ".join(Page(path).ungated)
                for term in ("beta-3.6.0", "168 authentic", "636 maps", "63 tracks", "105", "20–24 badges"):
                    self.assertIn(term, public)

    def test_seal_names_and_title_options_are_spoiler_free(self):
        for name in PAGE_PAIRS[1]:
            page = Page(DOCS / name)
            public = " ".join(page.ungated)
            terms = (("Rot-Siegel", "Smaragd-Siegel", "Platin-Siegel", "Siegel & Hilfe", "OPTIONEN → SELECT")
                     if page.lang == "de" else
                     ("Red Seal", "Emerald Seal", "Platinum Seal", "Seals & Guide", "OPTION → SELECT"))
            for term in terms:
                self.assertIn(term, public)
        for spoiler in ("Red on Mt. Silver", "Rot am Silberberg", "Red", "Rot"):
            self.assertRegex(spoiler, SPOILER_TERMS)

    def test_journal_and_short_intro_controls(self):
        for name in ("guide.html", "guide-de.html", "player-guide.md"):
            text = " ".join(Page(DOCS / name).ungated)
            for term in (("Abenteuer-Journal", "Weltkarte", "Kurzfassung") if name == "guide-de.html"
                         else ("Adventure Journal", "World Map", "Short Intro")):
                self.assertIn(term, text)
            self.assertRegex(text, r"(?:Hold|Halte) [* ]*R\b")
            self.assertIn("START", text)

    def test_refreshed_gallery_frames_in_beta_showcase(self):
        refreshed = {1, 3, 11, 12, 13, 14, 18, 27, 28, 33, 34, 36, 37}
        notes = (DOCS / "images/screenshots/README.md").read_text(encoding="utf-8")
        showcase, history = notes.split("## beta-3.0.0 showcase")
        self.assertIn(f"## {TAG} showcase", showcase)
        self.assertIn("four frames from 20 December 2026", showcase)
        for i in refreshed:
            self.assertIn(SCREENSHOTS[i], showcase)
            self.assertNotIn(SCREENSHOTS[i], history)
        current = showcase.split("## beta-3.1.0 showcase")[0]
        for i in refreshed - {36}:
            frame = DOCS / "images/screenshots" / SCREENSHOTS[i]
            self.assertIn(f"]({frame.name})", current)
            self.assertIn(hashlib.sha256(frame.read_bytes()).hexdigest(), current)
        latest = showcase.split("## beta-3.2.0 showcase")[0]
        self.assertIn("Controlled verification saves", latest)
        for i in (13, *range(43, 68)):
            name = SCREENSHOTS[i]
            self.assertIn(f"]({name})", latest)
            self.assertIn(hashlib.sha256((DOCS / "images/screenshots" / name).read_bytes()).hexdigest(), latest)
        de_showcase = showcase.split("## beta-3.1.1 showcase")[0]
        for i in range(39, 43):
            frame = DOCS / "images/screenshots" / SCREENSHOTS[i]
            self.assertIn(f"]({frame.name})", de_showcase)
            self.assertIn(hashlib.sha256(frame.read_bytes()).hexdigest(), de_showcase)
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        self.assertIn(f"{TAG} showcase", readme)
        self.assertNotIn("development build", readme)
        table = next(block for block in readme.split("\n\n") if SCREENSHOTS[37] in block)
        self.assertIn("| Newmoon Island |", table.splitlines()[0])
        for name in (*PAGE_PAIRS[0], *PAGE_PAIRS[1]):
            with self.subTest(page=name):
                html = (DOCS / name).read_text(encoding="utf-8")
                lang = Page(DOCS / name).lang
                label = "(Entwicklungsversion)" if lang == "de" else "(development build)"
                figures = re.findall(r"<figure\b[^>]*>(.*?)</figure>", html, re.S)
                for number in refreshed:
                    i = localized_frame(number, lang)
                    source = f'src="images/screenshots/{SCREENSHOTS[i]}"'
                    captures = [figure for figure in figures if source in figure]
                    if name in PAGE_PAIRS[0]:
                        self.assertTrue(captures, SCREENSHOTS[i])
                    self.assertEqual(len(captures), html.count(source))
                    for figure in captures:
                        caption = re.search(r"<figcaption>(.*?)</figcaption>", figure, re.S)
                        self.assertIsNotNone(caption, SCREENSHOTS[i])
                        self.assertNotIn(label, caption[1], SCREENSHOTS[i])
        for name in PAGE_PAIRS[0]:
            page = Page(DOCS / name)
            descriptions = {Path(a["src"]).name: a["alt"] for tag, a in page.tags if tag == "img" and "src" in a}
            self.assertNotRegex((DOCS / name).read_text(), r"Archive image from v1|Archivbild aus v1")
            options = SCREENSHOTS[localized_frame(33, page.lang)]
            self.assertIn("gesperrt" if page.lang == "de" else "locked", descriptions[options])
            self.assertIn("START", descriptions[SCREENSHOTS[localized_frame(1, page.lang)]])
            self.assertIn("78", descriptions[SCREENSHOTS[localized_frame(13, page.lang)]])
            self.assertIn("Blumen" if page.lang == "de" else "flowers", descriptions[SCREENSHOTS[36]])

    def test_gallery_visual_descriptions_do_not_repeat_captions(self):
        for name in (*PAGE_PAIRS[0], *PAGE_PAIRS[1]):
            html = (DOCS / name).read_text()
            covered = set()
            for figure in re.findall(r"<figure\b[^>]*>(.*?)</figure>", html, re.S):
                src = re.search(r'<img [^>]*src="images/screenshots/([^"]+)"[^>]*alt="([^"]+)"', figure)
                if src is None:
                    continue
                caption = re.search(r"<figcaption[^>]*>(.*?)</figcaption>", figure, re.S)
                self.assertIsNotNone(caption, src[1])
                words = " ".join(re.sub(r"<[^>]*>", "", caption[1]).split())
                self.assertNotEqual(src[2].strip(), words, (name, src[1]))
                covered.add(src[1])
            if name in PAGE_PAIRS[0]:
                self.assertEqual({SCREENSHOTS[i] for i in HOME_FRAMES[Page(DOCS / name).lang]}, covered)

    def test_player_onboarding_precedes_optional_tools(self):
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        pitch, rest = readme.split("## Play in 3 Steps")
        self.assertEqual(len([line for line in pitch.splitlines() if line and not line.startswith("#")]), 2)
        steps, features = rest.split("## Highlights")
        self.assertEqual(re.findall(r"^([0-9]+)\.", steps, re.M), ["1", "2", "3"])
        for term in ("US Rev 0", "Emerald", "FireRed", "HeartGold", "Platinum", "Web Patcher",
                     OFFLINE_PATCHER_URL, BUILD_LABELS[0], "mGBA", "Delta", "RetroArch", "New Game", "Continue"):
            self.assertIn(term, steps)
        self.assertNotRegex(steps, r"CLI|Docker|make release")
        self.assertIn("docs/images/screenshots/README.md) (contains late-game spoilers)", features)
        showcase, dev = features.split("## For Developers & Reproducible Builds")
        self.assertIn("## In-game screenshots", showcase)
        for term in ("<details>", "CLI", "Docker", "make release-repro"):
            self.assertIn(term, dev)
        self.assertIn(f"`make release-repro` from the {TAG} tag", dev)
        for name, qualifier in zip(WIKI_PAGES, (f"from the {TAG} tag", f"vom Tag {TAG}")):
            html = (DOCS / name).read_text(encoding="utf-8")
            self.assertIn(f"<code>make release-repro</code> {qualifier}", html)

    def test_bilingual_fly_spoilers_and_legendary_level_caps(self):
        for name, stops, cap in (
            ("guide.html", ("Mt. Silver", "Fight, Survival and Resort Areas", "north side"),
             "On Hard and Expert the Lv. 85 cap applies"),
            ("guide-de.html", ("Silberberg", "Kampfareal", "Überlebensareal", "Erholungsgebiet",
                               "LIGA NORD", "LIGA SÜD", "Kampfgebiet auf den Routen 225–230",
                               "alle acht Johto-Orden, alle acht Kanto-Orden und den Sieg in der Indigo-Liga"),
             "Auf SCHWER und EXPERTE gilt die Obergrenze von Lv. 85"),
        ):
            with self.subTest(page=name):
                html = (DOCS / name).read_text(encoding="utf-8")
                walkthrough = html.split('<section id="walkthrough"', 1)[1].split("</section>", 1)[0]
                spoiler = walkthrough.split('<details class="spoilers">', 1)[1].split("</details>", 1)[0]
                for stop in stops:
                    self.assertIn(stop, spoiler)
                self.assertIn(cap, html)
                if name == "guide-de.html":
                    self.assertIn("Tohjo-Fälle (Tohjo Falls)", html_text(spoiler))
                    self.assertNotIn("Tojo-Fälle", html)

    def test_german_menu_labels_and_game_terms(self):
        html = (DOCS / "guide-de.html").read_text(encoding="utf-8")
        guide = html_text(html)
        for term in ("NEUES SPIEL (New Game)", "WEITER (Continue)", "KARRIERE (Career Options",
                     "STORY, NORMAL, SCHWER (Hard) oder EXPERTE (Expert)", "Fossilmaniac"):
            self.assertIn(term, guide)
        for label in ("New Game", "Continue", "Career Options", "Hard", "Expert"):
            self.assertEqual(html.count(f'<span lang="en">{label}</span>'), html.count(label))
        for name in ("guide-de.html", "de.html"):
            copy = (DOCS / name).read_text(encoding="utf-8")
            for term in ("Ziellevel 78 auf NORMAL", "im Abendlicht des Weltstadions", "Halle der Champs"):
                self.assertIn(term, copy)

        for term in ("START → SICHERN (EN: START → SAVE)", "START → WELTKARTE (EN: START → WORLD MAP)",
                     "den örtlichen Fährhafen noch nicht registriert hast, bringt dich der Gastgeber "
                     "im Gästehaus in deine Heimatregion zurück", "Fahrkarte (Train Pass)",
                     "beide Regionen bereits besucht", "Geheimtrank für Amphi", "Galaktik-Zentrale in Schleiede",
                     "Champs der Regionen", "1.OG bis 5.OG und UG (EN: 2F–6F und B1F)", "Trainerturm (Trainer Hill)",
                     "Regionale Supermärkte", "Supermärkte der Liga", "Verbindungsschnur (Linking Cord)",
                     "Metarost City (1.OG, EN: 2F)", "Prismania City (3. OG, EN: 4F)",
                     "Itemradar (EN: Dowsing Machine)", "Detektor (EN: Itemfinder)", "Siegesstraße im 1. OG (EN: 2F)",
                     "Radio-Karte (im Gespräch „RADIO-ZUSATZSET“)", "Spitze des Himmelsturms",
                     "Baum in der Kampfzone", "Hüter vor dem Tempel Fridas Uralten Schlüssel"):
            self.assertIn(term, guide)
        self.assertEqual(guide.count("Für die Indigo-Liga genügen alle acht Orden aus Johto oder alle acht aus Kanto"), 2)
        self.assertEqual(guide.count("Liga-Gesandten"), 2)

    def test_german_gallery_labels_and_alt_text(self):
        for name in ("guide-de.html", "de.html"):
            page = Page(DOCS / name)
            labels = {Path(a["href"]).name: a["aria-label"] for tag, a in page.tags if "data-gallery" in a}
            descriptions = {Path(a["src"]).name: a["alt"] for tag, a in page.tags if tag == "img" and "src" in a}
            self.assertEqual(labels[SCREENSHOTS[52]], "Bild vergrößern · KARRIERE")
            self.assertIn("NORMAL ist ausgewählt", descriptions[SCREENSHOTS[52]])
            self.assertIn("Deutscher Trainerpass", descriptions[SCREENSHOTS[45]])
            if name == "de.html":
                for index, title in ((31, "Tunnel an Route 214 (Maniac-Tunnel)"), (22, "Himmelsturm"),
                                     (27, "Halle der Champs")):
                    self.assertEqual(labels[SCREENSHOTS[index]], f"Bild vergrößern · {title}")
                self.assertIn("am Kanal vor dem Museum", descriptions[SCREENSHOTS[59]])
                self.assertIn("Deutscher Nationaldex", descriptions["42-de-pokedex-az.png"])

    def test_german_field_action_badges_match_glossary(self):
        html = (DOCS / "guide-de.html").read_text(encoding="utf-8")
        self.assertIn("Benötigte Orden pro Region · Namen der deutschen Spielversion · Seitlich scrollen",
                      html_text(html))
        badges = json.loads((ROOT / "l10n/de/glossary.json").read_text(encoding="utf-8"))["badges"]
        # Regional badge order and zero-based requirements from horizon_gba_field_actions.c.
        regions = {
            "Johto": "Zephyr Hive Plain Fog Storm Mineral Glacier Rising".split(),
            "Kanto": "Boulder Cascade Thunder Rainbow Soul Marsh Volcano Earth".split(),
            "Hoenn": "Stone Knuckle Dynamo Heat Balance Feather Mind Rain".split(),
            "Sinnoh": "Coal Forest Relic Cobble Fen Mine Icicle Beacon".split(),
        }
        requirements = {
            "Zerschneider": (1, 1, 0, 1),
            "Fliegen": (4, 2, 5, 3),
            "Surfer": (3, 4, 4, 4),
            "Stärke": (2, 3, 3, 5),
            "Blitz": (0, 0, 1, 0),
            "Zertrümmerer": (0, 0, 2, 0),
            "Kaskade": (7, 6, 7, 7),
            "Taucher": (None, None, 6, None),
            "Whirlpool": (6, 5, None, None),
            "Kraxler": (None, 7, None, 6),
            "Auflockern": (None, None, None, 2),
        }
        header, *rows = table_rows(html, "badge-table")
        self.assertEqual(header, ("Aktion", *regions))
        self.assertEqual([row[0] for row in rows], list(requirements))
        for action, *cells in rows:
            with self.subTest(action=action):
                expected = [
                    "—" if index is None else badges[f"{names[index]} Badge"]
                    for names, index in zip(regions.values(), requirements[action])
                ]
                if action == "Kraxler":
                    expected[0] = badges["Earth Badge"] + " (Kanto)"
                    self.assertEqual(cells[:2], ["Erdorden (Kanto)", "Erdorden"])
                self.assertEqual(cells, expected)

    def test_guide_quick_reference_and_quest_tracker(self):
        quests = "mew celebi jirachi deoxys manaphy phione darkrai shaymin arceus".split()
        for name in PAGE_PAIRS[1]:
            with self.subTest(page=name):
                page = Page(DOCS / name)
                html = (DOCS / name).read_text(encoding="utf-8")
                for target in ("quick-reference", "save-upgrade", "mythicals", "travel", "pokedex"):
                    self.assertIn(("a", None, "href", "#" + target), page.refs)
                quick = html.split('<section id="quick-reference"', 1)[1].split("</section>", 1)[0]
                for term in ("START → OPTION → SELECT", "Olivine", "Vermilion", "Slateport", "Canalave",
                             "Travel Pass", "26", "27"):
                    self.assertIn(term, quick)
                self.assertEqual(quick.count('<th scope="row">'), 4)
                rows = table_rows(quick, "career-table")[1:]
                expected_rows = (
                    [("STORY", "−3", "75", "77–87"), ("NORMAL", "+0", "78", "80–90"),
                     ("SCHWER (Hard)", "+4", "82", "84–94"), ("EXPERTE (Expert)", "+8", "86", "88–98")]
                    if page.lang == "de" else
                    [("Story", "−3", "75", "77–87"), ("Normal", "+0", "78", "80–90"),
                     ("Hard", "+4", "82", "84–94"), ("Expert", "+8", "86", "88–98")]
                )
                self.assertEqual(rows, expected_rows)
                self.assertIn('<ol class="checklist">', html)
                self.assertIn("T ≥ 21", html)
                self.assertIn('id="mythicals"', html)
                tracker = html.split('id="mythicals"', 1)[1].split("</section>", 1)[0]
                self.assertEqual(re.findall(r'<input type="checkbox" value="(\w+)"', tracker), quests)
                self.assertIn("data-total", tracker)
                self.assertIn("Manaphy", tracker)
                self.assertIn("Phione-Ei allein" if page.lang == "de" else "Phione Egg alone", tracker)
                hints = re.findall(
                    r'<div class="quest">\s*<label><input type="checkbox" value="(\w+)">'
                    r'<strong>([^<]+)</strong></label>\s*<details>\s*<summary>(.*?)</summary>(.*?)</details>',
                    tracker, re.S,
                )
                self.assertEqual([row[0] for row in hints], quests)
                for key, label, title, hint in hints:
                    self.assertEqual(label, key.title())
                    self.assertIn(label, title)
                    self.assertTrue(hint.strip().startswith("<p>"))
                by_species = {key: hint for key, _, _, hint in hints}
                self.assertIn("Indigo", by_species["celebi"])
                self.assertRegex(by_species["shaymin"], "Cynthia.*224")
                self.assertIn(SCREENSHOTS[35], by_species["arceus"])
                self.assertNotRegex(tracker.split("</fieldset>", 1)[0], r"<details [^>]*\bopen\b")
                self.assertIn("Aerodactyl", quick)
                self.assertIn("45 geprüften Preisen wurden 36 angepasst" if page.lang == "de"
                              else "36 adjusted prices (45 audited total)", html)
                self.assertIn("Basiswert T" if page.lang == "de" else "base career target T", html)

    def test_public_evidence_and_community_resources(self):
        readme = (ROOT / "README.md").read_text()
        self.assertNotRegex(readme, INTERNAL_TERMS)
        self.assertIn("36 adjusted prices (45 audited total)", readme)
        self.assertIn("Aerodactyl is a family of one", readme)
        links = re.findall(r"\[([^\]]+)\]\(docs/gba-beta-3-6-0-release-evidence.md[^)]*\)", readme)
        self.assertTrue(links)
        self.assertTrue(all("spoiler" in link.lower() for link in links))
        evidence = (ROOT / release_ci.EVIDENCE).read_text()
        self.assertIn("Spoiler warning", evidence.split("##", 1)[0])
        self.assertNotRegex(evidence, r"Publication awaits|candidate branch|refs/heads/")
        previous_beta = (DOCS / "gba-beta-3-1-0-release-evidence.md").read_text()
        archived = json.loads((ROOT / "config/release-beta-3.1.0.json").read_text())["patch"]
        self.assertIn(f"{release_ci.REPOSITORY}/blob/beta-3.1.0/docs/patches/{archived['filename']}", previous_beta)
        self.assertNotIn(f"blob/main/docs/patches/{archived['filename']}", previous_beta)
        previous = (DOCS / "gba-beta-3-0-0-release-evidence.md").read_text()
        pin = json.loads((ROOT / "config/release-beta-3.0.0.json").read_text())["patch"]
        tagged = f"{release_ci.REPOSITORY}/blob/beta-3.0.0/docs/patches/{pin['filename']}"
        rendered = re.sub(r"```.*?```", "", previous, flags=re.S)
        self.assertIn(f"[official beta-3.0.0 patch]({tagged}) is {pin['size_bytes']:,} bytes. SHA-256 `{pin['sha256']}`", rendered)
        self.assertNotIn(f"patches/{pin['filename']}", rendered.replace(tagged, ""))
        for path in ("SECURITY.md", "CODE_OF_CONDUCT.md", ".github/PULL_REQUEST_TEMPLATE.md"):
            self.assertTrue((ROOT / path).read_text().strip())
        for path in DOCS.glob("*.md"):
            self.assertNotRegex(path.read_text(), r"/(?:home|tmp|dev/shm)/", path.name)
        self.assertIn("Report a vulnerability", (ROOT / "SECURITY.md").read_text())
        self.assertIn("personal saves", (ROOT / ".github/PULL_REQUEST_TEMPLATE.md").read_text())

    def test_public_markdown_links_and_fragments(self):
        files = [*ROOT.glob("*.md"), *DOCS.rglob("*.md")]
        self.assertIn(ROOT / "CONTRIBUTING.md", files)
        self.assertGreater(gba_check.check_markdown_files(ROOT, files)[1], 0)
        for path in files:
            with self.subTest(page=path.name):
                check_project_links(self, path.read_text(encoding="utf-8"))

    def test_share_metadata_icons_and_issue_links(self):
        template = (ROOT / ".github/ISSUE_TEMPLATE/bug_report.yml").read_text(encoding="utf-8")
        self.assertIn(f"placeholder: {TAG}", template)
        images = [(DOCS / f"images/social-preview{suffix}.png").read_bytes() for suffix in ("", "-de")]
        self.assertNotEqual(*images)
        for image in images:
            self.assertEqual(image[:16], b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR")
            self.assertEqual(struct.unpack_from(">II", image, 16), (1200, 630))
            self.assertEqual(struct.unpack_from(">I", image, 29)[0], zlib.crc32(image[12:29]))
        svg = ElementTree.parse(DOCS / "favicon.svg").getroot()
        self.assertEqual((svg.tag, svg.get("viewBox")), ("{http://www.w3.org/2000/svg}svg", "0 0 32 32"))
        ico = (DOCS / "favicon.ico").read_bytes()
        self.assertEqual(struct.unpack_from("<HHH", ico), (0, 1, 3))
        for i, size in enumerate((16, 32, 48)):
            width, height, length, offset = struct.unpack_from("<BB6xII", ico, 6 + 16 * i)
            self.assertEqual((width, height), (size, size))
            self.assertGreater(length, 0)
            self.assertLessEqual(offset + length, len(ico))
        for name in PUBLIC_PAGES:
            with self.subTest(page=name):
                page = Page(DOCS / name)
                fields = [(attrs.get("property", attrs.get("name")), attrs["content"])
                          for tag, attrs in page.tags if tag == "meta" and "content" in attrs]
                meta = dict(fields)
                self.assertEqual(len(meta), len(fields))
                html = (DOCS / name).read_text(encoding="utf-8")
                self.assertEqual(re.findall(r"<title>(.*?)</title>", html), [meta["og:title"]])
                self.assertEqual(meta["description"], meta["og:description"])
                self.assertEqual(meta["og:site_name"], "Pokémon Horizon: World Champion")
                for field in ("og:title", "og:description"):
                    self.assertIn(TAG, meta[field])
                self.assertEqual(meta["og:type"], "website")
                self.assertEqual([url for _, rel, _, url in page.refs if rel == "canonical"], [meta["og:url"]])
                self.assertEqual(meta["og:url"], canonical_url(name))
                alternates = [(a["hreflang"], a["href"]) for t, a in page.tags
                              if t == "link" and a.get("rel") == "alternate"]
                self.assertCountEqual(alternates, alternate_urls(name))
                self.assertEqual((meta["og:locale"], meta["og:locale:alternate"]),
                                 ("de_DE", "en_US") if page.lang == "de" else ("en_US", "de_DE"))
                self.assertEqual(meta["twitter:card"], "summary_large_image")
                suffix = "-de" if page.lang == "de" else ""
                self.assertEqual(meta["og:image"], SITE + f"images/social-preview{suffix}.png")
                self.assertEqual(meta["og:image:type"], "image/png")
                self.assertEqual((meta["og:image:width"], meta["og:image:height"]), ("1200", "630"))
                for field in ("title", "description", "image", "image:alt"):
                    self.assertTrue(meta[f"og:{field}"])
                    self.assertEqual(meta[f"og:{field}"], meta[f"twitter:{field}"])
                icons = [(a["href"], a["sizes"], a.get("type")) for t, a in page.tags
                         if t == "link" and a.get("rel") == "icon"]
                self.assertCountEqual(icons, [("favicon.ico", "16x16 32x32 48x48", None),
                                              ("favicon.svg", "any", "image/svg+xml")])
                self.assertIn(("a", None, "href", release_ci.REPOSITORY + "/issues/new?template=bug_report.yml"),
                              page.refs)

    def test_offline_patcher_downloads_follow_pinned_release(self):
        for name in PUBLIC_PAGES:
            with self.subTest(page=name):
                page = Page(DOCS / name)
                links = [attrs["href"] for tag, attrs in page.tags
                         if tag == "a" and attrs.get("href", "").endswith("/horizon-patcher.html")]
                self.assertEqual(links, [OFFLINE_PATCHER_URL] if name in PATCHER_PAGES + WIKI_PAGES else [])
                visible = " ".join(page.ungated)
                language = int(page.lang == "de")
                self.assertIn(BUILD_LABELS[language], visible)
                self.assertNotRegex(visible, r"Assemble ROM|nur die Diagnosemeldungen|diagnostics only|development branch|Entwicklungszweig")
                if name in WIKI_PAGES + PATCHER_PAGES:
                    self.assertIn(DOWNLOAD_LABELS[language], visible)
                    self.assertIn(f'href="{Path(HOSTED_PATCH).relative_to("docs").as_posix()}" download',
                                  (DOCS / name).read_text(encoding="utf-8"))
        for path in (ROOT / "README.md", DOCS / "player-guide.md", DOCS / "save-compatibility.md",
                     DOCS / "multirom-patcher.md", DOCS / "build-and-release.md"):
            with self.subTest(page=path.name):
                source = path.read_text(encoding="utf-8")
                links = re.findall(r"\]\((https://[^)]+/horizon-patcher\.html)\)", source)
                self.assertEqual(links, [OFFLINE_PATCHER_URL])
                self.assertIn(SITE + "patcher.html#saves", source)
                self.assertNotRegex(source, r"Assemble ROM|diagnostics only|development branch")
                if path.name != "save-compatibility.md":
                    for label in (BUILD_LABELS[0], DOWNLOAD_LABELS[0]):
                        self.assertIn(f"**{label}**", source)
        # A4 (R2-U10): direct DE offline link & instructions in offline step of README, player-guide, multirom-patcher
        de_name = Path(HOSTED_PATCH_DE).name
        for path, rel_link, section_end in (
            (ROOT / "README.md", f"docs/patches/{de_name}", "## Highlights"),
            (DOCS / "player-guide.md", f"patches/{de_name}", "## Emulator settings"),
            (DOCS / "multirom-patcher.md", f"patches/{de_name}", "### Open your game"),
        ):
            with self.subTest(de_offline_doc=path.name):
                section = path.read_text(encoding="utf-8").split(section_end, 1)[0]
                self.assertIn(f"]({rel_link})", section)
                self.assertIn("Use a separate patch → Choose patch", section)
                self.assertIn("Custom HZMP", section)
        # A4: bilingual menu label parity in guide.html and German Career Options labels in guide-de.html
        guide_en = (DOCS / "guide.html").read_text(encoding="utf-8")
        self.assertIn('New Game / <span lang="de">NEUES SPIEL</span>', guide_en)
        self.assertIn('Continue / <span lang="de">WEITER</span>', guide_en)
        guide_de = (DOCS / "guide-de.html").read_text(encoding="utf-8")
        training_de = guide_de.split('<section id="training"', 1)[1].split("</section>", 1)[0]
        training_text = html_text(training_de)
        for term in ("START → OPTIONEN → SELECT (EN: START → OPTION → SELECT)", "KARRIERE (Career Options)",
                     "SCHWER (Hard)", "EXPERTE (Expert)", "EP-TEILER (EN: EXP. SHARE)",
                     "BEGLEITER AN/AUS (EN: FOLLOWER ON/OFF)"):
            self.assertIn(term, training_text)
        for path in (ROOT / "README.md", DOCS / "player-guide.md"):
            with self.subTest(limitations_md=path.name):
                text = path.read_text(encoding="utf-8")
                self.assertIn("### Known limitations", text)
                for term in ("US Rev 0", "Pokéathlon", "Sinnoh Underground", "168-track",
                             "regional-systems.md", "gba-beta-3-6-0-release-evidence.md"):
                    self.assertIn(term, text)

    def test_patcher_routes_and_local_only_processing(self):
        readme = (ROOT / "README.md").read_text(encoding="utf-8").split("## Highlights")[0]
        for name, lang, routes in zip(PATCHER_PAGES, ("en", "de"),
                                      (("index.html", "guide.html"), ("de.html", "guide-de.html"))):
            with self.subTest(page=name):
                page = Page(DOCS / name)
                self.assertIn(f"]({SITE}{name})", readme)
                for route in routes:
                    links = [attrs["href"] for tag, attrs in Page(DOCS / route).tags
                             if tag == "a" and "patch-link" in attrs.get("class", "").split()]
                    self.assertEqual(links, [name])

                self.assertIn(("link", "stylesheet", "href", "site.css"), page.refs)
                switches = {attrs["hreflang"]: (attrs["href"], attrs.get("aria-current"))
                            for tag, attrs in page.tags if tag == "a" and "data-language-link" in attrs}
                self.assertEqual(switches, {code: (path, "page" if code == lang else None)
                                            for code, path in zip(("en", "de"), PATCHER_PAGES)})
                self.assertEqual([a["href"] for tag, a in page.tags if tag == "a"
                                  and a.get("class") == "patch-link"], [name])
                self.assertIn("hzmp-panel", page.ids)
                self.assertIn("hosted-patch-card", page.ids)
                html = (DOCS / name).read_text()
                manifest = json.loads((ROOT / f"config/release-{TAG}.json").read_text())
                for prefix, code in (("hosted", lang), ("alternate", "en" if lang == "de" else "de")):
                    spec = manifest["languages"][code]
                    patch = spec["multirom_patch"]
                    self.assertIn(f'id="{prefix}-patch-link" href="patches/{patch["filename"]}"', html)
                    size = f'{patch["size_bytes"]:,}'
                    if lang == "de":
                        size = size.replace(",", ".")
                    self.assertIn(f'id="{prefix}-patch-size">{size} ', html)
                    self.assertIn(f'id="{prefix}-patch-sha256">{patch["sha256"]}</code>', html)
                    self.assertIn(f'id="{prefix}-rom-sha256">{spec["target_rom"]["sha256"]}</code>', html)
                self.assertIn(f'id="output-rom-filename">{manifest["languages"][lang]["rom_filename"]}</code>', html)
                self.assertNotIn("bps-panel", page.ids)
                self.assertFalse(any(tag == "form" for tag, _ in page.tags))

        app = PATCHER_APP.read_text(encoding="utf-8")
        self.assertNotRegex(app, r"https?://|\b(?:XMLHttpRequest|sendBeacon|WebSocket|EventSource)\s*\(")
        self.assertNotRegex((DOCS / "site.css").read_text(encoding="utf-8"),
                            r"https?://|@import\b|url\(\s*['\"]?//")

    def test_build_and_download_labels_match_both_patchers(self):
        app = PATCHER_APP.read_text(encoding="utf-8")
        offline = (ROOT / release_ci.PATCHER).read_text(encoding="utf-8")
        for i, lang in enumerate(("en", "de")):
            with self.subTest(language=lang):
                build, download = BUILD_LABELS[i], DOWNLOAD_LABELS[i]
                for pair in (PAGE_PAIRS[1], PATCHER_PAGES, WIKI_PAGES):
                    html = (DOCS / pair[i]).read_text(encoding="utf-8")
                    self.assertIn(f"<strong>{build}</strong>", html)
                home = (DOCS / PAGE_PAIRS[0][i]).read_text(encoding="utf-8")
                self.assertIn(f'href="{PATCHER_PAGES[i]}">{build}</a>', home)
                messages = app.split(f"  {lang}: {{", 1)[1].split("\n  },", 1)[0]
                self.assertIn(f'action: "{build}"', messages)
                self.assertIn(f'download: "{download}"', messages)
                patcher = (DOCS / PATCHER_PAGES[i]).read_text(encoding="utf-8")
                self.assertRegex(patcher, f'<button [^>]*id="assemble"[^>]*>{build}</button>')
                self.assertRegex(patcher, f'<a [^>]*id="patch-download"[^>]*>{re.escape(download)}</a>')
                self.assertIn(f"**{build}**", (DOCS / "multirom-patcher.md").read_text(encoding="utf-8"))
        for target, labels in (("assemble", BUILD_LABELS), ("download", DOWNLOAD_LABELS)):
            self.assertRegex(offline, f'id="{target}"[^>]+data-de="{re.escape(labels[1])}"[^>]*>{re.escape(labels[0])}<')

    def test_offline_patcher_is_self_contained_and_guides_next_steps(self):
        path = ROOT / release_ci.PATCHER
        page = Page(path)
        source = path.read_text(encoding="utf-8")
        self.assertNotRegex(source, r"(?i)analytics\.js|goatcounter|horizonCountEvent|gc\.zgo\.at")
        self.assertEqual({value for _, _, _, value in page.refs}, {"#saves", "#main"})
        self.assertNotRegex(source, r"(?i)https?://|\b(?:fetch|XMLHttpRequest|sendBeacon|WebSocket)\s*\(")
        for tag, _, attr, _ in page.refs:
            self.assertEqual((tag, attr), ("a", "href"))
        first = next(attrs for tag, attrs in page.tags if tag == "a")
        self.assertEqual((first["class"], first["href"]), ("skip", "#main"))
        self.assertIn(("main", {"id": "main", "tabindex": "-1"}), page.tags)
        self.assertIn('data-de="Mitgelieferten Patch verwenden"', source)
        self.assertIn('Use included patch', source)
        self.assertIn('id="patcher-unsupported"', source)
        self.assertIn('navigator?.language', source)
        self.assertEqual(len(page.ids), len(set(page.ids)))
        self.assertNotRegex(source, r"\b(?:fetch|XMLHttpRequest|sendBeacon|WebSocket|EventSource)\s*\(")
        [csp] = [attrs["content"] for tag, attrs in page.tags if tag == "meta" and
                 attrs.get("http-equiv") == "Content-Security-Policy"]
        rules = dict(directive.strip().split(maxsplit=1) for directive in csp.split(";"))
        for directive in ("default-src", "base-uri", "form-action"):
            self.assertEqual(rules[directive], "'none'")
        self.assertEqual(rules.get("connect-src", rules["default-src"]), "'none'")
        self.assertEqual([a["value"] for t, a in page.tags if t == "option"], ["en", "de"])
        self.assertIn('id="diagnostic-language"', source)
        self.assertIn('id="patch-options"', source)
        # A3 (R2-U9): conditional embedded-vs-separate offline patch guidance, hidden until JS evaluates includedPatch
        self.assertIn('id="included-patch-guide" hidden', source)
        self.assertIn('id="separate-patch-guide" hidden', source)
        self.assertIn('docs/patches/', source)
        self.assertIn('Der mitgelieferte Patch erstellt die englische ROM', source)
        self.assertIn('Diese Vorlage enthält keinen eingebetteten Patch', source)
        self.assertLess(source.index('id="download"'), source.index('class="next-step"'))
        card = source.split('class="next-step"', 1)[1].split("</div>", 1)[0]
        for term in ("Next Step: Play in Your Emulator", "Nächster Schritt: Im Emulator spielen",
                     "mGBA (tested)", "mGBA (getestet)", "Delta", "iOS", "RetroArch", "mGBA core",
                     "New Game", "back up", ".sav", ".srm", 'href="#saves"', "Continue"):
            self.assertIn(term, card)
        for patcher in (path, *(DOCS / name for name in PATCHER_PAGES)):
            with self.subTest(path=patcher.name):
                controls = {a["id"]: a for _, a in Page(patcher).tags if "id" in a}
                self.assertIn("disabled", controls["assemble"])
                self.assertIn("hidden", controls["patch-progress"])
                self.assertIn(("progress", controls["patch-progress"]), Page(patcher).tags)
                status = controls["assemble"]["aria-describedby"]
                self.assertEqual(controls[status]["role"], "status")
                link = controls["download" if patcher == path else "patch-download"]
                self.assertIn("hidden", link)
                self.assertNotIn("href", link)

    def test_emulator_import_help_in_both_languages_and_offline(self):
        for path in [ROOT / release_ci.PATCHER, *(DOCS / name for name in WIKI_PAGES)]:
            with self.subTest(page=path.name):
                refs = [attrs for tag, attrs in Page(path).tags
                        if tag == "a" and attrs.get("href") in EMULATOR_URLS]
                self.assertCountEqual([anchor["href"] for anchor in refs],
                                      [] if path == ROOT / release_ci.PATCHER else EMULATOR_URLS)
                for anchor in refs:
                    self.assertEqual((anchor["target"], anchor["rel"]), ("_blank", "noopener noreferrer"))
                for phrase in ("Horizon.sav", "Horizon.srm", "Manage Save File → Import Save File",
                               "Settings → Directory → Save Files", "File → Load ROM"):
                    self.assertIn(phrase, path.read_text())

    def test_web_patcher_pins_match_both_manifests(self):
        app = PATCHER_APP.read_text(encoding="utf-8")
        pins = json.loads(re.search(r"^export const PINS = (\{.*?^\});$", app, re.M | re.S)[1])
        filename = json.loads(re.search(r'^export const OUTPUT_FILENAME = (.*);$', app, re.M)[1])
        hosted_raw = re.search(r"^export const HOSTED_HZMP_PATCH = (\{.*?^\});$", app, re.M | re.S)[1]
        hosted = json.loads(re.sub(r",(\s*\})", r"\1", hosted_raw))
        hosted_patches_raw = re.search(r"^export const HOSTED_HZMP_PATCHES = (\{.*?^\});$", app, re.M | re.S)[1]
        hosted_patches = json.loads(re.sub(r",(\s*[}\]])", r"\1", hosted_patches_raw))
        manifest = json.loads((ROOT / "config/release-beta-3.6.0.json").read_text(encoding="utf-8"))
        self.assertEqual(pins, PINS)
        self.assertEqual(pins["release_version"], internal_version(manifest["version"]))
        self.assertEqual(pins["target_rom_sha256"], manifest["rom"]["sha256"])
        self.assertEqual(pins["target_rom_size_bytes"], manifest["measured"]["rom_file_bytes"])
        self.assertEqual(filename, manifest["rom"]["filename"])
        self.assertEqual(hosted["url"], "./" + Path(HOSTED_PATCH).relative_to("docs").as_posix())
        patch_path = ROOT / HOSTED_PATCH
        self.assertEqual(hosted["filename"], patch_path.name)
        self.assertEqual(manifest["patch"], {k: hosted[k] for k in ("filename", "size_bytes", "sha256")})
        self.assertEqual(set(hosted_patches.keys()), {"en", "de"})
        self.assertEqual(hosted_patches["en"]["rom_filename"], filename)
        self.assertEqual(hosted_patches["en"]["target_rom_sha256"], pins["target_rom_sha256"])
        self.assertEqual(hosted_patches["en"]["target_rom_size_bytes"], pins["target_rom_size_bytes"])
        self.assertEqual({k: hosted_patches["en"][k] for k in ("url", "filename", "size_bytes", "sha256")}, hosted)
        de_spec = manifest["languages"]["de"]
        self.assertEqual(hosted_patches["de"]["rom_filename"], de_spec["rom_filename"])
        self.assertEqual(hosted_patches["de"]["target_rom_sha256"], de_spec["target_rom"]["sha256"])
        self.assertEqual(hosted_patches["de"]["filename"], de_spec["multirom_patch"]["filename"])
        self.assertEqual(hosted_patches["de"]["size_bytes"], de_spec["multirom_patch"]["size_bytes"])
        self.assertEqual(hosted_patches["de"]["sha256"], de_spec["multirom_patch"]["sha256"])
        offline_html = (ROOT / release_ci.PATCHER).read_text(encoding="utf-8")
        self.assertIn(f"const HOSTED_HZMP_PATCHES = {hosted_patches_raw};", offline_html)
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
            page_ids = set(Page(DOCS / page_name).ids)
            for hook_id in (
                "rom-language-picker", "rom-language-options", "rom-language-note",
                "output-new-game", "output-continue", "save-language-picker", "save-filename-example",
                "patch-file-template", "rom-slots", "patch-result", "patch-progress", "rom-count",
                "hosted-patch-link", "hosted-patch-size", "hosted-patch-sha256",
                "hosted-rom-sha256", "custom-hzmp-file", "custom-hzmp-clear", "output-rom-filename",
            ):
                self.assertIn(hook_id, page_ids)
            self.assertIn(f'href="{hosted["url"].removeprefix("./")}" download', page)
            self.assertIn(f'{len(patch_bytes):,}'.replace(",", separator), page)
            self.assertIn(hosted["sha256"], page)
            self.assertIn(pins["target_rom_sha256"], page)

    def test_navigation_and_player_pages_stay_concise(self):
        for i, (home, guide, patcher, wiki) in enumerate(zip(*PAGE_PAIRS)):
            labels = (("Get started", "Gallery", "Guide", "Wiki", "Web Patcher"),
                      ("Start", "Galerie", "Guide", "Wiki", "Web-Patcher"))[i]
            for name in (home, guide, patcher, wiki):
                with self.subTest(page=name):
                    html = (DOCS / name).read_text(encoding="utf-8")
                    self.assertNotRegex(html, INTERNAL_TERMS)
                    self.assertIn(TAG, html)
                    self.assertIn("Public Beta", html)
                    nav = html.split('<div class="nav-links">')[1].split("</div>")[0]
                    base = "" if name == home else home
                    routes = (base + "#play", base + "#showcase", guide, wiki, patcher)
                    self.assertEqual(re.findall(r'href="([^"]+)"[^>]*>([^<]+)</a>', nav), list(zip(routes, labels)))
                    footer = html.split("<footer")[1]
                    self.assertEqual(footer.count('href="'), 8)  # Brand and seven links
                    self.assertNotRegex(footer, r"SourceCopy|TargetInsert|release-evidence")
                    if name != wiki:
                        self.assertNotRegex(html, r"SourceCopy|TargetInsert|FLASH1M|128 KiB|v1\.0\.0|alpha-2|"
                                                  r"make release-repro|Python|Docker|Manage Save File|16.byte RTC|"
                                                  r"Use a separate patch|Separate Patchdatei verwenden")
            with self.subTest(home=home):
                html = (DOCS / home).read_text()
                self.assertNotRegex(html, r"BPEE|BPRE|IPKE|CPUE|\.hzmp|\.sav|\.srm|32 MiB|SHA-256|"
                                          r"33[,.]906|verification save|Testspielstand|636 (maps|Karten)|"
                                          r'class="(limitations|encounter|step-facts)"')
                play = html.split('<section id="play"')[1].split("</section>")[0]
                self.assertEqual(play.count("<li>"), 3)
                self.assertNotRegex(play, r"<ul|<details")
                self.assertEqual(play.split("</ol>")[1].count("<p>"), 1)
                self.assertIn(f'href="{wiki}"', play.split("</ol>")[1])
                for term in ("Emerald", "FireRed", "HeartGold", "Platinum", ".gba", ".nds", "mGBA",
                             "Delta", "RetroArch", f'href="{patcher}"'):
                    self.assertIn(term, play)
                self.assertEqual(html.split('<ol class="route">')[1].split("</ol>")[0].count("<li>"), 4)
            with self.subTest(patcher=patcher):
                html = (DOCS / patcher).read_text()
                top = html.split('<div class="patcher-instructions">')[1].split("</div>")[0]
                self.assertEqual(top.count("<p"), 1)
                self.assertLess(len(html_text(top)), 125)
                note = html.split('<p class="patcher-privacy">')[1].split("</p>")[0]
                self.assertLess(html.index(note), html.index('id="rom-slots"'))
                for term in (f'href="{wiki}#legal"', f'href="{wiki}#offline"',
                             ("ROMs and saves", "ROMs und Spielstände")[i],
                             ("anonymous, cookie-free", "anonym und ohne Cookies")[i]):
                    self.assertIn(term, note)
                self.assertNotRegex(html, r"patcher-tip|import-steps|Fossil|\bRAM\b|class=\"encounter\"")
                title = ("Game language", "Spielsprache")[i]
                self.assertIn(f'<h2 id="patch-title">{title}</h2>', html)
                saves = html.split('<section class="patcher-saves"')[1].split("</section>")[0]
                for control, label in (("clear-roms", ("Clear selected ROMs", "ROM-Auswahl leeren")[i]),
                                       ("save-clear", ("Clear save", "Auswahl leeren")[i])):
                    self.assertRegex(saves if control == "save-clear" else html,
                                     f'<button [^>]*id="{control}" type="button" hidden>{label}</button>')
                self.assertNotIn("<details", saves)
                self.assertEqual(saves.split("<fieldset")[0].count("<p>"), 1)
                details = [d for d in Page(DOCS / patcher).disclosures if d["attrs"].get("class") == "patch-details"]
                self.assertEqual(len(details), 2)
                self.assertTrue(all("open" not in d["attrs"] for d in details))
                self.assertIn(OFFLINE_PATCHER_URL, html.split('<details class="patch-details">')[1].split("</details>")[0])
                for term in ("mGBA", "Delta", "RetroArch", "#saves", "New Game"):
                    self.assertIn(term, html)
            with self.subTest(guide=guide):
                html = (DOCS / guide).read_text()
                setup = html.split('<section id="emulator"')[1].split("</section>")[0]
                self.assertEqual(setup.count("<li"), 3)
                self.assertIn('id="save-upgrade"', setup)
                patcher_html = (DOCS / patcher).read_text()
                for target in ("offline", "emulator", "saves"):
                    self.assertIn(f'href="{wiki}#{target}"', setup)
                    self.assertIn(f'href="{wiki}#{target}"', patcher_html)
                for term in ("493/493", "Career Options", "Story", "Normal", "Hard", "Expert", "767",
                             "itemfinder", "211/211", ("Exp. Share All", "EP-TEILER")[i], "Ho-Oh", "Lugia",
                             "Lv. 45", "Lv. 70", "Lv. 76", "Lv. 85", "581", "492", "386", "498",
                             "Route 11,", "Route 207", "Route 110"):
                    self.assertIn(term.lower(), html.lower())

    def test_technical_wiki_covers_both_languages_and_release_pins(self):
        manifest = json.loads((ROOT / f"config/release-{TAG}.json").read_text())
        sections = ["roms", "offline", "emulator", "saves", "limitations", "technical", "legal"]
        for i, name in enumerate(WIKI_PAGES):
            with self.subTest(page=name):
                html = (DOCS / name).read_text()
                self.assertEqual(re.findall(r'<section id="([^"]+)"', html), sections)
                toc = html.split('<nav class="guide-nav"')[1].split("</nav>")[0]
                self.assertEqual(re.findall(r'href="#([^"]+)"', toc), sections)
                parts = {key: html.split(f'<section id="{key}"')[1].split("</section>")[0] for key in sections}
                for source in PINS["sources"]:
                    self.assertIn(f'{source["title"].split()[1]}</th><td>{source["game_code"]}</td>', parts["roms"])
                self.assertRegex(parts["roms"], r"HeartGold (?:and|und) Platinum.*SHA-1.*NTR.*DSi")
                for term in (OFFLINE_PATCHER_URL, Path(HOSTED_PATCH_DE).name, BUILD_LABELS[i], DOWNLOAD_LABELS[i],
                             ("Use a separate patch → Choose patch", "Separate Patchdatei verwenden → Patch wählen")[i],
                             ("Custom HZMP", "Eigener HZMP-Patch")[i], "RAM", "desktop"):
                    self.assertIn(term.lower(), parts["offline"].lower())
                for term in ("VBA-M", "FLASH1M", "RTC", "-en.gba", "-en.sav", "-de.gba", "-de.sav"):
                    self.assertIn(term, parts["emulator"])
                self.assertRegex(parts["saves"], r"v1\.0\.0, v1\.1\.0, alpha-1\.1\.0, alpha-1\.2\.0, "
                                 r"alpha-1\.3\.0, alpha-1\.4\.0, alpha-1\.5\.0, alpha-2\.0\.0, alpha-2\.1\.0, "
                                 r"alpha-2\.2\.0, beta-3\.0\.0, beta-3\.1\.0, beta-3\.1\.1, beta-3\.2\.0, beta-3\.3\.0, beta-3\.4\.0, beta-3\.4\.1, beta-3\.4\.2 (?:or|oder) beta-3\.5\.0")
                for term in ("128 KiB", "FLASH1M", ("16-byte RTC", "16 Byte RTC")[i], "Route 114",
                             "save-compatibility.md", PATCHER_PAGES[i] + "#saves"):
                    self.assertIn(term, parts["saves"])
                for term in ("Pokéathlon", ("Sinnoh Underground", "Sinnoh-Untergrund")[i], "168", "regional-systems.md"):
                    self.assertIn(term, parts["limitations"])
                self.assertRegex(parts["limitations"], rf'{re.escape(release_ci.EVIDENCE)}">[^<]*[Ss]poiler')
                for term in ("SourceCopy", "TargetInsert", "16 ", "Python", "Docker", "multirom-patcher.md",
                             "build-and-release.md", "636", "168", ("33,906", "33.906")[i], "85"):
                    self.assertIn(term, parts["technical"])
                self.assertNotIn("(P2)", parts["saves"])
                self.assertIn(("path, query string or fragment", "Pfad, Suchparameter oder Fragment")[i], parts["legal"])
                for term in ("GoatCounter", "pokemon-horizon.goatcounter.com", ("no cookies", "weder Cookies")[i],
                             ("makes no network requests", "stellt keine Netzwerkanfragen")[i],
                             "SourceCopy", ("without complete ROMs", "ohne vollständige ROMs")[i]):
                    self.assertIn(term, parts["legal"])
                for spec in manifest["languages"].values():
                    patch = spec["multirom_patch"]
                    self.assertIn(f'href="patches/{patch["filename"]}" download', parts["technical"])
                    size = f'{patch["size_bytes"]:,}'.replace(",", (",", ".")[i])
                    self.assertIn(size, parts["technical"])
                    for pin in (patch, spec["target_rom"]):
                        self.assertIn(f'<code>{pin["sha256"]}</code>', parts["technical"])
                self.assertNotRegex(html, r"alpha-2\.[012]\.0\.(?:gba|sav|hzmp)|/download/alpha-2\.[012]\.0/")

    def test_start_guides_cover_starter_confirmation_and_both_shoe_handoffs(self):
        for name, terms in (
            ("guide.html", ("Poké Balls", "No", "Yes", "Running Shoes", "Mom", "Hold B")),
            ("guide-de.html", ("Pokébälle", "„NEIN“ (No)", "„JA“ (Yes)", "Fremdenführer (Guide Gent)",
                               "beim Ältesten im Knofensa-Turm Blitz", "Turbotreter", "Mutter", "B gedrückt")),
        ):
            with self.subTest(page=name):
                start = (DOCS / name).read_text(encoding="utf-8").split('<section id="start"')[1].split("</section>")[0]
                start = html_text(start)
                for term in (*terms, "Guide Gent", "Cherrygrove City", "Pallet Town"):
                    self.assertIn(term, start)

    def test_playtest_navigation_and_inspector_controls(self):
        for suffix in ("", "-de"):
            guide = Page(DOCS / f"guide{suffix}.html")
            self.assertTrue({"walkthrough", "legendaries", "actions", "itemfinder", "faq"} <= set(guide.ids))
            for page in (Page(DOCS / f"wiki{suffix}.html"), guide):
                self.assertIn(f"patcher{suffix}.html#saves", [ref[3] for ref in page.refs])
        for path in (DOCS / "patcher.html", DOCS / "patcher-de.html", ROOT / release_ci.PATCHER):
            page = Page(path)
            tags = {attrs["id"]: (tag, attrs) for tag, attrs in page.tags if "id" in attrs}
            self.assertIn("disabled", tags["save-file"][1])
            self.assertEqual(tags["save-file"][1]["accept"], ".sav,.srm")
            self.assertEqual(tags["save-report"][1]["role"], "status")
            self.assertEqual(tags["save-download"][0], "a")
            self.assertIn("hidden", tags["save-download"][1])
            self.assertNotIn("href", tags["save-download"][1])

    def test_all_pngs_have_native_3x_dimensions(self):
        images = DOCS / "images/screenshots"
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        notes = (images / "README.md").read_text(encoding="utf-8")
        self.assertEqual(sorted(path.name for path in images.glob("*.png")), list(SCREENSHOT_FILES))
        self.assertEqual(set(SCREENSHOTS), set(range(68)) - {38})
        for number, name in SCREENSHOTS.items():
            with self.subTest(name=name):
                if 27 <= number <= 51:
                    self.assertIn(f"docs/images/screenshots/{name}", readme)
                self.assertIn(name, notes)
                data = (images / name).read_bytes()
                self.assertEqual(data[:16], b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR")
                self.assertEqual(struct.unpack_from(">II", data, 16), (720, 480))
                if number >= 52:
                    self.assertEqual(data[24:26], b"\x08\x02")  # 8-bit RGB
                    [row] = [line for line in notes.splitlines() if f"]({name})" in line]
                    self.assertIn("720 × 480", row)
                    self.assertIn(hashlib.sha256(data).hexdigest(), row)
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

    def test_analytics_pageviews_and_fixed_patcher_events(self):
        self.run_node(r"""
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { runInNewContext } from "node:vm";

const code = readFileSync("docs/analytics.js", "utf8");
runInNewContext(code, {});  // No browser globals in Node.
const site = "https://auda29.github.io/pokemon-horizon-world-champion/patcher.html";
const title = "Pokémon & Horizon";
function load(url = site, referrer = "", webdriver = false, visibilityState = "visible") {
    const window = {location: new URL(url)};
    const document = {title, referrer, visibilityState,
        addEventListener(name, fn) { this[name] = fn; },
        removeEventListener(name, fn) { if (this[name] === fn) delete this[name]; },
    };
    const hits = [];
    class Image { set src(value) { hits.push(new URL(value)); } }
    runInNewContext(code, {window, navigator: {webdriver}, document, Image, URL, URLSearchParams});
    return {hits, count: window.horizonCountEvent, document};
}
function check(hit, expected) {
    assert.equal(hit.origin + hit.pathname, "https://pokemon-horizon.goatcounter.com/count");
    const {rnd, ...params} = Object.fromEntries(hit.searchParams);
    assert.ok(rnd);
    assert.deepEqual(params, expected);
}
for (const url of ["http://localhost:3000/", "http://127.0.0.1/", "file:///tmp/index.html",
                   "https://auda29.github.io.example.org/", "https://other.github.io/", site]) {
    const {hits, count} = load(url, "", url === site);
    count("save-checked", "Horizon save checked");
    assert.equal(hits.length, 0);
}
const page = {p: new URL(site).pathname, t: title};
const external = "https://www.reddit.com/r/example/?a=1&b=2#secret";
check(load(site, external).hits[0], {...page, r: "https://www.reddit.com"});
check(load(site, "https://user:pass@external.test:8443/path?q=1#private").hits[0],
      {...page, r: "https://external.test:8443"});
check(load(site, "data:text/plain,private").hits[0], page);
check(load(site, site + "#saves").hits[0], page);
check(load(site, "not a url").hits[0], page);
const {hits, count} = load(site + "?private=ignored#saves");
check(hits.shift(), page);
for (const [name, label] of [["rom-built-en", "ROM built (EN)"], ["rom-built-de", "ROM built (DE)"],
                             ["rom-built-custom", "ROM built (Custom)"], ["save-checked", "Horizon save checked"],
                             ["save-checked"]]) {
    count(name, label);
    check(hits.shift(), {p: "event/" + name, t: label || "Horizon save checked", e: "true"});
}
for (const invalid of ["", "Save", "save checked", "a/b", "career.sav", "a".repeat(64), null]) count(invalid);
count("save-checked", "career.sav");
assert.equal(hits.length, 0);

const deferred = load(site, "", false, "prerender");
for (const state of ["hidden", "visible", "visible"]) {
    deferred.document.visibilityState = state;
    deferred.document.visibilitychange?.();
    assert.equal(deferred.hits.length, state === "visible" ? 1 : 0);
}
check(deferred.hits[0], page);
""")

    def test_analytics_build_count(self):
        self.run_node(r"""
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { setImmediate } from "node:timers/promises";
import { runInNewContext } from "node:vm";

const code = readFileSync("docs/analytics.js", "utf8");
const site = "https://auda29.github.io/pokemon-horizon-world-champion/";
const requests = ["en", "de", "custom"].map(kind => [
    "https://pokemon-horizon.goatcounter.com/counter/event%2From-built-" + kind + ".json",
    {credentials: "omit"},
]);
const errors = [];
process.on("unhandledRejection", error => errors.push(error));

async function check({url = site, webdriver = false, slot = true, lang = "en", responses, text = ""}) {
    const el = {hidden: true, textContent: ""};
    const document = {
        documentElement: {lang},
        getElementById: id => slot && id === "build-count" ? el : null,
    };
    const calls = [];
    async function fetch(url, options) {
        const response = responses?.[calls.length];
        calls.push([url, {...options}]);
        if (response instanceof Error) throw response;
        if (typeof response === "number") {
            return {ok: false, status: response, json: async () => ({count: "999"})};
        }
        return {ok: true, json: async () => ({count: response})};
    }
    runInNewContext(code, {
        window: {location: new URL(url)}, navigator: {webdriver}, document, fetch,
        Image: class {}, URLSearchParams, console: {error: (...args) => errors.push(args)},
    });
    // All three requests must start before any response resolves.
    assert.deepEqual(calls, responses ? requests : []);
    await setImmediate();
    assert.deepEqual(errors, []);
    assert.deepEqual(el, {hidden: !text, textContent: text});
}

for (const url of ["http://localhost/", "http://127.0.0.1/", "file:///tmp/index.html"]) {
    await check({url});
}
await check({webdriver: true});
await check({slot: false});
await check({responses: ["20", "29", "0"]});
await check({responses: ["20", "29", "1"], text: "50 games built"});
const responses = ["1,200", "45", 404];
await check({responses, text: "1,245 games built"});
await check({responses, lang: "de", text: "1.245 Spiele gebaut"});
await check({responses: ["1.000", "2\u202f000", undefined], text: "3,000 games built"});
await check({responses: [403, 403, 403]});
await check({responses: [new Error("blocked"), new Error("offline"), 404]});
await check({responses: [new Error("blocked"), "50", 403], text: "50 games built"});
""")

    def test_language_switch_confirms_before_losing_files_or_diagnostics(self):
        self.run_node(r"""
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { runInNewContext } from "node:vm";
const code = readFileSync("docs/language.js", "utf8");
const element = () => ({
    addEventListener(name, callback, capture) { this[name] = callback; this.capture = capture; },
});
for (const lang of ["en", "de"]) {
    for (const selection of ["save", "rom", "drop"]) {
        const slots = element(), current = element(), other = element(), patcher = {dataset: {}};
        current.hasAttribute = name => name === "aria-current";
        other.hasAttribute = () => false;
        current.href = "https://example.test/patcher.html";
        other.href = "https://example.test/patcher-de.html";
        const document = {
            ...element(), documentElement: {lang},
            querySelectorAll: () => [current, other],
            querySelector: id => id === "#patcher" ? patcher : id === "#rom-slots" ? slots : null,
        };
        let confirmation = false;
        const messages = [];
        const window = {...element(), location: {hash: "#saves"},
                        confirm(message) {messages.push(message); return confirmation;}};
        runInNewContext(code, {document, window, URL});
        assert.ok(other.href.endsWith("#saves"));
        window.location.hash = "#patcher";
        window.hashchange();
        assert.ok(other.href.endsWith("#patcher"));
        const click = (link, extra = {}) => {
            let prevented = false;
            link.click({button: 0, preventDefault() {prevented = true;}, ...extra});
            return prevented;
        };
        document.change({target: {type: "file", files: []}});
        assert.equal(click(other), false);
        if (selection === "drop") slots.drop({dataTransfer: {files: [{}, {}]}});
        else {
            // ROM pickers clear their native input in the bubble phase.
            assert.equal(document.capture, true);
            const target = {type: "file", files: [{size: 12}], id: selection + "-file"};
            document.change({target});
            target.files.length = 0;
        }
        assert.equal(click(current), true);
        assert.equal(click(other, {ctrlKey: true}), false);
        assert.equal(messages.length, 0);
        assert.equal(click(other), true);
        assert.match(messages[0], lang === "de" ? /Dateiauswahl.*Prüfergebnisse/ : /selected files.*results/);
        confirmation = true;
        assert.equal(click(other), false);
        assert.equal(messages.length, 2);
        confirmation = false;
        patcher.dataset.hasSelection = "false";
        assert.equal(click(other), false);
        assert.equal(messages.length, 2);
        patcher.dataset.hasSelection = "true";
        assert.equal(click(other), true);
        assert.equal(messages.length, 3);
        patcher.dataset.hasSelection = "false";
        assert.equal(click(other), false);
        assert.equal(messages.length, 3);
    }
}
""")

    def test_gallery_keys_cannot_reveal_closed_spoilers(self):
        self.run_node(r"""
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { runInNewContext } from "node:vm";
let open = false, focus;
function element() {
    return {
        dataset: {}, listeners: {},
        focus() { focus = this; },
        addEventListener(type, fn) { this.listeners[type] = fn; },
        removeAttribute(name) { delete this[name]; },
        setAttribute(name, value) { this[name] = value; },
    };
}
const dialog = element();
const nodes = new Map();
dialog.querySelector = selector => {
    if (!nodes.has(selector)) nodes.set(selector, element());
    return nodes.get(selector);
};
dialog.showModal = () => {};
const links = ["title", "map", "spoiler"].map(href => ({
    ...element(), href,
    closest(selector) {
        if (selector === "figure") return {querySelector: () => ({textContent: href})};
        return selector === "details:not([open])" && href === "spoiler" && !open ? {} : null;
    },
    querySelector: () => ({alt: href}),
}));
const document = {
    documentElement: {lang: "en"},
    querySelector: selector => selector === "[data-lightbox]" ? dialog : null,
    querySelectorAll: () => links,
};
runInNewContext(readFileSync("docs/site.js", "utf8"), {document});
const image = nodes.get("img");
dialog.listeners.close(); // A programmatic close need not have an opener.
assert.equal(focus, undefined);
const key = key => dialog.listeners.keydown({key, preventDefault() {}});
for (open of [false, true, false]) {
    links[0].listeners.click({button: 0, preventDefault() {}});
    assert.equal(focus, nodes.get("[data-close]"));
    assert.equal(nodes.get("[data-count]").textContent, open ? "1 / 3" : "1 / 2");
    const viewport = nodes.get("#lightbox-view"), zoom = nodes.get("[data-zoom]");
    assert.equal(zoom["aria-pressed"], "false");
    zoom.listeners.click();
    assert.equal(focus, viewport);
    assert.equal(zoom["aria-pressed"], "true");
    assert.equal(viewport.dataset.zoomed, "true");
    viewport.scrollTop = viewport.scrollLeft = 100;
    dialog.listeners.keydown({key: "ArrowRight", target: viewport, preventDefault() {assert.fail("pan");}});
    assert.equal(image.src, "title");
    nodes.get("[data-next]").listeners.click();
    assert.equal(image.src, "map");
    assert.equal(zoom["aria-pressed"], "false");
    assert.equal(viewport.scrollTop, 0);
    assert.equal(viewport.scrollLeft, 0);
    for (const k of ["End", "Home", "ArrowLeft", "ArrowRight"]) {
        key(k);
        const last = k === "End" || k === "ArrowLeft";
        assert.equal(image.src, last ? (open ? "spoiler" : "map") : "title");
        assert.equal(image.alt, image.src);
        assert.equal(nodes.get("[data-caption]").textContent, image.src);
    }
    dialog.listeners.close();
    assert.equal(image.src, undefined);
    assert.equal(image.alt, "");
    assert.equal(nodes.get("[data-caption]").textContent, "");
    assert.equal(focus, links[0]);
}
""")

    def test_tracker_syncs_open_translations_and_works_without_storage(self):
        self.run_node(r"""
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { runInNewContext } from "node:vm";
const script = readFileSync("docs/site.js", "utf8");
const key = "horizon.mythicals";
function load(lang, localStorage) {
    const html = readFileSync(lang === "de" ? "docs/guide-de.html" : "docs/guide.html", "utf8");
    const boxes = Array.from(html.matchAll(/<input type="checkbox" value="(\w+)"/g),
                             ([, value]) => ({value, checked: false}));
    assert.equal(boxes.length, 9);
    const note = {}, total = {};
    const window = {addEventListener(type, handler) { this[type] = handler; }};
    const tracker = {
        querySelectorAll: () => boxes,
        querySelector: key => key === "[data-total]" ? total : note,
        addEventListener(type, update) { this[type] = update; },
    };
    const document = {
        documentElement: {lang}, querySelectorAll: () => [],
        querySelector: key => key === "[data-tracker]" ? tracker : null,
    };
    runInNewContext(script, {document, window, localStorage});
    return {
        window, note,
        toggle(value) {
            const target = boxes.find(box => box.value === value);
            target.checked = !target.checked;
            tracker.change({target});
        },
        expect(count, ...values) {
            assert.equal(total.textContent, count);
            assert.deepEqual(boxes.filter(box => box.checked).map(box => box.value), values);
        },
    };
}
const store = new Map();
const storage = {getItem: k => store.get(k), setItem: (k,v) => store.set(k,v), removeItem: k => store.delete(k)};
const en = load("en", storage);
const de = load("de", storage);
en.toggle("mew");
en.expect("1 of 9", "mew");
// Simulate the second click before delivery of the first storage event.
de.expect("0 von 9");
de.toggle("celebi");
de.expect("2 von 9", "mew", "celebi");
en.window.storage({key});
en.expect("2 of 9", "mew", "celebi");
load("en", storage).expect("2 of 9", "mew", "celebi");
en.toggle("mew");
de.window.pageshow({persisted: true});
de.expect("1 von 9", "celebi");
de.toggle("celebi");
de.expect("0 von 9");
assert.equal(store.size, 0);
en.window.storage({key, newValue: null});
en.expect("0 of 9");
load("de", storage).expect("0 von 9");
en.toggle("mew");
store.clear();
en.window.storage({key: null});
en.expect("0 of 9");

const ephemeral = load("en", undefined);
ephemeral.toggle("celebi");
ephemeral.window.pageshow({persisted: true});
ephemeral.expect("1 of 9", "celebi");
assert.match(ephemeral.note.textContent, /unavailable/);
const full = load("de", {...storage, setItem() { throw new Error("quota"); }});
full.toggle("mew");
full.toggle("celebi");
full.window.pageshow({persisted: true});
full.expect("2 von 9", "mew", "celebi");
assert.match(full.note.textContent, /gesperrt/);
""")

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
    // Only the hosted inspector reports a successful save check.
    let expected = String(offline[name]).replace(/^  /gm, "");
    if (name === "bindInspector") {
        expected = expected.replace("link.hidden = pendingTarget;",
            '$&\n        countEvent("save-checked", "Horizon save checked");');
    }
    assert.equal(String(hosted[name]), expected);
}
globalThis.fetch = () => assert.fail("unexpected network request");
for (const api of [hosted, offline]) {
    for (const de of [true, false]) {
        const summary = api.saveReport({badges: {}, crc: 0, qualifications: 7}, de);
        assert.match(summary, /3\/3 Kanto\/Johto, Hoenn, Sinnoh/);
        assert.doesNotMatch(summary, /\b(Red|Rot|Cynthia|Wallace)\b/i);
    }
    const listeners = {};
    const input = {addEventListener: (event, fn) => { listeners[event] = fn; }};
    const link = {hidden: true, removeAttribute: key => delete link[key]};
    const report = {dataset: {}};
    const elements = {"#save-file": input, "#save-report": report, "#save-download": link};
    const clear = {addEventListener: (event, fn) => { listeners[event] = fn; }};
    if (api === hosted) elements["#save-clear"] = clear;
    const selections = [];
    input.focus = () => {};
    api.bindInspector({querySelector: id => elements[id]}, hosted.OUTPUT_FILENAME, () => true,
                      {onSelectionChange: selected => selections.push(selected)});
    const idle = report.textContent;
    let resolve;
    input.files = [{size: 131072, arrayBuffer: () => new Promise(done => { resolve = done; })}];
    const pending = listeners.change();
    input.files = [{size: 12, arrayBuffer: () => assert.fail("oversized or truncated file read")}];
    await listeners.change();
    assert.match(report.textContent, /12 Byte.*131.072.*131.088/);
    if (api === hosted) {
        assert.equal(clear.hidden, false);
        listeners.click();
        assert.equal(clear.hidden, true);
        assert.equal(report.dataset.state, undefined);
        assert.equal(report.textContent, idle);
        assert.deepEqual(selections, [true, true, false]);
    }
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
    const hzmpSlice = (start = 0) => {
        if (start === 0) {
            const header = Buffer.alloc(12);
            header.write("HZMP1\0", 0);
            header[6] = 1;
            header.writeUInt32LE(1, 8);
            return new Blob([header]);
        }
        const payloadLen = Buffer.alloc(4);
        payloadLen.writeUInt32LE(limit - 53, 0);
        return new Blob([payloadLen]);
    };
    const file = {size: limit, slice: mode === "hzmp" ? hzmpSlice : () => new Blob([magic]), arrayBuffer: noRead};
    await checkPatchFile(file, mode);
    await assert.rejects(checkPatchFile(tooBig, mode), sizeError);
    await assert.rejects(applyPatchFiles(mode, tooBig, tooBig), sizeError);
    const pins = mode === "hzmp" ? PINS.sources : PINS.sources.slice(0, 1);
    const roms = pins.map(pin => ({size: pin.size_bytes, arrayBuffer: noRead, slice: noRead}));
    // Size may change between patch header preflight and the full read.
    file.slice = (start = 0) => {
        file.size = limit + 1;
        return mode === "hzmp" ? hzmpSlice(start) : new Blob([magic]);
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
        manifest = json.loads((ROOT / "config/release-beta-3.6.0.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["rom"]["sha256"],
                         "b7a3d6aecdacce8c1c01cbf74e4b0375e45c647f15800971a7d6353858c18e5e")
        self.assertEqual(manifest["languages"]["de"]["target_rom"]["sha256"],
                         "fbb2a6c0089239f98d28dc58377a4178bdebc3775a67d618063252635646be5f")
        data = json.loads(self.release("prepare", "--tag", TAG).stdout)
        self.assertEqual(data["release_tag"], TAG)
        self.assertEqual(data["rom_version"], manifest["version"].removeprefix("v"))
        self.assertEqual(data["rom_release_date"], manifest["release_date"])
        self.assertEqual(data["rom_sha256"], manifest["rom"]["sha256"])
        self.assertEqual(data["elf_sha256"], manifest["elf"]["sha256"])
        self.assertEqual(set(data["languages"].keys()), {"en", "de"})
        for tag in ("v1.0.0-rc.1", "v01.0.1", "alpha-1.01.0", "alpha-1.1", "alpha-1.1.0-rc", "beta-03.0.0", "beta-3.0", "beta-3.1.0-rc", "beta-3.1.1-rc", "beta-3.6.0-rc"):
            with self.subTest(tag=tag):
                result = self.release("prepare", "--tag", tag, check=False)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("vX.Y.Z format", result.stderr)

    def test_release_commands_refuse_stable_or_unrelated_tags_over_beta(self):
        with tempfile.TemporaryDirectory() as work:
            out = Path(work) / "kit"
            for tag in ("v3.6.0", "beta-3.5.0", "v3.5.0", "beta-3.4.2", "v3.4.2", "beta-3.4.1", "v3.4.1", "beta-3.4.0", "v3.4.0", "beta-3.3.0", "v3.3.0", "beta-3.2.0", "v3.2.0", "beta-3.1.1", "v3.1.1", "beta-3.1.0", "v3.1.0", "beta-3.0.0", "v3.0.0", "beta-3.0.1", "alpha-2.2.0", "v2.0.0", "v1.0.0", "v2.4.0", "alpha-2.0.1", "alpha-2.0.0", "alpha-2.1.0", "v2.1.0"):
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
        with mock.patch.object(release_ci, "RELEASE_MANIFEST", "config/release-v2.0.0.json"):
            with self.assertRaisesRegex(ValueError, "filenames do not match"):
                release_ci.prepare(TAG)

    def test_prepare_rejects_missing_web_assets_and_stale_pins(self):
        with tempfile.TemporaryDirectory() as work, mock.patch.object(release_ci, "ROOT", Path(work)):
            docs = Path(work) / "docs"
            docs.mkdir()
            app = PATCHER_APP.read_text(encoding="utf-8")
            for name in PATCHER_PAGES:
                shutil.copyfile(DOCS / name, docs / name)
            (docs / "patches").mkdir()
            for rel in HOSTED_PATCHES:
                shutil.copyfile(ROOT / rel, docs / "patches" / Path(rel).name)
            hosted_patch = ROOT / HOSTED_PATCH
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
                "release-beta-3.6.0.json", "multirom-inputs.json", "SHA256SUMS.txt",
                "RELEASE_NOTES.md", "VERIFICATION.txt",
                Path(HOSTED_PATCH).name, Path(HOSTED_PATCH_DE).name,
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
            self.assertIn("Running Shoes", notes)
            self.assertIn("168 authentic tracks across all 636 maps in Johto and Sinnoh", notes)
            standalone = (first / "horizon-patcher.html").read_bytes()
            embedded = re.search(rb'<script id="horizon-bundle" [^>]+>([^<]+)</script>', standalone)[1]
            self.assertEqual(base64.b64decode(embedded, validate=True), (ROOT / HOSTED_PATCH).read_bytes())
            self.assertEqual(standalone.replace(embedded, b""), (ROOT / release_ci.PATCHER).read_bytes())
            for member in ("config/multirom-inputs.json",
                           "config/release-beta-3.6.0.json", HOSTED_PATCH, HOSTED_PATCH_DE):
                self.assertEqual((first / Path(member).name).read_bytes(), (ROOT / member).read_bytes())

            extracted = Path(work) / "extracted"
            with zipfile.ZipFile(first / f"{ARCHIVE_STEM}.zip") as archive:
                names = archive.namelist()
                self.assertLessEqual(REQUIRED_ARCHIVE_FILES, set(names))
                self.assertTrue(set(names).isdisjoint(f"docs/{name}" for name in PUBLIC_PAGES))
                self.assertEqual(names, sorted(set(names)))
                for member in archive.infolist():
                    if member.filename not in HOSTED_PATCHES:
                        self.assertFalse(set(Path(member.filename.lower()).suffixes) & FORBIDDEN_SUFFIXES)
                    self.assertEqual(member.date_time, (1980, 1, 1, 0, 0, 0))
                    self.assertEqual(member.external_attr >> 16, stat.S_IFREG | 0o644)
                    if member.filename == release_ci.SUMMARY:
                        summary = json.loads(archive.read(member))
                        self.assertEqual(summary["release_tag"], TAG)
                        if (ROOT / ".git").exists():
                            self.assertEqual(summary["source_sha"], gba_release.git(ROOT, "rev-parse", "HEAD"))
                        self.assertIsNone(summary["public_tests"])
                        self.assertEqual(summary["static_limits_bytes"]["iwram"], gba_release.IWRAM_STATIC_CEILING)
                        self.assertTrue(summary["native_checks"]["three_way_build_match"])
                        manifest = json.loads((ROOT / release_ci.RELEASE_MANIFEST).read_bytes())
                        self.assertEqual(summary["compiler"], manifest["compiler"])
                        for key in ("rom", "elf", "patch"):
                            self.assertEqual(summary["outputs"][key + "_sha256"], manifest[key]["sha256"])
                        for field in ("rom", "iwram", "ewram", "save_block1", "save_block2", "save_block3",
                                      "pokemon_storage"):
                            self.assertLess(summary["static_used_bytes"][field], summary["static_limits_bytes"][field])
                        inputs = json.loads((ROOT / release_ci.INPUT_MANIFEST).read_bytes())
                        for pin in inputs["sources"]:
                            self.assertEqual(summary["cartridge_sha1"][pin["id"]],
                                             [pin["sha1"], *pin.get("alt_sha1s", [])])
                        bundle = hzmp.read_hzmp_manifest(archive.read(HOSTED_PATCH))
                        self.assertEqual(summary["normalized_cartridge_sha256"],
                                         {pin["id"]: pin["sha256"] for pin in bundle["sources"]})
                        self.assertNotRegex(archive.read(member), rb"[/\\]|\.gba|\.elf|\.sav|\.srm|\.nds")
                    else:
                        self.assertEqual(archive.read(member), (ROOT / member.filename).read_bytes())
                archive.extractall(extracted)

            with tarfile.open(first / f"{ARCHIVE_STEM}.tar.gz", "r:gz") as archive:
                self.assertEqual(archive.getnames(), names)
                for member in archive.getmembers():
                    if member.name not in HOSTED_PATCHES:
                        self.assertFalse(set(Path(member.name.lower()).suffixes) & FORBIDDEN_SUFFIXES)
                    self.assertTrue(member.isfile())
                    self.assertEqual((member.uid, member.gid, member.mtime, member.mode), (0, 0, 0, 0o644))
                    with archive.extractfile(member) as content:
                        self.assertEqual(content.read(), (extracted / member.name).read_bytes())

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
            self.assertNotRegex(notes, INTERNAL_TERMS)
            for term in ("New Game", "Continue", "36 adjusted prices (45 audited total)", "Aerodactyl",
                         "verification-summary.json", "late-game spoilers", "SourceCopy", "493/493", "211/211", "Career Options", "Expert", "nine Mythicals",
                         "27 families", f"**{BUILD_LABELS[0]}**", "Play in your emulator", "guide.html#mythicals"):
                self.assertIn(term, notes)
            self.assertNotRegex(notes, SPOILER_TERMS)
            check_project_links(self, notes)
            self.assertIn(OFFLINE_PATCHER_URL, notes)
            self.assertIn(SITE + "patcher.html", notes)
            self.assertNotRegex(notes, r"Assemble ROM|diagnostics only|development branch")
            for term in (f"**{DOWNLOAD_LABELS[0]}**", "20–24 badges", "all 636 maps in Johto and Sinnoh", SITE + "patcher.html#saves"):
                self.assertIn(term, notes)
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
        preflight, publish = text.split("\n  publish:\n", 1)
        package, gate = preflight.split("\n  verify-source:\n", 1)
        self.assertIn("needs: package", gate)
        self.assertIn("actions: read", gate)
        self.assertNotIn("contents: write", gate)
        self.assertIn('git merge-base --is-ancestor "$TAG_COMMIT" origin/main', gate)
        self.assertIn('actions/workflows/check.yml/runs', gate)
        self.assertIn('head_sha="$TAG_COMMIT"', gate)
        self.assertIn('TAG_COMMIT: ${{ needs.package.outputs.commit }}', gate)
        self.assertIn('environment: release', publish)
        self.assertIn('repos/$GH_REPO/environments/release', gate)
        self.assertIn('.protection_rules', gate)
        self.assertIn('--test-log "$RUNNER_TEMP/public-tests.log"', package)
        self.assertIn('tee "$RUNNER_TEMP/public-tests.log"', package)
        self.assertIn('PYTHONUNBUFFERED=1 python3 -B -m unittest', package)
        self.assertIn("set -euo pipefail", package)
        check = (ROOT / ".github/workflows/check.yml").read_text(encoding="utf-8")
        for workflow in (check, package):
            self.assertIn("persist-credentials: false", workflow)
            self.assertIn("node-version: '22'", workflow)
            self.assertIn("--only-binary=:all: --require-hashes -r config/ci-requirements.txt", workflow)
        for command in ("python-version: '3.12'", "python3 tools/gba_check.py",
                        "python3 -B -m unittest discover -s tests -v", "make patcher-check",
                        "python3 tools/gba_release.py verify-manifest", "tools/release_ci.py package",
                        "sha256sum -c SHA256SUMS.txt", "actions/upload-artifact@"):
            self.assertIn(command, package)
        self.assertIn('if [[ ! "$RELEASE_TAG" =~ ^(v|alpha-|beta-)', package)
        self.assertIn('if [[ "$RELEASE_TAG" == alpha-* || "$RELEASE_TAG" == beta-* ]]; then', publish)
        self.assertIn("PRERELEASE=true", publish)
        self.assertIn("git rev-parse HEAD", package)
        self.assertIn("needs.package.outputs.commit", publish)
        self.assertIn("needs.package.outputs.sums", publish)
        self.assertIn("git ls-remote --exit-code", publish)
        self.assertIn('"$ref^{}"', publish)
        self.assertNotIn("--clobber", publish)
        self.assertNotIn("./*", publish)
        self.assertIn("needs: [package, verify-source]", publish)
        self.assertIn("if: github.event_name == 'push' || inputs.publish == true", publish)
        self.assertNotIn("contents: write", package)
        self.assertIn("contents: write", publish)
        self.assertIn("sha256sum -c --strict SHA256SUMS.txt", publish)
        self.assertIn('RELEASE_ID=$(gh api --method POST "repos/$GH_REPO/releases"', publish)
        self.assertIn('-F draft=true -F prerelease="$PRERELEASE" | verify_release created)', publish)
        self.assertNotIn("gh release upload", publish)
        self.assertNotIn("gh release edit", publish)
        self.assertIn('gh api --method PATCH "repos/$GH_REPO/releases/$RELEASE_ID" -F draft=false', publish)
        self.assertLess(publish.index("RELEASE_ID=$(gh api --method POST"), publish.rindex("verify_tag"))
        self.assertLess(publish.rindex("verify_tag"), publish.index('gh api --method PATCH "repos/$GH_REPO/releases/$RELEASE_ID" -F draft=false'))


if __name__ == "__main__":
    unittest.main()
