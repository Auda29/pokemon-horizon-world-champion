HorizonWorldStadium_Lobby_MapScripts::
    map_script MAP_SCRIPT_ON_TRANSITION, HorizonWorld_SetRespawn
    map_script MAP_SCRIPT_ON_RESUME, CableClub_OnResume
    .byte 0

HorizonWorldStadium_HallOfChampions_MapScripts::
    .byte 0

HorizonWorldStadium_Plaza_MapScripts::
    .byte 0

HorizonWorld_SetRespawn:
    setrespawn HEAL_LOCATION_HORIZON_WORLD_STADIUM
    end

HorizonWorld_Envoy::
    lock
    faceplayer
    specialvar VAR_RESULT, HorizonM5_HasAllQualifications
    goto_if_eq VAR_RESULT, FALSE, HorizonWorld_Unqualified
    call HorizonWorld_BufferEnvoyGreeting
    specialvar VAR_RESULT, HorizonM5_IsWorldChampion
    goto_if_eq VAR_RESULT, TRUE, HorizonWorld_ChampionBoard
    msgbox HorizonWorld_BoardText, MSGBOX_YESNO
    goto HorizonWorld_BoardChoice
HorizonWorld_ChampionBoard:
    msgbox HorizonWorld_ChampionBoardText, MSGBOX_YESNO
HorizonWorld_BoardChoice:
    goto_if_ne VAR_RESULT, YES, HorizonWorld_Close
    specialvar VAR_RESULT, HorizonM5_SpecialBoard
    goto_if_eq VAR_RESULT, FALSE, HorizonWorld_Unqualified
    waitstate
    end

HorizonWorld_Unqualified:
    specialvar VAR_RESULT, HorizonM5_GetMissingQualificationMask
    goto_if_eq VAR_RESULT, 7, HorizonWorld_ShowProgress
    msgbox HorizonWorld_SealGreeting, MSGBOX_DEFAULT
HorizonWorld_ShowProgress:
    special HorizonM5_SpecialQualificationNumbers
    msgbox HorizonWorld_QualificationNumbersText, MSGBOX_DEFAULT
    special HorizonM5_SpecialQualificationStatus
    msgbox HorizonWorld_QualificationStatusText, MSGBOX_DEFAULT
    goto HorizonWorld_Close

HorizonWorld_Registrar::
    lock
    faceplayer
    specialvar VAR_RESULT, HorizonM5_HasAllQualifications
    goto_if_eq VAR_RESULT, FALSE, HorizonWorld_Unqualified
    specialvar VAR_RESULT, HorizonM5_GetBracketState
    goto_if_ne VAR_RESULT, 0, HorizonWorld_ActiveBracket
    specialvar VAR_RESULT, HorizonM5_IsWorldChampion
    goto_if_eq VAR_RESULT, TRUE, HorizonWorld_LobbyGifts
    msgbox HorizonWorld_RulesText, MSGBOX_YESNO
    goto_if_ne VAR_RESULT, YES, HorizonWorld_Close
    setvar VAR_0x8004, 0
    goto HorizonWorld_StartBracket

HorizonWorld_LobbyGifts:
    call HorizonWorld_ClaimGifts
HorizonWorld_TitleDefense:
    specialvar VAR_0x8004, HorizonM5_GetTitleCount
    buffernumberstring STR_VAR_1, VAR_0x8004
    message HorizonWorld_DefenseText
    waitmessage
    dynmultipush HorizonWorld_CanonicalText, 0
    dynmultipush HorizonWorld_ChallengerText, 1
    dynmultipush HorizonWorld_AlternatingText, 2
    dynmultipush HorizonWorld_CancelText, 127
    dynmultistack 0, 0, FALSE, 4, 0, 0, DYN_MULTICHOICE_CB_NONE
    goto_if_gt VAR_RESULT, 2, HorizonWorld_Close
    copyvar VAR_0x8004, VAR_RESULT

