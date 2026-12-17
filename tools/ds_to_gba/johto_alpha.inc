// Shared Johto field scripts. Map bindings and local IDs are emitted by the converter.

.macro johto_if_flag flag:req, destination:req
	setvar VAR_0x8004, \flag
	specialvar VAR_RESULT, HorizonM2b_GetStoryFlag
	goto_if_eq VAR_RESULT, TRUE, \destination
.endm

.macro johto_set_flag flag:req
	setvar VAR_0x8004, \flag
	special HorizonM2b_SetStoryFlag
.endm

HorizonM2b_Frontier::
	msgbox HorizonM2b_Text_Frontier, MSGBOX_SIGN
	end

HorizonM2b_Text_Frontier::
	.string "This area opens after the alpha.\n"
	.string "Return to the early routes.$"

HorizonM2b_NoStarter::
	msgbox HorizonM2b_Text_NoStarter, MSGBOX_SIGN
	end

HorizonM2b_Text_NoStarter:
	.string "Visit Professor Elm before heading\n"
	.string "out onto Route 29.$"

HorizonM2b_ReturnToElm::
	msgbox HorizonM2b_Text_ReturnToElm, MSGBOX_SIGN
	end

HorizonM2b_Text_ReturnToElm:
	.string "Elm is waiting for the Mystery Egg\n"
	.string "in New Bark Town.$"

HorizonM2b_AfterWhiteOutMomHeal::
	lockall
	textcolor NPC_TEXT_COLOR_FEMALE
	applymovement LOCALID_JOHTO_NEW_BARK_MOM, Common_Movement_WalkInPlaceFasterDown
	waitmovement 0
	msgbox gText_HadQuiteAnExperienceTakeRest
	call Common_EventScript_OutOfCenterPartyHeal
	msgbox gText_MomExplainHPGetPotions
	fadedefaultbgm
	releaseall
	end

HorizonM2b_Mom::
	.ifdef HorizonM3Enabled
	goto HorizonM3_Host
	.endif
	lock
	faceplayer
	msgbox HorizonM2b_Text_Mom, MSGBOX_DEFAULT
	special HealPlayerParty
	waitfanfare
	release
	end

HorizonM2b_Text_Mom:
	.string "Welcome home, {PLAYER}!\n"
	.string "Take a rest with your team.$"

HorizonM2b_Elm::
	lock
	faceplayer
	call HorizonM2b_PickupCall
	specialvar VAR_RESULT, HorizonM2b_CompletePrologue
	goto_if_eq VAR_RESULT, TRUE, HorizonM2b_ElmReturned
	johto_if_flag HORIZON_ENTRY_PROLOGUE, HorizonM2b_ElmViolet
	johto_if_flag HORIZON_ENTRY_STARTER, HorizonM2b_ElmErrand
	specialvar VAR_RESULT, HorizonM2b_GetStarterChoice
	goto_if_ne VAR_RESULT, 0, HorizonM2b_ElmDeliver
	message HorizonM2b_Text_Choose
	waitmessage
	multichoice 17, 2, MULTI_HORIZON_JOHTO_STARTERS, FALSE
	goto_if_eq VAR_RESULT, MULTI_B_PRESSED, HorizonM2b_Release
	addvar VAR_RESULT, 1
HorizonM2b_ElmDeliver:
	copyvar VAR_0x8004, VAR_RESULT
	specialvar VAR_RESULT, HorizonM2b_GiveStarter
	goto_if_eq VAR_RESULT, FALSE, HorizonM2b_ElmNoSpace
	msgbox HorizonM2b_Text_ReceivedStarter, MSGBOX_DEFAULT
HorizonM2b_ElmErrand:
	msgbox HorizonM2b_Text_Errand, MSGBOX_DEFAULT
	goto HorizonM2b_Release

HorizonM2b_ElmReturned:
	msgbox HorizonM2b_Text_ReturnedEgg, MSGBOX_DEFAULT
	goto HorizonM2b_Release

