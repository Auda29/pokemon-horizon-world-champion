"""M4-only Galactic, lakes, Distortion and sequential League campaign.

Event identities, scripts, native checks and the evidence manifest share this
one table. Receipts stay in the reviewed regional ranges; keys are local
story receipts, so a key carried from another region cannot open an HQ door.
"""
import json
from dataclasses import replace
from . import pilot
from .sinnoh_gyms import Gyms, PREFIX
from .m3 import object_event

# label, header, preferred point, graphic, receipt, prerequisite, local badge,
# opponent A, opponent B, partner, dialogue. 255 denotes no prerequisite/badge.
EVENTS = (
 ('JubilifeTag','JUBILIFE_CITY',(30,9),'SCIENTIST_1',132,255,0,1936,1937,'ASSISTANT',r'ROWAN: Help my assistant!\nGALACTIC must leave these people.'),
 ('MeadowGrunt','FLOAROMA_MEADOW',(24,17),'MAGMA_MEMBER_M',133,132,255,1938,0,None,r'GALACTIC: This meadow is ours!'),
 ('WorksKey','FLOAROMA_MEADOW',(26,17),'MAGMA_MEMBER_M',134,133,255,1939,0,None,r'The other grunt has the WORKS KEY!'),
 ('WindworksMars','VALLEY_WINDWORKS_BUILDING',(10,5),'MAGMA_MEMBER_F',135,134,255,1922,0,None,r'MARS: Try to stop our energy plan!'),
 ('Cheryl','ETERNA_FOREST',(27,54),'WOMAN_1',136,135,255,0,0,None,r'CHERYL: Walk with me to ETERNA.\nI will keep your team healthy.'),
 ('EternaJupiter','TEAM_GALACTIC_ETERNA_BUILDING_4F',(10,5),'MAGMA_MEMBER_F',137,204,1,1924,0,None,r'JUPITER: You came for the owner\nof the BIKE SHOP?'),
 ('VeilstoneTag','VEILSTONE_CITY',(17,9),'WOMAN_1',138,137,3,1940,1941,'ASSISTANT',r'ASSISTANT: Help recover my POKEDEX!\nLOOKER is watching GALACTIC.'),
 ('MarshBomb','PASTORIA_CITY',(18,8),'MAGMA_MEMBER_M',139,138,4,0,0,None,r'GALACTIC: The bomb is ready!\nCatch me on ROUTE 213!'),
 ('Chase213','ROUTE_213',(59,14),'MAGMA_MEMBER_M',140,139,255,1942,0,None,r'GALACTIC: Stop following me\ntoward VALOR LAKEFRONT!'),
 ('SecretPotion','VALOR_LAKEFRONT',(48,28),'WOMAN_1',141,140,255,0,0,None,r'CYNTHIA: Take the SECRETPOTION\nto the PSYDUCK on ROUTE 210.'),
 ('Psyduck','ROUTE_210_SOUTH',(21,15),'PSYDUCK',142,141,255,0,0,None,r'The SECRETPOTION works!\nThe PSYDUCK move out of the way.'),
 ('OldCharm','ROUTE_210_SOUTH',(20,14),'WOMAN_1',143,142,255,0,0,None,r'CYNTHIA: Deliver this OLD CHARM\nto my grandmother in CELESTIC.'),
 ('CelesticGrunt','CELESTIC_TOWN',(15,11),'MAGMA_MEMBER_M',144,143,255,1943,0,None,r'GALACTIC: These ruins are useless!'),
 ('Mural','CELESTIC_TOWN_CAVE',(12,5),'EXPERT_F',146,144,255,0,0,None,r'ELDER: The OLD CHARM belongs here.\nLook at the three lights in the mural.'),
 ('CelesticCyrus','CELESTIC_TOWN_CAVE',(12,8),'MAN_2',145,146,255,1927,0,None,r'CYRUS: This world must change!'),
 ('Library','CANALAVE_LIBRARY_3F',(10,6),'SCIENTIST_1',147,145,5,0,0,None,r'ROWAN: An explosion at LAKE VALOR!\nBARRY, go north. We split up now!'),
 ('ValorSaturn','VALOR_CAVERN',(10,5),'MAN_2',148,147,255,1925,0,None,r'SATURN: The drained lake was\nonly the beginning of our plan!'),
 ('VerityMars','LAKE_VERITY',(45,44),'MAGMA_MEMBER_F',149,148,255,1923,0,None,r'MARS: ROWAN and the assistant\ncannot stop us here at VERITY!'),
 ('AcuityWitness','LAKE_ACUITY_LOW_WATER',(12,19),'MAGMA_MEMBER_F',150,149,6,0,0,None,r'JUPITER: BARRY already lost to me.\nOur prisoners are at VEILSTONE HQ!'),
 ('StorageKey','VEILSTONE_CITY_GALACTIC_WAREHOUSE',(9,7),'MAN_2',151,150,255,0,0,None,r'LOOKER: Take this STORAGE KEY.\nSearch the warehouse basement!'),
 ('GalacticKey','GALACTIC_HQ_B2F',(10,8),'ITEM_BALL',156,151,255,0,0,None,r'Found the GALACTIC KEY!\nIt opens the headquarters doors.'),
 ('Assembly','GALACTIC_HQ_HALL',(12,7),'MAN_2',201,156,255,0,0,None,r'LOOKER: CYRUS is giving a speech.\nFind him upstairs on the fourth floor.'),
 ('HQCyrus','GALACTIC_HQ_4F',(10,5),'MAN_2',157,201,255,1928,0,None,r'CYRUS: The RED CHAIN will create\na new universe at SPEAR PILLAR!'),
 ('HQSaturn','GALACTIC_HQ_CONTROL_ROOM',(10,5),'MAN_2',158,157,255,1926,0,None,r'SATURN: The lake trio are held\nin this control room!'),
 ('ReleaseTrio','GALACTIC_HQ_CONTROL_ROOM',(12,5),'SCIENTIST_1',159,158,255,0,0,None,r'UXIE, MESPRIT and AZELF are free!\nFollow them to SPEAR PILLAR.'),
 ('SummitGrunts','SPEAR_PILLAR',(15,20),'MAGMA_MEMBER_M',174,159,255,1944,1945,'BARRY',r'GALACTIC: You cannot pass us!'),
 ('SpearTag','SPEAR_PILLAR',(28,14),'MAGMA_MEMBER_F',175,174,255,1930,1931,'BARRY',r'BARRY: Together against MARS\nand JUPITER! We can do this!'),
 ('DistortionCyrus','DISTORTION_WORLD_B7F',(12,7),'MAN_2',195,194,255,1929,0,None,r'CYRUS: Even here, you oppose me?\nI will erase this imperfect world!'),
 ('DistortionCynthia','DISTORTION_WORLD_B7F',(15,6),'WOMAN_1',200,195,255,0,0,None,r'CYNTHIA: GIRATINA waits ahead.\nMeet it with the heart of a trainer.'),
 ('SpringCynthia','SENDOFF_SPRING',(31,30),'WOMAN_1',198,197,255,0,0,None,r'CYNTHIA: The worlds are safe.\nSPRING PATH is open. Tell ROWAN.'),
 ('RowanDebrief','SANDGEM_TOWN_POKEMON_RESEARCH_LAB',(6,4),'SCIENTIST_1',199,198,255,0,0,None,r'ROWAN: You resolved the crisis!\nThe road to SUNYSHORE is open.'),
)
FOLLOWUP = {
 'WorksKey':r'Received the WORKS KEY!\nThe WINDWORKS door is unlocked.',
 'WindworksMars':r'The scientist and his daughter\nare reunited! ROUTE 205 is safe.',
 'EternaJupiter':r'The BIKE SHOP owner is free!\nHe gives you a BICYCLE.',
 'VeilstoneTag':r'The POKEDEX is safe. LOOKER opens\nthe warehouse. The FLY guide is there.',
 'SpearTag':r'RED CHAINS bind DIALGA and PALKIA!\nGIRATINA pulls CYRUS into a rift.\pCYNTHIA: We must follow them!\nThe distorted summit portal is open.',
}
DW = ('DISTORTION_WORLD_1F', *(f'DISTORTION_WORLD_B{i}F' for i in range(1,8)), 'DISTORTION_WORLD_GIRATINA_ROOM')
LEAGUE = ('Aaron','Bertha','Flint','Lucian','Cynthia')


