HorizonM23_DenEntry::
	setflag FLAG_TEMP_2
	setflag FLAG_TEMP_3
	specialvar VAR_RESULT, HorizonM5_DenReady
	goto_if_eq VAR_RESULT, FALSE, HorizonM23_Done
	clearflag FLAG_TEMP_2
	return

HorizonM23_LeagueEntry::
	setflag FLAG_TEMP_2
	setvar VAR_0x8004, HORIZON_MYTHICAL_DRAGONS_DEN_TAG
	specialvar VAR_RESULT, HorizonM5_GetMythicalFlag
	goto_if_eq VAR_RESULT, FALSE, HorizonM23_Done
	clearflag FLAG_TEMP_2
HorizonM23_Done:
	return

HorizonM23_Silver::
	lockall
	faceplayer
	specialvar VAR_RESULT, HorizonM5_DenReady
	goto_if_eq VAR_RESULT, FALSE, HorizonM23_End
say Training SILVER: Again, Weavile! This time, watch my hand... Huh? You saw that?
say Training2 SILVER: We came here to train. He keeps looking back at me. Am I giving the wrong order?
	closemessage
	clearflag FLAG_TEMP_3
	addobject @Lance
	addobject @Clair
	applymovement @Lance, HorizonM23_Enter
	applymovement @Clair, HorizonM23_Enter
	waitmovement 0
	turnobject @Silver, DIR_SOUTH
say Lance LANCE: Perhaps he's waiting for you to look back. Shall we find out?
say Clair CLAIR: Lance! You promised me a battle. Fine, I'll take both of them with you!
ask Tag SILVER: You and me against those two? Heh. Pick three Pokémon and leave the rest to us. Ready?
	goto_if_eq VAR_RESULT, NO, HorizonM23_Leave
	setvar VAR_0x8004, PARTY_SIZE
	specialvar VAR_RESULT, CountPartyAliveNonEggMons_IgnoreVar0x8004Slot
	goto_if_lt VAR_RESULT, 3, HorizonM23_TooFew
	closemessage
	special SavePlayerParty
	fadescreen FADE_TO_BLACK
	special ChooseHalfPartyForBattle
	goto_if_eq VAR_RESULT, FALSE, HorizonM23_Cancel
	multi_2_vs_2 TRAINER_LANCE_DRAGONS_DEN, HorizonM23_LanceLossText, TRAINER_CLAIR_DRAGONS_DEN, HorizonM23_ClairLossText, PARTNER_SILVER
	specialvar VAR_RESULT, GetBattleOutcome
	goto_if_ne VAR_RESULT, B_OUTCOME_WON, HorizonM23_Loss
say Trust LANCE: Did you see it? Even with a dragon bearing down on him, Weavile looked back at you.
say Trust2 SILVER: I did. He knew I'd be there. All this time I kept asking him to trust me... I had to trust him, too.
say Trust3 SILVER: Thanks, partner. Both of you. Come find us at the Indigo Plateau. Next time, all six of us will be waiting!
	setvar VAR_0x8004, HORIZON_MYTHICAL_DRAGONS_DEN_TAG
	special HorizonM5_SetMythicalFlag
	setflag FLAG_TEMP_2
	removeobject @Silver
	goto HorizonM23_Leave
HorizonM23_Cancel:
	special LoadPlayerParty
	goto HorizonM23_Leave
HorizonM23_TooFew:
say Three SILVER: Bring three Pokémon fit to battle. I'll wait.
	goto HorizonM23_Leave
HorizonM23_Loss:
	special HealPlayerParty
say Try SILVER: Easy, Weavile. Take a breath. We'll try again when you're ready.
HorizonM23_Leave:
	closemessage
	setflag FLAG_TEMP_3
	removeobject @Lance
	removeobject @Clair
	goto HorizonM23_End
HorizonM23_Enter:
	walk_up
	walk_up
	step_end
text LanceLoss LANCE: What a team!
text ClairLoss CLAIR: Even my Kingdra couldn't split you two up!

