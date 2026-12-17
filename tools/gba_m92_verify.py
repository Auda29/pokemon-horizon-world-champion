"""Linked-ROM and live controller checks for M9.2; invoked by gba_m9_verify."""

from collections import defaultdict, deque
from types import SimpleNamespace
import struct

from ds_to_gba.johto_m92_expansion import (
    FIRST_MAP, LAPRAS, MAPS, MAP_SECTION_POINTS, TOUCHED, TRAINERS, TRAINER_FIRST, TRAINER_SAVE_FIRST,
    WILD_MAPS, header, map_id,
)
from ds_to_gba.sinnoh_reach_m5 import SURF_MOUNT, TravelGraph, compatible, direction_allowed, grid_tile, shift
from gba_m9_verify import (
    CAUGHT, RAN, WON, ROM_START, encounter, event_flag, flag_uses, linked_maps, read, require,
    setup_career, shortest_path, stage_badges, travel, walk_portal,
)


def climb_axes(name, tiles):
    from ds_to_gba.rock_climb_m5 import RUNS, course
    from ds_to_gba.sinnoh_m94b_battlezone import map_id

    # A single-cell cliff can't be oriented from its neighbours. Use
    # the authored axis, and only for cells that actually linked as cliffs.
    return {p: x != a for n, runs in RUNS.items() if map_id(n) == name
            for x, y, a, b in runs for p in course((x, y, a, b))[1:-1]
            if p in tiles and tiles[p][1] == 0xEF}


class DungeonGraph(TravelGraph):
    def __init__(self, terrain, occupied, field_actions):
        self.controls = {}
        self.climb_axes = getattr(terrain, "climb_axes", {})
        super().__init__(terrain, occupied, field_actions)

    def step_target(self, point, delta, available, warps):
        target = shift(point, delta)
        if target not in self.tiles:
            return None
        a, b = self.tiles[point][1], self.tiles[target][1]
        # GetCollisionAtCoords' sideways-stair edge guards precede even
        # ordinary collision and elevation tests in the native engine.
        if ((b == 0x4C and delta == (1,0)) or (b == 0x4B and delta == (-1,0))
                or (b == 0x4D and delta in ((1,0),(0,1)))
                or (b == 0x4E and delta in ((-1,0),(0,1)))
                or (a in (0x4B,0x4C) and delta == (0,-1))
                or (a not in (0x4B,0x4C) and b in (0x4B,0x4C) and delta == (0,1))
                or (a not in (0x4D,0x4E) and b in (0x4D,0x4E) and delta == (0,-1))):
            return None
        ordinary = super().step_target(point,delta,available,warps)
        side = 0
        if b not in SURF_MOUNT and (delta[0] or ordinary is not None):
            if b in (0x4A,0x4E):
                if delta != (-1,0) or a == b: side = -1
            elif b in (0x49,0x4D):
                if delta != (1,0) or a == b: side = 1
            elif a in (0x4A,0x4C,0x4E) and delta == (-1,0) and a != b:
                side = -1
            elif a in (0x49,0x4B,0x4D) and delta == (1,0) and a != b:
                side = 1
        if side:
            # Native directionOverwrite turns East/West into a diagonal.
            landing = shift(target,(0,side*delta[0]))
            if landing not in available or target not in available:
                return None
            self.controls[point,landing] = delta
            return landing
        if ordinary is not None:
            self.controls[point,ordinary] = delta
        return ordinary

    def can_step(self, src, dest, direction, available):
        # Waterfalls and Silver's climb are vertical. Sinnoh has both axes.
        for point in (src, dest):
            if point in self.tiles and self.tiles[point][1] in (0x13, 0xEF):
                if bool(direction[0]) != self.climb_axes.get(point, False):
                    return False
        return super().can_step(src,dest,direction,available)


def directed_map(grid, warps, objects, clearable=(), boulders=()):
    """Keep every entrance as its own source, including disjoint native wings."""
    w, h = grid[:2]
    terrain = SimpleNamespace(tiles={(x,y):grid_tile(grid,(x,y)) for y in range(h) for x in range(w)},
                              warp_points={row[:2] for row in warps})
    occupied = {p for cells in objects.values() for p in cells}
    result = {}
    for actions in (False,True):
        graph = DungeonGraph(terrain,occupied,actions)
        for i,row in enumerate(warps):
            reached=graph.reached(row[:2])
            if actions and (clearable or boulders):
                # Smashable rocks and collected/caught objects can open the
                # next approach. Do not remove inaccessible obstacles at once.
                active=set(clearable)
                blocked=set(occupied)
                positions={lid:next(iter(objects[lid])) for lid in boulders}
                while True:
                    opened={lid for lid in active if any((x+dx,y+dy) in reached for x,y in objects[lid]
                            for dx,dy in ((1,0),(-1,0),(0,1),(0,-1)))}
                    for lid in opened: blocked-=objects[lid]
                    active-=opened
                    if opened:
                        reached=DungeonGraph(terrain,blocked,True).reached(row[:2])
                        continue
                    pushes=[]
                    for lid,p in positions.items():
                        for dx,dy in ((1,0),(-1,0),(0,1),(0,-1)):
                            stand=(p[0]-dx,p[1]-dy); dest=(p[0]+dx,p[1]+dy)
                            if stand not in reached or dest not in terrain.tiles or dest in blocked|terrain.warp_points:
                                continue
                            a,b,c=terrain.tiles[stand],terrain.tiles[p],terrain.tiles[dest]
                            if (c[0]&0xC00 or c[0]>>12==1 or c[1]==0x60
                                    or not compatible(a[0]>>12,b[0]>>12) or not compatible(b[0]>>12,c[0]>>12)
                                    or not direction_allowed(a[1],b[1],(dx,dy)) or not direction_allowed(b[1],c[1],(dx,dy))):
                                continue
                            after=(blocked-{p})|{dest}
                            possible=DungeonGraph(terrain,after,True).reached(row[:2])
                            if len(possible)>len(reached) and reached-{dest}<=possible:
                                pushes.append((len(possible),lid,dest,after,possible))
                    if not pushes:
                        break
                    _,lid,dest,blocked,reached=max(pushes,key=lambda row:row[0])
                    positions[lid]=dest
            if actions:
                require(len(reached)>1,f"Warp {i} at {row[:2]} has no passable departure")
            result[actions,i]=reached
    return result


