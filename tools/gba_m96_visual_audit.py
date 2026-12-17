#!/usr/bin/env python3
"""Stage and verify a linked M9.6 mGBA field capture matrix for visual review."""

from collections import Counter, defaultdict
from contextlib import ExitStack
from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path
import struct
from tempfile import TemporaryDirectory
import zlib

BUILD = "63d6136e6d374e69b44b6350dc946a7b"
M123_SHA256 = "c5800f3a5735ede4089af24df751251ace2128c3924955d8120e92394d1d7a77"
M153_SHA256 = "2013f10698039fb2c17cb60065fae5ae76ecda19bce8513de4c23734f08e1f69"
ROM_SHA256 = "f71788cf4dd0cdd24ace56e779bb7a98c604cbf4aa1ccfe9146b56b65e268dc2"
BATCHES = {
    "batch_a": ("m91", "m95", "m92"),
    "batch_b": ("m93", "m94a"),
    "batch_c": ("m94b",),
}
RECEIPT_SECTIONS = {
    "m92": ("johto_m92", 27, 12),
    "m93": ("johto_m93", 19, 2),
    "m94a": ("sinnoh_m94a", 16, 11),
    "m94b": ("sinnoh_m94b", 40, 2),
}
KANTO = {
    "MAP_CERULEAN_CAVE_B1F", "MAP_SEAFOAM_ISLANDS_B4F",
    "MAP_POWER_PLANT", "MAP_JOHTO_VICTORY_ROAD_2F",
}
HOENN = {
    "MAP_LILYCOVE_CITY_HARBOR", "MAP_SOUTHERN_ISLAND_EXTERIOR",
    "MAP_SOUTHERN_ISLAND_INTERIOR", "MAP_SKY_PILLAR_TOP",
    "MAP_MARINE_CAVE_END", "MAP_TERRA_CAVE_END", "MAP_DESERT_RUINS",
    "MAP_ISLAND_CAVE", "MAP_ANCIENT_TOMB",
}
BEASTS = {"MAP_JOHTO_ROUTE37", "MAP_JOHTO_ROUTE42", "MAP_JOHTO_CIANWOOD_CITY"}
ORIGIN = "MAP_SINNOH_DISTORTION_WORLD_GIRATINA_ROOM"
SPEAR = "MAP_SINNOH_SPEAR_PILLAR"
HEATRAN = "MAP_SINNOH_STARK_MOUNTAIN_ROOM3"
SNOWPOINT = "MAP_SINNOH_SNOWPOINT_CITY"
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
FRAME_SIZE = (240, 160)
PNG_SIZE = (720, 480)
SCRIPTED_APPROACHES = {"lati", "kyogre", "groudon"}
KEYS = {(-1, 0): 32, (1, 0): 16, (0, -1): 64, (0, 1): 128}


def require(condition, message):
    if not condition:
        raise ValueError(message)


@dataclass(frozen=True)
class MapEntry:
    batch: str
    phase: str
    category: str
    name: str
    map_id: int | None = None


@dataclass(frozen=True)
class View:
    name: str
    targets: tuple = ()
    actors: tuple = ()
    surf: bool = False
    follower: bool = False
    story: str = ""


def roster(world):
    """Keep distinct phase assignments even when phases touch the same map."""
    added, touched = {}, {"m91": KANTO, "m95": HOENN}
    for phase, (section, new_count, touch_count) in RECEIPT_SECTIONS.items():
        data = world[section]
        added[phase] = data["maps"]
        touched[phase] = set(data["touched"])
        require(len(added[phase]) == new_count, f"{section}: expected {new_count} added maps")
        require(len(touched[phase]) == len(data["touched"]) == touch_count,
                f"{section}: expected {touch_count} distinct touched maps")
    require({enc["map"] for enc in world["kanto_legendaries"]["encounters"].values()} == KANTO,
            "M9.1 receipt changed the Kanto chamber roster")
    require({enc["map"] for enc in world["johto_m93"]["encounters"].values()} == BEASTS,
            "M9.3 receipt changed the Beast encounter roster")
    touched["m93"] |= BEASTS
    touched["m94a"].add(ORIGIN)
    rows = [
        MapEntry(batch, phase, category, name, packed)
        for batch, phases in BATCHES.items() for phase in phases
        for category, names in (("added", added.get(phase, {})),
                                ("touched", dict.fromkeys(touched[phase])))
        for name, packed in sorted(names.items())
    ]
    new = {row.name for row in rows if row.category == "added"}
    changed = Counter(row.name for row in rows if row.category == "touched")
    require(len(new) == 102 and len(changed) == 42 and not new.intersection(changed),
            "Expected 102 distinct added maps and 42 distinct touched maps")
    require({name: count for name, count in changed.items() if count > 1}
            == {"MAP_JOHTO_ROUTE42": 2, SNOWPOINT: 2}, "Unexpected cross-phase map overlap")
    return rows


def capture_id(entry, view):
    return f"{entry.phase}-{entry.name.removeprefix('MAP_').lower().replace('_', '-')}-{view.name}"


def png_chunk(kind, data):
    return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))


def write_rgb_png(path, size, pixels):
    """Write the matrix's lossless 8-bit RGB PNG format with unfiltered rows."""
    width, height = size
    stride = width * 3
    require(len(pixels) == stride * height, "Unexpected RGB byte count")
    rows = b"".join(b"\x00" + pixels[i:i + stride] for i in range(0, len(pixels), stride))
    header = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    path.write_bytes(PNG_SIGNATURE + png_chunk(b"IHDR", header)
                     + png_chunk(b"IDAT", zlib.compress(rows)) + png_chunk(b"IEND", b""))