HorizonWorld_StartBracket:
    specialvar VAR_RESULT, HorizonM5_SpecialBeginBracket
    goto_if_eq VAR_RESULT, FALSE, HorizonWorld_Close
    closemessage
    hidefollower
    playse SE_PIN
    applymovement 3, HorizonWorld_Notice
    waitmovement 3
    msgbox HorizonWorld_AnnouncementText, MSGBOX_DEFAULT
    closemessage
    playfanfare MUS_OBTAIN_SYMBOL
    special HealPlayerParty
    waitfanfare
    clearflag FLAG_SAFE_FOLLOWER_MOVEMENT
    goto HorizonWorld_ResumeBracket

HorizonWorld_ActiveBracket:
    message HorizonWorld_ActiveText
    waitmessage
    dynmultipush HorizonWorld_ResumeText, 0
    dynmultipush HorizonWorld_ForfeitText, 1
    dynmultipush HorizonWorld_CancelText, 127
    dynmultistack 0, 0, FALSE, 3, 0, 0, DYN_MULTICHOICE_CB_NONE
    goto_if_eq VAR_RESULT, 0, HorizonWorld_ResumeBracket
    goto_if_eq VAR_RESULT, 1, HorizonWorld_Forfeit
    goto HorizonWorld_Close

HorizonWorld_ResumeBracket:
    specialvar VAR_RESULT, HorizonM5_SpecialResumeBracket
    goto_if_eq VAR_RESULT, FALSE, HorizonWorld_Close
    waitstate
    end

HorizonWorld_Forfeit::
    lockall
    msgbox HorizonWorld_ForfeitConfirmText, MSGBOX_YESNO
    goto_if_ne VAR_RESULT, YES, HorizonWorld_Close
    closemessage
    special HealPlayerParty
    special HorizonM5_AbortOrLoseBracket
    warp MAP_HORIZON_WORLD_STADIUM_LOBBY, 8, 9
    waitstate
    end

HorizonWorld_RoundFinished:
    msgbox HorizonWorld_RoundFinishedText, MSGBOX_DEFAULT
    goto HorizonWorld_Close

HorizonWorld_Charter::
    lock
    faceplayer
    message HorizonWorld_CharterText
    waitmessage
    setvar VAR_0x8004, 0
    specialvar VAR_RESULT, HorizonM5_SpecialHasCharterPort
    call_if_eq VAR_RESULT, TRUE, HorizonWorld_OfferOlivine
    setvar VAR_0x8004, 1
    specialvar VAR_RESULT, HorizonM5_SpecialHasCharterPort
    call_if_eq VAR_RESULT, TRUE, HorizonWorld_OfferVermilion
    setvar VAR_0x8004, 2
    specialvar VAR_RESULT, HorizonM5_SpecialHasCharterPort
    call_if_eq VAR_RESULT, TRUE, HorizonWorld_OfferSlateport
    setvar VAR_0x8004, 3
    specialvar VAR_RESULT, HorizonM5_SpecialHasCharterPort
    call_if_eq VAR_RESULT, TRUE, HorizonWorld_OfferCanalave
    dynmultipush HorizonWorld_DepartureText, 4
    dynmultipush HorizonWorld_CancelText, 127
    dynmultistack 0, 0, FALSE, 6, 0, 0, DYN_MULTICHOICE_CB_NONE
    goto_if_gt VAR_RESULT, 4, HorizonWorld_Close
    copyvar VAR_0x8004, VAR_RESULT
    specialvar VAR_RESULT, HorizonM5_SpecialCharterReturn
    goto_if_eq VAR_RESULT, FALSE, HorizonWorld_Close
    waitstate
    end

HorizonWorld_OfferOlivine:
    dynmultipush HorizonWorld_OlivineText, 0
    return

HorizonWorld_OfferVermilion:
    dynmultipush HorizonWorld_VermilionText, 1
    return

HorizonWorld_OfferSlateport:
    dynmultipush HorizonWorld_SlateportText, 2
    return

HorizonWorld_OfferCanalave:
    dynmultipush HorizonWorld_CanalaveText, 3
    return

HorizonWorld_Nurse::
    setvar VAR_0x800B, 1
    call Common_EventScript_PkmnCenterNurse
    setrespawn HEAL_LOCATION_HORIZON_WORLD_STADIUM
    waitmessage
    waitbuttonpress
    goto HorizonWorld_Close