def audit_m92(maps, ids, world, checks, projection):
    from gba_m83_verify import before_items
    from gba_m56_playtest import _elf_symbols
    from gba_m85_verify import audit_parties, linked_text, palette_count
    from gba_m84_verify import object_cells
    from gba_m5_verify import add
    from ds_to_gba.kanto_living_m5 import neighbors

    expected={map_id(name):FIRST_MAP+i for i,name in enumerate(MAPS)}
    require(world["maps"]==expected and all(maps.ids[name]==packed for name,packed in expected.items()),
            "M9.2 linked append-only map roster differs")
    headers=dict(linked_maps(maps.rom,maps.groups,_elf_symbols(maps.elf)))
    from gba_m5_verify import linked_roster_totals
    require(len(headers)==linked_roster_totals(maps.ids)[0],"M9.2 linked map count changed")
    by_id={packed:name for name,packed in maps.ids.items() if packed in headers}
    flags=set(world["flag_ids"])|set(world["temporary_flags"])
    require(len(flags)==len(world["flag_ids"])+len(world["temporary_flags"]),"M9.2 flag aliases")
    if "johto_items" in projection:
        originals = {r["flag_id"] for r in world["pickups"]}
        active = {r["flag_id"] for r in projection["johto_items"]["visible"]} & originals
        retired = originals & set(projection["johto_items"]["retired"])
        gifts = {g["flag_id"] for g in world["gifts"].values()}
        require(len(originals) == 52 and len(active) == 43 and len(retired) == 9
                and active | retired == originals and not gifts & originals, "M9.2 pickup or gift migration")
        add(checks, "52 M9.2 pickup owners preserved", active=len(active), retired=len(retired))
    bindings=defaultdict(list)
    for obj in world["objects"]:
        flag=obj.get("flag_id")
        if obj["flag"].startswith("FLAG_HORIZON_M92_"):
            flag=int(obj["flag"].rsplit("_",1)[-1],16)
        elif obj["flag"]=="FLAG_TEMP_D":
            flag=0xD
        else:
            continue
        bindings[flag].append((maps.ids[obj["map"]],obj["local_id"]))
    require(flag_uses(maps.rom,headers,flags)==dict(bindings),"M9.2 flag overlaps a linked map object or hidden item")
    require(len(world["trainers"])==len(TRAINERS)
            and {r["id"] for r in world["trainers"]}==set(range(TRAINER_FIRST,TRAINER_FIRST+len(TRAINERS)))
            and {r["slot"] for r in world["trainers"]}==set(range(TRAINER_SAVE_FIRST,TRAINER_SAVE_FIRST+len(TRAINERS))),
            "M9.2 trainer or Johto defeat slots collide")
    from gba_m14_verify import johto_parties
    from ds_to_gba import johto_parity_m5 as johto
    audit_parties(maps.rom, maps.elf, ids, world["trainers"][:1])
    with johto.archive("johto_gba", johto.PATHS) as (source, _):
        johto_parties(maps, ids, world["trainers"][1:], johto.sources(source)[2])
    for trainer in world["trainers"][1:]:
        row = maps.rows(trainer["map"])[0][trainer["local_id"]-1]
        require(row[7] == 1 and row[-2:] == (ids[trainer["script"]], 0), "M9.2 trainer binding")
    lapras=world["lapras"]
    obj=maps.rows(lapras["map"])[0][lapras["local_id"]-1]
    require(obj[1]==0x4000|ids["SPECIES_LAPRAS"] and obj[2:4]==LAPRAS.position
            and obj[-2:]==(ids[LAPRAS.script],LAPRAS.hide),"Lapras lost its native catchable object binding")
    code=maps.rom[ids[LAPRAS.script]-ROM_START:ids[LAPRAS.script+"_End"]-ROM_START]
    for var,value in ((0x8004,ids["SPECIES_LAPRAS"]),(0x8005,25),(0x8006,0),(0x8007,65)):
        require(struct.pack("<BHH",ids["SCR_OP_SETVAR"],var,value) in code,"Lapras lost its Model B preparation")
    require(struct.pack("<BHH",ids["SCR_OP_SPECIALVAR"],0x800D,ids["SPECIAL_HorizonM5_PrepareLegendaryBattle"]) in code
            and struct.pack("<BH",ids["SCR_OP_SPECIAL"],ids["SPECIAL_BattleSetup_StartLegendaryBattle"]) in code,
            "Lapras lost its native battle")
    require(read(maps.rom,"<BH",ids[LAPRAS.script+"_Caught"])==(ids["SCR_OP_SETFLAG"],LAPRAS.receipt),
            "Lapras has no catch-only permanent receipt")
    require(read(maps.rom,"<BI",ids["HorizonM92_LaprasEntry"])==(ids["SCR_OP_CALL"],ids[LAPRAS.script+"_OnEntry"]),
            "Lapras lost its re-entry respawn hook")
    heal=ids[world["heal_location"]]
    center=maps.ids[map_id("MtSilver_PokemonCenter")]
    center_scripts,=read(maps.rom,"<I",headers[center]+8)
    require(read(maps.rom,"<BI",center_scripts)==(5,ids["CableClub_OnResume"]),
            "Mt. Silver Center must initialize native nurse/Union Room state on resume")
    require(read(maps.rom,"<4H",ids["sWhiteoutRespawnHealCenterMapIdxs"]+8*(heal-1))==(center>>8,center&255,7,4)
            and read(maps.rom,"<B",ids["sWhiteoutRespawnHealerNpcIds"]+heal-1)==(1,),
            "Mt. Silver's whiteout heal location is unsafe")
    widths=read(maps.rom,"<256B",ids["gFontNormalLatinGlyphWidths"])
    maximum=max(sum(widths[g] for g in row) for label in world["text_labels"] for row in linked_text(maps.rom,ids,label))
    require(maximum==world["max_line_px"]<=208,"M9.2 dialogue exceeds native font width")
    from gba_m56_playtest import read_rom_map_header_meta, validate_linked_map_popups
    popup_maps, _ = validate_linked_map_popups(maps.rom, maps.elf)
    sections = {}
    sizes = {ids["MAPSEC_JOHTO_DARK_CAVE"]: (2, 1), ids["MAPSEC_JOHTO_RUINS_OF_ALPH"]: (1, 2),
             ids["MAPSEC_JOHTO_UNION_CAVE"]: (1, 2), ids["MAPSEC_JOHTO_GOLDENROD_CITY"]: (1, 2)}
    for name in expected:
        section = read_rom_map_header_meta(maps.rom, maps.groups, maps.ids[name])["mapsec"]
        x, y, w, h = read(maps.rom, "<4B", ids["gRegionMapEntries"] + section*8)
        require(x + w <= 28 and y + h <= 15 and (w, h) == sizes.get(section, (1, 1)), f"{name}: invalid Johto chart coordinates")
        require(name in popup_maps and popup_maps[name][1] <= 80, f"{name}: invalid map popup")
        sections[name] = dict(section=section, cell=[x, y], popup_px=popup_maps[name][1])
    for suffix, point in MAP_SECTION_POINTS.items():
        index = ids["MAPSEC_JOHTO_"+suffix]
        require(read(maps.rom, "<4B", ids["gRegionMapEntries"] + index*8) == (*point, *sizes[index]),
                f"{suffix}: misplaced Johto location")
    add(checks, "All 27 M9.2 maps have valid Johto chart entries and native popups <=80 px", maps=sections)
    all_names=tuple(expected)+tuple(world["touched"])
    pairs=entrances=0
    matrices={}
    for name in all_names:
        objects,warps,coords,signs,borders=maps.rows(name)
        require(warps,f"{name} has no exits")
        grid=maps.grid(maps.ids[name])
        if name == map_id("DarkCave_SouthSide"):
            require(all(grid_tile(grid, (x, 21))[0] == 0x3281 for x in range(22, 43)),
                    "Dark Cave shelf must stay entirely clear of foreground cliffs")
        if name == map_id("SlowpokeWell_B1F"):
            require([grid_tile(grid, (18, y))[0] for y in (18, 19)] == [0x68E, 0x3296],
                    "Lower well ladder is incomplete")
        budget=palette_count(maps.rom,ids,objects)
        require(budget==world["obj_palettes"][name]<=14,f"{name} exceeds its OBJ palette budget")
        before_items(projection, name, objects, ids)
        footprints={o[0]:object_cells(o) for o in objects}
        clearable={o[0] for o in objects if o[-1] or o[-2]==ids["EventScript_RockSmash"]}
        boulders={o[0] for o in objects if o[-2]==ids["EventScript_StrengthBoulder"]}
        matrix=directed_map(grid,warps,footprints,clearable,boulders)
        matrices[name]=matrix
        if name in (map_id("MtSilver_Outside"), map_id("Route28_Link")):
            side, x, y = ("MtSilver_Outside", 39, 26) if name == map_id("MtSilver_Outside") else ("Route28_Link", 2, 21)
            require((x, y, 1, ids["HorizonM92_Trail_" + side]) in signs and grid_tile(grid, (x, y))[0] == 0x403
                    and any((x, y+1) in matrix[True, i] for i in range(len(warps))),
                    f"{name}: inaccessible trail sign")
        for i,warp in enumerate(warps):
            source=grid_tile(grid,warp[:2])
            require(not source[0]&0xC00 or source[1] in (0x60,0x69),
                    f"{name}:{i} is blocked by an unopened wall or door")
            target=warp[5]*256+warp[4]
            require(target in headers,f"{name}:{i} dangles to map {target:#x}")
            target_name=by_id[target]
            target_objects,target_warps,*_=maps.rows(target_name)
            require(warp[3]<len(target_warps),f"{name}:{i} dangles to warp {warp[3]}")
            back=target_warps[warp[3]]
            require(back[5]*256+back[4]==maps.ids[name],f"{name}:{i} has no bidirectional return")
            # Native door animation exits one tile south of its target.
            tile=grid_tile(maps.grid(target),back[:2])
            landing=(back[0],back[1]+1) if tile[1] in (0x60,0x69) else back[:2]
            cell=grid_tile(maps.grid(target),landing)
            require(cell and not cell[0]&0xC00,f"{name}:{i} lands in a wall")
            require(landing not in set().union(*(object_cells(o) for o in target_objects)),f"{name}:{i} lands on an actor")
            entrances+=1
            pairs+=sum(row[:2] in matrix[True,i] for row in warps)
        if name in expected:
            # Compare every source with and without added civilian/trainer
            # footprints; pickups and native field obstacles retain their roles.
            fixed={o[0]:object_cells(o) for o in objects if o[-1] or o[-2] in
                   (ids["EventScript_StrengthBoulder"],ids["EventScript_RockSmash"])}
            baseline=directed_map(grid,warps,fixed,clearable,boulders)
            for key,reached in matrix.items():
                require(all(row[:2] not in baseline[key] or row[:2] in reached for row in warps),
                        f"{name}: an added actor obstructs entrance {key[1]}")
            reached=set().union(*(matrix[True,i] for i in range(len(warps))))
            for o in objects:
                p=o[2:4]
                if p == (-128, -128) and o[-1] in projection.get("johto_items", {}).get("retired", ()):
                    require(not any(o[6:-1]), "Retired pickup remains interactive")
                    continue
                if name == map_id("GoldenrodCity_UndergroundStorage") and o[0] == 4:
                    require(p == (-128, -128) and not any(o[6:]), "Eddie's retired storage slot")
                    continue
                approaches=set(neighbors(p))
                # Nurses and shopkeepers can speak across a native counter.
                approaches|={q for q in ( (p[0],p[1]+2),(p[0],p[1]-2),(p[0]+2,p[1]),(p[0]-2,p[1]))
                             if grid_tile(grid,((q[0]+p[0])//2,(q[1]+p[1])//2))[1]==0x80}
                require(approaches&reached,f"{name}: no directed approach to object {o[0]} at {p}")
                require(o[-2] and maps.rom[o[-2]-ROM_START]!=ids["SCR_OP_END"],f"{name}: placeholder object script")
                if o[-2]==ids["EventScript_RockSmash"]:
                    require(o[-1] in world["flag_ids"],f"{name}: smashable rock has no persistent removal flag")
    require(maps.rows(map_id("MtSilver_3F"))[1][0][5]*256+
            maps.rows(map_id("MtSilver_3F"))[1][0][4]==ids["MAP_JOHTO_MT_SILVER_SUMMIT"],"Summit climb lost Red")
    # A real D022 face separates both 3F entrances until Rock Climb is granted.
    silver=maps.rows(map_id("MtSilver_3F"))[1]
    matrix=matrices[map_id("MtSilver_3F")]
    require(silver[0][:2] not in matrix[False,1] and silver[0][:2] in matrix[True,1],
            "Mt. Silver no longer requires and supports D022 Rock Climb")
    wild={}
    for i in range(1500):
        group,number,*areas=read(maps.rom,"<BB2x20I",ids["gWildMonHeaders"]+84*i)
        if group==number==255:
            break
        wild[group*256+number]=areas
    for name in world["wild_maps"]:
        areas=wild.get(maps.ids[name])
        require(areas and all(areas[t*5] for t in range(4)),f"{name}: missing time-of-day land encounters")
        for j,pointer in enumerate(areas):
            if not pointer:
                continue
            rate,mons=read(maps.rom,"<B3xI",pointer)
            count={0: 12, 3: 10}.get(j%5, 5)
            slots=[read(maps.rom,"<BBH",mons+4*k) for k in range(count)]
            require(rate and all(1<=lo<=hi<=100 and 1<=sp<=493 for lo,hi,sp in slots),f"{name}: non Gen 1–4 encounter")
            if name==map_id("RuinsOfAlph_B1F"):
                require({sp for _,_,sp in slots}=={ids["SPECIES_UNOWN"]},"Ruins chamber lost its dedicated Unown table")
    add(checks,"All M9.2 linked maps, warps, directed entrances, parties, flags, wild tables and dialogue",
        maps=len(expected),touched=len(world["touched"]),entrances=entrances,directed_pairs=pairs,
        linked_maps=len(headers),flag_collisions=0,pickups=len(world["pickups"]),trainers=len(world["trainers"]),
        max_line_px=maximum,max_obj_palettes=max(world["obj_palettes"].values()),wild_maps=len(world["wild_maps"]))


def game_graph(game,maps,name):
    objects,warps,coords,*_=maps.rows(name)
    grid=maps.grid(maps.ids[name]); w,h=grid[:2]
    occupied={p for o in objects if not o[-1] or not event_flag(game,o[-1])
              for p in [(game.object_tile(o[0]) if game.map_is(name) else None) or o[2:4]]}
    occupied-={game.tile()} if game.map_is(name) else set()
    terrain=SimpleNamespace(tiles={(x,y):grid_tile(grid,(x,y)) for y in range(h) for x in range(w)},
                            warp_points={r[:2] for r in warps})
    return DungeonGraph(terrain,occupied,True),warps


def journey(game,maps,destination,*,point=None,visited=None):
    """Choose portals with actual directed controller paths, including native wings."""
    names={map_id(n) for n in (*MAPS,*TOUCHED)}
    names.add("MAP_JOHTO_SLOWPOKE_WELL_ENTRANCE")
    lookup={maps.ids[n]:n for n in names}
    source=lookup[game.map_id]
    start=(source,game.tile())
    queue=deque([(start,[])])
    seen={start}
    graphs={}
    while queue:
        (name,position),route=queue.popleft()
        if name not in graphs:
            graphs[name]=game_graph(game,maps,name)
        graph,warps=graphs[name]
        reached=graph.reached(position)
        if name==destination and (point is None or point in reached):
            for current,index,target in route:
                walk_portal(game,maps,current,target,point=maps.rows(current)[1][index][:2],surf=True)
                if visited is not None: visited.add(target)
            if point is not None: travel(game,maps,goal=point,surf=True)
            return
        for i,row in enumerate(warps):
            target=lookup.get(row[5]*256+row[4])
            if target and row[:2] in reached:
                arrival=maps.rows(target)[1][row[3]][:2]
                tile=grid_tile(maps.grid(maps.ids[target]),arrival)
                if tile[1] in (0x60,0x69):arrival=arrival[0],arrival[1]+1
                state=(target,arrival)
                if state not in seen:
                    seen.add(state); queue.append((state,route+[(name,i,target)]))
    # A native field obstacle can divide a wing until it is actually removed.
    # Only act on a rock with a reachable approach, then re-plan from the
    # resulting engine state. Its unique flag keeps all map views consistent.
    graph,warps=game_graph(game,maps,source)
    reached=graph.reached(game.tile())
    rocks=[o for o in maps.rows(source)[0] if o[-2]==game.symbols["EventScript_RockSmash"] and o[-1]
           and any((o[2]+dx,o[3]+dy) in reached for dx,dy in ((1,0),(-1,0),(0,1),(0,-1)))
           and not event_flag(game,o[-1])]
    if rocks:
        rock=min(rocks,key=lambda o:abs(o[2]-game.tile()[0])+abs(o[3]-game.tile()[1]))
        travel(game,maps,adjacent=rock[2:4],surf=True)
        game.gba.press(1); game.yes("native M9.2 Rock Smash",advance=True)
        game.settle("finish native M9.2 Rock Smash",3600)
        require(event_flag(game,rock[-1]) and game.object_tile(rock[0]) is None,
                "M9.2 rock was not persistently removed")
        if hasattr(game,"_m92_actions"):game._m92_actions.add("rock_smash")
        if hasattr(game,"_m92_capture"):game._m92_capture(f"m92-rock-smash-{game.map_id:04x}-{rock[0]}")
        return journey(game,maps,destination,point=point,visited=visited)
    raise ValueError(f"No directed M9.2 controller route {start} -> {destination} {point}")


def underground_services(game, shot, maps, out, checks):
    from gba_m2b_verify import SECURE_OFFSET, unpack_mon
    from gba_m5_verify import add
    from gba_m8_verify import picture, capture_pages

    ids = game.symbols
    def budget(amount):
        block1, block2 = game.blocks()
        key = game.gba.read32(game.gba.core, block2 + 0x44)
        game.write(block1 + 0x490, struct.pack("<I", key ^ amount))
    def friendship():
        _, _, data, growth, *_ = unpack_mon(game.party())
        return data[growth + 9]  # PokemonSubstruct0.friendship / MON_DATA_FRIENDSHIP.

    budget(10000)
    travel(game, maps, adjacent=(6, 24), surf=True)
    before, money = game.item_count(ids["POCKET_ITEMS"], ids["ITEM_ENERGY_POWDER"]), game.money()
    game.gba.press(1)
    game.wait(lambda: game.task("Task_ShopMenu") is not None, "Underground herb shop options", 1800)
    game.gba.step(30)
    picture(shot, out, "m92-herb-shop-open")
    game.gba.press(1)
    game.wait(lambda: game.task("Task_BuyMenu") is not None, "Underground bitter herb stock", 2400)
    game.gba.step(45)
    require(read(maps.rom, "<5H", ids["HorizonM92_Herbs_Stock"]) == tuple(
        ids["ITEM_"+name] for name in ("ENERGY_POWDER", "ENERGY_ROOT", "HEAL_POWDER", "REVIVAL_HERB", "NONE")),
        "Herb seller lost its authentic Johto stock")
    picture(shot, out, "m92-herb-shop-stock")
    game.gba.press(1)
    game.wait(lambda: game.task("Task_BuyHowManyDialogueHandleInput") is not None, "Herb quantity", 1800, 1)
    game.gba.press(1)
    game.wait(lambda: game.item_count(ids["POCKET_ITEMS"], ids["ITEM_ENERGY_POWDER"]) == before+1,
              "Buy an Energy Powder", 1800, 1)
    game.wait(lambda: game.task("Task_BuyMenu") is not None, "Return to herbs", 1800, 1)
    require(game.money() == money-500, "Energy Powder purchase did not charge its native price")
    picture(shot, out, "m92-herb-shop-purchased")
    game.wait(lambda: game.task("Task_ShopMenu") is not None, "Leave herb list", 2400, 2)
    game.wait(lambda: game.message_is("HorizonM92_Herbs_Close"), "Herb seller farewell", 2400, 2)
    capture_pages(game, shot, out, "m92-herb-shop-close", "HorizonM92_Herbs_Close")
    game.settle("Leave herb seller", 1800)
    add(checks, "Live Underground herb purchase adds Energy Powder to Bag and spends exactly 500", item_before=before,
        item_after=before+1, money_before=money, money_after=money-500)

    # Seed a non-max friendship fixture before the interaction; all effects and
    # payment below are performed by the NPC's actual controller-driven script.
    mon = bytearray(game.party())
    pid, ot, data, growth, *_ = unpack_mon(mon)
    data[growth+9] = 70
    struct.pack_into("<H", mon, 28, sum(struct.unpack("<24H", data)) & 0xFFFF)
    struct.pack_into("<12I", mon, SECURE_OFFSET, *(word ^ pid ^ ot for word in struct.unpack("<12I", data)))
    game.write(ids["gParties"], mon)
    travel(game, maps, adjacent=(6, 20), surf=True)
    before, money = friendship(), game.money()
    game.gba.press(1)
    game.wait(lambda: game.message_is("HorizonM92_Groomer_Offer"), "Grooming offer", 1800)
    capture_pages(game, shot, out, "m92-groomer-offer", "HorizonM92_Groomer_Offer")
    game.yes("Accept 300 grooming", advance=True)
    game.wait(lambda: game.message_is("HorizonM92_Groomer_Done"), "Grooming success", 1800, 1)
    require(game.money() == money-300 and friendship() == min(255, before+10),
            "Groomer did not charge exactly 300 and increase lead friendship")
    capture_pages(game, shot, out, "m92-groomer-done", "HorizonM92_Groomer_Done")
    game.settle("Grooming farewell", 1800)
    add(checks, "Live Underground grooming charges exactly 300 and increases MON_DATA_FRIENDSHIP", money_before=money,
        money_after=game.money(), friendship_before=before, friendship_after=friendship())
    budget(200)
    before = friendship()
    game.gba.press(1)
    game.yes("Attempt grooming with insufficient money", advance=True)
    game.wait(lambda: game.message_is("HorizonM92_Groomer_Poor"), "Grooming insufficient funds", 1800, 1)
    capture_pages(game, shot, out, "m92-groomer-insufficient-money", "HorizonM92_Groomer_Poor")
    game.settle("Grooming refusal", 1800)
    require(game.money() == 200 and friendship() == before, "Refused grooming changed money or friendship")
    add(checks, "Live grooming insufficient-funds refusal preserves money and friendship")
    budget(10000)


def play_m92(rom,ids,maps,world,out,checks):
    from gba_m2b_verify import unpack_mon
    from gba_m5_verify import WorldMapGame, add, pokenav_header_parts, verify_regional_art
    from gba_m8_verify import picture, capture_pages, no_fade
    from gba_m86_verify import cartridge
    from gba_m56_playtest import _read_flag,_set_hzsv_badges,_set_hzsv_field_actions,_set_hzsv_story_flag

    ids = dict(ids)
    for callback in ("GetRegionMapCallback", "GetMenuHandlerCallback"):
        ids[callback] &= ~1  # WorldMapGame compares normalized Thumb function pointers.
    with cartridge(rom,ids,out,"m92-world",WorldMapGame) as (game,shot,_):
        setup_career(game); stage_badges(game,high=True)
        _set_hzsv_badges(game,(255,)*4); _set_hzsv_field_actions(game,(1<<11)-1)
        _set_hzsv_story_flag(game,0,212)  # Established Indigo Hall victory; keep the real Silver gate.
        import json
        from gba_m56_playtest import read_rom_map_header_meta
        from gba_m9_verify import patrol_cells
        projection = json.loads(rom.with_name("receipt.json").read_text())["conversion"]["m5_world"]
        regional = projection["regional_maps"]["johto"]
        game.patrols = patrol_cells(projection.get("johto_parity", {}).get("actors", []))
        game.run_fixture(struct.pack("<BH", ids["SCR_OP_SETFLAG"], 0x862))  # Established PokéNav ownership.
        game.warp("MAP_JOHTO_NEW_BARK_TOWN", 20, 12)
        game.open_pokenav_map()
        full_header = tuple(part.tobytes() for part in pokenav_header_parts(shot()))
        game.close_pokenav_map()
        checked_maps = {}
        def check_pokenav(name):
            if name in checked_maps or name not in world["maps"]:
                return
            section = read_rom_map_header_meta(maps.rom, maps.groups, maps.ids[name])["mapsec"]
            expected = read(maps.rom, "<2B", ids["gRegionMapEntries"] + section*8)
            game.open_pokenav_map()
            require(not game.gba.read(game.read("sRegionMap") + 0x78, 1)[0], "M9.2 PokéNav must start at FULL VIEW")
            require(game.regional_cursor_cell() == expected != (0, 0), f"{name}: PokéNav lost its Johto cursor")
            require(tuple(part.tobytes() for part in pokenav_header_parts(shot())) == full_header,
                    f"{name}: PokéNav header is not JOHTO MAP FULL VIEW")
            art_checks = []
            verify_regional_art(game, "johto", regional, art_checks, "M9.2 PokéNav")
            checked_maps[name] = list(expected)
            if name in (map_id("DarkCave_SouthSide"), map_id("RuinsOfAlph_Outside")):
                picture(shot, out, "m92-pokenav-" + ("dark-cave" if "DARK_CAVE" in name else "ruins-of-alph"))
            game.close_pokenav_map()
        game._m92_actions=set()
        game._m92_capture=lambda slug:picture(shot,out,slug)
        visited=set()
        def start(name,point):
            graph,warps=game_graph(game,maps,name)
            grid=maps.grid(maps.ids[name])
            regional={maps.ids[map_id(n)] for n in (*MAPS,*TOUCHED)}
            entrances={r[:2] for r in warps if r[5]*256+r[4] in regional}
            entrances=entrances or {r[:2] for r in warps}
            candidates={p for p,(block,beh) in graph.tiles.items() if not block&0xC00 and block>>12 in (0,3)
                        and p not in entrances and beh in (0,2,3,8,0x21)}
            candidates={p for p in candidates if graph.reached(p)&entrances}
            require(candidates,f"No safe controller fixture on {name}")
            stand=min(candidates,key=lambda p:(abs(p[0]-point[0])+abs(p[1]-point[1]),p))
            game.warp(name,*stand); visited.add(name)
        def visit(name,slug=None,point=None):
            journey(game,maps,map_id(name),point=point,visited=visited)
            game.wait(lambda:game.field_control() and no_fade(game),"M9.2 map capture fade",1200)
            picture(shot,out,slug or "m92-"+name.lower().replace("_","-"))
            check_pokenav(map_id(name))
        start(map_id("Route31"),(42,8))
        # Isolate controller traversal from ordinary sight encounters. Keep Kiyo fresh.
        from gba_m84_verify import clear_ordinary
        clear_ordinary(game)
        for n in ("DarkCave_SouthSide","DarkCave_NorthSide","Route45","DarkCave_NorthSide","DarkCave_SouthSide",
                  "Route46","DarkCave_SouthSide","Route31"):
            visit(n)
            if n=="DarkCave_NorthSide" and not _read_flag(game,world["gifts"]["BlackGlasses"]["flag_id"]):
                gift=world["gifts"]["BlackGlasses"]
                travel(game,maps,adjacent=(gift["x"],gift["y"]),surf=True)
                capture_pages(game,shot,out,"m92-black-glasses",gift["script"]+"_Intro",key=1)
                game.wait(lambda:_read_flag(game,gift["flag_id"]),"BlackGlasses delivered",3600,1)
                game.settle("BlackGlasses gift",3000)
        add(checks,"Live Dark Cave Route 31, both floors, Route 45 and Route 46 controller traversal")
        start(map_id("Route42"),(12,12))
        for n in ("MtMortar_1F","MtMortar_1F_North","MtMortar_B1F"):
            visit(n)
        kiyo=world["gifts"]["Tyrogue"]
        journey(game,maps,kiyo["map"],point=(39,9),visited=visited)
        travel(game,maps,adjacent=(kiyo["x"],kiyo["y"]),surf=True)
        party=game.gba.read(ids["gParties"],600)
        count=game.read("gPartiesCount",8)
        pc=game.read("gPokemonStoragePtr")+4
        storage=game.gba.read(pc,80*420)
        mon=game.party()
        game.write(ids["gParties"],mon*6); game.write(ids["gPartiesCount"],b"\x06")
        game.write(pc,mon[:80]*420)
        picture(shot,out,"m92-kiyo-before")
        game.gba.press(1)
        game.wait(lambda:game.callback("CB2_InitBattle"),"Kiyo native trainer battle",3000,1)
        game.wait(lambda:game.read("gBattle_BG0_Y",16)==160,"Kiyo action menu",4800,1)
        enemy=game.party(0,enemy=True)
        require(unpack_mon(enemy)[5]==ids["SPECIES_HITMONLEE"] and enemy[84]>50,
                "Kiyo's live team lost its authored species or T-scaled level")
        picture(shot,out,"m92-kiyo-battle")
        game.wait(lambda:game.message_is("HorizonM92_Kiyo_FullText"),"Kiyo full-party/full-PC refusal",18000,1)
        # Battle return deliberately relocates the native save/storage blocks.
        pc=game.read("gPokemonStoragePtr")+4
        require(not _read_flag(game,kiyo["flag_id"]),"Failed Tyrogue delivery consumed its receipt")
        filled=mon[:80]*420
        current=game.gba.read(pc,len(filled))
        differences=[i for i,(a,b) in enumerate(zip(filled,current)) if a!=b]
        require(not differences,f"Failed Tyrogue delivery changed storage at {differences[:20]}")
        capture_pages(game,shot,out,"m92-tyrogue-full-pc-retry","HorizonM92_Kiyo_FullText")
        game.settle("Kiyo full PC refusal",3000)
        game.write(pc,bytes(80))
        game.gba.press(1)
        game.wait(lambda:_read_flag(game,kiyo["flag_id"]),"Tyrogue successful delivery",12000,1)
        game.settle("Kiyo gift dialogue",3000)
        gift_mon=game.gba.read(pc,80)
        require(unpack_mon(gift_mon+bytes(20))[5]==ids["SPECIES_TYROGUE"],"Tyrogue was not safely delivered to the PC")
        before=game.gba.read(pc,80*420)
        game.gba.press(1); game.settle("Kiyo post-gift dialogue",3000)
        require(game.gba.read(pc,80*420)==before,"Kiyo duplicated the Tyrogue gift")
        game.write(ids["gParties"],party); game.write(ids["gPartiesCount"],bytes([count]))
        game.write(pc,storage); game.write(pc,gift_mon)
        picture(shot,out,"m92-kiyo-tyrogue")
        visit("MtMortar_2F")
        add(checks,"Live Mt. Mortar, Kiyo battle, full-party/full-PC refusal, PC-safe Tyrogue retry and no duplicate gift")
        start(map_id("SlowpokeWell_B1F"),(16,17)); visit("SlowpokeWell_B2F")
        travel(game,maps,goal=(16,19),surf=True); game.face_for_step(16); game.gba.press(1)
        op,strength_flag=read(maps.rom,"<BH",ids["EventScript_ActivateStrength"])
        require(op==ids["SCR_OP_SETFLAG"],"Native Strength activation script changed")
        game.wait(lambda:game.field_control() and _read_flag(game,strength_flag),
                  "D022 Strength in the lower well",3600,1)
        game.gba.step(30,16)
        game.wait(lambda:game.field_control() and game.field_state()["settled"],"push well boulder sideways",1200)
        require(game.object_tile(1)==(18,19),"Strength did not clear the well's Surf passage")
        picture(shot,out,"m92-well-strength-passage")
        gift=world["gifts"]["KingsRock"]
        travel(game,maps,adjacent=(gift["x"],gift["y"]),surf=True)
        capture_pages(game,shot,out,"m92-kings-rock",gift["script"]+"_Intro",key=1)
        game.wait(lambda:_read_flag(game,gift["flag_id"]),"King's Rock delivered",3600,1)
        game.settle("King's Rock gift",3000)
        add(checks,"Live Slowpoke Well lower stair, Surf and persistent King's Rock gift")
        start(map_id("UnionCave_1F"),(7,46))
        visit("UnionCave_B1F"); visit("UnionCave_B2F")
        entry=world["lapras"]
        for slug,outcome in (("ko",WON),("flee",RAN),("catch",CAUGHT)):
            travel(game,maps,adjacent=LAPRAS.position,surf=True)
            encounter(game,shot,out,LAPRAS,entry,"m92-lapras-"+slug,65,finish=outcome)
            visit("UnionCave_B1F","m92-lapras-"+slug+"-left")
            visit("UnionCave_B2F","m92-lapras-"+slug+"-reentry")
            travel(game,maps,adjacent=LAPRAS.position,surf=True)
            require(bool(game.object_tile(entry["local_id"]))==(outcome!=CAUGHT),"Lapras re-entry state changed")
            picture(shot,out,"m92-lapras-"+slug+("-retired" if outcome==CAUGHT else "-respawn"))
        add(checks,"Live static Lapras Model B cap 65, KO/flee re-entry respawn and native catch")
        start("MAP_KANTO_ROUTE28_LINK",(2,22))
        visit("MtSilver_Outside"); visit("MtSilver_PokemonCenter")
        game.write(ids["gParties"]+86,b"\x01\x00")
        travel(game,maps,goal=(7,4),surf=True); game.face_for_step(64)
        capture_pages(game,shot,out,"m92-silver-nurse","gText_WouldYouLikeToRestYourPkmn",key=1)
        game.settle("Mt. Silver nurse healing",8000)
        require(game.party()[86:88]==game.party()[88:90],"Mt. Silver nurse did not restore HP")
        travel(game,maps,goal=(11,2),surf=True); game.face_for_step(64); game.gba.press(1)
        game.wait(lambda:game.task("Task_HandleMultichoiceInput") is not None or game.task("Task_PCMainMenu") is not None,
                  "Mt. Silver native PC menu",2400,1)
        game.gba.step(20)  # Draw the native choice window before its capture.
        picture(shot,out,"m92-silver-pc")
        game.wait(game.field_control,"close Mt. Silver PC",2400,2)
        visit("MtSilver_1F_WaterfallRoom")
        for n in ("MtSilver_1F_ItemRoom","MtSilver_1F_MoltresRoom","MtSilver_MountainSide","MtSilver_2F","MtSilver_Snow","MtSilver_3F","MtSilverSummit"):
            visit(n)
        travel(game,maps,adjacent=(10,6),surf=True)
        game.visible_actor(1,(10,6)); picture(shot,out,"m92-silver-red-reachable")
        visit("MtSilver_3F","m92-summit-south-exit")
        require({"surf","waterfall","rock_climb"}<=game._m92_actions,
                f"Live cave traversal missed native D022 actions: {game._m92_actions}")
        add(checks,"Live Route 28, Mt. Silver Center, all cave floors, D022 Rock Climb and Red's summit")
        start(map_id("GoldenrodCity"),(38,35))
        for n in ("GoldenrodCity_BikeShop","GoldenrodCity_UndergroundEntrance","GoldenrodCity_UndergroundTunnel",
                  "GoldenrodCity_UndergroundSwitches","GoldenrodCity_UndergroundStorage"):
            visit(n)
            if n=="GoldenrodCity_BikeShop":
                travel(game,maps,adjacent=(6,4),surf=True)
                for bike in ("MACH_BIKE","ACRO_BIKE","MACH_BIKE"):
                    game.gba.press(1); game.settle("Goldenrod bike exchange",3600)
                    require(game.item_count(ids["POCKET_KEY_ITEMS"],ids["ITEM_"+bike])==1,"Bike exchange failed")
                picture(shot,out,"m92-goldenrod-bike-exchange")
            if n=="GoldenrodCity_UndergroundTunnel":
                underground_services(game, shot, maps, out, checks)
                journey(game,maps,map_id("GoldenrodCity_UndergroundEntrance"),point=(5,6),visited=visited)
                walk_portal(game,maps,map_id("GoldenrodCity_UndergroundEntrance"),map_id("GoldenrodCity"),point=(5,7),surf=True)
                journey(game,maps,map_id("GoldenrodCity_UndergroundEntrance"),point=(22,6),visited=visited)
                picture(shot,out,"m92-underground-both-entrances")
                journey(game,maps,map_id("GoldenrodCity_UndergroundTunnel"),visited=visited)
        add(checks,"Live Goldenrod Bike Shop and both underground entrance wings through storage")
        start(map_id("Route32"),(10,10))
        for n in ("Gate_RuinsOfAlph_Route32","RuinsOfAlph_Outside","RuinsOfAlph_Lab","RuinsOfAlph_B1F",
                  "Gate_RuinsOfAlph_Route36","Route36","RuinsOfAlph_Outside","UnionCave_B1F"):
            visit(n)
            if n=="RuinsOfAlph_B1F":
                travel(game,maps,goal=(13,2),surf=True); game.face_for_step(64)
                capture_pages(game,shot,out,"m92-alph-inscription","HorizonM92_AncientWall_Text",key=1)
                game.settle("ancient inscription",1800)
                game.run_fixture(struct.pack("<BHH",ids["SCR_OP_SETVAR"],0x4021,0))
                for step in range(160):
                    game.gba.press(16 if step%2==0 else 32,18)
                    if not game.field_control():
                        break
                game.wait(lambda:game.callback("CB2_InitBattle"),"native Unown chamber encounter",1800,1)
                game.wait(lambda:game.read("gBattle_BG0_Y",16)==160,"Unown battle menu",4800,1)
                unown={value for name,value in ids.items() if name=="SPECIES_UNOWN" or name.startswith("SPECIES_UNOWN_")}
                require(unpack_mon(game.party(0,enemy=True))[5] in unown,"Alph generated a non-Unown encounter")
                picture(shot,out,"m92-alph-unown-battle")
                from gba_m9_verify import escape_or_catch
                escape_or_catch(game,RAN)
                game.settle("Unown chamber battle return",8000)
        require(set(world["maps"])<=visited,"Live traversal missed an M9.2 map")
        require(set(checked_maps) == set(world["maps"]), "Live PokéNav checks missed an M9.2 map")
        add(checks, "Live JOHTO MAP FULL VIEW header, Johto VRAM and valid cursors from all 27 new maps", maps=checked_maps)
        add(checks,"Live Ruins of Alph Route 32/36 gates, Lab, Unown chamber and Union Cave link",visited=sorted(visited))
