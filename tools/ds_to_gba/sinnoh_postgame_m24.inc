HorizonM24_FightEntry::
	setflag FLAG_TEMP_2
	setvar VAR_0x8004, HORIZON_MYTHICAL_FIGHT_AREA_TAG
	specialvar VAR_RESULT, HorizonM5_GetMythicalFlag
	goto_if_eq VAR_RESULT, TRUE, HorizonM24_Done
	clearflag FLAG_TEMP_2
	return

HorizonM24_SurvivalEntry::
	setflag FLAG_TEMP_2
	setvar VAR_0x8004, HORIZON_MYTHICAL_FIGHT_AREA_TAG
	specialvar VAR_RESULT, HorizonM5_GetMythicalFlag
	goto_if_eq VAR_RESULT, FALSE, HorizonM24_Done
	clearflag FLAG_TEMP_2
HorizonM24_Done:
	return

HorizonM24_Flint::
	msgbox HorizonM24_FireText, MSGBOX_NPC
	end
HorizonM24_Volkner::
	msgbox HorizonM24_SparkText, MSGBOX_NPC
	end
HorizonM24_Barry::
	lockall
	faceplayer
say Late BARRY: Thud! Hey, what took you so long? I found us two opponents while you were getting off the boat!
say Fire FLINT: Two Champions in the making? Volkner, I think we just found a way to heat up your day!
say Spark VOLKNER: You did all the talking, Flint. Let's see if you can keep up with me.
ask Tag BARRY: You and me against those two! Pick three Pokémon. Ready?
	goto_if_eq VAR_RESULT, NO, HorizonM24_End
	call HorizonM24_Select
	goto_if_eq VAR_RESULT, FALSE, HorizonM24_End
	setvar VAR_LAST_TALKED, @Barry
	multi_2_vs_2 TRAINER_FLINT_FIGHT_AREA, HorizonM24_FlintLossText, TRAINER_VOLKNER_FIGHT_AREA, HorizonM24_VolknerLossText, PARTNER_BARRY_POSTGAME
	specialvar VAR_RESULT, GetBattleOutcome
	goto_if_ne VAR_RESULT, B_OUTCOME_WON, HorizonM24_Loss
	setvar VAR_0x8004, HORIZON_MYTHICAL_FIGHT_AREA_TAG
	special HorizonM5_SetMythicalFlag
say Cheers FLINT: Ha! You two had us beat the moment you started covering for each other!
say Grin VOLKNER: Now that was a battle! You even got Flint to stand still for a second.
say Challenge BARRY: Next time, it's you against me! I'll be training in the Survival Area. Bring all six!
	closemessage
	setflag FLAG_TEMP_2
	removeobject @Flint
	removeobject @Volkner
	removeobject @Barry
	goto HorizonM24_End
text FlintLoss FLINT: You burned right through us!
text VolknerLoss VOLKNER: What a pair!

HorizonM24_Select:
	setvar VAR_0x8004, PARTY_SIZE
	specialvar VAR_RESULT, CountPartyAliveNonEggMons_IgnoreVar0x8004Slot
	goto_if_lt VAR_RESULT, 3, HorizonM24_TooFew
	closemessage
	special HealPlayerParty
	special SavePlayerParty
	fadescreen FADE_TO_BLACK
	special ChooseHalfPartyForBattle
	goto_if_eq VAR_RESULT, TRUE, HorizonM24_Done
	special LoadPlayerParty
	setvar VAR_RESULT, FALSE
	return
HorizonM24_TooFew:
say Three You need three Pokémon fit to battle.
	setvar VAR_RESULT, FALSE
	return
HorizonM24_Loss:
	special HealPlayerParty
say Retry Your team is back on its feet. Give it another go when you're ready!
	goto HorizonM24_End

HorizonM24_Rematch::
	lockall
	faceplayer
	playbgm MUS_HORIZON_ENCOUNTER_BARRY, FALSE
ask Rematch BARRY: I did a hundred laps around town! Well, ninety-nine. Want to battle before my last lap?
	goto_if_eq VAR_RESULT, NO, HorizonM24_Quiet
	setvar VAR_LAST_TALKED, @Rematch
	trainerbattle_no_intro TRAINER_BARRY_SURVIVAL_REMATCH, HorizonM24_BarryLossText