HorizonWorld_StadiumSign::
    msgbox HorizonWorld_SignText, MSGBOX_SIGN
    end

HorizonWorld_PlazaMonument::
    lockall
    specialvar VAR_RESULT, HorizonM5_IsWorldChampion
    goto_if_eq VAR_RESULT, TRUE, HorizonWorld_PlazaChampionMonument
    msgbox HorizonWorld_PlazaInscription, MSGBOX_DEFAULT
    goto HorizonWorld_Close

HorizonWorld_PlazaChampionMonument:
    specialvar VAR_0x8004, HorizonM5_GetTitleCount
    buffernumberstring STR_VAR_1, VAR_0x8004
    msgbox HorizonWorld_PlazaChampionInscription, MSGBOX_DEFAULT
    goto HorizonWorld_Close

HorizonWorld_PlazaJohto::
    lock
    faceplayer
    specialvar VAR_RESULT, HorizonM5_IsWorldChampion
    loadword 0, HorizonWorld_PlazaJohtoText
    goto_if_eq VAR_RESULT, FALSE, HorizonWorld_PlazaSpectator
    loadword 0, HorizonWorld_PlazaJohtoChampionText
    goto HorizonWorld_PlazaSpectator
HorizonWorld_PlazaKanto::
    lock
    faceplayer
    specialvar VAR_RESULT, HorizonM5_IsWorldChampion
    loadword 0, HorizonWorld_PlazaKantoText
    goto_if_eq VAR_RESULT, FALSE, HorizonWorld_PlazaSpectator
    loadword 0, HorizonWorld_PlazaKantoChampionText
    goto HorizonWorld_PlazaSpectator
HorizonWorld_PlazaHoenn::
    lock
    faceplayer
    specialvar VAR_RESULT, HorizonM5_IsWorldChampion
    loadword 0, HorizonWorld_PlazaHoennText
    goto_if_eq VAR_RESULT, FALSE, HorizonWorld_PlazaSpectator
    loadword 0, HorizonWorld_PlazaHoennChampionText
    goto HorizonWorld_PlazaSpectator
HorizonWorld_PlazaSinnoh::
    lock
    faceplayer
    specialvar VAR_RESULT, HorizonM5_IsWorldChampion
    loadword 0, HorizonWorld_PlazaSinnohText
    goto_if_eq VAR_RESULT, FALSE, HorizonWorld_PlazaSpectator
    loadword 0, HorizonWorld_PlazaSinnohChampionText
    goto HorizonWorld_PlazaSpectator
HorizonWorld_PlazaSpectator:
    callstd MSGBOX_DEFAULT
    goto HorizonWorld_Close

HorizonWorld_Mart::
    lock
    faceplayer
    message HorizonWorld_MartText
    waitmessage
    pokemart HorizonWorld_MartStock
    msgbox gText_PleaseComeAgain, MSGBOX_DEFAULT
    goto HorizonWorld_Close

HorizonWorld_Reminder::
HorizonM5_MoveReminder::
    lockall
    faceplayer
HorizonWorld_ReminderMenu:
    message HorizonWorld_ReminderText
    waitmessage
    dynmultipush MoveRelearner_Text_LevelUpMoves, 0
    dynmultipush MoveRelearner_Text_EggMoves, 1
    dynmultipush HorizonWorld_CancelText, 127
    dynmultistack 0, 0, FALSE, 3, 0, 0, DYN_MULTICHOICE_CB_NONE
    goto_if_gt VAR_RESULT, 1, HorizonWorld_Close
    goto_if_eq VAR_RESULT, 1, HorizonWorld_RemindEggMove
    setmoverelearnerstate MOVE_RELEARNER_LEVEL_UP_MOVES
    goto HorizonWorld_RemindChooseMon
HorizonWorld_RemindEggMove:
    setmoverelearnerstate MOVE_RELEARNER_EGG_MOVES
