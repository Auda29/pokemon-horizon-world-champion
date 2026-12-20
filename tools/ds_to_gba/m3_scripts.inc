HorizonM3_Host::
	lock
	faceplayer
	specialvar VAR_RESULT, HorizonM3_IsGuestHere
	goto_if_eq VAR_RESULT, TRUE, HorizonM3_Guest
	msgbox HorizonM3_Text_Rest, MSGBOX_DEFAULT
	special HealPlayerParty
	goto HorizonM3_EndInteraction

HorizonM3_Guest:
	.ifdef HorizonM5Enabled
	specialvar VAR_RESULT, HorizonM5_CareerTitleTier
	goto_if_eq VAR_RESULT, 2, HorizonM5_GuestWorldChampion
	goto_if_eq VAR_RESULT, 1, HorizonM5_GuestChampion
	.endif
	msgbox HorizonM3_Text_GuestRest, MSGBOX_DEFAULT
	.ifdef HorizonM5Enabled
HorizonM5_FinishGuestGreeting:
	.endif
	special HealPlayerParty
	.ifdef HorizonM4Enabled
	specialvar VAR_RESULT, HorizonM4_IsLocalPierDiscovered
	goto_if_eq VAR_RESULT, TRUE, HorizonM4_GuestUseHarbor
	.endif
	msgbox HorizonM3_Text_ReturnOffer, MSGBOX_YESNO
	goto_if_ne VAR_RESULT, YES, HorizonM3_EndInteraction
	setvar VAR_0x8004, 1
	.ifdef HorizonM4Enabled
	goto HorizonM3_PrepareCrossing
	.else
	goto HorizonM3_ChooseDestination
	.endif

	.ifdef HorizonM5Enabled
HorizonM5_GuestWorldChampion:
	msgbox HorizonM5_Text_GuestWorldChampion, MSGBOX_DEFAULT
	goto HorizonM5_FinishGuestGreeting
HorizonM5_GuestChampion:
	msgbox HorizonM5_Text_GuestChampion, MSGBOX_DEFAULT
	goto HorizonM5_FinishGuestGreeting
HorizonM5_Text_GuestWorldChampion:
	.string "Welcome, World Champion!\n"
	.string "Rest here with your team.$"
HorizonM5_Text_GuestChampion:
	.string "Welcome, Champion!\n"
	.string "Rest here with your team.$"

HorizonM5_ProfessorGreeting::
	specialvar VAR_RESULT, HorizonM5_ProfessorTitleTier
	goto_if_eq VAR_RESULT, 2, HorizonM5_ProfessorWorldChampion
	goto_if_eq VAR_RESULT, 1, HorizonM5_ProfessorChampion
	return
HorizonM5_ProfessorWorldChampion:
	msgbox HorizonM5_Text_ProfessorWorldChampion, MSGBOX_DEFAULT
	return
HorizonM5_ProfessorChampion:
	msgbox HorizonM5_Text_ProfessorChampion, MSGBOX_DEFAULT
	return
HorizonM5_Text_ProfessorWorldChampion:
	.string "Congratulations, World Champion!\n"
	.string "You and your team earned it.$"
HorizonM5_Text_ProfessorChampion:
	.string "Congratulations, Champion!\n"
	.string "Your training has paid off.$"
	.endif

HorizonM3_AfterWhiteout::
	lockall
	specialvar VAR_RESULT, HorizonM3_IsGuestHere
	goto_if_eq VAR_RESULT, TRUE, HorizonM3_AfterWhiteoutGuest
	msgbox HorizonM3_Text_Rest, MSGBOX_DEFAULT
	goto HorizonM3_FinishRecovery
HorizonM3_AfterWhiteoutGuest:
	msgbox HorizonM3_Text_GuestRest, MSGBOX_DEFAULT
HorizonM3_FinishRecovery:
	special HealPlayerParty
	fadedefaultbgm
	releaseall
	end

HorizonM3_Pier::
	lock
	faceplayer
	specialvar VAR_RESULT, HorizonM3_DiscoverPier
	goto_if_eq VAR_RESULT, FALSE, HorizonM3_PierUnreached
	setvar VAR_0x8004, 0

HorizonM3_ChooseDestination:
	message HorizonM3_Text_Destination
	waitmessage
	special HorizonM3_ShowDestinations
	waitstate
	goto_if_ge VAR_RESULT, 3, HorizonM3_EndInteraction
	copyvar VAR_0x8005, VAR_RESULT
	.ifdef HorizonM4Enabled
