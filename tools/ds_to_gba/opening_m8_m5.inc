.ifdef HorizonM5Enabled

// Local hide flags are rebuilt from HZSV on every entry, including Continue.
.macro horizon_starter_ball name, choice, deliver, remaining, local_id, hide_flag, professor, species
	.global HorizonM8_\name\()Ball
HorizonM8_\name\()Ball:
	lockall
	specialvar VAR_RESULT, HorizonM3_StarterState
	goto_if_eq VAR_RESULT, TRUE, \remaining
	call HorizonM8_\professor\()Ceremony
	bufferspeciesname STR_VAR_1, \species
	showmonpic \species, 10, 3
	playmoncry \species, CRY_MODE_NORMAL
	msgbox HorizonM8_Text_\name, MSGBOX_YESNO
	hidemonpic
	goto_if_ne VAR_RESULT, YES, HorizonM3_EndInteraction
	setvar VAR_RESULT, \choice
	goto \deliver

HorizonM8_Take\name:
	bufferspeciesname STR_VAR_1, \species
	removeobject \local_id
HorizonM8_Hide\name:
	setflag \hide_flag
	return
.endm

horizon_starter_ball Bulbasaur, 1, HorizonM3_DeliverOakStarter, HorizonM8_OakRemaining, LOCALID_BULBASAUR_BALL, FLAG_HIDE_HORIZON_BULBASAUR, Oak, SPECIES_BULBASAUR
horizon_starter_ball Charmander, 2, HorizonM3_DeliverOakStarter, HorizonM8_OakRemaining, LOCALID_CHARMANDER_BALL, FLAG_HIDE_HORIZON_CHARMANDER, Oak, SPECIES_CHARMANDER
horizon_starter_ball Squirtle, 3, HorizonM3_DeliverOakStarter, HorizonM8_OakRemaining, LOCALID_SQUIRTLE_BALL, FLAG_HIDE_HORIZON_SQUIRTLE, Oak, SPECIES_SQUIRTLE
horizon_starter_ball Chikorita, 1, HorizonM2b_ElmDeliver, HorizonM8_ElmRemaining, LOCALID_HORIZON_CHIKORITA, FLAG_HIDE_HORIZON_CHIKORITA, Elm, SPECIES_CHIKORITA
horizon_starter_ball Cyndaquil, 2, HorizonM2b_ElmDeliver, HorizonM8_ElmRemaining, LOCALID_HORIZON_CYNDAQUIL, FLAG_HIDE_HORIZON_CYNDAQUIL, Elm, SPECIES_CYNDAQUIL
horizon_starter_ball Totodile, 3, HorizonM2b_ElmDeliver, HorizonM8_ElmRemaining, LOCALID_HORIZON_TOTODILE, FLAG_HIDE_HORIZON_TOTODILE, Elm, SPECIES_TOTODILE

HorizonM8_Text_Bulbasaur::
	.string "{STR_VAR_1}, Grass/Poison type.\nChoose this POKéMON?$"
HorizonM8_Text_Charmander::
	.string "{STR_VAR_1}, Fire type.\nChoose this POKéMON?$"
HorizonM8_Text_Squirtle::
	.string "{STR_VAR_1}, Water type.\nChoose this POKéMON?$"
HorizonM8_Text_Chikorita::
	.string "{STR_VAR_1}, Grass type.\nChoose this POKéMON?$"
HorizonM8_Text_Cyndaquil::
	.string "{STR_VAR_1}, Fire type.\nChoose this POKéMON?$"
HorizonM8_Text_Totodile::
	.string "{STR_VAR_1}, Water type.\nChoose this POKéMON?$"

HorizonM8_OakRemaining:
	msgbox HorizonM8_Text_OakRemaining, MSGBOX_DEFAULT
	goto HorizonM3_EndInteraction
HorizonM8_ElmRemaining:
	msgbox HorizonM8_Text_ElmRemaining, MSGBOX_DEFAULT
	goto HorizonM3_EndInteraction
HorizonM8_Text_OakRemaining::
	.string "It's one of PROF. OAK's remaining\nPOKé BALLS. The clasp is shut.$"
HorizonM8_Text_ElmRemaining::
	.string "The machine is keeping ELM's\nremaining POKé BALLS warm.$"

HorizonM8_OakTableOnTransition::
	setvar VAR_TEMP_F, 0
	clearflag FLAG_TEMP_1B
	setflag FLAG_HIDE_HORIZON_KANTO_SILVER
	clearflag FLAG_HIDE_HORIZON_BULBASAUR
	clearflag FLAG_HIDE_HORIZON_CHARMANDER
	clearflag FLAG_HIDE_HORIZON_SQUIRTLE
	specialvar VAR_RESULT, HorizonM3_StarterState
	goto_if_eq VAR_RESULT, FALSE, HorizonM8_TableReady
	specialvar VAR_RESULT, HorizonM3_GetStarterChoice
	call HorizonM8_HideOakChoice
	specialvar VAR_RESULT, HorizonM3_IsGuestHere
	goto_if_eq VAR_RESULT, TRUE, HorizonM8_TableReady
	goto_if_eq VAR_HORIZON_OAK_BALLS, TRUE, HorizonM8_OakCheckTheft
	setvar VAR_TEMP_F, 1
HorizonM8_OakCheckTheft:
	setvar VAR_0x8004, HORIZON_KANTO_SILVER_THEFT
	specialvar VAR_RESULT, HorizonKanto_GetStoryFlag
	goto_if_eq VAR_RESULT, FALSE, HorizonM8_TableReady
	call HorizonM8_OakCounterChoice
	call HorizonM8_HideOakChoice
	end

HorizonM8_ElmTableOnTransition::
	setvar VAR_TEMP_F, 0
	clearflag FLAG_TEMP_1B
	clearflag FLAG_HIDE_HORIZON_CHIKORITA
	clearflag FLAG_HIDE_HORIZON_CYNDAQUIL
	clearflag FLAG_HIDE_HORIZON_TOTODILE
	specialvar VAR_RESULT, HorizonM3_StarterState
	goto_if_eq VAR_RESULT, FALSE, HorizonM8_TableReady
	specialvar VAR_RESULT, HorizonM2b_GetStarterChoice
	call HorizonM8_HideElmChoice
	specialvar VAR_RESULT, HorizonM3_IsGuestHere
	goto_if_eq VAR_RESULT, TRUE, HorizonM8_TableReady
	johto_if_flag HORIZON_M2B_FLAG_SUPPLIES_BALLS, HorizonM8_ElmCheckPotions
	goto HorizonM8_ElmPending