HorizonM23_Rematch::
	lockall
	faceplayer
ask Rematch SILVER: Crobat heard you coming before I did. Look at him! He's just itching to fly. How about a battle?
	goto_if_eq VAR_RESULT, NO, HorizonM23_End
	trainerbattle_no_intro TRAINER_SILVER_INDIGO_REMATCH, HorizonM23_RematchLossText
say After SILVER: We lost. Funny... I used to hate saying that. Now I can tell them how proud I am. Come back anytime!
	goto HorizonM23_End
text RematchLoss SILVER: Everyone gave it all they had. Even me.

HorizonM23_Shrine::
	setvar VAR_0x8004, HORIZON_MYTHICAL_GIOVANNI_TIME_TRAVEL
	specialvar VAR_RESULT, HorizonM5_GetMythicalFlag
	goto_if_eq VAR_RESULT, TRUE, HorizonM23_Pichu
	setvar VAR_0x8004, SPECIES_CELEBI
	specialvar VAR_RESULT, HorizonM5_HasEventMon
	goto_if_eq VAR_RESULT, TRUE, HorizonM23_Travel
	setvar VAR_0x8004, HORIZON_MYTHICAL_SPIKY_EARED_PICHU
	specialvar VAR_RESULT, HorizonM5_GetMythicalFlag
	goto_if_eq VAR_RESULT, TRUE, HorizonM23_TimeHint
	setvar VAR_0x8004, SPECIES_PICHU
	specialvar VAR_RESULT, HorizonM5_HasEventMon
	goto_if_eq VAR_RESULT, TRUE, HorizonM23_Claim
	setvar VAR_0x8004, HORIZON_MYTHICAL_CELEBI
	specialvar VAR_RESULT, HorizonM5_GetMythicalFlag
	goto_if_eq VAR_RESULT, FALSE, HorizonM186_CelebiCall
	lockall
say Hint Tiny footprints circle the shrine. Bring a Pichu to meet their owner, or let Celebi lead you through time.
	goto HorizonM23_End

HorizonM23_TimeHint:
	setvar VAR_0x8004, HORIZON_MYTHICAL_CELEBI
	specialvar VAR_RESULT, HorizonM5_GetMythicalFlag
	goto_if_eq VAR_RESULT, FALSE, HorizonM186_CelebiCall
	lockall
say TimeHint Bring Celebi to the shrine. It can take you back in time!
	goto HorizonM23_End

HorizonM23_Pichu:
	setvar VAR_0x8004, HORIZON_MYTHICAL_SPIKY_EARED_PICHU
	specialvar VAR_RESULT, HorizonM5_GetMythicalFlag
	goto_if_eq VAR_RESULT, TRUE, HorizonM186_CelebiCall
HorizonM23_Claim:
	lockall
	playmoncry SPECIES_PICHU_SPIKY_EARED, CRY_MODE_NORMAL
say Rustle A tiny ear pokes out of the leaves. Three little spikes! A Pichu from another time jumps into your arms.
	showmonpic SPECIES_PICHU_SPIKY_EARED, 10, 3
say Mouse She holds out a Zap Plate. It looks like she wants to come with you!
	hidemonpic
	setvar VAR_0x8004, SPECIES_PICHU_SPIKY_EARED
	specialvar VAR_RESULT, HorizonM5_GiveEventMon
	goto_if_eq VAR_RESULT, MON_CANT_GIVE, HorizonM23_Full
	copyvar VAR_0x8005, VAR_RESULT
	playfanfare MUS_OBTAIN_ITEM
say Received You received Spiky-eared Pichu!
	waitfanfare
	goto_if_eq VAR_0x8005, MON_GIVEN_TO_PC, HorizonM23_Box
	goto HorizonM23_End

HorizonM23_Travel:
	lockall