def image_sanity(path):
    """Check CRCs, dimensions and decoded RGB values in a matrix PNG."""
    data = path.read_bytes()
    require(data.startswith(PNG_SIGNATURE), f"{path.name}: invalid PNG signature")
    offset, header, compressed = len(PNG_SIGNATURE), None, []
    while offset + 12 <= len(data):
        size, kind = struct.unpack_from(">I4s", data, offset)
        start, end = offset + 8, offset + 8 + size
        require(end + 4 <= len(data), f"{path.name}: truncated PNG chunk")
        payload = data[start:end]
        require(zlib.crc32(kind + payload) == struct.unpack_from(">I", data, end)[0],
                f"{path.name}: PNG CRC mismatch")
        if kind == b"IHDR":
            require(offset == len(PNG_SIGNATURE) and size == 13, f"{path.name}: invalid PNG header")
            header = struct.unpack(">IIBBBBB", payload)
            require(header[:2] == PNG_SIZE, f"{path.name}: expected 720×480, got {header[:2]}")
            require(header[2:] == (8, 2, 0, 0, 0), f"{path.name}: expected RGB matrix format")
        elif kind == b"IDAT":
            compressed.append(payload)
        elif kind == b"IEND":
            break
        offset = end + 4
    require(header and compressed and kind == b"IEND" and size == 0 and end + 4 == len(data),
            f"{path.name}: incomplete PNG")
    width, height = PNG_SIZE
    stride = width * 3 + 1
    decoder = zlib.decompressobj()
    try:
        rows = decoder.decompress(b"".join(compressed), stride * height + 1)
    except zlib.error as exc:
        raise ValueError(f"{path.name}: invalid PNG image data") from exc
    require(len(rows) == stride * height and decoder.eof and not decoder.unused_data
            and not any(rows[::stride]), f"{path.name}: invalid RGB matrix scanlines")
    pixels = b"".join(rows[i + 1:i + stride] for i in range(0, len(rows), stride))
    counts = Counter(zip(pixels[::3], pixels[1::3], pixels[2::3]))
    mean = sum((0.2126*r + 0.7152*g + 0.0722*b) * n for (r, g, b), n in counts.items()) / (width * height)
    require(mean > 5 and len(counts) > 8,
            f"{path.name}: blank or faded frame (luminance {mean:.2f}, {len(counts)} colors)")
    return dict(width=width, height=height, mean_luminance=mean, unique_colors=len(counts),
                sha256=sha256(data).hexdigest())


def point(x, y):
    return ("tile", (x, y))


def door(destination, x=None, y=None):
    """Select a linked warp, optionally at a particular endpoint of a repeated link."""
    return ("warp", (f"MAP_{destination}", (x, y) if x is not None else None))


def border(direction, x, y):
    return ("border", (direction, (x, y)))


def scene(name, *targets, actors=(), surf=False, follower=False, story=""):
    return View(name, targets, actors, surf, follower, story)


# Existing maps with phase-specific seams, plus hand-picked views for the outdoor roster.
# A warp or border target is resolved against the linked ROM before choosing the standing tile.
JOHTO_VIEWS = {
    "DARK_CAVE_SOUTH_SIDE": (scene("room-overview", point(39, 21)), scene("west-shelf", point(27, 21))),
    "ROUTE31": (scene("dark-cave-south", door("JOHTO_DARK_CAVE_SOUTH_SIDE")),
                scene("violet-gate", door("JOHTO_ROUTE31_GATEHOUSE"))),
    "ROUTE45": (scene("dark-cave-north", door("JOHTO_DARK_CAVE_NORTH_SIDE")),
                scene("blackthorn-border", border("up", 14, 0))),
    "ROUTE46": (scene("dark-cave-south", door("JOHTO_DARK_CAVE_SOUTH_SIDE")),
                scene("route29-gate", door("JOHTO_ROUTE29_NORTH_GATEHOUSE"))),
    "ROUTE42": tuple(scene(f"mt-mortar-{label}", door("JOHTO_MT_MORTAR_1F", *tile))
                     for label, tile in (("west", (22, 10)), ("middle", (50, 13)),
                                         ("east", (80, 10)), ("north", (53, 2)))),
    "MT_MORTAR_1F": (
        scene("north-room-west", point(29, 28), door("JOHTO_MT_MORTAR_1F_NORTH", 30, 26)),
        scene("north-room-east", door("JOHTO_MT_MORTAR_1F_NORTH", 54, 26)),
        scene("north-room-upper-west", door("JOHTO_MT_MORTAR_1F_NORTH", 22, 10)),
        scene("north-room-upper-east", door("JOHTO_MT_MORTAR_1F_NORTH", 64, 11)),
        scene("north-room-far-east", door("JOHTO_MT_MORTAR_1F_NORTH", 77, 27)),
        scene("upper-floor", door("JOHTO_MT_MORTAR_2F")),
        scene("lower-floor", door("JOHTO_MT_MORTAR_B1F")),
    ),
    "SLOWPOKE_WELL_B1F": (scene("lower-well-stair", door("JOHTO_SLOWPOKE_WELL_B2F")),),
    "UNION_CAVE_1F": (scene("lower-floor-west", door("JOHTO_UNION_CAVE_B1F", 6, 47)),
                      scene("lower-floor-north", door("JOHTO_UNION_CAVE_B1F", 10, 30))),
    "GOLDENROD_CITY": (scene("bike-shop", door("JOHTO_GOLDENROD_CITY_BIKE_SHOP")),
                       scene("underground-north", door("JOHTO_GOLDENROD_CITY_UNDERGROUND_ENTRANCE", 20, 12)),
                       scene("underground-south", point(18, 37), door("JOHTO_GOLDENROD_CITY_UNDERGROUND_ENTRANCE", 21, 38))),
    "GOLDENROD_CITY_BIKE_SHOP": (scene("bike-shop-clerk", actors=((1, "Bike Shop clerk"),)),),
    "GOLDENROD_CITY_UNDERGROUND_ENTRANCE": (
        scene("west-wing", door("JOHTO_GOLDENROD_CITY_UNDERGROUND_TUNNEL", 4, 3),
              door("JOHTO_GOLDENROD_CITY", 5, 7)),
        scene("east-wing", door("JOHTO_GOLDENROD_CITY_UNDERGROUND_TUNNEL", 23, 3),
              door("JOHTO_GOLDENROD_CITY", 22, 7)),
    ),
    "GOLDENROD_CITY_UNDERGROUND_TUNNEL": (
        scene("groomer-and-herb-shop", actors=((6, "Groomer"), (7, "Herb Shop seller"))),
        scene("switch-room-door", door("JOHTO_GOLDENROD_CITY_UNDERGROUND_SWITCHES")),
    ),
    "ROUTE32": (scene("ruins-gate", door("JOHTO_GATE_RUINS_OF_ALPH_ROUTE32")),
                scene("union-cave-entry", door("JOHTO_UNION_CAVE_1F"))),
    "ROUTE36": (scene("ruins-gate", door("JOHTO_GATE_RUINS_OF_ALPH_ROUTE36", 56, 25)),
                scene("national-park-gate", door("JOHTO_NATIONAL_PARK_EAST_GATEHOUSE"))),
    "MT_SILVER_OUTSIDE": (scene("pokemon-center-and-guide", door("JOHTO_MT_SILVER_POKEMON_CENTER"),
                                actors=((1, "Mt. Silver guide"),)),
                          scene("waterfall-room-entry", door("JOHTO_MT_SILVER_1F_WATERFALL_ROOM")),
                          scene("route28-border", door("KANTO_ROUTE28_LINK", 43, 28))),
    "MT_SILVER_MOUNTAIN_SIDE": tuple(scene(f"waterfall-room-{label}", door("JOHTO_MT_SILVER_1F_WATERFALL_ROOM", *tile))
                                   for label, tile in (("north", (28, 18)), ("middle", (35, 31)), ("south", (42, 40)))),
    "MT_SILVER_SNOW": (
        scene("upper-cave", door("JOHTO_MT_SILVER_3F")),
        *(scene(f"second-floor-{i}", door("JOHTO_MT_SILVER_2F", *tile))
          for i, tile in enumerate(((18, 51), (32, 51), (39, 43), (39, 34), (39, 23), (24, 17)), 1)),
    ),
    "MT_SILVER_SUMMIT": (scene("red", actors=((1, "Red"),)), scene("third-floor-exit", door("JOHTO_MT_SILVER_3F"))),
    "RUINS_OF_ALPH_OUTSIDE": (
        scene("ruins-plaza", door("JOHTO_RUINS_OF_ALPH_B1F"), actors=((1, "Ruins resident"),)),
        scene("route32-gate", door("JOHTO_GATE_RUINS_OF_ALPH_ROUTE32")),
        scene("route36-gate", door("JOHTO_GATE_RUINS_OF_ALPH_ROUTE36")),
    ),
    "ECRUTEAK_CITY": (scene("bellchime-gate", door("JOHTO_ECRUTEAK_CITY_SAGE_OFFICE2")),
                      scene("dance-theater-plaza", point(39, 41), door("JOHTO_ECRUTEAK_CITY_DANCE_THEATER"))),
    "BELLCHIME_TRAIL": (scene("sage-office-gate", door("JOHTO_ECRUTEAK_CITY_SAGE_OFFICE2", 8, 37)),
                        scene("tin-tower-entry", door("JOHTO_TIN_TOWER_1F"))),
    "TIN_TOWER_1F": (scene("bellchime-trail-door", door("JOHTO_BELLCHIME_TRAIL")), scene("room-overview")),
    "WHIRL_ISLANDS_B1F": (scene("inner-cave-stair", door("JOHTO_WHIRL_ISLANDS_B1F_INNER", 43, 36)),
                         scene("descent-stair", door("JOHTO_WHIRL_ISLANDS_DESCENT", 33, 56))),
    "WHIRL_ISLANDS_B1F_INNER": (scene("inner-south-stair", door("JOHTO_WHIRL_ISLANDS_B1F", 8, 24)),
                               scene("lower-cave-stair", door("JOHTO_WHIRL_ISLANDS_B2F"))),
    "WHIRL_ISLANDS_B2F": (scene("inner-stair", door("JOHTO_WHIRL_ISLANDS_B1F_INNER")),
                         scene("third-floor-stair", door("JOHTO_WHIRL_ISLANDS_B3F"))),
    "WHIRL_ISLANDS_B3F": (scene("second-floor-stair", door("JOHTO_WHIRL_ISLANDS_B2F")),
                         scene("descent-stair", door("JOHTO_WHIRL_ISLANDS_DESCENT"))),
    "WHIRL_ISLANDS_DESCENT": (scene("upper-stair", door("JOHTO_WHIRL_ISLANDS_B1F", 30, 13)),
                             scene("lugia-chamber-entry", door("JOHTO_WHIRL_ISLANDS_LUGIA_CHAMBER")),
                             scene("third-floor-exit", door("JOHTO_WHIRL_ISLANDS_B3F"))),
    "WHIRL_ISLANDS_LUGIA_CHAMBER": (scene("descent-exit", door("JOHTO_WHIRL_ISLANDS_DESCENT")),),
    "ROUTE37": (scene("ecruteak-gate", door("JOHTO_ECRUTEAK_CITY", 17, 10)),),
    "CIANWOOD_CITY": (scene("gym-plaza", door("JOHTO_CIANWOOD_CITY_GYM")),),
}