HorizonM8_ElmCheckPotions:
	johto_if_flag HORIZON_M2B_FLAG_SUPPLIES_POTIONS, HorizonM8_ElmCheckTheft
HorizonM8_ElmPending:
	setvar VAR_TEMP_F, 1
HorizonM8_ElmCheckTheft:
	johto_if_flag HORIZON_M8_JOHTO_SILVER_THEFT, HorizonM8_ElmHideStolen
	// A won Cherrygrove duel records the theft in v1.0.0 saves.
	goto_if_defeated TRAINER_SILVER, HorizonM8_ElmHideStolen
	end
HorizonM8_ElmHideStolen:
	specialvar VAR_RESULT, HorizonM2b_GetStarterChoice
	call HorizonM8_NextChoice
	call HorizonM8_HideElmChoice
HorizonM8_TableReady:
	end

HorizonM8_HideOakChoice:
	call_if_eq VAR_RESULT, 1, HorizonM8_HideBulbasaur
	call_if_eq VAR_RESULT, 2, HorizonM8_HideCharmander
	call_if_eq VAR_RESULT, 3, HorizonM8_HideSquirtle
	return
HorizonM8_HideElmChoice:
	call_if_eq VAR_RESULT, 1, HorizonM8_HideChikorita
	call_if_eq VAR_RESULT, 2, HorizonM8_HideCyndaquil
	call_if_eq VAR_RESULT, 3, HorizonM8_HideTotodile
	return

HorizonM8_OakCounterChoice:
	specialvar VAR_RESULT, HorizonM3_GetStarterChoice
HorizonM8_NextChoice:
	addvar VAR_RESULT, 1
	goto_if_ne VAR_RESULT, 4, HorizonM8_Return
	setvar VAR_RESULT, 1
HorizonM8_Return:
	return

// Read the same receipts as the table. Guests never saw the Kanto theft.
.macro horizon_oak_aide number
	.global PalletTown_ProfessorOaksLab_EventScript_Aide\number
PalletTown_ProfessorOaksLab_EventScript_Aide\number:
	specialvar VAR_RESULT, HorizonM3_IsGuestHere
	goto_if_eq VAR_RESULT, TRUE, HorizonM104_Aide\number\()Guest
	specialvar VAR_RESULT, HorizonM3_StarterState
	goto_if_eq VAR_RESULT, FALSE, HorizonM104_Aide\number\()Before
	setvar VAR_0x8004, HORIZON_KANTO_SILVER_THEFT
	specialvar VAR_RESULT, HorizonKanto_GetStoryFlag
	.if \number == 1
	goto_if_eq VAR_RESULT, TRUE, HorizonM8_AideCheck
	.else
	goto_if_eq VAR_RESULT, TRUE, HorizonM104_Aide\number\()Theft
	.endif
	goto HorizonM104_Aide\number\()Partner
.endm

horizon_oak_aide 1
horizon_oak_aide 2
horizon_oak_aide 3

// Exp. Share is a Bag switch. Only point out the local gift if it's missing.
.macro horizon_guest_share professor
	.global HorizonM172_\professor\()Share
HorizonM172_\professor\()Share:
	setvar VAR_0x8004, ITEM_EXP_SHARE
	setvar VAR_0x8005, FLAG_RECEIVED_EXP_SHARE
	specialvar VAR_RESULT, HorizonM5_HasSharedGift
	goto_if_eq VAR_RESULT, TRUE, HorizonM172_ShareTip
	msgbox HorizonM172_\professor\()Source, MSGBOX_DEFAULT
	goto HorizonM172_ShareTip
.endm

horizon_guest_share Oak
horizon_guest_share Elm
horizon_guest_share Birch
horizon_guest_share Rowan

HorizonM172_ShareTip:
	msgbox HorizonM172_ShareText, MSGBOX_DEFAULT
	return

HorizonM172_ShareText::
	.string "Once you have it, turn on the\n"
	.string "Exp. Share in your Bag.\p"
	.string "New partners catch up faster!$"
HorizonM172_OakSource::
	.string "My aide has an Exp. Share for you.\n"
	.string "Try Route 15's west gate, upstairs.$"
HorizonM172_ElmSource::
	.string "With four Johto Badges, visit\n"
	.string "Mr. Pokémon on Route 30.\p"
	.string "He has an Exp. Share for you!$"
HorizonM172_BirchSource::
	.string "Deliver the letter to Steven.\n"
	.string "Then return to Mr. Stone on 3F\p"
	.string "of Devon Corp. in Rustboro for\n"
	.string "your Exp. Share!$"
HorizonM172_RowanSource::
	.string "A scientist at Route 206's south\n"
	.string "gate has an Exp. Share for you.$"

// FLAG_TEMP_1B lasts for one lab visit. Declining a ball or a full PC
// never commits the choice, the theft, or the professor's introduction.
HorizonM8_ShortIntro:
	message HorizonM8_Text_ShortIntro
	waitmessage
	// MULTI_YESNO returns 0 for YES, 1 for NO and 127 for B.
	multichoicedefault 20, 8, MULTI_YESNO, 1, FALSE
	return

HorizonM8_Text_ShortIntro::
	.string "Short introduction?$"

HorizonM8_OakCeremony::
	goto_if_set FLAG_TEMP_1B, HorizonM8_Return
	specialvar VAR_RESULT, HorizonM3_IsGuestHere
	goto_if_eq VAR_RESULT, TRUE, HorizonM8_OakWelcomeGuest
	call HorizonM8_ShortIntro
	goto_if_eq VAR_RESULT, 0, HorizonM8_CeremonyDone
	msgbox HorizonM8_Text_OakWelcome, MSGBOX_DEFAULT
	goto HorizonM8_OakPartners
