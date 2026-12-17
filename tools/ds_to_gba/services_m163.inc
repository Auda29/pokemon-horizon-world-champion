HorizonM163_Delete::
	lockall
	faceplayer
	msgbox LilycoveCity_MoveDeletersHouse_Text_ICanMakeMonForgetMove, MSGBOX_YESNO
	goto_if_eq VAR_RESULT, YES, LilycoveCity_MoveDeletersHouse_EventScript_ChooseMonAndMoveToForget
	goto LilycoveCity_MoveDeletersHouse_EventScript_ComeAgain

HorizonM163_RestNPC::
	lockall
	faceplayer
	goto HorizonM163_Heal

HorizonM163_Rest::
	lockall
HorizonM163_Heal:
	call HorizonM8_HealParty
	msgbox HorizonM163_Healed, MSGBOX_DEFAULT
	releaseall
	end

HorizonM163_Rate::
	lock
	faceplayer
	call HorizonM163_Bond
	release
	end

HorizonM163_Bond:
	setvar VAR_0x8004, 2
	specialvar VAR_RESULT, HorizonM5_GroomPartner
	switch VAR_RESULT
	case 0, HorizonM163_NoPartner
	case 1, HorizonM163_Low
	case 2, HorizonM163_Mid
	case 3, HorizonM163_High
	msgbox HorizonM163_Max, MSGBOX_DEFAULT
	return
HorizonM163_NoPartner:
	msgbox HorizonM163_None, MSGBOX_DEFAULT
	return
HorizonM163_Low:
	msgbox HorizonM163_Wary, MSGBOX_DEFAULT
	return
HorizonM163_Mid:
	msgbox HorizonM163_Warm, MSGBOX_DEFAULT
	return
HorizonM163_High:
	msgbox HorizonM163_Close, MSGBOX_DEFAULT
	return

HorizonM163_Daisy::
	lock
	faceplayer
	call HorizonM163_Bond
	setvar VAR_0x8004, 0
	specialvar VAR_RESULT, HorizonM5_GroomPartner
	goto_if_ne VAR_RESULT, 2, HorizonM163_End
	goto HorizonM163_OfferMassage
HorizonM163_Massage::
	lock
	faceplayer
	setvar VAR_0x8004, 0
	specialvar VAR_RESULT, HorizonM5_GroomPartner
	goto_if_ne VAR_RESULT, 2, HorizonM163_CheckOnly
HorizonM163_OfferMassage:
	msgbox HorizonM163_Offer, MSGBOX_YESNO
	goto_if_ne VAR_RESULT, YES, HorizonM163_End
	setvar VAR_0x8004, 1
	specialvar VAR_RESULT, HorizonM5_GroomPartner
	msgbox HorizonM163_Done, MSGBOX_DEFAULT
HorizonM163_End:
	release
	end
HorizonM163_CheckOnly:
	call HorizonM163_Bond
	release
	end