say Lap BARRY: I'll run that last lap with my Pokémon. Race you back here for another battle!
HorizonM24_Quiet:
	fadedefaultbgm
	goto HorizonM24_End
text BarryLoss BARRY: Whoa! Even my last one?

HorizonM24_ChamberEntry::
	setflag FLAG_TEMP_3
	setflag FLAG_TEMP_2
	setvar VAR_0x8004, HORIZON_MYTHICAL_STARK_EPILOGUE
	specialvar VAR_RESULT, HorizonM5_GetMythicalFlag
	goto_if_eq VAR_RESULT, TRUE, HorizonM94_Heatran_OnEntry
	clearflag FLAG_TEMP_2
	setflag FLAG_HORIZON_M94_HIDE_HEATRAN
	return

HorizonM24_Mars::
	msgbox HorizonM24_MarsText, MSGBOX_NPC
	end
HorizonM24_Jupiter::
	msgbox HorizonM24_JupiterText, MSGBOX_NPC
	end
HorizonM24_Charon::
	msgbox HorizonM24_SchemeText, MSGBOX_NPC
	end
HorizonM24_Stark::
	lockall
	faceplayer
say Scheme CHARON: The threat of an eruption should fetch a handsome price. Now, find me that Magma Stone!
say Mars MARS: Cyrus wanted a new world. Now we're digging around in a cave for money?
say Jupiter JUPITER: Hold it, Mars. We've got company. I owe this kid a battle!
ask Stark BUCK: I'll take the hits! Can you get past those two with me?
	goto_if_eq VAR_RESULT, NO, HorizonM24_End
	call HorizonM24_Select
	goto_if_eq VAR_RESULT, FALSE, HorizonM24_End
	setvar VAR_LAST_TALKED, @Buck
	multi_2_vs_2 TRAINER_MARS_STARK, HorizonM24_MarsLossText, TRAINER_JUPITER_STARK, HorizonM24_JupiterLossText, PARTNER_BUCK_STARK
	specialvar VAR_RESULT, GetBattleOutcome
	goto_if_ne VAR_RESULT, B_OUTCOME_WON, HorizonM24_Loss
say Quit MARS: That's it! I quit! I'm going to look for Cyrus myself.
say Disband JUPITER: I'm through, too. Team Galactic is finished, Charon. Dig up your own fortune!
	closemessage
	removeobject @Mars
	removeobject @Jupiter
say Alone CHARON: Bah! Who needs them? The stone must be here somewhere...
	closemessage
	clearflag FLAG_TEMP_3
	addobject @Looker
	setvar VAR_LAST_TALKED, @Looker
	applymovement @Looker, HorizonM24_StepIn
	waitmovement @Looker
	turnobject @Charon, DIR_EAST
say Arrest LOOKER: In the name of the International Police, Charon, you are under arrest!
say Caught CHARON: You! How long have you been hiding back there?
say Escort LOOKER: Long enough! And now, if you please, we take a little walk.
	closemessage
	setvar VAR_LAST_TALKED, @Looker
	applymovement @Looker, HorizonM24_Lead
	waitmovement @Looker
	setvar VAR_LAST_TALKED, @Charon
	applymovement @Charon, HorizonM24_Follow
	waitmovement @Charon
	setflag FLAG_TEMP_3
	removeobject @Looker
	removeobject @Charon
	setvar VAR_0x8004, HORIZON_MYTHICAL_STARK_EPILOGUE
	special HorizonM5_SetMythicalFlag
	goto_if_set FLAG_HORIZON_M94_STONE, HorizonM24_Legacy
HorizonM24_Fresh:
	msgbox HorizonM94_StoneText, MSGBOX_DEFAULT
	setflag FLAG_HORIZON_M94_MET_BUCK
	setflag FLAG_HORIZON_M94_STONE
	goto HorizonM24_Depart
HorizonM24_Legacy:
say Safe BUCK: Thanks! Charon won't get his hands on the Magma Stone now.
	goto_if_unset FLAG_HORIZON_M94_RETURNED, HorizonM24_Grandpa
	goto_if_set FLAG_HORIZON_HEATRAN_CAUGHT, HorizonM24_QuietMountain