HorizonM3_PrepareCrossing:
	.endif
	specialvar VAR_RESULT, HorizonM3_CheckCrossing
	goto_if_eq VAR_RESULT, 2, HorizonM3_TravelLocked
	goto_if_ne VAR_RESULT, 0, HorizonM3_TravelUnreached
	msgbox HorizonM3_Text_Crossing, MSGBOX_DEFAULT
	closemessage
	special HorizonM3_Cross
	waitstate
	end

HorizonM3_TravelLocked:
	msgbox HorizonM3_Text_TravelLocked, MSGBOX_DEFAULT
	goto HorizonM3_EndInteraction
HorizonM3_TravelUnreached:
	msgbox HorizonM3_Text_TravelUnreached, MSGBOX_DEFAULT
	goto HorizonM3_EndInteraction
HorizonM3_PierUnreached:
	msgbox HorizonM3_Text_PierUnreached, MSGBOX_DEFAULT
	goto HorizonM3_EndInteraction

HorizonM3_Frontier::
	msgbox HorizonM3_Text_Frontier, MSGBOX_SIGN
	end
HorizonM3_Text_Frontier:
	.string "This route is closed. Regional\n"
	.string "crossings depart from the pier.$"
HorizonM3_Text_Destination:
	.string "Where would you like to go?$"
HorizonM3_Text_Crossing:
	.string "All aboard! We're ready to sail.$"
HorizonM3_Text_TravelLocked::
	.string "You need four Badges and a Travel\n"
	.string "Pass to sail to that region.$"
HorizonM3_Text_TravelUnreached:
	.string "Your host can only arrange passage\n"
	.string "to a region you've already visited.$"
HorizonM3_Text_PierUnreached:
	.string "Finish your introduction with the\n"
	.string "local professor before sailing.$"
HorizonM3_Text_Rest:
	.string "Welcome home! Your POKéMON can\n"
	.string "rest here whenever they need to.$"
HorizonM3_Text_GuestRest:
	.string "You're welcome to stay here.\n"
	.string "Let's give your POKéMON a rest.$"
HorizonM3_Text_ReturnOffer:
	.ifdef HorizonM4Enabled
	.string "Would you like me to arrange a\n"
	.string "crossing back home?$"
	.else
	.string "Shall I arrange a return crossing\n"
	.string "for you?$"
	.endif
	.ifdef HorizonM4Enabled
HorizonM4_GuestUseHarbor:
	msgbox HorizonM4_Text_GuestUseHarbor, MSGBOX_DEFAULT
	goto HorizonM3_EndInteraction
HorizonM4_Text_GuestUseHarbor::
	.string "For your next trip, please speak\n"
	.string "to the local ferry attendant.$"
	.endif
HorizonM3_Text_HoennWelcome::
	.string "Welcome to LITTLEROOT! I'll show\n"
	.string "you to the guest house.$"

HorizonM3_BirchOpenPaths::
	setvar VAR_OLDALE_TOWN_STATE, 1
	setvar VAR_LITTLEROOT_TOWN_STATE, 4
	return

HorizonM3_OfferPass::
	specialvar VAR_RESULT, HorizonM3_ProfessorPass
	goto_if_eq VAR_RESULT, 1, HorizonM3_ReceivedPass
	goto_if_eq VAR_RESULT, 0, HorizonM3_PassRefused
	return
HorizonM3_ReceivedPass:
	msgbox HorizonM3_Text_ReceivedPass, MSGBOX_DEFAULT
	return
HorizonM3_PassRefused:
	msgbox HorizonM3_Text_PassRefused, MSGBOX_DEFAULT
	return
HorizonM3_Text_ReceivedPass:
	.string "You've earned four Badges. Take\n"
	.string "this Travel Pass with you.\p"
	.string "The piers now offer crossings to\n"
	.string "all three other regions.$"
HorizonM3_Text_PassRefused:
	.string "Earn four Badges and I'll issue\n"
	.string "your Travel Pass.$"

HorizonM3_Oak::
	lock
	faceplayer
	specialvar VAR_RESULT, HorizonM3_StarterState
	goto_if_eq VAR_RESULT, TRUE, HorizonM3_OakRevisit
	specialvar VAR_RESULT, HorizonM3_GetStarterChoice
	goto_if_ne VAR_RESULT, 0, HorizonM3_DeliverOakStarter
	message HorizonM3_Text_OakChoose
	waitmessage
	multichoice 16, 1, MULTI_HORIZON_KANTO_STARTERS, FALSE
	goto_if_ge VAR_RESULT, 3, HorizonM3_EndInteraction
	addvar VAR_RESULT, 1