HorizonM8_OakWelcomeGuest:
	msgbox HorizonM8_Text_OakWelcomeGuest, MSGBOX_DEFAULT
	call HorizonM172_OakShare
HorizonM8_OakPartners:
	bufferspeciesname STR_VAR_1, SPECIES_BULBASAUR
	bufferspeciesname STR_VAR_2, SPECIES_SQUIRTLE
	bufferspeciesname STR_VAR_3, SPECIES_CHARMANDER
	msgbox HorizonM8_Text_OakPartners, MSGBOX_DEFAULT
HorizonM8_CeremonyDone:
	setflag FLAG_TEMP_1B
	return

HorizonM8_Text_OakWelcome::
	.string "OAK: Welcome, {PLAYER}! So you want\n"
	.string "to be a great trainer?\p"
	.string "Here's my first question. What\n"
	.string "makes a POKéMON trust you?\p"
	.string "I study how POKéMON live in the\n"
	.string "wild. You can help me find out.\p"
	.string "Your POKéDEX records each species\n"
	.string "you meet. Watch what it does, too.\p"
	.string "KANTO has eight Gyms. Aiming for\n"
	.string "the World Championship?\p"
	.string "Those eight Badges are your first\n"
	.string "steps across all four regions.\p"
	.string "My grandson BLUE was once the\n"
	.string "INDIGO Champion. Now he leads\p"
	.string "VIRIDIAN GYM, the eighth Gym.\n"
	.string "He mentors trainers on ROUTE 22.\p"
	.string "A boy named SILVER came by twice\n"
	.string "this morning. Too eager to wait!\p"
	.string "He wants to prove he's the best.\n"
	.string "You might have a rival already.$"
HorizonM8_Text_OakWelcomeGuest::
	.string "OAK: Welcome to PALLET TOWN!\n"
	.string "ELM told me about your journey.\p"
	.string "So SILVER still has the partner\n"
	.string "he took from ELM's lab…\p"
	.string "BLUE, our former INDIGO Champion,\n"
	.string "leads KANTO's eighth Gym.\p"
	.string "Take seven KANTO Badges to\n"
	.string "VIRIDIAN to challenge him.$"
HorizonM8_Text_OakPartners::
	.string "OAK: {STR_VAR_1} is a Grass and\n"
	.string "Poison type. A patient sunbather!\p"
	.string "{STR_VAR_3} is a bold Fire type.\n"
	.string "Watch its tail flare when it runs.\p"
	.string "{STR_VAR_2} is a playful Water type.\n"
	.string "Mind your shoes when it grins!$"

HorizonM8_ElmCeremony::
	goto_if_set FLAG_TEMP_1B, HorizonM8_Return
	specialvar VAR_RESULT, HorizonM3_IsGuestHere
	goto_if_eq VAR_RESULT, TRUE, HorizonM8_ElmWelcomeGuest
	call HorizonM8_ShortIntro
	goto_if_eq VAR_RESULT, 0, HorizonM8_CeremonyDone
	msgbox HorizonM8_Text_ElmWelcome, MSGBOX_DEFAULT
	goto HorizonM8_ElmPartners
HorizonM8_ElmWelcomeGuest:
	msgbox HorizonM8_Text_ElmWelcomeGuest, MSGBOX_DEFAULT
	call HorizonM172_ElmShare
HorizonM8_ElmPartners:
	bufferspeciesname STR_VAR_1, SPECIES_CHIKORITA
	bufferspeciesname STR_VAR_2, SPECIES_CYNDAQUIL
	bufferspeciesname STR_VAR_3, SPECIES_TOTODILE
	msgbox HorizonM8_Text_ElmPartners, MSGBOX_DEFAULT
	setflag FLAG_TEMP_1B
	return
HorizonM8_Text_ElmWelcome::
	.string "ELM: There you are, {PLAYER}! Quick,\n"
	.string "come look at my notes.\p"
	.string "I study how POKéMON grow. One\n"
	.string "puzzle keeps me up at night.\p"
	.string "What changes when a POKéMON\n"
	.string "leaves the lab with a trainer?\p"
	.string "You're aiming for the World\n"
	.string "Championship, aren't you?\p"
	.string "Eight JOHTO Gyms, four regions…\n"
	.string "Think of the notes you could take!\p"
	.string "SILVER was at that window again.\n"
	.string "He asked which one is strongest.\p"
	.string "He ran off before I could say\n"
	.string "that depends on the trainer.$"
HorizonM8_Text_ElmWelcomeGuest::
	.string "ELM: Welcome to NEW BARK TOWN!\n"
	.string "OAK told me about you.\p"
	.string "He said SILVER took a POKéMON.\n"
	.string "I hope he's looking after it.\p"
	.string "I study how POKéMON grow. Could\n"
	.string "you raise one alongside your team?$"
HorizonM8_Text_ElmPartners::
	.string "ELM: {STR_VAR_1}, our Grass type,\n"
	.string "calms the lab with its sweet leaf.\p"
	.string "{STR_VAR_2} is a shy Fire type.\n"
	.string "It sparks when it gets excited!\p"
	.string "{STR_VAR_3} is a lively Water type.\n"
	.string "It tried to eat my pencil twice.$"

HorizonM8_OakHandoff::
	specialvar VAR_RESULT, HorizonM3_GetStarterChoice
	call_if_eq VAR_RESULT, 1, HorizonM8_TakeBulbasaur
	call_if_eq VAR_RESULT, 2, HorizonM8_TakeCharmander
	call_if_eq VAR_RESULT, 3, HorizonM8_TakeSquirtle
	playfanfare MUS_OBTAIN_ITEM
	msgbox HorizonM3_Text_OakReceived, MSGBOX_DEFAULT
	waitfanfare
	call HorizonM8_CheckStorage
	specialvar VAR_RESULT, HorizonM3_IsGuestHere
	goto_if_eq VAR_RESULT, TRUE, HorizonM8_OakGuestHandoff
	msgbox HorizonM8_Text_OakHomeHandoff, MSGBOX_DEFAULT
	goto HorizonKanto_OakSilver
HorizonM8_OakGuestHandoff:
	msgbox HorizonM8_Text_OakGuestHandoff, MSGBOX_DEFAULT
	goto HorizonM3_EndInteraction