SINNOH_VIEWS = {
    "CANALAVE_CITY": (scene("eldritch-ferry-and-house", door("SINNOH_CANALAVE_CITY_SAILOR_ELDRITCH_HOUSE"),
                             actors=((10, "Sailor Eldritch"),)),
                      scene("canalave-harbor", door("SINNOH_CANALAVE_HARBOR"))),
    "CANALAVE_CITY_SAILOR_ELDRITCH_HOUSE": (scene("eldritch-family", actors=((1, "Eldritch family"), (2, "Sleeping child"))),),
    "SANDGEM_TOWN_ROWANS_LAB": (scene("rowan-orb-debrief", actors=((1, "Rowan"),)),),
    "SENDOFF_SPRING": (scene("turnback-cave-entry", door("SINNOH_TURNBACK_CAVE_ENTRANCE"),
                             actors=((1, "Cynthia"),), story="spring-cynthia"),
                      scene("spring-path-exit", door("SINNOH_SPRING_PATH", 4, 49))),
    "SNOWPOINT_TEMPLE_1F": (scene("snowpoint-exit", door("SINNOH_SNOWPOINT_CITY")),
                          scene("first-basement-stair", door("SINNOH_SNOWPOINT_TEMPLE_B1F"))),
    "SNOWPOINT_TEMPLE_B5F": (scene("fourth-basement-stair", door("SINNOH_SNOWPOINT_TEMPLE_B4F")),),
    "TURNBACK_CAVE_ENTRANCE": (scene("distortion-world-rift", point(12, 16), actors=((1, "Distortion World rift"),)), scene("room-overview")),
    "TURNBACK_CAVE_GIRATINA_ROOM": (scene("shadow-sign", point(12, 15)),),
    "MT_CORONET_6F": (scene("spear-pillar-exit", door("SINNOH_SPEAR_PILLAR")),),
    "FULLMOON_ISLAND": (scene("return-boat", actors=((1, "Return sailor"),)),
                        scene("forest-entry", door("SINNOH_FULLMOON_ISLAND_FOREST", 20, 12))),
    "FULLMOON_ISLAND_FOREST": (scene("island-exit", door("SINNOH_FULLMOON_ISLAND", 8, 13)),),
    "FIGHT_AREA": (
        scene("ferry-landing", actors=((1, "Snowpoint return sailor"),)),
        scene("frontier-gate", point(50, 9), door("SINNOH_FIGHT_AREA_FRONTIER_GATE", 50, 7)),
        scene("route225-access", point(22, 6), door("SINNOH_ROUTE225_ACCESS", 22, 4)),
        scene("pokemon-center-plaza", door("SINNOH_FIGHT_AREA_POKEMON_CENTER_1F")),
        scene("route230-border", border("right", 69, 17)),
    ),
    "FIGHT_AREA_FRONTIER_GATE": (scene("frontier-attendant", actors=((1, "Frontier Gate attendant"),)),),
    "SURVIVAL_AREA": (
        scene("battleground-plaza", door("SINNOH_SURVIVAL_AREA_BATTLEGROUND", 10, 17)),
        scene("route225-border", border("left", 0, 15)),
        scene("pokemon-center-plaza", door("SINNOH_SURVIVAL_AREA_POKEMON_CENTER_1F")),
        scene("route226-upper-border", border("right", 31, 5)),
        scene("route226-lower-border", border("right", 31, 18)),
    ),
    "SURVIVAL_AREA_BATTLEGROUND": (scene("grandpa-and-buck", actors=((1, "Grandpa"), (2, "Buck")),
                                         story="battleground"),),
    "RESORT_AREA": (
        scene("villa-plaza", door("SINNOH_RESORT_AREA_VILLA", 18, 21)),
        scene("ribbon-syndicate", door("SINNOH_RESORT_AREA_RIBBON_SYNDICATE_F1")),
        scene("pokemon-center-plaza", door("SINNOH_RESORT_AREA_POKEMON_CENTER_1F", 9, 10)),
        scene("house-door", door("SINNOH_RESORT_AREA_HOUSE", 4, 17)),
        scene("route229-border", border("up", 9, 0)),
    ),
    "ROUTE224": (scene("victory-road-entrance", door("SINNOH_VICTORY_ROAD_1F")),
                 scene("seabreak-north-edge", point(39, 0), surf=True),
                 scene("white-rock", point(37, 12)), scene("woodland-path", point(50, 33))),
    "ROUTE225": (scene("fight-area-access", door("SINNOH_ROUTE225_ACCESS", 22, 90)),
                 scene("route-house", door("SINNOH_ROUTE225_HOUSE", 9, 46)),
                 scene("survival-area-border", border("right", 31, 15))),
    "ROUTE226": (scene("survival-area-lower-border", border("left", 0, 18)),
                 scene("survival-area-upper-border", border("left", 0, 5)),
                 scene("route-house", door("SINNOH_ROUTE226_HOUSE", 67, 21)),
                 scene("route227-border", border("up", 79, 0)),
                 scene("route228-access", door("SINNOH_ROUTE226_ACCESS"))),
    "ROUTE227": (scene("route226-border", border("down", 13, 59)),
                 scene("route-house", door("SINNOH_ROUTE227_HOUSE")),
                 scene("stark-mountain-border", border("up", 38, 0))),
    "ROUTE228": (scene("route226-access", door("SINNOH_ROUTE226_ACCESS")),
                 scene("northern-route-house", door("SINNOH_ROUTE228_HOUSE1")),
                 scene("southern-route-house", door("SINNOH_ROUTE228_HOUSE2")),
                 scene("route229-border", border("down", 19, 93))),
    "ROUTE229": (scene("route228-border", border("up", 19, 0)),
                 scene("resort-area-border", border("down", 39, 29)),
                 scene("route230-border", border("left", 0, 18)), scene("central-coast", point(33, 17))),
    "ROUTE230": (scene("fight-area-border", border("left", 0, 16)),
                 scene("central-island", point(34, 14)),
                 scene("swimmer-and-coast", actors=((1, "Swimmer Leon"),), surf=True),
                 scene("route229-water-border", border("right", 95, 16), surf=True)),
    "STARK_MOUNTAIN": (scene("cave-mouth", door("SINNOH_STARK_MOUNTAIN_ROOM1")),
                       scene("route227-border", border("down", 38, 31))),
    "STARK_MOUNTAIN_ROOM1": (scene("buck-introduction", actors=((1, "Buck"),), story="buck-intro"),
                             scene("second-room-door", door("SINNOH_STARK_MOUNTAIN_ROOM2_WEST"))),
    "STARK_MOUNTAIN_ROOM2_EAST": (scene("west-room-upper-seam", border("left", 0, 4)),
                                 scene("interior-trainer-path", point(29, 65)),
                                 scene("west-room-lower-seam", border("left", 0, 67))),
    "STARK_MOUNTAIN_ROOM2_WEST": (scene("east-room-upper-seam", point(46, 6), border("right", 47, 4)),
                                 scene("east-room-lower-seam", border("right", 47, 67)),
                                 scene("heatran-chamber-door", door("SINNOH_STARK_MOUNTAIN_ROOM3"))),
    "VICTORY_ROAD_1F": (scene("route224-postgame-exit", door("SINNOH_ROUTE224")),),
}