class Campaign(Gyms):
    def actor_near(self,header,label,point,gfx):
        m=self.by[header]
        if 'legacy_metadata' in m and not m.get('campaign_legacy'):
            m['objects']=list(m['legacy_metadata']['object_events'])+m['objects']
            m['campaign_legacy']=True
        super().actor_near(header,label,point,gfx)

    def install(self):
        self.distortion_rooms()
        for label,header,p,gfx,bit,prereq,badge,a,b,partner,text in EVENTS:
            if gfx=='PSYDUCK': gfx='SPECIES(PSYDUCK)'
            self.actor_near(header,label,p,gfx)
            mirror=0x4E9+sum(1 for actor in self.actors.values() if actor.get('map')==self.by[header]['id'] and 'receipt' in actor)
            self.by[header]['objects'][-1]['flag']=f'FLAG_HORIZON_SINNOH_MIRROR_{mirror:X}'
            self.actors[label].update(mirror=mirror,receipt=bit,prerequisite=prereq,badge=badge,opponents=[n for n in (a,b) if n],partner=partner)
            # Receipt commits after a win or scene; failed/cancelled battles do
            # not reach this command, and saved career wins repair interruption.
            script='\tlock\n\tfaceplayer\n'+self.call('StoryReady',bit)
            script+='\tgoto_if_eq VAR_RESULT, 0, HorizonSinnoh_StoryLocked\n'
            script+='\tgoto_if_eq VAR_RESULT, 2, HorizonSinnoh_StoryDone\n'
            script+=self.say(label+'Intro',text)
            if a:
                self.say(label+'Defeat',r'Your resolve is powerful!')
                if b:
                    script+=f'\tgoto_if_defeated {a}, {PREFIX}{label}CheckB\n\tgoto {PREFIX}{label}Battle\n{PREFIX}{label}CheckB:\n\tgoto_if_defeated {b}, {PREFIX}{label}Complete\n{PREFIX}{label}Battle:\n'
                else:script+=f'\tgoto_if_defeated {a}, {PREFIX}{label}Complete\n'
                if b:
                    script+=f'\tmulti_fixed_2_vs_2 {a}, {PREFIX}{label}DefeatText, {b}, {PREFIX}{label}DefeatText, PARTNER_HORIZON_{partner}\n'
                    script+='\tspecialvar VAR_RESULT, GetBattleOutcome\n\tgoto_if_ne VAR_RESULT, B_OUTCOME_WON, HorizonSinnoh_StoryBlackout\n'
                else: script+=f'\ttrainerbattle_no_intro {a}, {PREFIX}{label}DefeatText\n'
            script+=f'{PREFIX}{label}Complete:\n'+self.call('StoryComplete',bit)
            script+='\tgoto_if_eq VAR_RESULT, 0, HorizonSinnoh_StoryLocked\n'
            script+='\tgoto_if_eq VAR_RESULT, 3, HorizonSinnoh_StoryFull\n'
            if label in FOLLOWUP: script+=self.say(label+'Result',FOLLOWUP[label])
            if label in ('Cheryl','SpearTag'):script+='\tspecial HealPlayerParty\n'
            script+=('' if label=='Cheryl' else '\tremoveobject VAR_LAST_TALKED\n')+'\trelease\n\tend\n'
            self.emit(label,script)
        # Verity has two water-state maps. The same Mars identity and receipt
        # are used on both, never a second battle identity.
        original=self.actors['VerityMars']
        self.actor_near('LAKE_VERITY_LOW_WATER','VerityMarsLow',(45,44),'MAGMA_MEMBER_F')
        self.by['LAKE_VERITY_LOW_WATER']['objects'][-1].update(script=original['script'],flag='FLAG_HORIZON_SINNOH_MIRROR_4E9')
        for label,text in (
            ('StoryLocked',r'Finish the earlier local task first.'),
            ('StoryDone',r'Thank you! The next stage of your\nSINNOH journey is waiting.'),
            ('StoryFull',r'Make room in your BAG, then\nreturn for this gift.'),
        ): self.emit(label,self.say(label,text)+'\trelease\n\tend\n')
        self.emit('GateRefusal',self.say('GateRefusal',r'Check your local SINNOH BADGES\nand finish the current task first.').replace('MSGBOX_DEFAULT','MSGBOX_SIGN')+'\tend\n')
        self.emit('StoryBlackout','\tspecial SetCB2WhiteOut\n\twaitstate\n\tend\n')
        # NPCs establish the scenes without borrowing any DS event/hide flags.
        for header,label,p,gfx,text in (
            ('CANALAVE_LIBRARY_3F','LibraryBarry',(12,6),'RIVAL_BRENDAN_NORMAL',r'BARRY: I will check LAKE ACUITY!'),
            ('CANALAVE_LIBRARY_3F','LibraryAssistant',(8,6),'WOMAN_1',r'ASSISTANT: Meet us at LAKE VERITY.'),
            ('LAKE_ACUITY_LOW_WATER','AcuityBarry',(14,19),'RIVAL_BRENDAN_NORMAL',r'BARRY: JUPITER beat me.\nPlease free the lake POKEMON!'),
            ('VALLEY_WINDWORKS_BUILDING','WindworksFamily',(12,5),'LITTLE_GIRL',r'Dad can come home when MARS leaves!'),
            ('SPEAR_PILLAR','SpearBarry',(29,14),'RIVAL_BRENDAN_NORMAL',r'BARRY: I have your back!'),
            ('SPEAR_PILLAR_DISTORTED','SpearCynthia',(28,17),'WOMAN_1',r'CYNTHIA: Follow the gravity nodes\ninto the DISTORTION WORLD.'),
        ):
            self.actor_near(header,label,p,gfx);self.emit(label,self.say(label,text)+'\tend\n')
        for header,label,p,species,text in (
            ('SPEAR_PILLAR','BoundDialga',(28,12),'DIALGA',r'DIALGA is held by a RED CHAIN!'),
            ('SPEAR_PILLAR','BoundPalkia',(35,12),'PALKIA',r'PALKIA is held by a RED CHAIN!'),
            ('SPEAR_PILLAR_DISTORTED','GiratinaIntervention',(31,19),'GIRATINA_ORIGIN',r'GIRATINA tore open the rift\nand carried CYRUS into its world.'),
            ('DISTORTION_WORLD_1F','GravityCynthia',(16,17),'MESPRIT',r'The lake trio guide you.\nPaired blue nodes change gravity.'),
        ):
            self.actor_near(header,label,p,'SPECIES('+species+')');self.emit(label,self.say(label,text)+'\tend\n')
        self.league()
        self.emit('CampaignLoadScript','\tspecial HorizonSinnoh_CampaignLoad\n\tend\n')
        self.emit('CampaignEnterScript','\tspecial HorizonSinnoh_CampaignEnter\n\tend\n')
        self.emit('Giratina','\tlock\n\tfaceplayer\n'+self.call('GiratinaReady')
                  +'\tgoto_if_eq VAR_RESULT, FALSE, HorizonSinnoh_StoryLocked\n'
                  +self.say('Giratina',r'GIRATINA emerges in its ORIGIN FORM!')
                  +'\tsetwildbattle SPECIES_GIRATINA_ORIGIN, 47\n\tdowildbattle\n'
                  +'\tspecial HorizonSinnoh_GiratinaResult\n\trelease\n\tend\n')
        self.actor('DISTORTION_WORLD_GIRATINA_ROOM','Giratina',(12,10),'SPECIES(GIRATINA_ORIGIN)',flag='FLAG_HORIZON_SINNOH_MIRROR_4E8')
        # Ensure all changed warps trigger on standing native landings.
        for m in self.rooms:
            for w in m['warps']:
                point=w['x'],w['y'];self.cell(m,point,'node')
                m['art'][point]=replace(m['art'][point],behavior=0x61)
            m['source_floor']=tuple(not b&0xC00 for b in m['blocks'])
            m['art']={p:replace(r,preserve_palette_indices=False) for p,r in m['art'].items()}
        self.register()
        return self

    def distortion_rooms(self):
        # Keep the summit/spring reciprocal index, then replace the realm's
        # disconnected 3D surfaces with explicit paired 2D gravity nodes.
        summit=self.by['SPEAR_PILLAR_DISTORTED'];spring=self.by['SENDOFF_SPRING']
        outer=[]
        for m in (summit,spring):
            matches=[(i,w) for i,w in enumerate(m['warps']) if w['dest_map'] in {self.by[h]['id'] for h in DW}]
            if len(matches)!=1:raise ValueError('Distortion outer landing drift')
            outer.append(matches[0][0])
        for stage,header in enumerate(DW):
            m=self.by[header]
            m.update(width=25,height=25,raw=[0x8000]*625,blocks=[0x3400]*625,art={},footprints={},stamps=[],objects=[],bgs=[],campaign=stage,theme='Distortion')
            self.rooms.append(m)
            # Floating terraces separated by void, with narrow gravity bridges.
            for y in range(25):
                for x in range(25):
                    floor=3<=x<=21 and 4<=y<=21
                    self.cell(m,(x,y),'floor' if floor else 'wall',not floor)
                    if floor:m['raw'][y*25+x]=0
            # Separate floating terraces retain a connected route at each
            # gravity orientation. Native black cells are the surrounding void.
            for y in range(25):
                for x in range(25):
                    if not (3<=x<=21 and 4<=y<=21):m['art'][x,y]=self.art.black_request()
            if stage in (0,1,6,7):
                row={0:13,1:15,6:14,7:12}[stage]
                bridges={0:(8,16),1:(6,18),6:(10,14),7:(12,)}[stage]
                for x in range(3,22):
                    self.cell(m,(x,row),'bridge' if x in bridges else 'wall',x not in bridges)
                    if x not in bridges:m['art'][x,row]=self.art.black_request()
            # A native laboratory bank supplies the alien floor and warp nodes.
            for x,t in enumerate(('floor','wall','node','ball','water','bridge')):self.cell(m,(x,0),t,True)
            prev=self.by[DW[stage-1]] if stage else summit
            nxt=self.by[DW[stage+1]] if stage<8 else spring
            m['warps']=[dict(x=12,y=21,elevation=0,dest_map=prev['id'],dest_warp_id=1 if stage else outer[0]),
                        dict(x=12,y=4,elevation=0,dest_map=nxt['id'],dest_warp_id=0 if stage<8 else outer[1])]
            if stage==2:
                # Local waterfall/gravity ascent works independently of D022
                # Waterfall and the Beacon Badge. Both directions are paired.
                first=len(m['warps'])
                for i,p in enumerate(((8,16),(8,9))):m['warps'].append(dict(x=p[0],y=p[1],elevation=0,dest_map=m['id'],dest_warp_id=first+1-i))
                for y in range(10,16):self.cell(m,(8,y),'water',True)
                self.sign(m,(7,17),'GravityWaterfall')
            if 3<=stage<=5:
                i=stage-3;bit=192+i
                self.actor(header,'Boulder'+str(i),((8,12,16)[i],14),'PUSHABLE_BOULDER',flag=f'FLAG_HORIZON_SINNOH_MIRROR_{0x4E5+i:X}')
                self.cell(m,((6,12,18)[i],10),'water')
                self.sign(m,(5,19),'BoulderReset'+str(i));self.cell(m,(5,19),'node',True)
                self.emit('Boulder'+str(i),'\tlock\n'+self.call('DistortionPush',i)+'\tspecial DrawWholeMapView\n\trelease\n\tend\n')
                self.emit('BoulderReset'+str(i),'\tlock\n'+self.call('DistortionReset',i)+self.say('BoulderReset'+str(i),r'The misplaced boulder returns.\nAccepted lake-trio pits stay solved.')+'\tspecial DrawWholeMapView\n\trelease\n\tend\n')
                cue=('UXIE','MESPRIT','AZELF')[i]
                self.actor(header,'LakeCue'+str(i),(17,11),'SPECIES('+cue+')')
                self.emit('LakeCue'+str(i),self.say('LakeCue'+str(i),cue+r': Use STRENGTH to guide the\nboulder into the marked gravity pit.')+'\tend\n')
            if stage==6:
                for x in (6,12,18):self.cell(m,(x,10),'water')
        summit['warps'][outer[0]]['dest_warp_id']=0
        spring['warps'][outer[1]]['dest_warp_id']=1
        self.emit('GravityWaterfall',self.say('GravityWaterfall',r'Gravity carries this waterfall\nbetween paired blue platforms.')+'\tend\n')

    def cell(self,m,p,tile='floor',solid=False,elevation=3):
        if m.get('theme')=='Distortion':
            layout,n={'floor':('MOSSDEEP_CITY_GYM',0x203),'wall':('MOSSDEEP_CITY_GYM',0x206),'node':('MOSSDEEP_CITY_GYM',0x274),
                      'ball':('RUSTBORO_CITY',0x1EA),'water':('SOOTOPOLIS_CITY_GYM_1F',0x206),'bridge':('MOSSDEEP_CITY_GYM',0x254)}.get(tile,('MOSSDEEP_CITY_GYM',0x203))
            self.art.cell(m,p,layout,n,behavior=0,block=(elevation<<12)|(0x400 if solid else 0))
        else:super().cell(m,p,tile,solid,elevation)

    def league(self):
        for i,name in enumerate(LEAGUE):
            header='POKEMON_LEAGUE_'+('CHAMPION_ROOM' if i==4 else name.upper()+'_ROOM')
            self.actor_near(header,'League'+name,(7,5),'WOMAN_1' if name in ('Bertha','Cynthia') else 'MAN_2')
            intro = self.say('League'+name+'Intro',name.upper()+r': Welcome to the SINNOH LEAGUE!')
            if name == 'Cynthia':
                mark = len(self.scripts)
                regional = self.say('LeagueCynthiaRegionalChampion', r'CYNTHIA: A Regional Champion!\nShow me what Sinnoh taught you.')
                world = self.say('LeagueCynthiaWorldChampion', r'CYNTHIA: Welcome, World Champion.\nLet us see how far we have come.')
                self.scripts[mark:] = ['\t.ifdef HorizonM5Enabled\n' + '\n'.join(self.scripts[mark:]) + '\t.endif\n']
                intro = (
                    '\t.ifdef HorizonM5Enabled\n'
                    '\tspecialvar VAR_RESULT, HorizonM5_CareerTitleTier\n'
                    '\tgoto_if_eq VAR_RESULT, 1, HorizonSinnoh_LeagueCynthiaRegionalIntro\n'
                    '\tgoto_if_eq VAR_RESULT, 2, HorizonSinnoh_LeagueCynthiaWorldIntro\n'
                    '\t.endif\n'
                    + intro
                    + '\t.ifdef HorizonM5Enabled\n'
                    '\tgoto HorizonSinnoh_LeagueCynthiaBattle\n'
                    'HorizonSinnoh_LeagueCynthiaRegionalIntro:\n'
                    + regional
                    + '\tgoto HorizonSinnoh_LeagueCynthiaBattle\n'
                    'HorizonSinnoh_LeagueCynthiaWorldIntro:\n'
                    + world
                    + 'HorizonSinnoh_LeagueCynthiaBattle:\n'
                    '\t.endif\n'
                )
            self.emit('League'+name,'\tlock\n\tfaceplayer\n'+self.call('LeagueReady',i)
                      +'\tgoto_if_eq VAR_RESULT, FALSE, HorizonSinnoh_StoryLocked\n'
                      +intro
                      +f'\ttrainerbattle_no_intro {1912+i}, {PREFIX}League{name}DefeatText\n'
                      +self.call('LeagueWin',i)+self.say('League'+name+'Won',r'You won! Take the next lift.')+'\trelease\n\tend\n')
            self.say('League'+name+'Defeat',r'A magnificent battle!')
        self.actor_near('POKEMON_LEAGUE_NORTH_POKECENTER_1F','LeagueEntry',(7,2),'MAN_2')
        self.emit('LeagueEntry','\tlock\n\tfaceplayer\n'+self.call('LeagueBegin')
                  +'\tgoto_if_eq VAR_RESULT, FALSE, HorizonSinnoh_StoryLocked\n'
                  +self.say('LeagueEntry',r'Your eight local BADGES are checked.\nThe Elite Four challenge begins!')+'\trelease\n\tend\n')
        self.actor_near('POKEMON_LEAGUE_HALL_OF_FAME','HallOfFame',(7,3),'WOMAN_1')
        self.emit('HallOfFame','\tlock\n\tfaceplayer\n'+self.say('HallOfFame',r'CYNTHIA: SINNOH CHAMPION!\nLet us record your team in the Hall.')
                  +'\tspecialvar VAR_RESULT, HorizonSinnoh_CommitHall\n\tgoto_if_eq VAR_RESULT, FALSE, HorizonSinnoh_StoryLocked\n\twaitstate\n\tend\n')

    def register(self):
        rows=[]
        for label,header,p,gfx,bit,pre,badge,a,b,partner,text in EVENTS:
            rows.append(f'    {{0x{self.by[header]["packed"]:04X}, {bit}, {pre}, {badge}, {self.actors[label]["mirror"]}, {a}, {b}}},')
        (self.tree/'include/horizon_sinnoh_campaign_events.h').write_text('static const struct SinnohStoryEvent sSinnohStoryEvents[] = {\n'+'\n'.join(rows)+'\n};\n')
        p=self.tree/'include/constants/vars.h';body=p.read_text()
        import re
        body,n=re.subn(r'^#define VAR_UNUSED_0x40DC[^\n]*$','#define VAR_HORIZON_SINNOH_LEAGUE 0x40DC',body,flags=re.M)
        if n!=1:raise ValueError('Sinnoh League word occupied')
        p.write_text(body)
        # Native partner symbols, separate from normal opponent identities.
        p=self.tree/'include/constants/battle_partner.h';body=p.read_text().replace('#define PARTNER_COUNT 2','#define PARTNER_HORIZON_ASSISTANT 2\n#define PARTNER_HORIZON_BARRY 3\n#define PARTNER_HORIZON_CHERYL 4\n#define PARTNER_COUNT 5');p.write_text(body)
        parties=[]
        for label,species in (('ASSISTANT','Clefairy'),('BARRY','Staraptor'),('CHERYL','Chansey')):
            parties.append(f'\n=== PARTNER_HORIZON_{label} ===\nName: {label[:10]}\nClass: Rival\nPic: '+('May' if label!='BARRY' else 'Brendan')+'\nGender: '+('Female' if label!='BARRY' else 'Male')+f'\nMusic: Male\nAI: Basic Trainer\n\n{species}\nLevel: '+('45' if label=='BARRY' else '20')+'\n- Swift\n- Tackle\n')
        pilot.append(self.tree/'src/data/battle_partners.party','\n'.join(parties))
        grunts=[]
        for i in range(1936,1946):
            pilot.append(self.tree/'include/horizon_gba_trainer_ids.h',f'#define TRAINER_HORIZON_SINNOH_STORY_{i} {i}')
            grunts.append(f'\n=== TRAINER_HORIZON_SINNOH_STORY_{i} ===\nName: Galactic\nClass: Team Magma\nPic: Magma Grunt M\nGender: Male\nAI: Basic Trainer\n\nStunky\nLevel: 20\n\nZubat\nLevel: 20\n')
        for path in ('src/data/trainers.party','test/battle/trainer_control.party'):pilot.append(self.tree/path,'\n'.join(grunts))
        pilot.append(self.tree/'data/event_scripts.s','\t.include "data/scripts/horizon_sinnoh_campaign.inc"')
        (self.tree/'data/scripts/horizon_sinnoh_campaign.inc').write_text('\n'.join(self.scripts))
        specials=('StoryReady','StoryComplete','CampaignEnter','CampaignLoad','DistortionPush','DistortionReset','GiratinaReady','GiratinaResult','LeagueBegin','LeagueReady','LeagueWin','CommitHall')
        pilot.append(self.tree/'data/specials.inc','\n'.join('\tdef_special '+PREFIX+s for s in specials))
        # Reset only the current run on native blackout. All canonical career
        # records and the accepted Distortion deliveries remain untouched.
        p=self.tree/'src/field_control_avatar.c';body=p.read_text()
        body='#include \"horizon_gba_sinnoh_story.h\"\n'+body
        body=body.replace('bool8 TryStartStepBasedScript(struct MapPosition *position, u16 metatileBehavior, enum Direction direction)\n{','bool8 TryStartStepBasedScript(struct MapPosition *position, u16 metatileBehavior, enum Direction direction)\n{\n    HorizonSinnoh_ForestStep();')
        anchor='    if (HorizonWorld_GetRegionForMap(MAP_GROUP(currentMap), MAP_NUM(currentMap)) == HORIZON_REGION_HOENN)'
        if body.count(anchor)!=1:raise ValueError('Missing regional transition refusal hook')
        body=body.replace('#include \"global.h\"','#include \"global.h\"\nextern const u8 HorizonSinnoh_GateRefusal[];',1)
        body=body.replace(anchor,'    if (HorizonM4_IsSinnohMap(destination))\n        ScriptContext_SetupScript(HorizonSinnoh_GateRefusal);\n    else '+anchor.strip())
        p.write_text(body)
        # Origin is a property of the realm, not a held-item reward. Native
        # mon construction otherwise immediately applies the no-Orb reversion.
        p=self.tree/'src/pokemon.c';body=p.read_text()
        body='#include "horizon_gba_sinnoh_story.h"\n'+body
        anchor='enum Species GetFormChangeTargetSpecies_Internal(struct FormChangeContext ctx)\n{'
        if body.count(anchor)!=1:raise ValueError('Missing native Giratina form rule hook')
        body=body.replace(anchor,anchor+\
            '\n    if(ctx.method==FORM_CHANGE_ITEM_HOLD\n'\
            '     && (ctx.currentSpecies==SPECIES_GIRATINA_ALTERED || ctx.currentSpecies==SPECIES_GIRATINA_ORIGIN)\n'\
            '     && HorizonSinnoh_IsDistortionRealm()) return SPECIES_GIRATINA_ORIGIN;\n')
        p.write_text(body)
        p=self.tree/'src/overworld.c';body=p.read_text();body='#include "horizon_gba_sinnoh_story.h"\n'+body
        body=body.replace('void DoWhiteOut(void)\n{','void DoWhiteOut(void)\n{\n    HorizonSinnoh_Blackout();');p.write_text(body)

    def finish(self):
        rows=[]
        for m in self.rooms:
            # Prototype indices: floor,wall,node,ball,water,bridge.
            rows.append('    {0x%04X, {%s}},'%(m['packed'],','.join(str(m['blocks'][i]&1023) for i in range(6))))
        (self.tree/'include/horizon_sinnoh_distortion_tiles.h').write_text('static const struct SinnohDistortion sSinnohDistortion[] = {\n'+'\n'.join(rows)+'\n};\n')
        path=self.tree/'m4-sinnoh-campaign-registry.json';reg=json.loads(path.read_text())
        reg.update(status='full_campaign_implemented_pending_release',story_actors=self.actors,distortion_stages=[dict(map=m['id'],stage=m['campaign']) for m in self.rooms],league_word='0x40DC',pending=['campaign_release_verification'])
        pilot.write_json(path,reg)
        return dict(actors=self.actors,distortion_stages=reg['distortion_stages'],league=LEAGUE)