HorizonM8_Text_OakHomeHandoff::
	.string "OAK: I've registered you both in\n"
	.string "the POKéDEX. Now, who could…$"
HorizonM8_Text_OakGuestHandoff::
	.string "OAK: I've updated your POKéDEX.\nKeep it handy on the road.\p"
	.string "Eight KANTO Badges lie ahead.\nSee what your new partner can do!$"

HorizonM8_ElmHandoff::
	setvar VAR_TEMP_F, 1
	specialvar VAR_RESULT, HorizonM2b_GetStarterChoice
	call_if_eq VAR_RESULT, 1, HorizonM8_TakeChikorita
	call_if_eq VAR_RESULT, 2, HorizonM8_TakeCyndaquil
	call_if_eq VAR_RESULT, 3, HorizonM8_TakeTotodile
	playfanfare MUS_OBTAIN_ITEM
	msgbox HorizonM2b_Text_ReceivedStarter, MSGBOX_DEFAULT
	waitfanfare
	call HorizonM8_CheckStorage
	specialvar VAR_RESULT, HorizonM3_IsGuestHere
	call_if_eq VAR_RESULT, TRUE, HorizonM8_ElmGuestHandoff
	return
HorizonM8_ElmGuestHandoff:
	msgbox HorizonM8_Text_ElmGuestHandoff, MSGBOX_DEFAULT
	return
HorizonM8_Text_ElmGuestHandoff::
	.string "ELM: Eight JOHTO Badges will take\n"
	.string "you and that partner a long way.\p"
	.string "Before you try the first Gym,\n"
	.string "could you help with my research?$"
HorizonM8_AideShoes:
	goto_if_set FLAG_SYS_B_DASH, HorizonM8_Return
	msgbox HorizonM8_Text_AideShoes, MSGBOX_DEFAULT
	return
HorizonM8_Text_AideShoes::
	.string "AIDE: Say hello to the old guide\nin CHERRYGROVE CITY.\p"
	.string "He has Running Shoes for you!$"
HorizonM8_AideEgg:
	msgbox HorizonM8_Text_AideEgg, MSGBOX_DEFAULT
	goto HorizonM2b_Release
HorizonM8_AideViolet:
	msgbox HorizonM8_Text_AideViolet, MSGBOX_DEFAULT
	goto HorizonM2b_Release
HorizonM8_Text_AideEgg::
	.string "AIDE: Show that Mystery Egg to\nPROF. ELM!$"
HorizonM8_Text_AideViolet::
	.string "AIDE: Try SPROUT TOWER in VIOLET\nbefore challenging the Gym.$"
HorizonM8_AideRetry:
	johto_if_flag HORIZON_M2B_FLAG_SUPPLIES_POTIONS, HorizonM2b_AideDirections
	msgbox HorizonM8_Text_AideRetry, MSGBOX_DEFAULT
	goto HorizonM2b_AidePotions
HorizonM8_Text_AideRetry::
	.string "AIDE: I still have those three\n"
	.string "Potions for you!$"
HorizonM8_Text_AidePack::
	.string "AIDE: I packed five POKé BALLS\n"
	.string "and three Potions for the road.$"

// Enter at the door, then pass behind the interaction row at y=5.
HorizonKanto_OakSilver::
	specialvar VAR_RESULT, HorizonKanto_StartSilverTheft
	goto_if_eq VAR_RESULT, FALSE, HorizonM3_EndInteraction
	closemessage
	playse SE_DOOR
	clearflag FLAG_HIDE_HORIZON_KANTO_SILVER
	addobject LOCALID_HORIZON_KANTO_SILVER
	applymovement LOCALID_HORIZON_KANTO_SILVER, HorizonM8_SilverAisle
	waitmovement LOCALID_HORIZON_KANTO_SILVER
	call HorizonM8_OakCounterChoice
	switch VAR_RESULT
	case 1, HorizonM8_SilverBulbasaur
	case 2, HorizonM8_SilverCharmander
	case 3, HorizonM8_SilverSquirtle
	goto HorizonM3_EndInteraction

.macro horizon_silver_theft species, steps, column
HorizonM8_Silver\species:
	applymovement LOCALID_HORIZON_KANTO_SILVER, HorizonM8_SilverReach\species
	waitmovement LOCALID_HORIZON_KANTO_SILVER
	msgbox HorizonKanto_Text_OakSilver, MSGBOX_DEFAULT
	closemessage
	playse SE_CLICK
	call HorizonM8_Take\species
	getplayerxy VAR_0x8004, VAR_0x8005
	turnobject LOCALID_OAKS_LAB_PROF_OAK, DIR_EAST
	goto_if_lt VAR_0x8004, \column, HorizonM8_SilverLookLeft\species
	turnobject LOCALID_HORIZON_KANTO_SILVER, DIR_EAST
	turnobject LOCALID_PLAYER, DIR_WEST
	goto HorizonM8_SilverChallenge\species
HorizonM8_SilverLookLeft\species:
	turnobject LOCALID_HORIZON_KANTO_SILVER, DIR_WEST
	turnobject LOCALID_PLAYER, DIR_EAST
HorizonM8_SilverChallenge\species:
	msgbox HorizonM8_Text_SilverChallenge, MSGBOX_DEFAULT
	closemessage
	applymovement LOCALID_HORIZON_KANTO_SILVER, HorizonM8_SilverRetreat\species
	waitmovement LOCALID_HORIZON_KANTO_SILVER
	goto HorizonM8_SilverDepart

HorizonM8_SilverReach\species:
	.rept \steps
	walk_fast_right
	.endr
	walk_fast_up
	face_up
	step_end
HorizonM8_SilverRetreat\species:
	walk_fast_down
	.rept \steps
	walk_fast_left
	.endr
	step_end
.endm

horizon_silver_theft Bulbasaur, 1, 8
horizon_silver_theft Charmander, 3, 10
horizon_silver_theft Squirtle, 2, 9

HorizonM8_SilverAisle:
	.rept 6
	walk_fast_up
	.endr
	step_end
HorizonM8_SilverExit:
	.rept 6
	walk_fast_down
	.endr
	step_end