HorizonWorld_RemindChooseMon:
    getpartysize
    goto_if_eq VAR_RESULT, 0, HorizonWorld_Close
    msgbox MoveRelearner_Text_ChoosePkmn, MSGBOX_DEFAULT
    chooseboxmon SELECT_PC_MON_MOVE_RELEARNER
    waitstate
    goto_if_eq VAR_0x8004, PARTY_NOTHING_CHOSEN, HorizonWorld_ReminderMenu
    special IsSelectedMonEgg
    goto_if_eq VAR_RESULT, TRUE, HorizonWorld_NoMoves
    special Special_HasMoveToRelearn
    goto_if_eq VAR_RESULT, FALSE, HorizonWorld_NoMoves
    msgbox HorizonWorld_ChooseReminderMoveText, MSGBOX_DEFAULT
    special TeachMoveRelearnerMove
    goto HorizonWorld_ReminderMenu
HorizonWorld_NoMoves:
    msgbox HorizonWorld_NoMovesText, MSGBOX_DEFAULT
    goto HorizonWorld_ReminderMenu

HorizonWorld_Teach:
    goto_if_eq VAR_RESULT, 0, HorizonWorld_Close
    goto_if_eq VAR_RESULT, MULTI_B_PRESSED, HorizonWorld_Close
    copyvar VAR_0x8005, VAR_RESULT
    call HorizonM4_OfferTutorLesson
    goto_if_eq VAR_RESULT, FALSE, HorizonWorld_Close
    msgbox MoveRelearner_Text_ChoosePkmn, MSGBOX_DEFAULT
    call MoveTutor_EventScript_OpenBox
    goto_if_eq VAR_RESULT, FALSE, HorizonWorld_Close
    removemoney HorizonM4TutorPrice
    goto HorizonM4_TutorFinished

HorizonWorld_Notice:
    emote_exclamation_mark
    step_end

HorizonWorld_TurnNorth:
    face_up
    delay_16
    step_end

HorizonWorld_RedAside:
    getplayerxy VAR_0x8004, VAR_0x8005
    goto_if_eq VAR_0x8004, 8, HorizonWorld_RedLeft
    applymovement 1, HorizonWorld_NodRight
    goto HorizonWorld_RedWait
HorizonWorld_RedLeft:
    applymovement 1, HorizonWorld_NodLeft
HorizonWorld_RedWait:
    waitmovement 1
    copyobjectxytoperm 1
    return

HorizonWorld_NodLeft:
    walk_in_place_down
    delay_8
    walk_left
    face_player
    step_end

HorizonWorld_NodRight:
    walk_in_place_down
    delay_8
    walk_right
    face_player
    step_end

HorizonWorld_Gate:
    playse SE_DOOR
    setvar VAR_0x8004, 1
    setvar VAR_0x8005, 0
    setvar VAR_0x8006, 6
    setvar VAR_0x8007, 3
    special ShakeCamera
    waitstate
    special DrawWholeMapView
    return

HorizonWorld_Triumph:
    msgbox HorizonWorld_TriumphText, MSGBOX_DEFAULT
    goto HorizonWorld_Close

HorizonWorld_AnnouncementText:
    .string "The crowd takes up the chant!\n"
    .string "{PLAYER}! {PLAYER}! {PLAYER}!\p"
    .string "Let the quarterfinal begin!$"

HorizonWorld_TriumphText:
    .string "The last gate swings wide.\n"
    .string "Four flags rise above the stands.\p"
    .string "Welcome to the Hall of Champions,\n"
    .string "{PLAYER}!$"