def focal_views(world):
    views = defaultdict(list)

    def register(phase, map_name, view):
        views[phase, map_name].append(view)

    def encounter(phase, label, row, *, story="", surf=False):
        name = label.lower().replace(" ", "-")
        actors = ((row["local_id"], label),) if row["local_id"] is not None else ()
        x, y = row["position"]
        # Frame large sprites from the side so the player does not overlap them.
        offset = {
            "Articuno": (-2, 0), "Zapdos": (2, 1), "Mewtwo": (2, 1),
            "Ho-Oh": (-2, 1), "Lugia": (2, 1), "Giratina shadow": (2, 1),
        }.get(label, (0, 1) if actors else (0, 0))
        register(phase, row["map"], scene(name, point(x + offset[0], y + offset[1]),
                                          actors=actors, story=story, surf=surf))

    for label, row in world["kanto_legendaries"]["encounters"].items():
        encounter("m91", label, row)
    data = world["johto_m92"]
    encounter("m92", "Lapras", data["lapras"], surf=True)
    for label, gift in data["gifts"].items():
        register("m92", gift["map"], scene(label.lower(), actors=((gift["local_id"], gift.get("name", label)),)))
    register("m92", "MAP_KANTO_ROUTE28_LINK", scene("mt-silver-seam", point(3, 22), door("JOHTO_MT_SILVER_OUTSIDE", 0, 22)))
    register("m92", "MAP_KANTO_ROUTE28_LINK", scene("victory-road-gate", door("JOHTO_VICTORY_ROAD_GATEHOUSE")))

    data = world["johto_m93"]
    for label, row in {**data["encounters"], **data["box_encounters"]}.items():
        if label == "Suicune":
            guide = data["guide"]
            register("m93", row["map"], scene("suicune-and-eusine",
                                              actors=((row["local_id"], label), (guide["local_id"], "Eusine"))))
        else:
            encounter("m93", "Ho-Oh" if label == "HoOh" else label, row)
    sage = data["sage"]
    register("m93", sage["map"], scene("wing-sage", actors=((sage["local_id"], "Wing Sage"),)))
    for i, whirl in enumerate(data["whirlpools"], 1):
        register("m93", whirl["map"], scene(f"whirlpool-{i}", actors=((whirl["local_id"], f"Whirlpool {i}"),),
                                           surf=True))
    for i, tile in enumerate(((39, 14), (7, 53), (8, 15), (51, 54)), 1):
        register("m93", "MAP_JOHTO_WHIRL_ISLANDS_1F", scene(f"route41-exit-{i}", door("JOHTO_ROUTE41", *tile)))

    data = world["sinnoh_m94a"]
    for label, row in data["encounters"].items():
        if label not in {"Dialga", "Palkia"}:
            encounter("m94a", {"Giratina": "Giratina shadow", "Rotom": "Rotom TV"}.get(label, label), row)
    rifts = tuple((data["encounters"][label]["local_id"], label + " rift") for label in ("Dialga", "Palkia"))
    register("m94a", SPEAR, scene("dialga-and-palkia-rifts", point(14, 8), actors=rifts, follower=True))
    register("m94a", SPEAR, scene("mt-coronet-entry", door("SINNOH_MT_CORONET_6F"), follower=True))
    register("m94a", ORIGIN, scene("origin-giratina", point(14, 11), actors=((1, "Origin Giratina"),)))
    register("m94a", ORIGIN, scene("sendoff-spring-portal", door("SINNOH_SENDOFF_SPRING")))
    register("m94a", SNOWPOINT, scene("temple-keeper-and-door", door("SINNOH_SNOWPOINT_TEMPLE_1F", 16, 7),
                                      actors=((5, "Temple keeper"),)))
    register("m94a", SNOWPOINT, scene("snowpoint-town-center", door("SINNOH_SNOWPOINT_CITY_GYM")))
    register("m94b", SNOWPOINT, scene("champion-ferry", actors=((6, "Champion Ferry sailor"),)))
    register("m94b", SNOWPOINT, scene("acuity-lakefront-border", border("left", 0, 30)))
    heatran = world["sinnoh_m94b"]["encounters"]["Heatran"]
    register("m94b", HEATRAN, scene("heatran-and-rayquaza", point(5, 6), actors=((heatran["local_id"], "Heatran"),),
                                   follower=True, story="heatran"))
    register("m94b", HEATRAN, scene("buck-and-magma-stone", point(8, 7), actors=((1, "Buck"),), follower=True, story="buck-chamber"))

    register("m95", "MAP_LILYCOVE_CITY_HARBOR", scene("eon-ticket-attendant", actors=((1, "Eon Ticket attendant"),)))
    register("m95", "MAP_LILYCOVE_CITY_HARBOR", scene("docked-ferry", actors=((2, "S.S. Tidal"),)))
    register("m95", "MAP_SOUTHERN_ISLAND_EXTERIOR", scene("island-dock", actors=((1, "Return sailor"),)))
    register("m95", "MAP_SOUTHERN_ISLAND_EXTERIOR", scene("grove-entry", door("SOUTHERN_ISLAND_INTERIOR", 14, 5)))
    register("m95", "MAP_SOUTHERN_ISLAND_INTERIOR", scene("mysterious-stone", point(13, 11)))
    register("m95", "MAP_SOUTHERN_ISLAND_INTERIOR", scene("latios-approach", point(13, 12),
                                                        actors=((2, "Latios"),), story="lati"))
    for label, x, name in (("Kyogre", 9, "MARINE"), ("Groudon", 17, "TERRA")):
        register("m95", f"MAP_{name}_CAVE_END", scene(label.lower(), point(x, 27),
                                                    actors=((1, label),), story=label.lower()))
    register("m95", "MAP_SKY_PILLAR_TOP", scene("rayquaza", point(12, 7),
                                              actors=((2, "Rayquaza"),), story="rayquaza"))
    for name, local_id, label in (
        ("DESERT_RUINS", 1, "Regirock"),
        ("ISLAND_CAVE", 1, "Regice"), ("ANCIENT_TOMB", 1, "Registeel"),
    ):
        register("m95", "MAP_" + name, scene(label.lower(), actors=((local_id, label),), story=label.lower()))
    johto_m93 = set(world["johto_m93"]["maps"]) | set(world["johto_m93"]["touched"]) | (BEASTS - {"MAP_JOHTO_ROUTE42"})
    for suffix, items in JOHTO_VIEWS.items():
        phase = "m93" if "MAP_JOHTO_" + suffix in johto_m93 else "m92"
        views[phase, "MAP_JOHTO_" + suffix].extend(items)
    sinnoh_m94a = set(world["sinnoh_m94a"]["maps"]) | set(world["sinnoh_m94a"]["touched"])
    for suffix, items in SINNOH_VIEWS.items():
        phase = "m94a" if "MAP_SINNOH_" + suffix in sinnoh_m94a else "m94b"
        views[phase, "MAP_SINNOH_" + suffix].extend(items)
    return views