ask Time Celebi tugs at your sleeve. The shadow of the shrine runs backward. Follow Celebi?
	goto_if_eq VAR_RESULT, NO, HorizonM23_End
	closemessage
	playse SE_SHINY
	setvar VAR_0x800B, 0x2323
	warpwhitefade MAP_JOHTO_TOHJO_FALLS, 255, 46, 20
	waitstate
	end

HorizonM23_FallsEntry::
	setflag FLAG_TEMP_2
	setflag FLAG_TEMP_3
	return

HorizonM23_Arrival::
	map_script_2 VAR_0x800B, 0x2323, HorizonM23_Past
	.2byte 0

HorizonM23_Past::
	lockall
	setvar VAR_0x800B, 0
	turnobject LOCALID_PLAYER, DIR_NORTH
	clearflag FLAG_TEMP_2
	clearflag FLAG_TEMP_3
	addobject @Father
	addobject @Son
	turnobject @Father, DIR_WEST
say Past Three years ago... A boy's voice cuts through the roar of the falls.
say Young SILVER: Dad! You told me nobody could beat Team Rocket. One kid beats you and you run away?
say PastFather GIOVANNI: Red defeated me. I disbanded Team Rocket. I must go alone until I have the strength to lead again.
say Anger SILVER: You promised we'd be together! If trusting someone makes you this weak... I'll get strong all by myself!
	closemessage
	playse SE_SHINY
	fadescreen FADE_TO_WHITE
	setflag FLAG_TEMP_3
	removeobject @Son
	turnobject @Father, DIR_SOUTH
	playbgm MUS_HORIZON_ROCKET_TAKEOVER, FALSE
	fadescreen FADE_FROM_WHITE
say Broadcast Time rushes forward. A radio crackles in the cave. Goldenrod's Radio Tower is under siege!
say PastRadio ARCHER: Giovanni! Can you hear us? Your team has taken the tower. We're waiting for your orders!
say PastChallenge GIOVANNI: They still need me. Step aside... Those eyes! Red looked at me just like that. I won't be stopped twice!
	setvar VAR_LAST_TALKED, @Father
	trainerbattle_earlyrival TRAINER_GIOVANNI_TOHJO, RIVAL_BATTLE_HEAL_AFTER, HorizonM23_PastDefeatText, HorizonM23_PastVictoryText
	specialvar VAR_RESULT, GetBattleOutcome
	goto_if_ne VAR_RESULT, B_OUTCOME_WON, HorizonM23_Return
say PastFarewell GIOVANNI: Twice now, a child has shown me what I lack. Archer, forgive me. Team Rocket will have to live without me. For good.
	closemessage
	applymovement @Father, HorizonM23_Enter
	waitmovement 0
	setflag FLAG_TEMP_2
	removeobject @Father
say Silence The radio goes quiet. Somewhere far away, a boy is still training alone.
	setvar VAR_0x8004, HORIZON_MYTHICAL_GIOVANNI_TIME_TRAVEL
	special HorizonM5_SetMythicalFlag
HorizonM23_Return:
	closemessage
	playse SE_SHINY
	warpwhitefade MAP_JOHTO_ILEX_FOREST, 255, 32, 37
	waitstate
	end
text PastDefeat GIOVANNI: That same resolve... How could I have missed it?
text PastVictory GIOVANNI: Out of my way! They're calling me!
HorizonM23_Father::
HorizonM23_Son::
HorizonM23_Clair::
HorizonM23_Lance::
	end

Johto_SinjohRuins_Exterior_MapScripts::
	.byte 0
Johto_SinjohRuins_MystriStage_MapScripts::
	.byte 0
HorizonM23_Researcher::
	setvar VAR_0x8004, SPECIES_ARCEUS
	specialvar VAR_RESULT, HorizonM5_HasEventMon
	goto_if_eq VAR_RESULT, FALSE, HorizonM92_Researcher
	lockall
	faceplayer
ask Trip The Unown are moving! Your Arceus has opened the passage north. Shall we visit the Sinjoh Ruins?
	goto_if_eq VAR_RESULT, NO, HorizonM23_End
	warpwhitefade MAP_JOHTO_SINJOH_RUINS_EXTERIOR, 255, 14, 22
	waitstate
	end