HorizonM2b_ElmViolet:
	.ifdef HorizonM5Enabled
	call HorizonM5_ProfessorGreeting
	.endif
	.ifdef HorizonM3Enabled
	call HorizonM3_OfferPass
	.endif
	msgbox HorizonM2b_Text_ElmViolet, MSGBOX_DEFAULT
	goto HorizonM2b_Release

HorizonM2b_ElmNoSpace:
	msgbox HorizonM2b_Text_NoPokemonSpace, MSGBOX_DEFAULT
	goto HorizonM2b_Release

HorizonM2b_Text_Choose:
	.string "I'm Elm. Which partner will you\n"
	.string "take on your first trip?$"

HorizonM2b_Text_ReceivedStarter:
	.string "You received your first Pokémon!$"

HorizonM2b_Text_Errand:
	.string "Mr. Pokémon found something on\n"
	.string "Route 30. Will you bring it here?$"

HorizonM2b_Text_ReturnedEgg:
	.string "I'll study this egg. A Pokédex, too?\n"
	.string "You have a good reason to travel.\p"
	.string "Try Sprout Tower in Violet City\n"
	.string "before taking on its Gym.$"

HorizonM2b_Text_ElmViolet:
	.string "The people at Sprout Tower have\n"
	.string "a lot to teach new Trainers.$"

HorizonM2b_Text_NoPokemonSpace:
	.string "Make room in your party or PC\n"
	.string "and come back for your partner.$"

HorizonM2b_Aide::
	lock
	faceplayer
	call HorizonM2b_PickupCall
	johto_if_flag HORIZON_ENTRY_STARTER, HorizonM2b_AideBalls
	msgbox HorizonM2b_Text_NoStarter, MSGBOX_DEFAULT
	goto HorizonM2b_Release

HorizonM2b_AideBalls:
	johto_if_flag HORIZON_M2B_FLAG_SUPPLIES_BALLS, HorizonM2b_AidePotions
	checkitemspace ITEM_POKE_BALL, 5
	goto_if_eq VAR_RESULT, FALSE, HorizonM2b_BagFull
	giveitem ITEM_POKE_BALL, 5
	goto_if_eq VAR_RESULT, FALSE, HorizonM2b_Release
	johto_set_flag HORIZON_M2B_FLAG_SUPPLIES_BALLS
HorizonM2b_AidePotions:
	johto_if_flag HORIZON_M2B_FLAG_SUPPLIES_POTIONS, HorizonM2b_AideDirections
	checkitemspace ITEM_POTION, 3
	goto_if_eq VAR_RESULT, FALSE, HorizonM2b_BagFull
	giveitem ITEM_POTION, 3
	goto_if_eq VAR_RESULT, FALSE, HorizonM2b_Release
	johto_set_flag HORIZON_M2B_FLAG_SUPPLIES_POTIONS
HorizonM2b_AideDirections:
	msgbox HorizonM2b_Text_Aide, MSGBOX_DEFAULT
	goto HorizonM2b_Release

HorizonM2b_Text_Aide:
	.string "Take the west road to Cherrygrove,\n"
	.string "then follow Route 30 north.$"

HorizonM2b_MrPokemon::
	lock
	faceplayer
	johto_if_flag HORIZON_M2B_FLAG_MYSTERY_EGG, HorizonM2b_MrPokemonOak
	johto_if_flag HORIZON_ENTRY_STARTER, HorizonM2b_MysteryEgg
	msgbox HorizonM2b_Text_NoStarter, MSGBOX_DEFAULT
	goto HorizonM2b_Release

HorizonM2b_MysteryEgg:
	specialvar VAR_RESULT, HorizonM2b_ReceiveMysteryEgg
	goto_if_eq VAR_RESULT, FALSE, HorizonM2b_BagFull
	msgbox HorizonM2b_Text_MysteryEgg, MSGBOX_DEFAULT