HorizonM8_SilverDepart:
	applymovement LOCALID_OAKS_LAB_PROF_OAK, Common_Movement_FaceDown
	applymovement LOCALID_HORIZON_KANTO_SILVER, HorizonM8_SilverExit
	waitmovement LOCALID_HORIZON_KANTO_SILVER
	playse SE_DOOR
	removeobject LOCALID_HORIZON_KANTO_SILVER
	setflag FLAG_HIDE_HORIZON_KANTO_SILVER
	applymovement LOCALID_OAKS_LAB_PROF_OAK, Common_Movement_FacePlayer
	waitmovement LOCALID_OAKS_LAB_PROF_OAK
	turnobject LOCALID_PLAYER, DIR_NORTH
	msgbox HorizonKanto_Text_OakAfterSilver, MSGBOX_DEFAULT
	call HorizonM8_OakSupplies
	goto HorizonM3_EndInteraction
HorizonKanto_Text_OakSilver::
	.string "SILVER: You picked that one?\n"
	.string "Then I'm taking {STR_VAR_1}!$"
HorizonM8_Text_SilverChallenge::
	.string "SILVER: Go on, try to catch me!\n"
	.string "I'll prove I'm stronger than you.\p"
	.string "If you make it to CERULEAN CAPE,\n"
	.string "we'll settle it there!$"
HorizonKanto_Text_OakAfterSilver::
	.string "OAK: SILVER! Put that back!\n"
	.string "Oh dear… He's gone.\p"
	.string "He thinks a type advantage is\n"
	.string "all it takes to beat a rival.\p"
	.string "I'll report the theft. CERULEAN\n"
	.string "CAPE can wait. Train together.\p"
	.string "Stop by home for the Running\n"
	.string "Shoes Mom has for you.\p"
	.string "Take ROUTE 1 to VIRIDIAN CITY.\n"
	.string "Go north through VIRIDIAN FOREST\p"
	.string "to PEWTER CITY. BROCK is your\n"
	.string "first Gym Leader.\p"
	.string "Come back with four Badges. I'll\n"
	.string "authorize your Travel Pass.$"

HorizonM8_PalletGuard::
	msgbox HorizonM8_Text_PalletGuard, MSGBOX_SIGN
	end
HorizonM8_Text_PalletGuard::
	.string "OAK: Wait! ROUTE 1 has tall grass.\n"
	.string "Pick a partner at my lab first!$"

// Keep Route 22's original flag-free ROM template. Move only this visit's
// copy outside the camera spawner, including after a legacy Continue.
HorizonM8_SyncMentor::
	specialvar VAR_RESULT, HorizonM3_StarterState
	goto_if_eq VAR_RESULT, FALSE, HorizonM8_MentorAway
	specialvar VAR_RESULT, HorizonKanto_CountBadges
	goto_if_ge VAR_RESULT, 7, HorizonM8_MentorAway
	end
HorizonM8_MentorAway:
	setobjectxyperm LOCALID_HORIZON_MENTOR, 255, 255
	removeobject LOCALID_HORIZON_MENTOR
	end

HorizonM8_CheckStorage::
	goto_if_ne VAR_0x8006, MON_GIVEN_TO_PC, HorizonM8_Return
HorizonM8_Stored::
	msgbox HorizonM8_Text_Stored, MSGBOX_DEFAULT
	return
HorizonM8_Text_Stored::
	.string "{STR_VAR_1} was sent to the PC.$"

HorizonM8_GuideGent::
	lock
	faceplayer
	specialvar VAR_RESULT, HorizonM3_IsGuestHere
	goto_if_eq VAR_RESULT, TRUE, HorizonM8_GuideDirections
	specialvar VAR_RESULT, HorizonM3_StarterState
	goto_if_eq VAR_RESULT, FALSE, HorizonM8_GuideDirections
	goto_if_set FLAG_SYS_B_DASH, HorizonM8_GuideDirections
	msgbox HorizonM8_Text_GuideShoes, MSGBOX_DEFAULT
	call HorizonM8_Shoes
HorizonM8_GuideDirections:
	msgbox HorizonM84_JOHTO_CHERRYGROVE_CITY_Resident1_Text, MSGBOX_DEFAULT
	goto HorizonM3_EndInteraction
HorizonM8_MomShoes:
	msgbox HorizonM8_Text_MomShoes, MSGBOX_DEFAULT
HorizonM8_Shoes:
	setflag FLAG_SYS_B_DASH
	playfanfare MUS_OBTAIN_ITEM
	msgbox HorizonM8_Text_Shoes, MSGBOX_DEFAULT
	waitfanfare
	return
HorizonM8_Text_GuideShoes::
	.string "GUIDE GENT: All the way from New\nBark in those shoes? Try these!$"
HorizonM8_Text_MomShoes::
	.string "MOM: I saved these for your first\ntrip with your new partner.$"
HorizonM8_Text_Shoes::
	.string "You received the Running Shoes!\nHold B to run while moving.$"

HorizonM8_AideCheck:
	goto_if_eq VAR_HORIZON_OAK_BALLS, TRUE, HorizonM104_Aide1Theft
	lock
	faceplayer
	call HorizonM8_OakSupplies
	goto HorizonM3_EndInteraction
HorizonM8_OakSupplies:
	goto_if_eq VAR_HORIZON_OAK_BALLS, TRUE, HorizonM8_Return
	msgbox HorizonM8_Text_OakSupplies, MSGBOX_DEFAULT
	giveitem ITEM_POKE_BALL, 5
	goto_if_eq VAR_RESULT, FALSE, HorizonM8_OakFull
	setvar VAR_TEMP_F, 0
	setvar VAR_HORIZON_OAK_BALLS, TRUE
	return
HorizonM8_OakFull:
	setvar VAR_TEMP_F, 1
	msgbox HorizonM8_Text_OakFull, MSGBOX_DEFAULT
	return
HorizonM8_Text_OakSupplies::
	.string "AIDE: Here are five Poké Balls.\nWeaken a wild Pokémon first!$"
HorizonM8_Text_OakFull::
	.string "AIDE: Make room in your Bag and\nsee me by the door on the left.$"