HorizonM3_DeliverOakStarter:
	copyvar VAR_0x8004, VAR_RESULT
	specialvar VAR_RESULT, HorizonM3_GiveStarter
	goto_if_eq VAR_RESULT, FALSE, HorizonM3_NoStarterSpace
	msgbox HorizonM3_Text_OakReceived, MSGBOX_DEFAULT
	goto HorizonM3_EndInteraction
HorizonM3_OakRevisit:
	.ifdef HorizonM5Enabled
	call HorizonM5_ProfessorGreeting
	.endif
	call HorizonM3_OfferPass
	msgbox HorizonM3_Text_OakRevisit, MSGBOX_DEFAULT
	goto HorizonM3_EndInteraction

HorizonM3_LakeStarter::
	lock
	faceplayer
	specialvar VAR_RESULT, HorizonM3_StarterState
	goto_if_eq VAR_RESULT, TRUE, HorizonM3_EndInteraction
	specialvar VAR_RESULT, HorizonM3_HasVisitedBarry
	goto_if_eq VAR_RESULT, FALSE, HorizonM3_BarryNeedsTV
	specialvar VAR_RESULT, HorizonM3_GetStarterChoice
	goto_if_ne VAR_RESULT, 0, HorizonM3_DeliverLakeStarter
	message HorizonM3_Text_LakeChoose
	waitmessage
	multichoice 16, 1, MULTI_HORIZON_SINNOH_STARTERS, FALSE
	goto_if_ge VAR_RESULT, 3, HorizonM3_EndInteraction
	addvar VAR_RESULT, 1
HorizonM3_DeliverLakeStarter:
	copyvar VAR_0x8004, VAR_RESULT
	specialvar VAR_RESULT, HorizonM3_GiveStarter
	goto_if_eq VAR_RESULT, FALSE, HorizonM3_NoStarterSpace
	msgbox HorizonM3_Text_LakeReceived, MSGBOX_DEFAULT
	.ifdef HorizonM5Enabled
	applymovement LOCALID_HORIZON_LAKE_BARRY, Common_Movement_FacePlayer
	waitmovement LOCALID_HORIZON_LAKE_BARRY
	turnobject LOCALID_PLAYER, DIR_SOUTH
	goto HorizonM3_LakeChallenge
	.endif
	goto HorizonM3_EndInteraction

HorizonM3_NoStarterSpace:
	msgbox HorizonM3_Text_NoStarterSpace, MSGBOX_DEFAULT
HorizonM3_EndInteraction:
	release
	end
HorizonM3_Text_NoStarterSpace:
	.string "Your party and PC Boxes are full.\n"
	.string "Make room, then come back.$"
HorizonM3_Text_OakChoose:
	.string "OAK: Choose a POKéMON to join\n"
	.string "you on your journey.$"
HorizonM3_Text_OakReceived:
	.string "OAK: Take good care of your new\n"
	.string "partner. I updated your POKéDEX.$"
HorizonM3_Text_OakRevisit:
	.string "OAK: The pier is on the south\n"
	.string "shore of PALLET TOWN.$"
HorizonM3_Text_LakeChoose:
	.string "Choose a POKéMON from the case.$"
HorizonM3_Text_LakeReceived:
	.string "You found a new partner!\n"
	.string "BARRY is waiting to battle.$"

HorizonM3_HideGuestBarry::
	setflag FLAG_HIDE_HORIZON_GUEST_BARRY
	end