def install(tree,maps,art): return Campaign(tree,maps,art).install()


def register_keys(tree):
    """Append after Defog, preserving every item ID already stored in M4 saves."""
    keys=(('WORKS_KEY','Works Key',r'A key to the Valley\nWindworks building.'),
          ('SECRET_POTION','SecretPotion',r'A remedy for the\nPsyduck on Route 210.'),
          ('OLD_CHARM','Old Charm',r'A charm for the\nCelestic Town elder.'),
          ('STORAGE_KEY','Storage Key',r'Opens the Galactic\nwarehouse basement.'),
          ('GALACTIC_KEY','Galactic Key',r'Opens Team Galactic\nheadquarters doors.'))
    p=tree/'include/constants/items.h';body=p.read_text();anchor='    ITEMS_COUNT,'
    if body.count(anchor)!=1 or 'ITEM_HORIZON_DEFOG' not in body:raise ValueError('Sinnoh keys must append after retained Defog ID')
    p.write_text(body.replace(anchor,''.join('    ITEM_HORIZON_SINNOH_'+k+',\n' for k,_,_ in keys)+anchor))
    p=tree/'src/data/items.h';body=p.read_text();anchor='    [ITEM_MYSTERY_EGG] ='
    if body.count(anchor)!=1:raise ValueError('Missing native item append anchor')
    entries=''.join('    [ITEM_HORIZON_SINNOH_'+k+'] =\n    {\n'+f'        .name = ITEM_NAME("{name}"),\n        .description = COMPOUND_STRING("{desc}"),\n'+'''        .iconPic = gItemIcon_StorageKey,
        .iconPalette = gItemIconPalette_OldKey,
        .importance = 1,
        .pocket = POCKET_KEY_ITEMS,
        .type = ITEM_USE_BAG_MENU,
        .fieldUseFunc = ItemUseOutOfBattle_CannotUse,
    },
''' for k,name,desc in keys)
    p.write_text(body.replace(anchor,entries+anchor))