say Awake BUCK: Hear that rumbling? Heatran's still here!
	goto HorizonM24_Depart
HorizonM24_QuietMountain:
say QuietMountain BUCK: The mountain's quiet. I'm glad Heatran went with you!
	goto HorizonM24_Depart
HorizonM24_Grandpa:
say Grandpa BUCK: I've got to get back to Grandpa. Meet me at the Battleground in the Survival Area!
HorizonM24_Depart:
	closemessage
	setflag FLAG_TEMP_2
	removeobject @Buck
	call HorizonM94_Heatran_OnEntry
	goto_if_set FLAG_HORIZON_M94_HIDE_HEATRAN, HorizonM24_End
	addobject @Heatran
	goto HorizonM24_End
HorizonM24_Looker::
	end
HorizonM24_StepIn:
	walk_left
	step_end
HorizonM24_Lead:
	walk_right
	walk_down
	walk_down
	step_end
HorizonM24_Follow:
	walk_right
	walk_right
	walk_down
	step_end
text MarsLoss MARS: I can't win, can I?
text JupiterLoss JUPITER: Outdone again...

HorizonM24_Cheryl::
	lock
	faceplayer
ask Cheryl CHERYL: In Eterna Forest, I felt safe by your side. Could I try standing on the other side today?
	goto_if_eq VAR_RESULT, NO, HorizonM24_Leave
	setvar VAR_LAST_TALKED, @Cheryl
	trainerbattle_no_intro TRAINER_CHERYL_BATTLEGROUND, HorizonM24_CherylLossText
say Rest CHERYL: Even Blissey needs a little rest sometimes. Thank you!
	goto HorizonM24_Leave
text CherylLoss CHERYL: You wore us out!

HorizonM24_Riley::
	lock
	faceplayer
ask Riley RILEY: Lucario felt your aura before you opened the door. Shall we see what else it can sense?
	goto_if_eq VAR_RESULT, NO, HorizonM24_Leave
	setvar VAR_LAST_TALKED, @Riley
	trainerbattle_no_intro TRAINER_RILEY_BATTLEGROUND, HorizonM24_RileyLossText
say Aura RILEY: Your Pokémon knew what to do before you spoke. So that's what Lucario sensed.
	goto HorizonM24_Leave
text RileyLoss RILEY: Such clear focus!

HorizonM24_Mira::
	lock
	faceplayer
ask Mira MIRA: Mira taught her Pokémon some really big moves! Want to see?
	goto_if_eq VAR_RESULT, NO, HorizonM24_Leave
	setvar VAR_LAST_TALKED, @Mira
	trainerbattle_no_intro TRAINER_MIRA_BATTLEGROUND, HorizonM24_MiraLossText
say Learn MIRA: Mira wants to try that move you used! Which TM is it?
	goto HorizonM24_Leave
text MiraLoss MIRA: Even bigger moves!

HorizonM24_Marley::
	lock
	faceplayer
ask Marley MARLEY: ...Arcanine wants to race. I'd like to battle. Would you?
	goto_if_eq VAR_RESULT, NO, HorizonM24_Leave
	setvar VAR_LAST_TALKED, @Marley
	trainerbattle_no_intro TRAINER_MARLEY_BATTLEGROUND, HorizonM24_MarleyLossText
say Speed MARLEY: ...I think he liked that better than a race.
	goto HorizonM24_Leave
text MarleyLoss MARLEY: ...So fast.

HorizonM24_ClubBuck::
ask ClubBuck BUCK: My brother says the best defense is a good offense. Want to help me prove him wrong?
	goto_if_eq VAR_RESULT, NO, HorizonM24_Leave
	setvar VAR_LAST_TALKED, @ClubBuck
	trainerbattle_no_intro TRAINER_BUCK_BATTLEGROUND, HorizonM24_BuckLossText
say Defense BUCK: Don't tell Flint how that went! Give me another shot sometime.
HorizonM24_Leave:
	release
	end
text BuckLoss BUCK: You cracked my defense!
HorizonM24_End:
	releaseall
	end