HorizonM2b_MrPokemonOak:
	call HorizonM2b_AwardPokedex
	goto HorizonM2b_Release

HorizonM2b_Oak::
	lock
	faceplayer
	call HorizonM2b_AwardPokedex
	goto HorizonM2b_Release

HorizonM2b_AwardPokedex:
	setvar VAR_0x8004, HORIZON_M2B_FLAG_MYSTERY_EGG
	specialvar VAR_RESULT, HorizonM2b_GetStoryFlag
	goto_if_eq VAR_RESULT, FALSE, HorizonM2b_OakWait
	goto_if_set FLAG_SYS_NATIONAL_DEX, HorizonM2b_OakReturn
	setflag FLAG_SYS_POKEDEX_GET
	special EnableNationalPokedex
	msgbox HorizonM2b_Text_Pokedex, MSGBOX_DEFAULT
	return

HorizonM2b_OakWait:
	msgbox HorizonM2b_Text_OakWait, MSGBOX_DEFAULT
	return

HorizonM2b_OakReturn:
	msgbox HorizonM2b_Text_OakReturn, MSGBOX_DEFAULT
	return

HorizonM2b_Text_MysteryEgg:
	.string "An unusual egg turned up here.\n"
	.string "Please carry it back to Elm.\p"
	.string "You received the Mystery Egg!$"

HorizonM2b_Text_Pokedex:
	.string "Oak: I'd like to see what you find\n"
	.string "when you start exploring Johto.\p"
	.string "You received the Pokédex!$"

HorizonM2b_Text_OakWait:
	.string "Oak: My friend has something to\n"
	.string "show you. Talk to him first.$"

HorizonM2b_Text_OakReturn:
	.string "Oak: The Pokédex records what you\n"
	.string "see and catch along your travels.$"

HorizonM2b_Silver::
	lockall
	msgbox HorizonM2b_Text_SilverChallenge, MSGBOX_DEFAULT
	trainerbattle_no_intro TRAINER_SILVER, HorizonM2b_Text_SilverDefeat
	msgbox HorizonM2b_Text_SilverAfter, MSGBOX_DEFAULT
	goto HorizonM2b_Release

HorizonM2b_Text_SilverChallenge:
	.string "Silver: Elm gave you a Pokémon?\n"
	.string "He didn't give me mine. Battle me.$"

HorizonM2b_Text_SilverDefeat:
	.string "How did I lose with this Pokémon?$"

HorizonM2b_Text_SilverAfter:
	.string "Silver: Next time I'll be ready.$"

HorizonM2b_BerryHouse::
	lock
	faceplayer
	johto_if_flag HORIZON_M2B_FLAG_BERRY, HorizonM2b_BerryAdvice
	giveitem ITEM_ORAN_BERRY
	goto_if_eq VAR_RESULT, FALSE, HorizonM2b_Release
	johto_set_flag HORIZON_M2B_FLAG_BERRY
HorizonM2b_BerryAdvice:
	msgbox HorizonM2b_Text_Berry, MSGBOX_DEFAULT
	goto HorizonM2b_Release

HorizonM2b_Text_Berry:
	.string "Give an Oran Berry to a Pokémon\n"
	.string "to hold. It'll eat it when hurt.$"

HorizonM2b_TowerSilver::
	lock
	faceplayer
	call HorizonM2b_TowerScene
	goto HorizonM2b_Release

HorizonM2b_TowerScene:
	setvar VAR_0x8004, HORIZON_M2B_FLAG_TOWER_SCENE
	specialvar VAR_RESULT, HorizonM2b_GetStoryFlag
	goto_if_eq VAR_RESULT, TRUE, HorizonM2b_Return
	msgbox HorizonM2b_Text_TowerSilver, MSGBOX_DEFAULT
	johto_set_flag HORIZON_M2B_FLAG_TOWER_SCENE
	return