@ Arm these doorway triggers only during a visit with supplies outstanding.
@ Clear the trigger before displaying a reminder so the exit stays walkable.
HorizonM8_OakExit::
	setvar VAR_TEMP_F, 0
	msgbox HorizonM8_Text_OakReminder, MSGBOX_SIGN
	end
HorizonM8_ElmExit::
	setvar VAR_TEMP_F, 0
	johto_if_flag HORIZON_M2B_FLAG_SUPPLIES_BALLS, HorizonM8_PotionsExit
	msgbox HorizonM8_Text_ElmReminder, MSGBOX_SIGN
	end
HorizonM8_PotionsExit:
	msgbox HorizonM8_Text_PotionsReminder, MSGBOX_SIGN
	end
HorizonM8_Text_OakReminder::
	.string "OAK: My aide on the left still\nhas five Poké Balls for you!$"
HorizonM8_Text_ElmReminder::
	.string "ELM: My aide on the left has\nPoké Balls and Potions for you!$"
HorizonM8_Text_PotionsReminder::
	.string "ELM: My aide still has three\nPotions for you!$"

HorizonM8_BirchRetry::
	giveitem ITEM_POKE_BALL, 5
	goto_if_eq VAR_RESULT, FALSE, HorizonM2b_BagFull
	setvar VAR_HORIZON_BIRCH_PENDING, FALSE
	goto HorizonM3_EndInteraction
HorizonM8_Text_BirchPending::
	.string "Your Bag is full. Ask Prof. Birch\nfor your five Poké Balls later.$"
HorizonM8_Text_Rest::
	.string "MR. POKéMON: It's a long way back.\nWould you like to rest here?$"
HorizonM8_Text_LakeConfirm::
	.string "Choose {STR_VAR_1} as your partner?$"

HorizonM8_KantoHost::
	lock
	faceplayer
	specialvar VAR_RESULT, HorizonM3_IsGuestHere
	goto_if_eq VAR_RESULT, TRUE, HorizonM8_KantoGuest
	specialvar VAR_RESULT, HorizonM3_StarterState
	goto_if_eq VAR_RESULT, FALSE, HorizonM8_KantoMomOpening
	call HorizonM8_HomeRecognition
	call_if_unset FLAG_SYS_B_DASH, HorizonM8_MomShoes
	msgbox HorizonM8_Text_KantoMomRest, MSGBOX_DEFAULT
	goto HorizonM8_HomeHeal
HorizonM8_KantoMomOpening:
	msgbox HorizonM8_Text_KantoMomOpening, MSGBOX_DEFAULT
	goto HorizonM3_EndInteraction

HorizonM8_JohtoHost::
	lock
	faceplayer
	specialvar VAR_RESULT, HorizonM3_IsGuestHere
	goto_if_eq VAR_RESULT, TRUE, HorizonM8_JohtoGuest
	specialvar VAR_RESULT, HorizonM3_StarterState
	goto_if_eq VAR_RESULT, FALSE, HorizonM8_JohtoMomOpening
	call HorizonM8_HomeRecognition
	msgbox HorizonM8_Text_JohtoMomRest, MSGBOX_DEFAULT
	goto HorizonM8_HomeHeal
HorizonM8_JohtoMomOpening:
	msgbox HorizonM8_Text_JohtoMomOpening, MSGBOX_DEFAULT
	goto HorizonM3_EndInteraction

HorizonM8_HomeHeal:
	call HorizonM8_HealParty
	goto HorizonM3_EndInteraction
HorizonM8_HealParty:
	playfanfare MUS_HEAL
	special HealPlayerParty
	waitfanfare
	return
HorizonM8_HomeRecognition:
	specialvar VAR_RESULT, HorizonM5_CareerTitleTier
	goto_if_eq VAR_RESULT, 2, HorizonM8_MomWorldChampion
	goto_if_eq VAR_RESULT, 1, HorizonM8_MomChampion
	return
HorizonM8_MomWorldChampion:
	msgbox HorizonM8_Text_MomWorldChampion, MSGBOX_DEFAULT
	return
HorizonM8_MomChampion:
	msgbox HorizonM8_Text_MomChampion, MSGBOX_DEFAULT
	return

HorizonM8_Text_KantoMomOpening::
	.string "MOM: Up already, {PLAYER}?\n"
	.string "I thought you'd sleep till noon.\p"
	.string "PROF. OAK asked you to stop by.\n"
	.string "His lab is just east of here.\p"
	.string "Go meet your new partner. I'll\n"
	.string "be here when you two get back.$"
HorizonM8_Text_KantoMomRest::
	.string "MOM: Look at you two! Sit down\n"
	.string "and let your team catch its breath.\p"
	.string "Use a POKéMON CENTER when\n"
	.string "you're too far from home.$"
HorizonM8_Text_JohtoMomOpening::
	.string "MOM: Morning, {PLAYER}! ELM said\n"
	.string "he has a favor to ask of you.\p"
	.string "His lab is across town to the west.\n"
	.string "Take your time getting there.$"
HorizonM8_Text_JohtoMomRest::
	.string "MOM: Your partner looks tired.\n"
	.string "Come in and rest, both of you.\p"
	.string "The road west goes through grass.\n"
	.string "Save a Potion for the way back.$"
HorizonM8_Text_MomWorldChampion::
	.string "MOM: The World Champion, and\n"
	.string "you still make time to come home.\p"
	.string "I'd like to hear about the final.$"
HorizonM8_Text_MomChampion::
	.string "MOM: I heard you won the League!\n"
	.string "Tell me about your last battle.$"

HorizonM8_JohtoGuest:
	call HorizonM8_GuestRecognition
	msgbox HorizonM8_Text_JohtoGuest, MSGBOX_DEFAULT
	goto HorizonM5_FinishGuestGreeting
HorizonM8_Text_JohtoGuest::
	.string "HOST: Welcome to JOHTO. Here in\n"
	.string "NEW BARK TOWN we follow the wind.\p"
	.string "Rest here, then visit PROF. ELM's\n"
	.string "lab on the north side of town.$"