HorizonWorld_Ceremony::
    lock
    faceplayer
    specialvar VAR_RESULT, HorizonM5_GetBracketState
    goto_if_ne VAR_RESULT, 5, HorizonWorld_ReturnFromHall
    msgbox HorizonWorld_CeremonyText, MSGBOX_DEFAULT
    closemessage
    hidefollower
    playfanfare MUS_OBTAIN_BADGE
    playse SE_PIN
    applymovement 2, HorizonWorld_CheerRight
    applymovement 3, HorizonWorld_CheerLeft
    applymovement 4, HorizonWorld_CheerRight
    applymovement 5, HorizonWorld_CheerLeft
    waitmovement 2
    waitmovement 3
    waitmovement 4
    waitmovement 5
    waitfanfare
    specialvar VAR_RESULT, HorizonM5_IsWorldChampion
    goto_if_eq VAR_RESULT, TRUE, HorizonWorld_DefenseCeremony
    msgbox HorizonWorld_OakSpeech, MSGBOX_DEFAULT
    msgbox HorizonWorld_ElmSpeech, MSGBOX_DEFAULT
    msgbox HorizonWorld_BirchSpeech, MSGBOX_DEFAULT
    msgbox HorizonWorld_RowanSpeech, MSGBOX_DEFAULT
    closemessage
    specialvar VAR_RESULT, HorizonM5_SpecialHomeProfessor
    switch VAR_RESULT
    case 0, HorizonWorld_ElmTribute
    case 1, HorizonWorld_OakTribute
    case 2, HorizonWorld_BirchTribute
    case 3, HorizonWorld_RowanTribute
HorizonWorld_Gifts:
    msgbox HorizonWorld_GiftsText, MSGBOX_DEFAULT
HorizonWorld_Record:
    specialvar VAR_RESULT, HorizonM5_SpecialPrepareHall
    goto_if_eq VAR_RESULT, 0, HorizonWorld_Close
    call_if_eq VAR_RESULT, 1, HorizonWorld_ClaimGifts
    specialvar VAR_0x8004, HorizonM5_GetTitleCount
    buffernumberstring STR_VAR_1, VAR_0x8004
    msgbox HorizonWorld_CrownText, MSGBOX_DEFAULT
    closemessage
    fadescreen FADE_TO_BLACK
    clearflag FLAG_SAFE_FOLLOWER_MOVEMENT
    special HorizonM5_SpecialPlayHall
    waitstate
    end

HorizonWorld_DefenseCeremony:
    msgbox HorizonWorld_DefenseCeremonyText, MSGBOX_DEFAULT
    goto HorizonWorld_Record

HorizonWorld_ClaimGifts:
    specialvar VAR_RESULT, HorizonM5_SpecialClaimGifts
    goto_if_eq VAR_RESULT, 3, HorizonWorld_RewardFull
    goto_if_ne VAR_RESULT, 1, HorizonWorld_GiftsDone
HorizonWorld_FirstReward:
    playfanfare MUS_OBTAIN_ITEM
    msgbox HorizonWorld_FirstRewardText, MSGBOX_DEFAULT
    waitfanfare
    return

HorizonWorld_RewardFull:
    msgbox HorizonWorld_RewardFullText, MSGBOX_DEFAULT
HorizonWorld_GiftsDone:
    return

HorizonWorld_CheerRight:
    face_right
    emote_exclamation_mark
    step_end
HorizonWorld_CheerLeft:
    face_left
    emote_exclamation_mark
    step_end

HorizonWorld_StepRight:
    walk_right
    face_player
    step_end
HorizonWorld_StepLeft:
    walk_left
    face_player
    step_end

HorizonWorld_OakSpeech:
    .string "OAK: A Pokédex can tell me what\n"
    .string "lives in Kanto. At Indigo, you\l"
    .string "showed me what they can become!$"
HorizonWorld_ElmSpeech:
    .string "ELM: From New Bark to Mt. Silver,\n"
    .string "you kept pace with your Pokémon.\p"
    .string "Did you see them look back at you\n"
    .string "just now? That's trust, {PLAYER}.$"
HorizonWorld_BirchSpeech:
    .string "BIRCH: Mud on your boots, salt\n"
    .string "in your hair... That's fieldwork!\p"
    .string "You took what you learned out there\n"
    .string "and won the Hoenn League!$"
HorizonWorld_RowanSpeech:
    .string "ROWAN: Halfway up Mt. Coronet,\n"
    .string "even a veteran might lose heart.\p"
    .string "You met Cynthia with the same\n"
    .string "quiet resolve. Sinnoh is proud.$"
HorizonWorld_GiftsText:
    .string "The four regions send these gifts\n"
    .string "for your first World title.\p"
    .string "Please accept a Master Ball\n"
    .string "and Sacred Ash!$"