HorizonM2b_Text_TowerSilver:
	.string "Silver: The Elder says a strong\n"
	.string "Trainer has to trust their team.\p"
	.string "I came to win. He can give you\n"
	.string "the lecture if you want it.$"

HorizonM2b_ElderLi::
	lock
	faceplayer
	call HorizonM2b_TowerScene
	goto_if_defeated TRAINER_HORIZON_ELDER_LI, HorizonM2b_ElderReward
	trainerbattle_no_intro TRAINER_HORIZON_ELDER_LI, HorizonM2b_Text_ElderDefeat
HorizonM2b_ElderReward:
	johto_if_flag HORIZON_M2B_FLAG_FLASH, HorizonM2b_ElderAdvice
	giveitem ITEM_HM_FLASH
	goto_if_eq VAR_RESULT, FALSE, HorizonM2b_Release
	johto_set_flag HORIZON_M2B_FLAG_FLASH
HorizonM2b_ElderAdvice:
	msgbox HorizonM2b_Text_ElderAdvice, MSGBOX_DEFAULT
	goto HorizonM2b_Release

HorizonM2b_Text_ElderDefeat:
	.string "You've learned to move together.$"

HorizonM2b_Text_ElderAdvice:
	.string "Flash lights dark rooms. Show\n"
	.string "Falkner what you learned here.$"

HorizonM2b_Falkner::
	lock
	faceplayer
	johto_if_flag HORIZON_M2B_FLAG_FLASH, HorizonM2b_FalknerChallenge
	msgbox HorizonM2b_Text_FalknerTower, MSGBOX_DEFAULT
	goto HorizonM2b_Release

HorizonM2b_FalknerChallenge:
	goto_if_defeated TRAINER_FALKNER, HorizonM2b_FalknerReward
	msgbox HorizonM2b_Text_FalknerChallenge, MSGBOX_DEFAULT
	trainerbattle_no_intro TRAINER_FALKNER, HorizonM2b_Text_FalknerDefeat
HorizonM2b_FalknerReward:
	specialvar VAR_RESULT, HorizonM2b_GrantZephyrBadge
	call_if_eq VAR_RESULT, TRUE, HorizonM2b_FalknerBadge
	johto_if_flag HORIZON_M2B_FLAG_TM51, HorizonM2b_FalknerRevisit
	giveitem ITEM_TM_ROOST
	goto_if_eq VAR_RESULT, FALSE, HorizonM2b_Release
	johto_set_flag HORIZON_M2B_FLAG_TM51
HorizonM2b_FalknerRevisit:
	msgbox HorizonM2b_Text_FalknerRoost, MSGBOX_DEFAULT
	goto HorizonM2b_Release

HorizonM2b_FalknerBadge:
	playfanfare MUS_OBTAIN_BADGE
	msgbox HorizonM2b_Text_ZephyrBadge, MSGBOX_DEFAULT
	waitfanfare
	return

HorizonM2b_Text_FalknerTower:
	.string "Meet the Elder at Sprout Tower.\n"
	.string "Then I'll take your challenge.$"

HorizonM2b_Text_FalknerChallenge:
	.string "Falkner: My team has been training\n"
	.string "in the wind above Violet City.$"

HorizonM2b_Text_FalknerDefeat:
	.string "Your team stood its ground.$"

HorizonM2b_Text_ZephyrBadge:
	.string "You earned the Zephyr Badge!$"

HorizonM2b_Text_FalknerRoost:
	.string "TM51 teaches Roost. A Flying-type\n"
	.string "can land to recover its strength.$"

HorizonM2b_VioletOnFrame::
	map_script_2 VAR_TEMP_0, 0, HorizonM2b_VioletArrival
	.2byte 0

HorizonM2b_VioletArrival::
	setvar VAR_TEMP_0, 1
	lockall
	call HorizonM2b_PickupCall
	call HorizonM2b_PostHandoff
	goto HorizonM2b_Release