def partition(rows, views):
    roster_keys = {(entry.phase, entry.name) for entry in rows}
    require(views.keys() <= roster_keys, f"Views for maps outside the roster: {views.keys() - roster_keys}")
    batches = {batch: [] for batch in BATCHES}
    ids = set()
    for entry in rows:
        for view in views.get((entry.phase, entry.name), (scene("room-overview"),)):
            identifier = capture_id(entry, view)
            require(identifier not in ids, f"Duplicate capture ID {identifier}")
            ids.add(identifier)
            batches[entry.batch].append((entry, view))
    return batches


def distance(a, b):
    return abs(a[0] - b[0]) + abs(a[1] - b[1])


def target_tiles(maps, entry, view, grid, warps, borders):
    from ds_to_gba.sinnoh_reach_m5 import border_entries

    points = []
    for kind, value in view.targets:
        if kind == "tile":
            points.append(value)
        elif kind == "warp":
            name, endpoint = value
            linked = [w[:2] for w in warps if 256*w[5] + w[4] == maps.ids[name]]
            require(linked and (endpoint is None or endpoint in linked), f"{entry.name}: missing {value} warp")
            points.append(endpoint or linked[0])
        else:
            direction, anchor = value
            destinations = [(d, offset, maps.grid(target)) for d, offset, target in borders if d == direction]
            linked = [p for _, p in border_entries(grid, destinations)]
            require(linked, f"{entry.name}: missing passable {direction} border")
            points.append(min(linked, key=lambda p: distance(p, anchor)))
    return points


