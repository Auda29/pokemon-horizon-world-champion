HorizonM94_LakeLocked::
	msgbox HorizonM94_LakeLockedText, MSGBOX_SIGN
	end
HorizonM94_Quiet::
	msgbox HorizonM94_QuietText, MSGBOX_SIGN
	end
HorizonM94_TempleLocked::
	msgbox HorizonM94_TempleLockedText, MSGBOX_SIGN
	end
HorizonM94_Keeper::
	setflag FLAG_HORIZON_M94_ANCIENT_KEY
	msgbox HorizonM94_KeeperText, MSGBOX_NPC
	end
HorizonM94_Statue::
	msgbox HorizonM94_StatueText, MSGBOX_SIGN
	end
HorizonM94_Sage::
	msgbox HorizonM94_SageText, MSGBOX_NPC
	end

HorizonM94_Orbs::
	goto_if_set FLAG_HORIZON_M94_LUSTROUS, HorizonM94_Done
	msgbox HorizonM94_OrbsText, MSGBOX_DEFAULT
	goto_if_set FLAG_HORIZON_M94_ADAMANT, HorizonM94_Second
	giveitem ITEM_ADAMANT_ORB
	goto_if_eq VAR_RESULT, FALSE, HorizonM94_Full
	setflag FLAG_HORIZON_M94_ADAMANT
HorizonM94_Second:
	giveitem ITEM_LUSTROUS_ORB
	goto_if_eq VAR_RESULT, FALSE, HorizonM94_Full
	setflag FLAG_HORIZON_M94_LUSTROUS
	return
HorizonM94_Full:
	msgbox HorizonM94_FullText, MSGBOX_DEFAULT
HorizonM94_Done:
	return

HorizonM94_Portal::
	lockall
	msgbox HorizonM94_PortalText, MSGBOX_YESNO
	goto_if_eq VAR_RESULT, NO, HorizonM94_Stay
	warp MAP_SINNOH_DISTORTION_WORLD_GIRATINA_ROOM, 255, 12, 5
	waitstate
HorizonM94_Stay:
	releaseall
	end
HorizonM94_Shadow::
	setvar VAR_0x8004, 196
	specialvar VAR_RESULT, HorizonM5_GetSinnohStoryFlag
	goto_if_eq VAR_RESULT, TRUE, HorizonM94_ShadowGone
	msgbox HorizonM94_ShadowText, MSGBOX_SIGN
	end
HorizonM94_ShadowGone:
	msgbox HorizonM94_ShadowGoneText, MSGBOX_SIGN
	end

HorizonM94_Eldritch::
	goto_if_set FLAG_HORIZON_M94_AWAKE, HorizonM94_Again
	goto_if_set FLAG_HORIZON_M94_WING, HorizonM94_Home
	msgbox HorizonM94_EldritchText, MSGBOX_YESNO
	goto HorizonM94_Sail
HorizonM94_Home:
	msgbox HorizonM94_HomeText, MSGBOX_DEFAULT
HorizonM94_Again:
	msgbox HorizonM94_AgainText, MSGBOX_YESNO
HorizonM94_Sail:
	goto_if_eq VAR_RESULT, NO, HorizonM94_Iron
	warp MAP_SINNOH_FULLMOON_ISLAND, 255, 7, 21
	waitstate
	release
	end
HorizonM94_Return::
	lock
	faceplayer
	goto_if_set FLAG_HORIZON_CRESSELIA_CAUGHT, HorizonM94_ReturnWing
	goto_if_unset FLAG_HORIZON_M94_HIDE_CRESSELIA, HorizonM94_ReturnBoat
HorizonM94_ReturnWing:
	call HorizonM94_Wing
HorizonM94_ReturnBoat:
	msgbox HorizonM94_ReturnText, MSGBOX_YESNO
	goto_if_eq VAR_RESULT, NO, HorizonM94_End
	warp MAP_SINNOH_CANALAVE_CITY, 255, 13, 47
	waitstate
HorizonM94_End:
	release
	end
HorizonM94_Wing::
	goto_if_set FLAG_HORIZON_M94_WING, HorizonM94_Done
	msgbox HorizonM94_WingText, MSGBOX_DEFAULT
	giveitem ITEM_HORIZON_LUNAR_WING
	goto_if_eq VAR_RESULT, FALSE, HorizonM94_WingFull
	setflag FLAG_HORIZON_M94_WING
	return
HorizonM94_WingFull:
	msgbox HorizonM94_WingFullText, MSGBOX_DEFAULT
	return
HorizonM94_Child::
	goto_if_set FLAG_HORIZON_M94_AWAKE, HorizonM94_ChildAwake
	msgbox HorizonM94_AsleepText, MSGBOX_SIGN
	end
HorizonM94_ChildAwake:
	msgbox HorizonM94_MorningText, MSGBOX_NPC
	end
HorizonM94_Family::
	lock
	faceplayer
	goto_if_set FLAG_HORIZON_M94_AWAKE, HorizonM94_Awake
	goto_if_set FLAG_HORIZON_M94_WING, HorizonM94_Wake
	msgbox HorizonM94_FamilyText, MSGBOX_DEFAULT
	goto HorizonM94_End
HorizonM94_Wake:
	removeitem ITEM_HORIZON_LUNAR_WING, 1
	setflag FLAG_HORIZON_M94_AWAKE
	msgbox HorizonM94_WakeText, MSGBOX_DEFAULT
	goto HorizonM94_End
HorizonM94_Awake:
	msgbox HorizonM94_AwakeText, MSGBOX_DEFAULT
	goto HorizonM94_End