HorizonM2b_PickupCall:
	specialvar VAR_RESULT, HorizonM2b_HasZephyrBadge
	goto_if_eq VAR_RESULT, FALSE, HorizonM2b_Return
	setvar VAR_0x8004, HORIZON_M2B_FLAG_TM51
	specialvar VAR_RESULT, HorizonM2b_GetStoryFlag
	goto_if_eq VAR_RESULT, FALSE, HorizonM2b_Return
	setvar VAR_0x8004, HORIZON_M2B_FLAG_PICKUP_CALL
	specialvar VAR_RESULT, HorizonM2b_GetStoryFlag
	goto_if_eq VAR_RESULT, TRUE, HorizonM2b_Return
	msgbox HorizonM2b_Text_PickupCall, MSGBOX_DEFAULT
	johto_set_flag HORIZON_M2B_FLAG_PICKUP_CALL
	return

HorizonM2b_Text_PickupCall::
	.string "Rrring!\n"
	.string "Elm: We learned more about the egg.\p"
	.string "My assistant is at Violet Poké Mart.\n"
	.string "Please meet him there.$"

HorizonM2b_Assistant::
	lock
	faceplayer
	johto_if_flag HORIZON_M2B_FLAG_TOGEPI_EGG, HorizonM2b_AssistantRevisit
	johto_if_flag HORIZON_M2B_FLAG_PICKUP_CALL, HorizonM2b_AssistantHandoff
	msgbox HorizonM2b_Text_AssistantWait, MSGBOX_DEFAULT
	goto HorizonM2b_Release

HorizonM2b_AssistantHandoff:
	specialvar VAR_RESULT, HorizonM2b_GiveTogepiEgg
	goto_if_eq VAR_RESULT, FALSE, HorizonM2b_AssistantFull
	msgbox HorizonM2b_Text_AssistantEgg, MSGBOX_DEFAULT
	goto HorizonM2b_Release

HorizonM2b_AssistantRevisit:
	msgbox HorizonM2b_Text_AssistantRevisit, MSGBOX_DEFAULT
	goto HorizonM2b_Release

HorizonM2b_AssistantFull:
	msgbox HorizonM2b_Text_AssistantFull, MSGBOX_DEFAULT
	goto HorizonM2b_Release

HorizonM2b_Text_AssistantWait:
	.string "I'm waiting for news from Elm's lab.$"

HorizonM2b_Text_AssistantEgg:
	.string "You received a Togepi Egg!\p"
	.string "Keep it in your party as you walk.\n"
	.string "The movement will help it hatch.$"

HorizonM2b_Text_AssistantRevisit:
	.string "Please look after the egg for us.$"

HorizonM2b_Text_AssistantFull:
	.string "Make a space in your party first.\n"
	.string "I'll keep the egg here until then.$"

HorizonM2b_PostHandoff:
	setvar VAR_0x8004, HORIZON_M2B_FLAG_TOGEPI_EGG
	specialvar VAR_RESULT, HorizonM2b_GetStoryFlag
	goto_if_eq VAR_RESULT, FALSE, HorizonM2b_Return
	setvar VAR_0x8004, HORIZON_M2B_FLAG_POST_HANDOFF
	specialvar VAR_RESULT, HorizonM2b_GetStoryFlag
	call_if_eq VAR_RESULT, FALSE, HorizonM2b_PostHandoffScene
	specialvar VAR_RESULT, HorizonM2b_AnnounceCompletion
	goto_if_eq VAR_RESULT, FALSE, HorizonM2b_Return
	msgbox HorizonM2b_Text_Complete, MSGBOX_DEFAULT
	return

HorizonM2b_PostHandoffScene:
	msgbox HorizonM2b_Text_PostHandoff, MSGBOX_DEFAULT
	johto_set_flag HORIZON_M2B_FLAG_POST_HANDOFF
	return

