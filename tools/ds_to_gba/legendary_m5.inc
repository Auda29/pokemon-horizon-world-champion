	.ifdef HorizonM5Enabled

	@ Model B static encounters share the preparation and battle return.
	.macro horizon_static_battle species:req, floor:req, offset:req, cap:req, intro:req, start:req, failed:req, prepare=HorizonM5_PrepareLegendaryBattle, scene
	lock
	faceplayer
	.ifnb \scene
	call \scene
	.endif
	playmoncry \species, CRY_MODE_ENCOUNTER
	msgbox \intro, MSGBOX_DEFAULT
	waitmoncry
	closemessage
	setvar VAR_0x8004, \species
	setvar VAR_0x8005, \floor
	setvar VAR_0x8006, \offset
	setvar VAR_0x8007, \cap
	specialvar VAR_RESULT, \prepare
	goto_if_eq VAR_RESULT, 0, \failed
	setflag FLAG_SYS_CTRL_OBJ_DELETE
	special \start
	clearflag FLAG_SYS_CTRL_OBJ_DELETE
	specialvar VAR_RESULT, GetBattleOutcome
	.endm

	.macro horizon_legendary label:req, species:req, floor:req, offset:req, cap:req, caught:req, hide:req, johto_gate
	.global \label
\label:
	.ifnb \johto_gate
	setvar VAR_0x8004, \johto_gate
	specialvar VAR_RESULT, HorizonM2b_GetStoryFlag
	goto_if_eq VAR_RESULT, FALSE, \label\()_End
	goto_if_set \caught, \label\()_End
	.endif
	horizon_static_battle \species, \floor, \offset, \cap, \label\()_Intro, BattleSetup_StartLegendaryBattle, \label\()_End
	goto_if_eq VAR_RESULT, B_OUTCOME_CAUGHT, \label\()_Caught
	goto_if_eq VAR_RESULT, B_OUTCOME_WON, \label\()_Withdraw
	goto_if_eq VAR_RESULT, B_OUTCOME_RAN, \label\()_Withdraw
	goto_if_eq VAR_RESULT, B_OUTCOME_PLAYER_TELEPORTED, \label\()_Withdraw
	goto_if_eq VAR_RESULT, B_OUTCOME_MON_TELEPORTED, \label\()_Withdraw
\label\()_End:
	release
	end
\label\()_Caught:
	setflag \caught
	removeobject VAR_LAST_TALKED
	release
	end
\label\()_Withdraw:
	removeobject VAR_LAST_TALKED
	msgbox \label\()_Withdrawal, MSGBOX_DEFAULT
	release
	end

	@ Restore visibility from the story and catch receipts before templates spawn.
	.global \label\()_OnEntry
\label\()_OnEntry:
	.ifnb \johto_gate
	setvar VAR_0x8004, \johto_gate
	specialvar VAR_RESULT, HorizonM2b_GetStoryFlag
	goto_if_eq VAR_RESULT, FALSE, \label\()_Hide
	goto_if_set \caught, \label\()_Hide
	clearflag \hide
	return
\label\()_Hide:
	setflag \hide
	.else
	goto_if_unset \caught, \label\()_EntryDone
	setflag \hide
\label\()_EntryDone:
	.endif
	return
	.endm

	.macro horizon_electrode label:req
	.global \label
\label:
	horizon_static_battle SPECIES_ELECTRODE, 30, 0, 65, HorizonM91_Electrode_Intro, BattleSetup_StartScriptedWildBattle, \label\()_End
	goto_if_eq VAR_RESULT, B_OUTCOME_CAUGHT, \label\()_Clear
	special HorizonM5_WithdrawStatic
	goto \label\()_End
\label\()_Clear:
	@ Only a catch sets this template's permanent flag.
	removeobject VAR_LAST_TALKED
\label\()_End:
	release
	end
	.endm

	.endif

	.ifdef HorizonM5Enabled
	.macro horizon_prepare_story species:req, floor:req
	setvar VAR_0x8004, \species
	setvar VAR_0x8005, \floor
	setvar VAR_0x8006, 0
	setvar VAR_0x8007, 65
	specialvar VAR_RESULT, HorizonM5_PrepareLegendaryBattle
	.endm

HorizonM5_Withdraw::
	special HorizonM5_WithdrawStatic
	release
	end

HorizonM5_FinishStatic::
	specialvar VAR_RESULT, GetBattleOutcome
	goto_if_eq VAR_RESULT, B_OUTCOME_CAUGHT, HorizonM5_RetireStatic
	special HorizonM5_WithdrawStatic
	return
HorizonM5_RetireStatic:
	removeobject VAR_LAST_TALKED
	return
HorizonM5_RageAgainText::
	.string "A red fin breaks the surface.\nGYARADOS rises to meet you!$"
	.endif