HorizonM23_Guide::
	lockall
	faceplayer
ask Guide The Mystri Stage is in the temple up the slope. Shall I take you back to the Ruins of Alph?
	goto_if_eq VAR_RESULT, NO, HorizonM23_End
	warpwhitefade MAP_JOHTO_RUINS_OF_ALPH_OUTSIDE, 255, 36, 17
	waitstate
	end
HorizonM23_Cynthia::
	lockall
	faceplayer
	setvar VAR_0x8004, HORIZON_MYTHICAL_SINJOH_CREATION
	specialvar VAR_RESULT, HorizonM5_GetMythicalFlag
	goto_if_eq VAR_RESULT, TRUE, HorizonM23_Farewell
	setvar VAR_0x8004, SPECIES_ARCEUS
	specialvar VAR_RESULT, HorizonM5_HasEventMon
	goto_if_eq VAR_RESULT, FALSE, HorizonM23_Need
say Bond CYNTHIA: People from the Ruins of Alph met travelers from Sinnoh's Spear Pillar here. They built this stage together.
say ThreeSeals CYNTHIA: Time, space and the world on the other side. Arceus can give life to just one. Which life will you guide?
	dynmultichoice 15, 1, FALSE, 3, 0, DYN_MULTICHOICE_CB_NONE, HorizonM23_DialgaText, HorizonM23_PalkiaText, HorizonM23_GiratinaText
	goto_if_eq VAR_RESULT, 0, HorizonM23_Dialga
	goto_if_eq VAR_RESULT, 1, HorizonM23_Palkia
	goto_if_eq VAR_RESULT, 2, HorizonM23_Giratina
	goto HorizonM23_End
HorizonM23_Dialga:
	setvar VAR_0x8004, SPECIES_DIALGA
	goto HorizonM23_Create
HorizonM23_Palkia:
	setvar VAR_0x8004, SPECIES_PALKIA
	goto HorizonM23_Create
HorizonM23_Giratina:
	setvar VAR_0x8004, SPECIES_GIRATINA
HorizonM23_Create:
	bufferspeciesname STR_VAR_1, VAR_0x8004
ask Confirm CYNTHIA: Will you welcome {STR_VAR_1} into this world?
	goto_if_eq VAR_RESULT, NO, HorizonM23_End
	closemessage
	playmoncry SPECIES_ARCEUS, CRY_MODE_NORMAL
	fadescreen FADE_TO_WHITE
	delay 40
	playse SE_SHINY
	fadescreen FADE_FROM_WHITE
	specialvar VAR_RESULT, HorizonM5_GiveEventMon
	goto_if_eq VAR_RESULT, MON_CANT_GIVE, HorizonM23_Full
	copyvar VAR_0x8005, VAR_RESULT
	bufferspeciesname STR_VAR_1, VAR_0x8004
	playfanfare MUS_OBTAIN_ITEM
say Born A tiny heartbeat... You received {STR_VAR_1} at Lv. 1 with its very own Orb!
	waitfanfare
	goto_if_ne VAR_0x8005, MON_GIVEN_TO_PC, HorizonM23_Farewell
	call HorizonM23_Pc
HorizonM23_Farewell:
say Farewell CYNTHIA: I came here to study the beginning of the universe. I never thought I'd see the beginning of a friendship.
	goto HorizonM23_End
HorizonM23_Need:
say Need CYNTHIA: Bring Arceus here. I think it remembers this place.
	goto HorizonM23_End
HorizonM23_Full:
say Full Your party and PC Boxes are full. Make room and come back.
	goto HorizonM23_End
HorizonM23_Box:
	call HorizonM23_Pc
	goto HorizonM23_End
HorizonM23_Pc:
say Box Your party was full. Your new Pokémon was sent to your PC.
	return
HorizonM23_End:
	releaseall
	end
text Dialga Dialga
text Palkia Palkia
text Giratina Giratina