HorizonM8_KantoGuest:
	call HorizonM8_GuestRecognition
	msgbox HorizonM8_Text_KantoGuest, MSGBOX_DEFAULT
	call HorizonM8_HealParty
	specialvar VAR_RESULT, HorizonM4_IsLocalPierDiscovered
	goto_if_eq VAR_RESULT, FALSE, HorizonM8_GuestReturnOffer
	msgbox HorizonM8_Text_KantoHarbor, MSGBOX_DEFAULT
	goto HorizonM3_EndInteraction
HorizonM8_Text_KantoGuest::
	.string "HOST: Welcome to PALLET TOWN.\n"
	.string "Let your team rest a moment.\p"
	.string "Trainers on the championship\n"
	.string "circuit are always welcome here.$"
HorizonM8_Text_KantoHarbor::
	.string "The ferry attendant can help you\n"
	.string "at VERMILION HARBOR.$"

HorizonM8_TwinleafHost::
	lock
	faceplayer
	call HorizonM8_GuestRecognition
	specialvar VAR_RESULT, HorizonM3_HasVisitedBarry
	goto_if_eq VAR_RESULT, FALSE, HorizonM8_TwinleafTV
	msgbox HorizonM8_Text_TwinleafHost, MSGBOX_DEFAULT
	goto HorizonM5_FinishGuestGreeting
HorizonM8_TwinleafTV:
	msgbox HorizonM8_Text_TwinleafTV, MSGBOX_DEFAULT
	goto HorizonM5_FinishGuestGreeting
HorizonM8_Text_TwinleafTV::
	.string "HOST: BARRY lives next door. He's\n"
	.string "already calling you his rival!\p"
	.string "First, watch the TV report upstairs\n"
	.string "in your room. He'll meet you there.$"
HorizonM8_Text_TwinleafHost::
	.string "HOST: BARRY ran past so fast I\n"
	.string "could barely wave at him!\p"
	.string "That rival of yours never walks.\n"
	.string "You and your team can rest here.$"

HorizonM8_SinnohRedirect::
	lockall
	specialvar VAR_RESULT, HorizonM3_HasVisitedBarry
	goto_if_eq VAR_RESULT, FALSE, HorizonM3_BarryNeedsTV
	specialvar VAR_RESULT, HorizonM3_BarryBattleState
	goto_if_eq VAR_RESULT, 0, HorizonM3_RowanWaiting
	goto_if_eq VAR_RESULT, 1, HorizonM8_BarryRetry
	msgbox HorizonM8_Text_RowanRedirect, MSGBOX_DEFAULT
	goto HorizonM3_EndInteraction
HorizonM8_BarryRetry:
	msgbox HorizonM8_Text_BarryRetry, MSGBOX_DEFAULT
	goto HorizonM3_EndInteraction
HorizonM8_Text_BarryRetry::
	.string "BARRY: Hey, we have a match to\n"
	.string "finish! Meet me at Lake Verity.$"
HorizonM8_Text_RowanRedirect::
	.string "BARRY: Hold up! Rowan wants to\n"
	.string "hear about our first battle.\p"
	.string "Visit his lab in Sandgem Town\n"
	.string "before you head for Jubilife!$"

HorizonM8_HoennHost::
	lock
	faceplayer
	call HorizonM8_GuestRecognition
	goto_if_unset FLAG_SYS_POKENAV_GET, HorizonM8_HoennHostGreeting
	goto_if_unset FLAG_ENABLE_MOM_MATCH_CALL, PlayersHouse_1F_EventScript_TryRegisterMom
HorizonM8_HoennHostGreeting:
	goto_if_unset FLAG_BADGE05_GET, HorizonM8_HoennHostStory
	goto_if_set FLAG_RECEIVED_AMULET_COIN, HorizonM8_HoennHostStory
	msgbox HorizonM8_Text_HostCoin, MSGBOX_DEFAULT
	giveitem ITEM_AMULET_COIN
	goto_if_eq VAR_RESULT, FALSE, HorizonM8_HostCoinFull
	setflag FLAG_RECEIVED_AMULET_COIN
	goto HorizonM5_FinishGuestGreeting
HorizonM8_HostCoinFull:
	msgbox HorizonM2b_Text_BagFull, MSGBOX_DEFAULT
	goto HorizonM5_FinishGuestGreeting
HorizonM8_Text_HostCoin::
	.string "HOST: You beat Norman! Take this\n"
	.string "Amulet Coin for your travels.$"
HorizonM8_HoennHostStory:
	specialvar VAR_RESULT, HorizonM3_StarterState
	goto_if_eq VAR_RESULT, TRUE, HorizonM8_HoennHostAfterRescue
	msgbox HorizonM8_Text_HoennHost, MSGBOX_DEFAULT
	goto HorizonM5_FinishGuestGreeting
HorizonM8_HoennHostAfterRescue:
	goto_if_eq VAR_BIRCH_LAB_STATE, 4, HorizonM8_HoennHostLab
	goto_if_ge VAR_BIRCH_LAB_STATE, 5, HorizonM8_HoennHostRoad
	msgbox HorizonM8_Text_HoennHostAfterRescue, MSGBOX_DEFAULT
	goto HorizonM5_FinishGuestGreeting
HorizonM8_HoennHostLab:
	msgbox HorizonM8_Text_HoennHostLab, MSGBOX_DEFAULT
	goto HorizonM5_FinishGuestGreeting
HorizonM8_HoennHostRoad:
	msgbox HorizonM8_Text_HoennHostRoad, MSGBOX_DEFAULT
	goto HorizonM5_FinishGuestGreeting
HorizonM8_Text_HoennHost::
	.string "HOST: Your bags are upstairs.\n"
	.string "Come rest here between trips.\p"
	.string "BIRCH is out on ROUTE 101.\n"
	.string "You'll find him north of town.$"
HorizonM8_Text_HoennHostAfterRescue::
	.string "HOST: Thanks for helping BIRCH!\n"
	.string "His survey team is on ROUTE 103,\p"
	.string "just north of OLDALE TOWN. Rest\n"
	.string "here before you head out.$"
HorizonM8_Text_HoennHostLab::
	.string "HOST: Back from ROUTE 103?\n"
	.string "BIRCH is waiting in his lab.$"
