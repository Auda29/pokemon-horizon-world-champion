HorizonM166_Miltank::
	lock
	faceplayer
	goto_if_set {Miltank}, HorizonM166_Moo
	msgbox HorizonM166_CureText, MSGBOX_YESNO
	goto_if_ne VAR_RESULT, YES, HorizonM166_End
	checkitem ITEM_ORAN_BERRY
	goto_if_eq VAR_RESULT, FALSE, HorizonM166_Hungry
	removeitem ITEM_ORAN_BERRY
	goto_if_eq VAR_RESULT, FALSE, HorizonM166_End
	setflag {Miltank}
	playmoncry SPECIES_MILTANK, CRY_MODE_ENCOUNTER
	msgbox HorizonM166_BetterText, MSGBOX_DEFAULT
	goto HorizonM166_End
HorizonM166_Hungry:
	msgbox HorizonM166_HungryText, MSGBOX_DEFAULT
	goto HorizonM166_End
HorizonM166_Moo:
	msgbox HorizonM166_MooText, MSGBOX_DEFAULT
	goto HorizonM166_End

HorizonM166_Milk::
	lock
	faceplayer
	goto_if_set {Miltank}, HorizonM166_Sale
	msgbox HorizonM166_SickText, MSGBOX_DEFAULT
	goto HorizonM166_End
HorizonM166_Sale:
	showmoneybox 0, 0
	message HorizonM166_SaleText
	waitmessage
	dynmultipush HorizonM166_OneText, 1
	dynmultipush HorizonM166_TwelveText, 12
	dynmultipush HorizonWorld_CancelText, 127
	dynmultistack 0, 5, FALSE, 3, 0, 0, DYN_MULTICHOICE_CB_NONE
	goto_if_eq VAR_RESULT, 12, HorizonM166_Dozen
	goto_if_ne VAR_RESULT, 1, HorizonM166_SaleEnd
	checkmoney 500
	goto_if_eq VAR_RESULT, FALSE, HorizonM166_Money
	checkitemspace ITEM_MOOMOO_MILK
	goto_if_eq VAR_RESULT, FALSE, HorizonM166_SaleFull
	giveitem ITEM_MOOMOO_MILK
	goto_if_eq VAR_RESULT, FALSE, HorizonM166_SaleEnd
	removemoney 500
	goto HorizonM166_Paid
HorizonM166_Dozen:
	checkmoney 6000
	goto_if_eq VAR_RESULT, FALSE, HorizonM166_Money
	checkitemspace ITEM_MOOMOO_MILK, 12
	goto_if_eq VAR_RESULT, FALSE, HorizonM166_SaleFull
	giveitem ITEM_MOOMOO_MILK, 12
	goto_if_eq VAR_RESULT, FALSE, HorizonM166_SaleEnd
	removemoney 6000
HorizonM166_Paid:
	updatemoneybox
	delay 30
	goto HorizonM166_SaleEnd
HorizonM166_SaleFull:
	msgbox HorizonM166_FullText, MSGBOX_DEFAULT
	goto HorizonM166_SaleEnd
HorizonM166_Money:
	msgbox HorizonM166_MoneyText, MSGBOX_DEFAULT
HorizonM166_SaleEnd:
	hidemoneybox
	goto HorizonM166_End

HorizonM166_Power::
	lock
	faceplayer
	goto_if_set {HiddenPower}, HorizonM166_Learn
	checkitem ITEM_TM10
	goto_if_eq VAR_RESULT, TRUE, HorizonM166_Learn
	msgbox HorizonM166_TMText, MSGBOX_DEFAULT
	checkitemspace ITEM_TM10
	goto_if_eq VAR_RESULT, FALSE, HorizonM166_Full
	giveitem ITEM_TM10
	goto_if_eq VAR_RESULT, FALSE, HorizonM166_End
	setflag {HiddenPower}
HorizonM166_Learn:
	msgbox HorizonM166_LearnText, MSGBOX_DEFAULT
	goto HorizonM166_End

HorizonM166_Kurt::
	message HorizonM166_CraftText
	waitmessage
	dynmultipush HorizonM166_PickText, 1
	dynmultipush HorizonM166_MakeText, 2
	dynmultipush HorizonWorld_CancelText, 127
	dynmultistack 0, 0, FALSE, 3, 0, 0, DYN_MULTICHOICE_CB_NONE
	goto_if_eq VAR_RESULT, 1, HorizonM166_Pick
	goto_if_eq VAR_RESULT, 2, HorizonM166_Make
	goto HorizonM166_End
HorizonM166_Missing:
	msgbox HorizonM166_MissingText, MSGBOX_DEFAULT
	goto HorizonM166_End
HorizonM166_Full:
	msgbox HorizonM166_FullText, MSGBOX_DEFAULT
HorizonM166_End:
	release
	end