HorizonM2b_Text_PostHandoff:
	.string "The egg shifts gently as you leave\n"
	.string "the shop. Time for a walk!$"

HorizonM2b_Text_Complete::
	.string "Horizon Alpha complete!\n"
	.string "Save and keep exploring here.$"

HorizonM2b_Pier::
	.ifdef HorizonM3Enabled
	goto HorizonM3_Pier
	.endif
	lock
	faceplayer
	specialvar VAR_RESULT, HorizonM2b_VisitPier
	goto_if_eq VAR_RESULT, 2, HorizonM2b_PierLocked
	goto_if_eq VAR_RESULT, 0, HorizonM2b_PierClosed
	msgbox HorizonM2b_Text_PierUnreached, MSGBOX_DEFAULT
	goto HorizonM2b_Release

HorizonM2b_PierLocked:
	msgbox HorizonM2b_Text_PierLocked, MSGBOX_DEFAULT
	goto HorizonM2b_Release

HorizonM2b_PierClosed:
	msgbox HorizonM2b_Text_Frontier, MSGBOX_DEFAULT
	goto HorizonM2b_Release

HorizonM2b_Text_PierLocked::
	.string "I've registered New Bark Pier.\p"
	.string "Regional ferries require four\n"
	.string "Badges and a travel pass.$"

HorizonM2b_Text_PierUnreached:
	.string "Finish your errand for Professor\n"
	.string "Elm before registering the pier.$"

HorizonM2b_Clerk::
	lock
	faceplayer
	message gText_HowMayIServeYou
	waitmessage
	pokemart HorizonM2b_MartStock
	msgbox gText_PleaseComeAgain, MSGBOX_DEFAULT
	goto HorizonM2b_Release

	.align 2
HorizonM2b_MartStock:
	.2byte ITEM_POKE_BALL
	.2byte ITEM_POTION
	.2byte ITEM_ANTIDOTE
	pokemartlistend

	.ifndef HorizonM5Enabled
HorizonM2b_LinkClosed::
	msgbox HorizonM2b_Text_Frontier, MSGBOX_NPC
	end
	.endif

HorizonM2b_BagFull:
	msgbox HorizonM2b_Text_BagFull, MSGBOX_DEFAULT
HorizonM2b_Release:
	releaseall
	end

HorizonM2b_Return:
	return

HorizonM2b_Text_BagFull:
	.string "Your Bag is full. Make some room\n"
	.string "and come back.$"

HorizonM2b_Storage::
	lockall
	special ShowPokemonStorageSystemPC
	goto HorizonM2b_Release

HorizonM2b_Text_TrainerIntro:
	.string "Let's see what your team can do!$"

HorizonM2b_Text_TrainerDefeat:
	.string "You've trained your team well.$"

HorizonM2b_Trade::
	lock
	faceplayer
	ingame_trade INGAME_TRADE_JOHTO_ONIX, HorizonM2b_Text_TradeOffer, HorizonM2b_TradeDecline, HorizonM2b_TradeWrong, HorizonM2b_Text_TradeThanks
	goto HorizonM2b_Release

HorizonM2b_TradeDecline:
	msgbox HorizonM2b_Text_TradeDecline, MSGBOX_DEFAULT
	goto HorizonM2b_Release

HorizonM2b_TradeWrong:
	msgbox HorizonM2b_Text_TradeWrong, MSGBOX_DEFAULT
	goto HorizonM2b_Release

HorizonM2b_Text_TradeOffer:
	.string "Would you trade a Bellsprout\n"
	.string "for my Onix?$"

HorizonM2b_Text_TradeThanks:
	.string "Thanks! I'll make sure Bellsprout\n"
	.string "gets plenty of sunlight.$"

HorizonM2b_Text_TradeDecline:
	.string "Let me know if you change your mind.$"

HorizonM2b_Text_TradeWrong:
	.string "I'm looking for a Bellsprout.$"