HorizonWorld_DefenseCeremonyText:
    .string "ELM: You did it again!\n"
    .string "BIRCH: I was up on my seat!\p"
    .string "ROWAN: A fine defense, {PLAYER}.\n"
    .string "OAK: Let's record this team, too!$"
HorizonWorld_CrownText:
    .string "WORLD CHAMPION: {PLAYER}\n"
    .string "Titles won: {STR_VAR_1}\p"
    .string "Let the record show who stood\n"
    .string "beside you on this day!$"

HorizonWorld_ReturnFromHall::
    lockall
    warp MAP_HORIZON_WORLD_STADIUM_LOBBY, 8, 9
    waitstate
    end

HorizonWorld_Close:
    closemessage
    releaseall
    end

HorizonWorld_BoardText:
    .string "All three seals! We've saved you\n"
    .string "a place in the World Championship!\p"
    .string "{STR_VAR_3}\nBoard for the WORLD STADIUM?$"
HorizonWorld_ChampionBoardText:
    .string "Welcome back, WORLD CHAMPION!\n"
    .string "Board for the WORLD STADIUM?$"
HorizonWorld_SealGreeting:
    .string "A qualifying seal! Word of your win\n"
    .string "reached port before you did!$"
HorizonWorld_QualificationNumbersText:
    .string "Let me see your Trainer Card.\n"
    .string "Badges: {STR_VAR_1}/32   Target Level: {STR_VAR_2}$"
HorizonWorld_QualificationStatusText:
    .string "RED: {STR_VAR_1}\n"
    .string "HOENN CHAMPION: {STR_VAR_2}\l"
    .string "SINNOH CHAMPION: {STR_VAR_3}\p"
    .string "Bring me all three seals and I'll\n"
    .string "save you a place on our ship!$"
HorizonWorld_RulesText:
    .string "Win four single battles in a row.\n"
    .string "Your party heals between rounds.\p"
    .string "Lose or leave by the south door\n"
    .string "and the bracket starts over.\p"
    .string "Enter against STEVEN, LANCE,\n"
    .string "CYNTHIA and RED?$"
HorizonWorld_DefenseText:
    .string "WORLD CHAMPION titles: {STR_VAR_1}\n"
    .string "Choose your bracket.$"
HorizonWorld_CanonicalText:
    .string "Canonical Bracket$"
HorizonWorld_ChallengerText:
    .string "Challenger Bracket$"
HorizonWorld_AlternatingText:
    .string "Alternating$"
HorizonWorld_ActiveText:
    .string "Your bracket is still active.$"
HorizonWorld_ResumeText:
    .string "Resume Bracket$"
HorizonWorld_ForfeitText:
    .string "Forfeit$"
HorizonWorld_ForfeitConfirmText:
    .string "Forfeit your bracket and return\n"
    .string "to the STADIUM LOBBY?$"
HorizonWorld_CancelText:
    .string "Cancel$"
HorizonWorld_RoundFinishedText:
    .string "The round is yours!\n"
    .string "The north door is open.$"
HorizonWorld_DefeatText:
    .string "You earned the win!$"
HorizonWorld_CharterText:
    .string "Charter service.\n"
    .string "Where are we headed?$"
HorizonWorld_OlivineText:
    .string "Olivine Harbor$"
HorizonWorld_VermilionText:
    .string "Vermilion Harbor$"
HorizonWorld_SlateportText:
    .string "Slateport Harbor$"
HorizonWorld_CanalaveText:
    .string "Canalave Harbor$"
HorizonWorld_DepartureText:
    .string "Return to Departure$"
HorizonWorld_SignText:
    .string "HORIZON WORLD STADIUM\n"
    .string "Register for a bracket here.$"
HorizonWorld_PlazaInscription:
    .string "Four shores, one Championship.\n"
    .string "Bring the best of every journey.\p"
    .string "Leave a battle worth remembering.$"
HorizonWorld_PlazaChampionInscription:
    .string "WORLD CHAMPION: {PLAYER}\n"
    .string "Titles won: {STR_VAR_1}$"
HorizonWorld_PlazaJohtoText:
    .string "I sailed from OLIVINE to see LANCE.\n"
    .string "His dragons always draw a crowd!$"