HorizonM3_Report::
	lockall
	.ifdef HorizonM5Enabled
	playbgm MUS_HORIZON_TV, FALSE
	.endif
	msgbox HorizonM3_Text_Report, MSGBOX_DEFAULT
	specialvar VAR_RESULT, HorizonM3_WatchReport
	goto_if_eq VAR_RESULT, FALSE, HorizonM3_EndReport
	specialvar VAR_RESULT, HorizonM3_HasVisitedBarry
	goto_if_eq VAR_RESULT, TRUE, HorizonM3_EndReport
	closemessage
	.ifdef HorizonM5Enabled
	hidefollower
	playbgm MUS_HORIZON_ENCOUNTER_BARRY, FALSE
	.endif
	clearflag FLAG_HIDE_HORIZON_GUEST_BARRY
	addobject LOCALID_HORIZON_GUEST_BARRY
	.ifdef HorizonM5Enabled
	@ Place the hidden template before the first visible frame, including on old saves.
	setobjectxy LOCALID_HORIZON_GUEST_BARRY, 7, 1
	applymovement LOCALID_HORIZON_GUEST_BARRY, HorizonM8_BarryEnterRoom
	waitmovement 0
	applymovement LOCALID_PLAYER, Common_Movement_FaceRight
	waitmovement 0
	call HorizonM3_BarryDeliverNews
	applymovement LOCALID_HORIZON_GUEST_BARRY, HorizonM8_BarryExitRoom
	.else
	applymovement LOCALID_HORIZON_GUEST_BARRY, HorizonM3_BarryEnterRoom
	waitmovement 0
	getplayerxy VAR_0x8004, VAR_0x8005
	goto_if_eq VAR_0x8004, 6, HorizonM3_BarryApproachFromSouth
	applymovement LOCALID_PLAYER, Common_Movement_FaceRight
	waitmovement 0
	call HorizonM3_BarryDeliverNews
	goto HorizonM3_BarryLeaveRoom

HorizonM3_BarryApproachFromSouth:
	applymovement LOCALID_HORIZON_GUEST_BARRY, HorizonM3_BarryStepToTV
	applymovement LOCALID_PLAYER, Common_Movement_FaceDown
	waitmovement LOCALID_HORIZON_GUEST_BARRY
	call HorizonM3_BarryDeliverNews
	applymovement LOCALID_HORIZON_GUEST_BARRY, HorizonM3_BarryStepFromTV
	waitmovement 0

HorizonM3_BarryLeaveRoom:
	applymovement LOCALID_HORIZON_GUEST_BARRY, HorizonM3_BarryExitRoom
	.endif
	waitmovement 0
	removeobject LOCALID_HORIZON_GUEST_BARRY
	setflag FLAG_HIDE_HORIZON_GUEST_BARRY
HorizonM3_EndReport:
	.ifdef HorizonM5Enabled
	fadedefaultbgm
	.endif
	releaseall
	end

HorizonM3_BarryDeliverNews:
	msgbox HorizonM3_Text_BarryVisit, MSGBOX_DEFAULT
	closemessage
	special HorizonM3_VisitBarry
	return

	.ifndef HorizonM5Enabled
HorizonM3_BarryEnterRoom:
	walk_fast_down
	walk_fast_left
	walk_fast_left
	walk_fast_left
	walk_fast_left
	step_end

HorizonM3_BarryStepToTV:
	walk_fast_left
	walk_fast_left
	face_up
	step_end

HorizonM3_BarryStepFromTV:
	walk_fast_right
	walk_fast_right
	step_end

HorizonM3_BarryExitRoom:
	walk_fast_right
	walk_fast_right
	walk_fast_right
	walk_fast_right
	walk_fast_up
	step_end
	.endif

HorizonM3_Text_Report:
	.string "JUBILIFE TV: Ask PROF. ROWAN!\n"
	.string "The special program has ended.$"

HorizonM3_TwinleafBarry::
	lock
	faceplayer
	specialvar VAR_RESULT, HorizonM3_HasVisitedBarry
	goto_if_eq VAR_RESULT, FALSE, HorizonM3_BarryNeedsTV
	specialvar VAR_RESULT, HorizonM3_BarryBattleState
	goto_if_eq VAR_RESULT, 2, HorizonM3_BarryAfterBattle
	msgbox HorizonM3_Text_BarryVisit, MSGBOX_DEFAULT
	goto HorizonM3_EndInteraction
HorizonM3_BarryNeedsTV:
	msgbox HorizonM3_Text_BarryNeedsTV, MSGBOX_DEFAULT
	goto HorizonM3_EndInteraction
HorizonM3_Text_BarryVisit:
	.string "BARRY: You saw the report, too?\n"
	.string "Meet me at LAKE VERITY!$"
HorizonM3_Text_BarryNeedsTV:
	.string "BARRY: Catch the JUBILIFE TV\n"
	.string "report at the guest house first!$"