def framing(maps, entry, view):
    from ds_to_gba.sinnoh_reach_m5 import DOORS, ELEVATION_SURF, FORCED, SURF_MOUNT, grid_tile

    packed = maps.ids[entry.name]
    require(entry.map_id is None or packed == entry.map_id, f"{entry.name}: receipt map ID differs from ELF")
    grid = maps.grid(packed)
    width, height = grid[:2]
    objects, warps, coords, signs, borders = maps.rows(entry.name)
    templates = {row[0]: row for row in objects}
    staged = {row[:2] for row in warps + coords + signs} | {
        row[2:4] for row in objects if not (view.story == "lati" and row[0] == 1)
    }
    targets = target_tiles(maps, entry, view, grid, warps, borders)
    scripted = view.story in SCRIPTED_APPROACHES
    actors = [] if scripted else [templates[lid][2:4] for lid, _ in view.actors]
    require(all(grid_tile(grid, p) for p in targets + actors), f"{entry.name}: focus outside map")
    focus = actors + targets
    center = (width // 2, height // 2)
    aim = focus[0] if focus else center
    preferred = targets[0] if targets else (aim[0], aim[1] + (2 if actors else 0))
    if scripted:
        # The final native approach leaves the spawn template.
        focus = [(preferred[0], preferred[1] - (1 if view.story == "lati" else 2))]

    def valid(p):
        cell = grid_tile(grid, p)
        if cell is None or p in staged or not (0 < p[0] < width-1 and 0 < p[1] < height-1):
            return False
        block, behavior = cell
        # A stationary field warp onto the ice apron is safe here. No
        # controller step is issued and capture rechecks the settled position.
        if entry.name == "MAP_SINNOH_SNOWPOINT_TEMPLE_B5F" and view.name == "regigigas":
            return p == (12, 15) and not block & 0xC00 and behavior == 0x20
        if view.surf:
            return not block & 0xC00 and block >> 12 == ELEVATION_SURF and behavior in SURF_MOUNT - set(range(0x50, 0x54))
        return not block & 0xC00 and block >> 12 != ELEVATION_SURF and behavior not in DOORS | FORCED | SURF_MOUNT

    def in_frame(p, q):
        # Keep landmarks away from the screen edge and preserve headroom for tall sprites.
        return abs(p[0] - q[0]) <= 6 and -3 <= q[1] - p[1] <= 4

    def in_view(p):
        return all(in_frame(p, q) for q in focus) and (not actors or min(distance(p, q) for q in actors) <= 4)

    choices = [(x, y) for y in range(height) for x in range(width)
               if valid((x, y)) and in_view((x, y))]
    require(choices, f"{entry.name} {view.name}: no clear framing tile near {focus}")

    def rank(p):
        return distance(p, preferred), sum(distance(p, q) for q in focus), p[1], p[0]

    for tile in sorted(choices, key=rank):
        if view.follower:
            # One native step materializes the follower behind the player after a warp.
            # Stand to the side of landmarks so its 64×64 sprite does not cover them.
            starts = ((tile[0]-1, tile[1]), (tile[0]+1, tile[1]), (tile[0], tile[1]+1))
            if view.story == "buck-chamber":
                starts = ((tile[0], tile[1]-1), *starts)
            start = next((p for p in starts if valid(p) and grid_tile(grid, p)[0] >> 12
                          == grid_tile(grid, tile)[0] >> 12), None)
            if start is None:
                continue
        else:
            start = tile
        delta = aim[0]-tile[0], aim[1]-tile[1]
        face = (0, (delta[1] > 0) - (delta[1] < 0)) if abs(delta[1]) >= abs(delta[0]) and delta[1] else (
            ((delta[0] > 0) - (delta[0] < 0), 0) if delta[0] else (0, -1))
        return tile, start, KEYS[face], focus, (width, height)
    raise ValueError(f"{entry.name} {view.name}: no native follower step near {focus}")


def flag_script(ids, *, set_flags=(), clear_flags=(), variables=()):
    ops = [(ids["SCR_OP_SETFLAG"], flag) for flag in set_flags]
    ops.extend((ids["SCR_OP_CLEARFLAG"], flag) for flag in clear_flags)
    return (b"".join(struct.pack("<BH", *op) for op in ops)
            + b"".join(struct.pack("<BHH", ids["SCR_OP_SETVAR"], var, value) for var, value in variables))


def stage_game(game, world):
    from gba_m9_verify import setup_career, stage_badges
    from gba_m56_playtest import JOHTO, SINNOH, _set_hzsv_field_actions, _set_hzsv_story_flag
    from gba_m94a_verify import RESOLVED

    setup_career(game)
    stage_badges(game, high=True)
    _set_hzsv_field_actions(game, (1 << 11) - 1)
    for bit in (201, 210):  # Beasts awakened and Goldenrod Radio Tower restored.
        _set_hzsv_story_flag(game, JOHTO, bit)
    for bit in (*RESOLVED, 199, 200, 203):
        _set_hzsv_story_flag(game, SINNOH, bit)
    # Wing receipts, Rowan's Orbs, Ancient Key and native Hall of Fame.
    game.run_fixture(flag_script(game.symbols, set_flags=(
        *world["johto_m93"]["wing_flags"].values(), 0x3012, 0x3013, 0x3014, 0x864, 0x862,
    )))


def entry_script(game, entry, view):
    set_flags, clear_flags = [], []
    variables = [(0x4021, 2000)]  # Repel.
    if entry.phase == "m95":
        # Native ship, ticket and blue roaming choice receipts. Zero selects Latios
        # on Southern Island while Latias is the Hoenn roamer.
        set_flags.extend((0x8B3, 0x1AE, 0xFF))
        clear_flags.extend((0x35D, 0x38C))
        variables.append((0x40D5, 0))
    if view.story == "lati":
        set_flags.append(0x38E)  # Keep the native camera stand-in hidden.
    if view.story == "rayquaza":
        set_flags.append(0x305)
        variables.extend(((0x40CA, 2), (0x40D7, 1)))
    if view.story in {"groudon", "kyogre"}:
        variables.extend(((0x4037, 1 if view.story == "groudon" else 9), (0x4038, 0), (0x4039, 0)))
    if view.story in {"regirock", "regice", "registeel"}:
        set_flags.append(0x8B0 + ("regirock", "regice", "registeel").index(view.story))
    if view.story in {"battleground", "heatran"}:
        set_flags.extend((0x3022, 0x3023, 0x3024))
    if view.story == "buck-intro":
        clear_flags.append(0x3022)
    if view.story == "buck-chamber":
        set_flags.append(0x3022)
        clear_flags.extend((0x3023, 0x3024))
    return flag_script(game.symbols, set_flags=set_flags, clear_flags=clear_flags, variables=variables)


def frozen_field(game):
    from gba_m8_verify import no_fade

    return game.field_control() and no_fade(game) and game.field_state()["settled"]


def live_objects(game, requested, graphics):
    """Report on-screen ObjectEvents whose rendered sprites are active."""
    objects = game.gba.read(game.symbols["gObjectEvents"], 16 * 36)
    camera = tuple(struct.unpack("<h", game.gba.read(game.symbols["gSpriteCoordOffset" + axis], 2))[0]
                   for axis in "XY")
    visible = {}
    for i in range(0, len(objects), 36):
        obj = objects[i:i + 36]
        if not obj[0] & 1 or obj[1] & 0x60:
            continue
        local_id, sprite_id = obj[8], obj[35]
        if sprite_id >= 64:
            continue
        sprite = game.gba.read(game.symbols["gSprites"] + 68*sprite_id, 68)
        if sprite[62] & 5 != 1:
            continue
        x, y, dx, dy, left, top = struct.unpack_from("<hhhhbb", sprite, 32)
        x, y = x + dx + left, y + dy + top
        if sprite[62] & 2:
            x, y = x + camera[0], y + camera[1]
        width, height = -2 * left, -2 * top
        if not (x < 240 and y < 160 and x + width > 0 and y + height > 0):
            continue
        gfx, = struct.unpack_from("<H", obj, 4)
        label = "Player" if obj[2] & 1 else requested.get(local_id, graphics.get(gfx, f"Graphics {gfx:#x}"))
        tile = [v - 7 for v in struct.unpack_from("<hh", obj, 16)]
        visible[local_id] = dict(local_id=local_id, label=label, tile=tile, graphics_id=gfx,
                                 sprite_bounds=[x, y, width, height],
                                 fully_in_frame=x >= 0 and y >= 0 and x + width <= 240 and y + height <= 160)
    return visible


def capture(game, shot, maps, entry, view, frame, path, graphics):
    from gba_m8_verify import no_fade
    from gba_m56_playtest import SINNOH, _set_hzsv_story_flag

    tile, start, facing, targets, _ = frame
    if view.story == "spring-cynthia":
        _set_hzsv_story_flag(game, SINNOH, 198, False)
    game.warp(entry.name, *start, entry_script(game, entry, view))
    game.wait(lambda: frozen_field(game), "field control and fade", 1200)
    if view.surf:
        game.surf_checkpoint()
        require(game.field_state()["mode"] == 8, "Surf avatar did not activate")
    if view.follower:
        key = KEYS[tile[0]-start[0], tile[1]-start[1]]
        game.face_for_step(key)
        game.gba.step(1, key)
        game.wait(lambda: frozen_field(game) and game.tile() == tile, "native follower step", 180)
    else:
        game.face_for_step(facing)
    game.wait(lambda: frozen_field(game) and game.task("Task_MapNamePopUpWindow") is None,
              "unobstructed field", 1200)
    game.gba.step(24)
    if view.story in SCRIPTED_APPROACHES:
        game.face_for_step(64)
        lati = view.story == "lati"
        game.gba.press(1 if lati else 64, 1 if lati else 16)
        actor_id, arrival = view.actors[0][0], targets[0]
        game.wait(lambda: game.object_tile(actor_id) == arrival, f"{view.story} native approach", 1200)
        game.gba.step(18)
        require(not game.field_control() and game.callback("CB2_Overworld")
                and no_fade(game) and game.field_state()["settled"], "Legendary approach did not settle on the field")
        if not lati:
            tile = (tile[0], tile[1] - 1)
    else:
        require(frozen_field(game), "Field lost control or entered a fade before capture")
    require(game.map_is(entry.name) and game.tile() == tile, f"Expected {entry.name} {tile}, got {game.tile()}")
    requested = dict(view.actors)
    if view.follower:
        requested[0xFE] = "Rayquaza follower"
    visible = live_objects(game, requested, graphics)
    require(any(obj["label"] == "Player" and obj["fully_in_frame"] for obj in visible.values()), "Player sprite is not in frame")
    missing = [label for lid, label in requested.items() if not visible.get(lid, {}).get("fully_in_frame")]
    require(not missing, f"Focal sprites outside the frame: {', '.join(missing)}")
    if view.follower:
        follower = visible[0xFE]
        require(game.follower() == game.symbols["SPECIES_RAYQUAZA"] and follower["sprite_bounds"][2:] == [64, 64]
                and follower["tile"] != list(tile), "The visible follower is not an active 64×64 Rayquaza")
    if view.name == "rotom-tv":
        from gba_m9_verify import event_flag

        signs = maps.rows(entry.name)[3]
        require(any(row[:2] == (5, 1) and row[-1] == game.symbols["HorizonM94_Rotom"] for row in signs)
                and not event_flag(game, 0x300D + 1), "Rotom TV is not active")
    image = shot()
    if view.story == "spring-cynthia":
        _set_hzsv_story_flag(game, SINNOH, 198)
    require(image.size == FRAME_SIZE, "mGBA did not provide a native-size frame")
    write_rgb_png(path, PNG_SIZE, image.resize(PNG_SIZE, resample=0).tobytes())
    return dict(tile=tile, objects_visible=list(visible.values()), image_verification=image_sanity(path),
                no_fade=True, field_settled=True, field_control=game.field_control(),
                live_music_id=game.read("sCurrentMapMusic", 16))


def music_labels(world, rom_data, ids):
    from gba_m9_verify import read

    songs = {address: name.upper() for name, address in ids.items() if name.startswith("mus_")}
    return {
        number: name
        for number in range(1, 1500)
        if (address := read(rom_data, "<I", ids["gSongTable"] + 8*number)[0]) in songs
        for name in (songs[address],)
    } | {
        row["song_id"]: row["song"]
        for key, region in world["regional_bgm"].items()
        for row in (region.values() if key == "kanto_interiors" else
                    region["maps"].values() if "maps" in region else (region,))
    }


def music_row(labels, linked, playing=None):
    info = dict(map_song_id=linked, map_song=labels.get(linked))
    if playing is not None:
        info.update(playing_song_id=playing, playing_song=labels.get(playing))
    return info


def write_report(out, manifest):
    mode = manifest["mode"]
    report = [
        "# M9.6 visual capture matrix", "",
        f"Bundle `{manifest['bundle']}`", "",
        f"ROM SHA-256 `{manifest['rom_sha256']}`", "",
        f"**{manifest['added_maps_covered']} added maps** and **{manifest['touched_maps_covered']} touched maps**.",
        "",
        "Route 42 and Snowpoint City each have views in two phases. Unique map totals count each once.", "",
        "| Batch | Added maps | Touched maps in batch | " + ("Verified PNGs" if mode == "live" else "Planned views") + " |",
        "| --- | ---: | ---: | ---: |",
    ]
    for batch, rows in manifest["batches"].items():
        added = {row["map_name"] for row in rows if row["category"] == "added"}
        touched = {row["map_name"] for row in rows if row["category"] == "touched"}
        report.append(f"| [{batch}]({batch}.md) | {len(added)} | {len(touched)} | {len(rows)} |")
        index = [
            f"# {batch} visual audit index", "",
            f"{len(rows)} views across {len(added) + len(touched)} maps.", "",
            "| View | Map | Phase / category | Tile / size | Music | Objects in frame |",
            "| --- | --- | --- | --- | --- | --- |",
        ]
        for row in rows:
            view = row["view"].replace("-", " ")
            if row["png_path"]:
                view = f"[{view}]({row['png_path']})"
            music = row["music"]
            playing = music.get("playing_song") or music.get("playing_song_id") or music["map_song"] or music["map_song_id"]
            objects = ", ".join(obj["label"] for obj in row["objects_visible"])
            tile = ", ".join(map(str, row["tile"]))
            size = " × ".join(map(str, row["map_size"]))
            index.append(f"| {view} | `{row['map_name']}` | {row['phase']} / {row['category']} "
                         f"| ({tile}) / {size} | {playing} | {objects or '—'} |")
        (out / f"{batch}.md").write_text("\n".join(index) + "\n")

    report.extend(("", f"[Machine-readable manifest](manifest.json)", ""))
    if mode == "live":
        report.extend((
            f"All **{manifest['total_captures']}** PNGs passed 720 × 480, PNG integrity, mean luminance above 5, and more than 8 colors checks.",
            "All frames had a settled field and no palette fade. Latios, Kyogre and Groudon are shown during their native approaches.",
            "The PNGs use 3× nearest-neighbor scaling. Object metadata records live sprite bounds in native 240 × 160 pixels.",
            "The batch indexes link each frame at full resolution for visual inspection.",
        ))
    else:
        report.append(f"Static audit of {manifest['planned_captures']} views. Live PNG count is zero.")
    (out / "report.md").write_text("\n".join(report) + "\n")
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")


def verify(args, checks):
    from gba_m4_kanto_verify import symbols
    from gba_m5_verify import WorldMapGame, add
    from gba_m9_verify import ARTIFACTS, load_bundle, read
    from gba_m86_verify import cartridge

    bundle = args.bundle or ARTIFACTS / "gba/builds" / BUILD
    # The published live capture matrix remains pinned to alpha-1.2.0.
    # Later gates check the same camera plan against their pinned linked ROMs.
    rom, receipt, ids, maps = load_bundle(bundle)
    digest = sha256(maps.rom).hexdigest()
    require(digest == ROM_SHA256 or (args.static_only and digest in (M123_SHA256, M153_SHA256)),
            f"{bundle} does not match an audited visual build")
    world = receipt["conversion"]["m5_world"]
    rows = roster(world)
    batches = partition(rows, focal_views(world))
    labels = music_labels(world, maps.rom, ids)
    paths = {}
    manifest = dict(mode="static" if args.static_only else "live", bundle=str(bundle.resolve()), rom_sha256=digest,
                    added_maps_covered=len({row.name for row in rows if row.category == "added"}),
                    touched_maps_covered=len({row.name for row in rows if row.category == "touched"}),
                    phase_map_counts={phase: dict(added=sum(row.phase == phase and row.category == "added" for row in rows),
                                                 touched=sum(row.phase == phase and row.category == "touched" for row in rows))
                                      for phases in BATCHES.values() for phase in phases},
                    planned_captures=sum(map(len, batches.values())), total_captures=0, failed_captures=0, blank_captures=0,
                    batches={batch: [] for batch in batches})
    for batch, scenes in batches.items():
        for entry, view in scenes:
            identifier = capture_id(entry, view)
            try:
                frame = framing(maps, entry, view)
            except ValueError as exc:
                raise ValueError(f"{identifier}: {exc}") from exc
            tile, _, _, targets, size = frame
            linked, = read(maps.rom, "<H", maps.header(entry.name) + 16)
            row = dict(id=identifier, phase=entry.phase, map_name=entry.name, category=entry.category, view=view.name,
                       tile=tile, map_size=size, music=music_row(labels, linked), targets=targets,
                       required_objects=[label for _, label in view.actors] + (["Rayquaza follower"] if view.follower else []),
                       objects_visible=[], png_path=None, image_verification=None)
            manifest["batches"][batch].append(row)
            paths[identifier] = (entry, view, frame)

    add(checks, "Linked M9.6 roster and view placement", added_maps=manifest["added_maps_covered"],
        touched_maps=manifest["touched_maps_covered"], batches={batch: len(items) for batch, items in batches.items()})
    if not args.static_only:
        from gba_m94b_verify import rayquaza
        from gba_m95_verify import set_fixture_home
        from gba_m56_playtest import HOENN, KANTO

        live_ids = symbols(rom) | ids | maps.ids
        graphics = {value: name.removeprefix("OBJ_EVENT_GFX_").replace("_", " ").title()
                    for name, value in live_ids.items() if name.startswith("OBJ_EVENT_GFX_")}
        graphics[140] = "S.S. Tidal"
        graphics.update({0x4000 | value: name.removeprefix("SPECIES_").replace("_", " ").title()
                         for name, value in live_ids.items() if name.startswith("SPECIES_")})
        with TemporaryDirectory(prefix="m96-", dir=args.out_dir) as directory:
            scratch = Path(directory)
            with cartridge(rom, live_ids, scratch, "matrix", WorldMapGame) as (game, shot, _):
                stage_game(game, world)
                ordinary_party = game.campaign_party
                rayquaza_active = False
                for batch, items in manifest["batches"].items():
                    (scratch / batch).mkdir()
                    for row in items:
                        entry, view, frame = paths[row["id"]]
                        home = HOENN if entry.phase == "m95" else KANTO
                        if game.record()[12] != home:
                            set_fixture_home(game, home)
                        if view.follower != rayquaza_active:
                            if view.follower:
                                rayquaza(game)
                            else:
                                game.campaign_party = ordinary_party
                                game.prepare_campaign_party()
                            rayquaza_active = view.follower
                        row["png_path"] = f"{batch}/{row['id']}.png"
                        print(f"Capture {row['id']} at {row['tile']}", flush=True)
                        try:
                            with ExitStack() as staged:
                                runner, framebuffer = game, shot
                                if view.story in SCRIPTED_APPROACHES:
                                    # The three native approaches proceed directly to battle.
                                    runner, framebuffer, _ = staged.enter_context(
                                        cartridge(rom, live_ids, scratch, view.story, WorldMapGame))
                                    stage_game(runner, world)
                                    set_fixture_home(runner, home)
                                result = capture(runner, framebuffer, maps, entry, view, frame,
                                                 scratch / row["png_path"], graphics)
                        except ValueError as exc:
                            raise ValueError(f"{row['id']}: {exc}") from exc
                        row.update(result)
                        row["music"] = music_row(labels, row["music"]["map_song_id"], row.pop("live_music_id"))
                        manifest["total_captures"] += 1
            require(manifest["total_captures"] == manifest["planned_captures"], "Incomplete live capture matrix")
            require(sha256(rom.read_bytes()).hexdigest() == ROM_SHA256, "The linked ROM changed during capture")
            for batch, items in manifest["batches"].items():
                (args.out_dir / batch).mkdir(exist_ok=True)
                for row in items:
                    relative = Path(row["png_path"])
                    (scratch / relative).replace(args.out_dir / relative)
        add(checks, "Every M9.6 live PNG passed image and field checks", captures=manifest["total_captures"])
    write_report(args.out_dir, manifest)