HorizonWorld_PlazaKantoText:
    .string "I came from PALLET to see RED.\n"
    .string "I wonder what his team is like now.$"
HorizonWorld_PlazaHoennText:
    .string "I saw STEVEN battle in HOENN.\n"
    .string "Watch how he uses his steel types.$"
HorizonWorld_PlazaSinnohText:
    .string "Our boat left CANALAVE at dawn.\n"
    .string "We made it in time to see CYNTHIA!$"
HorizonWorld_PlazaSpectatorChampionText:
HorizonWorld_PlazaJohtoChampionText:
    .string "{PLAYER}! The ships in Olivine\n"
    .string "sounded their horns for you!$"
HorizonWorld_PlazaKantoChampionText:
    .string "{PLAYER}! Red gave you a nod!\n"
    .string "Wait till I tell everyone in Pallet!$"
HorizonWorld_PlazaHoennChampionText:
    .string "{PLAYER}! You had us on our feet!\n"
    .string "Even the judges from Lilycove!$"
HorizonWorld_PlazaSinnohChampionText:
    .string "{PLAYER}! I promised the lockkeeper\n"
    .string "in Canalave a story. What a finish!$"
HorizonWorld_MartText:
    .string "Welcome to the WORLD PREP MART!$"
HorizonWorld_ReminderText:
    .string "I can remind either kind of move\n"
    .string "for free. What should we review?$"
HorizonWorld_ChooseReminderMoveText:
    .string "Which move should it remember?$"
HorizonWorld_NoMovesText:
    .string "It has no moves of that kind\n"
    .string "to remember.$"
HorizonWorld_TutorText:
    .string "Which move would you like\n"
    .string "to learn for ¥4,000?$"
HorizonWorld_CeremonyText:
    .string "Welcome, {PLAYER}. Listen...\n"
    .string "Four familiar voices are calling!$"
HorizonWorld_FirstRewardText:
    .string "{PLAYER} received a Master Ball\n"
    .string "and Sacred Ash!$"
HorizonWorld_RewardFullText:
    .string "Bag full! The Lobby registrar\n"
    .string "will hold both gifts for you.\p"
    .string "Make room in Items and Poké Balls,\n"
    .string "then speak to him in the Lobby.$"

HorizonM5_PalletHomeTV::
	msgbox HorizonM5_Text_PalletHomeTV, MSGBOX_SIGN
	end
HorizonM5_Text_PalletHomeTV:
	.string "The weather report says it'll be\n"
	.string "clear all the way to VIRIDIAN.$"

HorizonM5_PalletHomeBooks::
	msgbox HorizonM5_Text_PalletHomeBooks, MSGBOX_SIGN
	end
HorizonM5_Text_PalletHomeBooks:
	.string "An old field guide is full of\n"
	.string "handwritten notes about ROUTE 1.$"

HorizonM5_PalletHomeTable::
	msgbox HorizonM5_Text_PalletHomeTable, MSGBOX_SIGN
	end
HorizonM5_Text_PalletHomeTable:
	.string "The table is set for breakfast.$"

HorizonM5_PalletHomePC::
	lockall
	playse SE_PC_ON
	special PlayerPC
	waitstate
	playse SE_PC_OFF
	releaseall
	end

HorizonM5_PalletHomeConsole::
	msgbox HorizonM5_Text_PalletHomeConsole, MSGBOX_SIGN
	end
HorizonM5_Text_PalletHomeConsole:
	.string "There's a SUPER NES here. The\n"
	.string "controller cord is neatly coiled.$"

HorizonM5_PalletHomeBed::
	msgbox HorizonM5_Text_PalletHomeBed, MSGBOX_SIGN
	end
HorizonM5_Text_PalletHomeBed:
	.string "The quilt is tucked in tight.$"

HorizonM5_PalletHomeWallSign::
	msgbox HorizonM5_Text_PalletHomeWallSign, MSGBOX_SIGN
	end
HorizonM5_Text_PalletHomeWallSign:
	.string "Places to go: KANTO, JOHTO,\n"
	.string "HOENN, and SINNOH. Pack a map!$"