HorizonM3_LakeBarry::
	lock
	faceplayer
	.ifdef HorizonM5Enabled
	specialvar VAR_RESULT, HorizonM3_HasVisitedBarry
	goto_if_eq VAR_RESULT, FALSE, HorizonM3_BarryNeedsTV
	.endif
	specialvar VAR_RESULT, HorizonM3_BarryBattleState
	goto_if_eq VAR_RESULT, 0, HorizonM3_BarryWaiting
	goto_if_eq VAR_RESULT, 2, HorizonM3_BarryAfterBattle
	.ifdef HorizonM5Enabled
HorizonM3_LakeChallenge:
	playbgm MUS_HORIZON_ENCOUNTER_BARRY, FALSE
	.endif
	msgbox HorizonM3_Text_BarryChallenge, MSGBOX_DEFAULT
	trainerbattle_no_intro TRAINER_HORIZON_BARRY, HorizonM3_Text_BarryDefeat
	special HorizonM3_BarryWon
HorizonM3_BarryAfterBattle:
	msgbox HorizonM3_Text_BarryAfterBattle, MSGBOX_DEFAULT
	goto HorizonM3_EndInteraction
HorizonM3_BarryWaiting:
	msgbox HorizonM3_Text_BarryWaiting, MSGBOX_DEFAULT
	goto HorizonM3_EndInteraction
HorizonM3_Text_BarryChallenge:
	.string "BARRY: Let's see how our new\n"
	.string "partners get along in a battle!$"
HorizonM3_Text_BarryDefeat:
	.string "You and your partner make a team!$"
HorizonM3_Text_BarryAfterBattle:
	.string "BARRY: Let's tell PROF. ROWAN\n"
	.string "about this in SANDGEM TOWN.$"
HorizonM3_Text_BarryWaiting:
	.string "BARRY: Check the case first.$"

HorizonM3_Rowan::
	lock
	faceplayer
	.ifdef HorizonM5Enabled
	call HorizonM5_ProfessorGreeting
	.endif
	specialvar VAR_RESULT, HorizonM3_CompleteSinnoh
	goto_if_eq VAR_RESULT, FALSE, HorizonM3_RowanWaiting
	msgbox HorizonM3_Text_RowanDone, MSGBOX_DEFAULT
	goto HorizonM3_EndInteraction
HorizonM3_RowanWaiting:
	.ifdef HorizonM5Enabled
	specialvar VAR_RESULT, HorizonM3_HasVisitedBarry
	goto_if_eq VAR_RESULT, FALSE, HorizonM3_BarryNeedsTV
	specialvar VAR_RESULT, HorizonM3_BarryBattleState
	goto_if_eq VAR_RESULT, 1, HorizonM8_BarryRetry
	.endif
	msgbox HorizonM3_Text_RowanWaiting, MSGBOX_DEFAULT
	goto HorizonM3_EndInteraction
HorizonM3_Text_RowanWaiting:
	.string "ROWAN: Find BARRY at LAKE VERITY\n"
	.string "first. I'll be here when you return.$"
HorizonM3_Text_RowanDone:
	.ifdef HorizonM4Enabled
	.string "ROWAN: Keep your new partner.\p"
	.string "Regional ferries leave from\n"
	.string "CANALAVE HARBOR.$"
	.else
	.string "ROWAN: Keep your new partner. The\n"
	.string "pier is south of town on ROUTE 219.$"
	.endif

HorizonM3_Storage::
	lockall
	special ShowPokemonStorageSystemPC
	releaseall
	end
HorizonM3_Link::
	msgbox HorizonM3_Text_Link, MSGBOX_NPC
	end
HorizonM3_Text_Link:
	.string "Welcome to the Cable Club.\n"
	.string "Link services are being prepared.$"
HorizonM3_Clerk::
	goto HorizonM2b_Clerk

HorizonM3_RedsMom::
	msgbox HorizonM3_Text_RedsMom, MSGBOX_NPC
	end
HorizonM3_Text_RedsMom:
	.string "RED's away on his journey. I hope\n"
	.string "he stops in when he's back in town.$"
HorizonM3_Daisy::
	msgbox HorizonM3_Text_Daisy, MSGBOX_NPC
	end
HorizonM3_Text_Daisy:
	.string "I'm DAISY, BLUE's sister.\n"
	.string "My grandfather works at the lab.$"
HorizonM3_PalletNPC::
	msgbox HorizonM3_Text_Pallet, MSGBOX_NPC
	end
HorizonM3_Text_Pallet:
	.string "Welcome to PALLET TOWN!\n"
	.string "PROF. OAK studies POKéMON here.$"