HorizonM8_Text_HoennHostRoad::
	.string "HOST: Go west from OLDALE to\n"
	.string "PETALBURG. Beyond the woods,\p"
	.string "you'll find RUSTBORO CITY and\n"
	.string "ROXANNE's Gym.$"

HorizonM8_BirchMay::
	msgbox HorizonM8_Text_BirchMay, MSGBOX_DEFAULT
	return
HorizonM8_BirchBrendan::
	msgbox HorizonM8_Text_BirchBrendan, MSGBOX_DEFAULT
	return
HorizonM8_Text_BirchMay::
	.string "BIRCH: My daughter MAY is out\n"
	.string "counting POKéMON on ROUTE 103.$"
HorizonM8_Text_BirchBrendan::
	.string "BIRCH: My son BRENDAN is taking\n"
	.string "field notes on ROUTE 103.$"
HorizonM8_BirchSurvey::
	msgbox LittlerootTown_ProfessorBirchsLab_Text_BirchRivalGoneHome, MSGBOX_DEFAULT
	goto HorizonM3_EndInteraction
HorizonM8_BirchRoad::
	msgbox HorizonM8_Text_BirchRoad, MSGBOX_DEFAULT
	return
HorizonM8_Text_BirchRoad::
	.string "BIRCH: Take ROUTE 102 west to\n"
	.string "PETALBURG, then head north to\p"
	.string "RUSTBORO CITY. ROXANNE leads\n"
	.string "your first HOENN Gym.$"

HorizonM8_MeetMay::
	msgbox HorizonM8_Text_MeetMay, MSGBOX_DEFAULT
	setvar VAR_LITTLEROOT_RIVAL_STATE, 3
	return
HorizonM8_MeetBrendan::
	msgbox HorizonM8_Text_MeetBrendan, MSGBOX_DEFAULT
	setvar VAR_LITTLEROOT_RIVAL_STATE, 3
	return
HorizonM8_Text_MeetMay::
	.string "MAY: Oh! We missed each other\n"
	.string "in LITTLEROOT. I'm MAY,\p"
	.string "PROF. BIRCH's daughter. I help\n"
	.string "Dad with his field surveys.$"
HorizonM8_Text_MeetBrendan::
	.string "BRENDAN: You must be our guest!\n"
	.string "I'm BRENDAN, PROF. BIRCH's son.\p"
	.string "I live next door. Guess we both\n"
	.string "spend more time in the field!$"

HorizonM8_NormanWelcome::
	specialvar VAR_RESULT, HorizonM5_CareerTitleTier
	goto_if_ne VAR_RESULT, 0, HorizonM8_NormanChampion
	msgbox HorizonM8_Text_NormanVeteran, MSGBOX_DEFAULT
	return
HorizonM8_NormanChampion:
	msgbox HorizonM8_Text_NormanChampion, MSGBOX_DEFAULT
	return
HorizonM8_Text_NormanChampion::
	.string "NORMAN: A visiting Champion!\n"
	.string "Your reputation reached us first.$"
HorizonM8_Text_NormanVeteran::
	.string "NORMAN: I heard about the Badges\n"
	.string "you earned overseas. Impressive!$"

HorizonM8_GuestRecognition:
	specialvar VAR_RESULT, HorizonM5_CareerTitleTier
	goto_if_eq VAR_RESULT, 2, HorizonM8_GuestWorldChampion
	goto_if_eq VAR_RESULT, 1, HorizonM8_GuestChampion
	return
HorizonM8_GuestWorldChampion:
	msgbox HorizonM5_Text_GuestWorldChampion, MSGBOX_DEFAULT
	return
HorizonM8_GuestChampion:
	msgbox HorizonM5_Text_GuestChampion, MSGBOX_DEFAULT
	return

@ From the Morti stairs at (7, 1), take the open aisle to (5, 2).
HorizonM8_BarryEnterRoom:
	walk_fast_down
	walk_fast_left
	walk_fast_left
	step_end

HorizonM8_BarryExitRoom:
	walk_fast_right
	walk_fast_right
	walk_fast_up
	step_end

.macro horizon_opening_local name, style
	.global HorizonM8_\name
HorizonM8_\name:
	msgbox HorizonM8_Text_\name, \style
	end
.endm

horizon_opening_local PalletGardener, MSGBOX_NPC
horizon_opening_local PalletWalker, MSGBOX_NPC
horizon_opening_local OakLabSign, MSGBOX_SIGN
horizon_opening_local BlueHouseSign, MSGBOX_SIGN
horizon_opening_local NewBarkSign, MSGBOX_SIGN
horizon_opening_local ElmLabSign, MSGBOX_SIGN
horizon_opening_local NewBarkHouseSign, MSGBOX_SIGN
horizon_opening_local ElmHouseSign, MSGBOX_SIGN

HorizonM8_Text_PalletGardener::
	.string "The lab's that big roof to the east.\n"
	.string "OAK was there before sunrise.\p"
	.string "If he asks you to come by, you'd\n"
	.string "best go before he skips lunch, too!$"
HorizonM8_Text_PalletWalker::
	.string "See the path north of town?\n"
	.string "That's ROUTE 1 to VIRIDIAN.\p"
	.string "I take the long way around when\n"
	.string "the PIDGEY are in the tall grass.$"
HorizonM8_Text_OakLabSign::
	.string "PROF. OAK's POKéMON LAB\n"
	.string "Please use the door to the north.$"
HorizonM8_Text_BlueHouseSign::
	.string "DAISY's house\n"
	.string "BLUE is usually at VIRIDIAN GYM.$"
HorizonM8_Text_NewBarkSign::
	.string "NEW BARK TOWN\n"
	.string "West to CHERRYGROVE CITY.$"
HorizonM8_Text_ElmLabSign::
	.string "PROF. ELM's POKéMON LAB\n"
	.string "Research and trainer registration$"
HorizonM8_Text_NewBarkHouseSign::
	.string "NEW BARK TOWN LODGING\n"
	.string "Ask inside if you need to rest.$"
HorizonM8_Text_ElmHouseSign::
	.string "ELM's house\n"
	.string "For lab visits, head north.$"
.endif
