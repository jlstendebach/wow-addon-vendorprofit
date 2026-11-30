"""Loads VendorProfit into a stubbed WoW client + Auctionator (real Lua 5.1)
and checks the Vendor Profit and Vendor Profit (route) lines.

The stub mirrors how Auctionator's crafting info frame is created and
refreshed, but it is not the real client: anything here still needs checking
in game.

    pip install lupa
    python tests/test.py
"""
import pathlib
import re
import sys

from lupa import lua51

ADDON = pathlib.Path(__file__).resolve().parent.parent / "VendorProfit"
HERE = pathlib.Path(__file__).resolve().parent
TOC = (ADDON / "VendorProfit.toc").read_text()
# The files it loads, in order, as paths in the addon folder (the .toc writes
# them the game's way, Core\Core.lua).
FILES = [f.replace("\\", "/") for f in re.findall(r"^([\w\\]+\.lua)\s*$", TOC, re.M)]
TOC_VERSION = re.search(r"^## Version: (.+)$", TOC, re.M).group(1).strip()

results = []


def check(label, cond):
    results.append((label, bool(cond)))
    print(("PASS " if cond else "FAIL ") + label)

def tooltip_at(owner, region):
    """The tooltip sits on top of the row, from the top right of region."""
    point = ev("GameTooltip.point")
    return (ev("GameTooltip.anchor") == "ANCHOR_NONE" and point is not None
            and point[1] == "BOTTOMLEFT" and ev("GameTooltip.point[2] == %s" % owner) and point[3] == "TOPLEFT"
            and point[4] == ev("%s:GetRight() - %s:GetLeft()" % (region, owner)) and point[5] == 0)

# Where a column's text or heading sits across the list, from its anchor:
# left and right edges, from the list's left edge.
SPAN = """function __Span(region, page)
    local p, w = region.__point, region:GetWidth()
    local left
    if p[2] == page.list then
        left = p[1] == "TOPLEFT" and p[4] or page.list:GetWidth() + p[4] - w
    else
        -- Headings are placed on the page: the list starts the page's 16 and
        -- the scroll box's 6 in.
        left = p[4] - 16 - 6 - (p[1] == "TOPRIGHT" and w or 0)
    end
    return left, left + w
end"""

def columns_apart(page, regions):
    """The regions (left to right) sit inside the list, at least the column
    gap apart, and their text fits without being cut short."""
    ev("(function() %s end)()" % SPAN.replace("function __Span", "__Span = function"))
    spans = [ev("__Span(%s, %s)" % (r, page)) for r in regions]
    gap = ev("VendorProfit.Columns.GAP")
    fits = all(ev("__stub.TextWidth(%s:GetText()) <= %s:GetWidth()" % (r, r)) for r in regions)
    return (gap >= 10 and spans[0][0] >= 0 and spans[-1][1] <= ev(page + ".list:GetWidth()") and fits
            and all(b[0] - a[1] >= gap for a, b in zip(spans, spans[1:])))

def sorted_headings_fit(headings):
    """Each heading still fits its column with the sort arrow added."""
    return all(ev("__stub.TextWidth(VendorProfit.Columns.SortedText(%s.label, %s)) <= %s:GetWidth()" % (h, up, h))
               for h in headings for up in ("true", "false"))




ADDED_GLOBALS = set()   # every global the addon's files define as they load

def client(before_load=""):
    """A fresh client with VendorProfit loaded. before_load runs after the
    stub and before the addon, to change what the addon sees at load."""
    lua = lua51.LuaRuntime(unpack_returned_tuples=True)
    lua.execute((HERE / "wowstub.lua").read_text())
    lua.execute('__stub.metadata.VendorProfit = { Version = "%s" }' % TOC_VERSION)
    lua.execute(before_load)
    ns = lua.eval("{}")
    loader = lua.execute("return function(src, name) return assert(loadstring(src, name)) end")
    names = "(function() local t = {} for k in pairs(_G) do t[#t + 1] = tostring(k) end return t end)()"
    before = set(lua.eval(names).values())
    for name in FILES:
        loader((ADDON / name).read_text(), "@" + name)("VendorProfit", ns)
    ADDED_GLOBALS.update(set(lua.eval(names).values()) - before)
    # The tests' handle on the addon. The game has no such global: the addon
    # keeps its table private (ns).
    lua.globals().VendorProfit = ns.VendorProfit
    # Coins as letters, so money reads "5s 07c" in the checks.
    lua.execute('VendorProfit.COINS = { gold = "g", silver = "s", copper = "c" }')
    lua.execute('__stub.Fire("ADDON_LOADED", "VendorProfit")')
    lua.execute('__stub.Fire("PLAYER_LOGIN")')
    return lua.execute, lua.eval


# Rough Bronze Cuirass: 7 Bronze Bars. Values are copper.
CUIRASS = """{
    recipeID = 2670, name = "Rough Bronze Cuirass", itemLink = "item:2866", quantityMin = 1,
    reagents = { { itemID = 2841, quantity = 7 } },
}"""

run, ev = client()
LINE = "AuctionatorCraftingInfoProfessionsFrame.VendorProfitLine"

# --- Loading and attaching ---------------------------------------------------
check("files loaded in toc order", FILES == ["Core/Core.lua", "Core/Events.lua", "Core/AuctionHouse.lua", "Core/MailWatcher.lua", "Core/VendorWatcher.lua", "UI/ScrollBox.lua", "Core/VendorPrices.lua", "CraftingScreen/CraftingInfo.lua", "CraftingScreen/VendorLine.lua", "Crafting/Recipes.lua", "Crafting/Route.lua", "CraftingScreen/RouteSection.lua", "Core/Inventory.lua", "Production/Plan.lua", "Production/Order.lua", "CraftingScreen/QueueButton.lua", "CraftingScreen/SearchButton.lua", "Production/Shopper.lua", "Production/Poster.lua", "Production/Crafter.lua", "UI/OpenButton.lua", "Production/Banker.lua", "Production/Merchant.lua", "Core/Auctions.lua", "Ledger/History.lua", "Gold/Gold.lua", "UI/Panel.lua", "Production/ProductionPage.lua", "UI/MinimapButton.lua", "UI/Columns.lua", "Crafting/TurnIns.lua", "BestCrafts/BestCrafts.lua", "BestCrafts/ProfessionCycle.lua", "BestCrafts/BestPanel.lua", "Ledger/HistoryPanel.lua", "Ledger/PurchasePanel.lua", "Gold/GoldPanel.lua"])
on_disk = sorted(f.relative_to(ADDON).as_posix() for f in ADDON.rglob("*.lua"))
check("the .toc loads every file in the addon's folders, and only those", on_disk == sorted(FILES))
# The README's file list, one table per folder, has every file under its own.
readme = (ADDON.parent / "README.md").read_text()
listed = {"%s/%s" % (folder, f) for folder, table in re.findall(r"^\*\*`(\w+)/`\*\*[^\n]*\n\n((?:\|[^\n]*\n)+)", readme, re.M)
          for f in re.findall(r"^\| `(\w+\.lua)` \|", table, re.M)}
check("the README lists every file under its folder", listed == set(FILES))
check("version read from the .toc", ev("VendorProfit.VERSION") == TOC_VERSION)
check("the .toc keeps the placeholder; releases and deploys stamp the real version", TOC_VERSION == "@project-version@")
check("not attached before the professions window opens", not ev("VendorProfit.CraftingInfo.IsAttached()"))
run('__stub.Fire("TRADE_SKILL_SHOW")')
check("attached when Auctionator makes its frame", ev("VendorProfit.CraftingInfo.IsAttached()"))
check("line added to Auctionator's frame", ev(LINE) is not None)
check("line anchored under Auctionator's text",
      ev(LINE + ".__point[2] == AuctionatorCraftingInfoProfessionsFrame.Total"))
run('__stub.Fire("TRADE_SKILL_SHOW")')
check("opening again causes no errors", ev("#__stub.errors") == 0)

# --- Loss: Rough Bronze Cuirass ---------------------------------------------
run('__stub.items["item:2866"] = { sellPrice = 147, cached = true }')
run('__stub.auctionPrices[2841] = 177')  # Bronze Bar, 1s 77c each -> 12s 39c
run('__stub.SetRecipe(%s)' % CUIRASS)
check("line shown", ev(LINE + ":IsShown()"))
text = ev(LINE + ":GetText()")
check("loss shown in red as -10s 92c", text == "Vendor Profit: |cffff2020-10s 92c|r")
check("Auctionator's own lines untouched",
      ev("AuctionatorCraftingInfoProfessionsFrame.Total:GetText()") == "To Craft: x\nProfit: y")
r = ev("VendorProfit.CraftingInfo.Calculate(ProfessionsFrame.CraftingPage.SchematicForm)")
check("result: sell 147 x 1 - cost 1239", r.sellPrice == 147 and r.count == 1 and r.cost == 1239 and r.profit == -1092)

# --- Profit, several made ----------------------------------------------------
run('__stub.items["item:3470"] = { sellPrice = 30, cached = true }')
run('__stub.vendorPrices[2835] = 8')
run('''__stub.SetRecipe({
    recipeID = 3320, itemLink = "item:3470", quantityMin = 3,
    reagents = { { itemID = 2835, quantity = 2 } },
})''')
check("profit counts every item made: 30 x 3 - 16 = 74c",
      ev(LINE + ":GetText()") == "Vendor Profit: |cffffffff74c|r")

# --- Uses Auctionator's craft cost, so it matches To Craft -------------------
run('__stub.craftCostOverride = 50')
run('AuctionatorCraftingInfoProfessionsFrame:UpdateTotal()')
check("cost comes from Auctionator's CalculateCraftCost", ev("VendorProfit.CraftingInfo.Calculate(ProfessionsFrame.CraftingPage.SchematicForm).cost") == 50)
check("line follows Auctionator's refresh", ev(LINE + ":GetText()") == "Vendor Profit: |cffffffff40c|r")
run('__stub.craftCostOverride = nil')

# --- Missing reagent prices --------------------------------------------------
run('''__stub.SetRecipe({
    recipeID = 3321, itemLink = "item:3470", quantityMin = 1,
    reagents = { { itemID = 2835, quantity = 1 }, { itemID = 9999, quantity = 1 } },
})''')
check("warns when a reagent has no price",
      ev(LINE + ":GetText()") == "Vendor Profit: |cffffffff22c|r |cffff2020(missing reagent prices)|r")
run('''__stub.SetRecipe({
    recipeID = 3322, itemLink = "item:3470", quantityMin = 1,
    reagents = { { itemID = 2835, quantity = 1 }, { itemID = 9999, quantity = 1, optional = true } },
})''')
check("optional reagents without a price don't warn", "missing" not in ev(LINE + ":GetText()"))

# --- Items vendors won't buy -------------------------------------------------
run('__stub.items["item:5000"] = { sellPrice = 0, cached = true }')
run('__stub.SetRecipe({ recipeID = 4000, itemLink = "item:5000", quantityMin = 1, reagents = { { itemID = 2835, quantity = 1 } } })')
check("no vendor price says so in grey",
      ev(LINE + ":GetText()") == "Vendor Profit: |cff808080can't be sold to vendors|r")

# --- Recipes that make no item -------------------------------------------------
run('__stub.SetRecipe({ recipeID = 4001, itemLink = nil, quantityMin = 1, reagents = { { itemID = 2835, quantity = 1 } } })')
check("no item made: line hidden", not ev(LINE + ":IsShown()"))
run('__stub.SetRecipe({ recipeID = 4002, itemLink = "item:3470", isEnchant = true, quantityMin = 1, reagents = { { itemID = 2835, quantity = 1 } } })')
check("enchant: line hidden", not ev(LINE + ":IsShown()"))

# --- Item info not cached yet ------------------------------------------------
run('__stub.items["item:6000"] = { sellPrice = 500, cached = false }')
run('__stub.SetRecipe({ recipeID = 4003, itemLink = "item:6000", quantityMin = 1, reagents = { { itemID = 2835, quantity = 1 } } })')
check("uncached item: hidden while loading", not ev(LINE + ":IsShown()"))
run('AuctionatorCraftingInfoProfessionsFrame:UpdateTotal()')
check("only one load request per item", ev('#__stub.loadCallbacks["item:6000"]') == 1)
run('__stub.LoadItem("item:6000")')
check("shown once the item loads", ev(LINE + ":GetText()") == "Vendor Profit: |cffffffff4s 92c|r" and ev(LINE + ":IsShown()"))

run('__stub.items["item:6001"] = { sellPrice = 100, cached = false }')
run('__stub.SetRecipe({ recipeID = 4004, itemLink = "item:6001", quantityMin = 1, reagents = { { itemID = 2835, quantity = 1 } } })')
run('__stub.SetRecipe(%s)' % CUIRASS)
run('__stub.LoadItem("item:6001")')
check("a late load for another recipe still shows the current one", "-10s 92c" in ev(LINE + ":GetText()"))

# --- Hidden frame and errors -------------------------------------------------
run('__stub.SetRecipe(nil)')
check("hidden Auctionator frame: refresh does nothing", ev("(function() VendorProfit.CraftingInfo.Refresh() return #__stub.errors end)()") == 0)
run('__stub.SetRecipe(%s)' % CUIRASS)
run('C_TradeSkillUI.GetRecipeSchematic = function() error("boom") end')
ok = ev("(function() return pcall(AuctionatorCraftingInfoProfessionsFrame.UpdateTotal, AuctionatorCraftingInfoProfessionsFrame) end)()")
check("an error in VendorProfit doesn't break Auctionator's refresh", ok)
check("...but it is still reported", ev("#__stub.errors") == 1 and "boom" in ev("__stub.errors[1]"))
check("no errors other than the forced one", ev("#__stub.errors") == 1)

# --- Attach order --------------------------------------------------------------
# VendorProfit sees TRADE_SKILL_SHOW before Auctionator and Auctionator's init
# function has been renamed: the next-frame retry still attaches.
run2, ev2 = client('''
    __stub.renamedInit = Auctionator.CraftingInfo.InitializeProfessionsFrame
    Auctionator.CraftingInfo.InitializeProfessionsFrame = nil
''')
run2('''
    local f = CreateFrame("Frame")
    f:RegisterEvent("TRADE_SKILL_SHOW")
    f:SetScript("OnEvent", function() __stub.renamedInit() end)
''')
run2('__stub.Fire("TRADE_SKILL_SHOW")')
check("not attached yet when VendorProfit handles the event first", not ev2("VendorProfit.CraftingInfo.IsAttached()"))
run2('__stub.RunTimers()')
check("attached on the next frame", ev2("VendorProfit.CraftingInfo.IsAttached()"))

# =============================================================================
# Vendor Profit (route)
# =============================================================================
# Mining: Copper Ore -> Copper Bar, Tin Ore -> Tin Bar, Copper Bar + Tin Bar ->
# 2 Bronze Bars. Blacksmithing: 7 Bronze Bars -> Rough Bronze Cuirass.
COPPER_ORE, TIN_ORE, COPPER_BAR, TIN_BAR, BRONZE_BAR, CUIRASS_ID = 2770, 2771, 2840, 3576, 2841, 2866
MINING = """{
    { recipeID = 2657, itemLink = "item:2840", quantityMin = 1, reagents = { { itemID = 2770, quantity = 1 } } },
    { recipeID = 3304, itemLink = "item:3576", quantityMin = 1, reagents = { { itemID = 2771, quantity = 1 } } },
    { recipeID = 2659, itemLink = "item:2841", quantityMin = 2, reagents = { { itemID = 2840, quantity = 1 }, { itemID = 3576, quantity = 1 } } },
    { recipeID = 9999, itemLink = "item:1234", quantityMin = 1, learned = false, reagents = { { itemID = 2770, quantity = 1 } } },
}"""
NAMES = {COPPER_ORE: "Copper Ore", TIN_ORE: "Tin Ore", COPPER_BAR: "Copper Bar", TIN_BAR: "Tin Bar",
         BRONZE_BAR: "Bronze Bar", CUIRASS_ID: "Rough Bronze Cuirass"}
SECTION = "AuctionatorCraftingInfoProfessionsFrame.VendorProfitRoute"
ROUTE = SECTION + ".vendor"


def route_client(before_load=""):
    run, ev = client(before_load)
    for item_id, name in NAMES.items():
        run('__stub.items["item:%d"] = { name = "%s", cached = true, sellPrice = 5 }' % (item_id, name))
    run('__stub.items["item:2866"].sellPrice = 147')
    # Auction prices: crafting copper bars is cheaper than buying them, buying
    # tin bars is cheaper than crafting them.
    run('''
        __stub.auctionPrices[2770] = 50   -- Copper Ore
        __stub.auctionPrices[2771] = 80   -- Tin Ore
        __stub.auctionPrices[2840] = 70   -- Copper Bar (craft: 50)
        __stub.auctionPrices[3576] = 75   -- Tin Bar (craft: 80)
        __stub.auctionPrices[2841] = 177  -- Bronze Bar (craft: (50 + 75) / 2 = 62.5)
        __stub.auctionPrices[2866] = 1300 -- Rough Bronze Cuirass
    ''')
    run('__stub.Fire("TRADE_SKILL_SHOW")')
    return run, ev


run, ev = route_client()

# --- Before Mining has been opened ------------------------------------------
run('__stub.OpenProfession(164, "Blacksmithing", { %s })' % CUIRASS)
run('__stub.SetRecipe(%s)' % CUIRASS)
EXACT = "AuctionatorCraftingInfoProfessionsFrame.VendorProfitExactQueueButton"
check("route line shown under the vendor line (and its Queue button)",
      ev(ROUTE + ":IsShown()") and ev(SECTION + ".separator.__point[2] == " + EXACT)
      and ev(EXACT + ".__point[2] == AuctionatorCraftingInfoProfessionsFrame.VendorProfitLine"))
check("separator titled Cheapest Route, with a gap above",
      ev(SECTION + ".separator.Label:GetText()") == "Cheapest Route" and ev(SECTION + ".separator.__point[5]") < -2
      and ev(SECTION + ".separator:IsShown()"))
check("section lines in order: To Craft, Profit, Vendor Profit",
      ev(SECTION + ".toCraft.__point[2] == " + SECTION + ".separator")
      and ev(SECTION + ".profit.__point[2] == " + SECTION + ".toCraft")
      and ev(SECTION + ".vendor.__point[2] == " + SECTION + ".profit"))
r = ev("VendorProfit.RouteSection.Calculate(VendorProfit.CraftingInfo.Calculate(ProfessionsFrame.CraftingPage.SchematicForm))")
check("without Mining saved, bronze bars are bought: same cost as Auctionator", r.cost == 1239)
check("vendor line unchanged by routes", ev(LINE + ":GetText()") == "Vendor Profit: |cffff2020-10s 92c|r")

# --- Mining opened: saved and used ------------------------------------------
run('__stub.OpenProfession(186, "Mining", %s)' % MINING)
check("Mining's learned recipes saved",
      ev('(function() local n = 0 for _ in pairs(VendorProfitCharDB.professions[186].recipes) do n = n + 1 end return n end)()') == 3)
check("unlearned recipes not saved", ev("VendorProfitCharDB.professions[186].recipes[9999]") is None)
check("both professions listed", list(ev("VendorProfit.Recipes.ProfessionNames()").values()) == ["Blacksmithing", "Mining"])

run('__stub.OpenProfession(164, "Blacksmithing", { %s })' % CUIRASS)
run('__stub.SetRecipe(%s)' % CUIRASS)
r = ev("VendorProfit.RouteSection.Calculate(VendorProfit.CraftingInfo.Calculate(ProfessionsFrame.CraftingPage.SchematicForm))")
check("route cost: 7 bronze bars at 62.5c = 438c", r.cost == 438)
check("vendor profit: 147 - 438 = -291", r.vendorProfit == -291)
check("route To Craft: 438", ev(SECTION + ".toCraft:GetText()") == "To Craft: |cffffffff4s 38c|r")
check("route Profit: 1300 x 0.95 - 438 = 797", ev(SECTION + ".profit:GetText()") == "Profit: |cffffffff7s 97c|r")
check("route Vendor Profit: 147 - 438", ev(ROUTE + ":GetText()") == "Vendor Profit: |cffff2020-2s 91c|r")

bronze = r.route.children[1].node
check("bronze bars crafted", bronze.source == "craft" and bronze.itemID == BRONZE_BAR)
kids = {c.node.itemID: c.node for c in bronze.children.values()}
check("copper bars crafted (50c beats 70c)", kids[COPPER_BAR].source == "craft")
check("tin bars bought (75c beats 80c)", kids[TIN_BAR].source == "auction")
check("half a copper bar per bronze bar", abs(bronze.children[1].perUnit - 0.5) < 1e-9)

# --- A profession dropped: its recipes stop counting ---------------------------
run2, ev2 = route_client()
run2('__stub.playerProfessions = { { name = "Blacksmithing", skillLine = 164 }, { name = "Mining", skillLine = 186 } }')
run2('__stub.Fire("SKILL_LINES_CHANGED")')
run2('__stub.OpenProfession(186, "Mining", %s)' % MINING)
run2('__stub.OpenProfession(164, "Blacksmithing", { %s })' % CUIRASS)
run2('__stub.SetRecipe(%s)' % CUIRASS)
CALC = "VendorProfit.RouteSection.Calculate(VendorProfit.CraftingInfo.Calculate(ProfessionsFrame.CraftingPage.SchematicForm))"
check("with Mining: bronze bars smelted", ev2(CALC).cost == 438)
run2('__stub.playerProfessions = { { name = "Blacksmithing", skillLine = 164 } }; __stub.Fire("SKILL_LINES_CHANGED")')
check("Mining dropped: its recipes don't count, so bronze bars are bought (same as never saved)",
      ev2(CALC).cost == 1239 and ev2(SECTION + ".toCraft:GetText()") == "To Craft: |cffffffff12s 39c|r"
      and ev2("#VendorProfit.Recipes.ForItem(2841)") == 0
      and list(ev2("VendorProfit.Recipes.ProfessionNames()").values()) == ["Blacksmithing"]
      and [p.name for p in ev2("VendorProfit.Recipes.Professions()").values()] == ["Blacksmithing"])
check("...its saved recipes are kept", ev2("VendorProfitCharDB.professions[186].recipes[2659]") is not None)
run2('__stub.playerProfessions = { { name = "Blacksmithing", skillLine = 164 }, { name = "Mining", skillLine = 186 } }; __stub.Fire("SKILL_LINES_CHANGED")')
check("...and count again if it's learned again", ev2(CALC).cost == 438)
# Saving a profession's recipes redraws the crafting screen: it hears
# RecipesChanged (Recipes doesn't reach up to redraw it).
run3, ev3 = route_client()
run3('__stub.playerProfessions = { { name = "Blacksmithing", skillLine = 164 }, { name = "Mining", skillLine = 186 } }')
run3('__stub.Fire("SKILL_LINES_CHANGED")')
run3('__stub.OpenProfession(164, "Blacksmithing", { %s })' % CUIRASS)
run3('__stub.SetRecipe(%s)' % CUIRASS)
before = ev3(SECTION + ".toCraft:GetText()")
run3('__stub.OpenProfession(186, "Mining", %s)' % MINING)
check("recipes saved: the Cheapest Route shown updates at once", before == "To Craft: |cffffffff12s 39c|r"
      and ev3(SECTION + ".toCraft:GetText()") == "To Craft: |cffffffff4s 38c|r")
run2('__stub.playerProfessions = {}; __stub.Fire("PLAYER_ENTERING_WORLD")')
check("the game not listing professions yet (just after logging in): every saved one counts", ev2(CALC).cost == 438)
check("no errors from dropped professions", ev2("#__stub.errors") == 0)

# --- Tooltip -----------------------------------------------------------------
tip = ev("__stub.HoverRoute()")
check("tooltip titled", tip.startswith("Cheapest Route"))
check("tooltip root: the crafted item and route cost", "Rough Bronze Cuirass x1 | |cffffffff4s 38c|r" in tip)
check("tooltip: bronze bars crafted in Mining, 2 per craft",
      "    |Ticon2841:0|t Bronze Bar x7 | |cff20ff20craft (Mining, makes 2)|r  |cffffffff4s 38c|r  |cff20ff20saves 8s 01c|r" in tip)
check("tooltip: copper bars nested under bronze bars",
      "        |Ticon2840:0|t Copper Bar x3.5 | |cff20ff20craft (Mining)|r  |cffffffff1s 75c|r  |cff20ff20saves 70c|r" in tip)
check("tooltip: copper ore nested under copper bars",
      "            |Ticon2770:0|t Copper Ore x3.5 | buy (auction)  |cffffffff1s 75c|r" in tip)
check("tooltip: tin bars bought, no saving shown", "        |Ticon3576:0|t Tin Bar x3.5 | buy (auction)  |cffffffff2s 63c|r\n" in tip)
r_ = ev("VendorProfit.RouteSection.Calculate(VendorProfit.CraftingInfo.Calculate(ProfessionsFrame.CraftingPage.SchematicForm))")
check("crafted steps know their buy price", r_.route.children[1].node.buyCost == 177)
check("tooltip doesn't repeat the section's numbers", "Crafting cost" not in tip and "Vendor profit" not in tip)
check("tooltip: Auctionator's cost and the saving",
      "Auctionator's To Craft | |cffffffff12s 39c|r" in tip and "Saves | |cffffffff8s 01c|r" in tip)
check("tooltip: which professions it used", "Uses your recipes from: Blacksmithing, Mining." in tip)
run('__stub.auctionPrices[2840] = nil; AuctionatorCraftingInfoProfessionsFrame:UpdateTotal()')
check("crafted item with no buy price: no saving shown",
      "        |Ticon2840:0|t Copper Bar x3.5 | |cff20ff20craft (Mining)|r  |cffffffff1s 75c|r\n" in ev("__stub.HoverRoute()"))
run('__stub.auctionPrices[2840] = 70; AuctionatorCraftingInfoProfessionsFrame:UpdateTotal()')
run(SECTION + '.hover.__scripts.OnLeave()')
check("tooltip hides on leave", not ev("GameTooltip.shown"))

# --- Prices change: the route follows ---------------------------------------
run('__stub.auctionPrices[2840] = 40')  # Copper Bar now cheaper to buy than craft
run('AuctionatorCraftingInfoProfessionsFrame:UpdateTotal()')
r = ev("VendorProfit.RouteSection.Calculate(VendorProfit.CraftingInfo.Calculate(ProfessionsFrame.CraftingPage.SchematicForm))")
check("cheaper copper bars bought instead", r.route.children[1].node.children[1].node.source == "auction")
check("route cost: 7 x (40 + 75) / 2 = 402.5 -> 403", r.cost == 403)
run('__stub.auctionPrices[2840] = 70')

# --- Profit and items vendors won't buy ----------------------------------------
run('__stub.items["item:2866"].sellPrice = 500')
run('AuctionatorCraftingInfoProfessionsFrame:UpdateTotal()')
check("route profit in white: 500 - 438 = 62c", ev(ROUTE + ":GetText()") == "Vendor Profit: |cffffffff62c|r")
run('__stub.items["item:2866"].sellPrice = 0')
run('AuctionatorCraftingInfoProfessionsFrame:UpdateTotal()')
check("can't be vendored: says so", ev(ROUTE + ":GetText()") == "Vendor Profit: |cff808080can't be sold to vendors|r")
check("...and the route tooltip still works", "Rough Bronze Cuirass x1 | |cffffffff4s 38c|r" in ev("__stub.HoverRoute()"))
run('__stub.auctionPrices[2866] = nil; AuctionatorCraftingInfoProfessionsFrame:UpdateTotal()')
check("no auction price: route Profit says so", ev(SECTION + ".profit:GetText()") == "Profit: |cff808080no auction price|r")
run('__stub.auctionPrices[2866] = 1300')
run('__stub.items["item:2866"].sellPrice = 147')

# --- Missing prices ------------------------------------------------------------
run('__stub.auctionPrices[2771] = nil; __stub.auctionPrices[3576] = nil')  # no tin prices at all
run('AuctionatorCraftingInfoProfessionsFrame:UpdateTotal()')
r = ev("VendorProfit.RouteSection.Calculate(VendorProfit.CraftingInfo.Calculate(ProfessionsFrame.CraftingPage.SchematicForm))")
check("bronze bar has a price, so buying beats a route with a free reagent", r.route.children[1].node.source == "auction")
check("...and the route is complete", not r.route.missing)
run('__stub.auctionPrices[2841] = nil')  # and no bronze price either
run('AuctionatorCraftingInfoProfessionsFrame:UpdateTotal()')
check("only route left counts tin as free and warns on To Craft", "(missing reagent prices)" in ev(SECTION + ".toCraft:GetText()"))
check("tooltip marks the item with no price", "no price" in ev("__stub.HoverRoute()"))
run('__stub.auctionPrices[2771] = 80; __stub.auctionPrices[3576] = 75; __stub.auctionPrices[2841] = 177')

# --- Item names load late ------------------------------------------------------
run('__stub.items["item:2770"].cached = false')
tip = ev("__stub.HoverRoute()")
check("unloaded name shown as a placeholder", "item 2770 x3.5" in tip)
run('__stub.LoadItem("item:2770")')
check("tooltip redrawn once the name loads", "Copper Ore x3.5" in ev("__stub.HoverRoute()"))

# --- Hidden with the vendor line ---------------------------------------------
run('__stub.SetRecipe({ recipeID = 4001, itemLink = nil, quantityMin = 1, reagents = { { itemID = 2835, quantity = 1 } } })')
check("no item made: route line and hover hidden",
      not ev(ROUTE + ":IsShown()") and not ev(SECTION + ".hover:IsShown()") and not ev(SECTION + ".separator:IsShown()"))
check("no errors from routes", ev("#__stub.errors") == 0)

# --- Scanning rules ---------------------------------------------------------------
run('__stub.tradeSkill.linked = true')
run('__stub.OpenProfession(186, "Mining", {})')
check("someone else's linked profession isn't saved",
      ev("VendorProfitCharDB.professions[186].recipes[2659]") is not None)
run('__stub.tradeSkill.linked = false')

run('__stub.tradeSkill.ready = false')
run('__stub.OpenProfession(186, "Mining", {})')
check("not saved before the window is ready", ev("VendorProfitCharDB.professions[186].recipes[2659]") is not None)
run('__stub.tradeSkill.ready = true')

run('''
    local all = C_TradeSkillUI.GetAllRecipeIDs
    C_TradeSkillUI.GetAllRecipeIDs = nil
    __stub.filteredRecipeIDs = { 2657 }
    __stub.OpenProfession(186, "Mining", %s)
    C_TradeSkillUI.GetAllRecipeIDs = all
    __stub.filteredRecipeIDs = nil
''' % MINING)
check("a filtered list adds to what's saved instead of replacing it",
      ev("VendorProfitCharDB.professions[186].recipes[2659]") is not None
      and ev("VendorProfitCharDB.professions[186].recipes[2657]") is not None)

run('__stub.OpenProfession(186, "Mining", { (%s)[1] })' % MINING)
check("a full list replaces what's saved (dropped recipes go)",
      ev("VendorProfitCharDB.professions[186].recipes[2659]") is None)
check("index follows: bronze bars no longer craftable", len(list(ev("VendorProfit.Recipes.ForItem(2841)").values())) == 0)

# --- Saved across sessions ---------------------------------------------------
run('__stub.OpenProfession(186, "Mining", %s)' % MINING)
dump = run('''
    local function dump(v)
        if type(v) == "table" then
            local parts = {}
            for k, x in pairs(v) do
                local key = type(k) == "number" and ("[" .. k .. "]") or ("[" .. string.format("%q", k) .. "]")
                parts[#parts + 1] = key .. "=" .. dump(x)
            end
            return "{" .. table.concat(parts, ",") .. "}"
        elseif type(v) == "string" then
            return string.format("%q", v)
        end
        return tostring(v)
    end
    return dump(VendorProfitCharDB)
''')
check("saved data holds only plain recipe fields", "profession" not in dump.replace("professions", ""))
run3, ev3 = route_client("VendorProfitCharDB = " + dump)
check("saved recipes load in a new session", len(list(ev3("VendorProfit.Recipes.ForItem(2841)").values())) == 1)
run3('__stub.SetRecipe(%s)' % CUIRASS)
check("and the route uses them without opening Mining", "-2s 91c" in ev3(ROUTE + ":GetText()"))

# --- Loops ---------------------------------------------------------------------
# Lesser <-> Greater essence: 3 lesser make 1 greater, 1 greater makes 3 lesser.
run4, ev4 = route_client()
run4('''
    __stub.items["item:10998"] = { name = "Lesser Astral Essence", cached = true, sellPrice = 1 }
    __stub.items["item:11082"] = { name = "Greater Astral Essence", cached = true, sellPrice = 1 }
    __stub.items["item:7777"] = { name = "Thing", cached = true, sellPrice = 900 }
    __stub.auctionPrices[10998] = 100
    __stub.auctionPrices[11082] = 200   -- cheaper than 3 lesser (300)
    __stub.OpenProfession(333, "Enchanting", {
        { recipeID = 13361, itemLink = "item:11082", quantityMin = 1, reagents = { { itemID = 10998, quantity = 3 } } },
        { recipeID = 13362, itemLink = "item:10998", quantityMin = 3, reagents = { { itemID = 11082, quantity = 1 } } },
    })
''')
run4('__stub.SetRecipe({ recipeID = 5000, itemLink = "item:7777", quantityMin = 1, reagents = { { itemID = 10998, quantity = 3 } } })')
r = ev4("VendorProfit.RouteSection.Calculate(VendorProfit.CraftingInfo.Calculate(ProfessionsFrame.CraftingPage.SchematicForm))")
check("loop: lesser essence made from a greater (200 / 3 each)", abs(r.route.cost - 200) < 1e-9)
check("loop: the greater is bought, not made from lesser again",
      r.route.children[1].node.children[1].node.source == "auction")
check("loop: no errors", ev4("#__stub.errors") == 0)

# --- Reagent slots with several options --------------------------------------------
run('''__stub.SetRecipe({
    recipeID = 5001, itemLink = "item:2866", quantityMin = 1,
    reagents = { { itemID = 2840, quantity = 2, options = { 3576 } } },
})''')
r = ev("VendorProfit.RouteSection.Calculate(VendorProfit.CraftingInfo.Calculate(ProfessionsFrame.CraftingPage.SchematicForm))")
check("slot with options uses the cheapest option (copper bar crafted at 50c)",
      r.route.children[1].node.itemID == COPPER_BAR and r.cost == 100)
check("no errors in the route section", ev("#__stub.errors") == 0)


# =============================================================================
# Queue, plan and shopping
# =============================================================================
def shop_client(sell=600, before_load=""):
    run, ev = route_client(before_load)
    run('__stub.OpenProfession(186, "Mining", %s)' % MINING)
    run('__stub.OpenProfession(164, "Blacksmithing", { %s })' % CUIRASS)
    run('__stub.items["item:2866"].sellPrice = %d' % sell)
    # Have: 12 Bronze Bars in bags, 3 Copper Bars in bags and 2 in the bank.
    run('__stub.bags[2841] = 12; __stub.bags[2840] = 3; __stub.bank[2840] = 2')
    run('__stub.SetRecipe(%s)' % CUIRASS)
    # The window only opens when you open it: open it, as a player would.
    run('VendorProfit.Panel.Show("shopping")')
    return run, ev


def lines(ev):
    # A collapsible divider's +/- icon isn't part of its title.
    return [re.sub(r"^\|TInterface\\Buttons\\UI-(Plus|Minus)Button-Up:12:12\|t ", "", l)
            for l in ev("VendorProfit.ProductionPage._test.Lines()").values()]


DIVIDERS = {"Crafting Queue", "Post Queue", "Profit", "To do", "Already in your bags"}
# To do's details, in their scroll box: each step's title, then its items.
DETAILS = {"Buy", "Collect from mailbox", "Take from bank", "Craft", "Hand in", "Post"}
HEADINGS = {"Shopping List"} | DIVIDERS | DETAILS
STEP = re.compile(r"^\d+\. (.*)$")


def is_heading(line):
    # A folded section's divider says how many rows it holds: "Queued (2)".
    # The Post step's prices are titled with the item: "Listed now: X".
    return (re.sub(r" \(\d+\)$", "", line) in HEADINGS or STEP.match(line) is not None
            or line.startswith("Listed now: "))


def section(ev, heading):
    """The panel rows under a heading (or numbered step), up to the next one."""
    ls = lines(ev)
    for i, l in enumerate(ls):
        m = STEP.match(l)
        if l == heading or (m and m.group(1) == heading):
            out = []
            for row in ls[i + 1:]:
                if is_heading(row):
                    break
                out.append(row)
            return out
    return None


def headings(ev):
    return [l for l in lines(ev) if is_heading(l)]


def has_line(ev, *parts):
    return any(all(p in l for p in parts) for l in lines(ev))


BUY = 'VendorProfit.ProductionPage._test.RowButton("Buy")'
SCAN = 'VendorProfit.ProductionPage._test.RowButton("Shopping List")'
CRAFT = 'VendorProfit.ProductionPage._test.RowButton("Craft")'


def click(run, name):
    """Clicks a panel button: Buy, Scan (on the title), Cancel (by the price to confirm)."""
    if name == "buy":
        run(BUY + ":Click()")
    elif name == "scan":
        run(SCAN + ":Click()")
    elif name == "cancel":
        run('VendorProfit.ProductionPage._test.FindButton("Cancel"):Click()')
    else:
        raise ValueError(name)


QUEUE = "AuctionatorCraftingInfoProfessionsFrame.VendorProfitQueueButton"
run, ev = shop_client()

# --- Queue button --------------------------------------------------------------
check("queue a little below the Vendor Profit line", ev(QUEUE + ".__point[5]") == -10)
check("queue button below the route's Vendor Profit line", ev(QUEUE + ":IsShown()") and ev(QUEUE + ".__point[2] == " + ROUTE)
      and ev(QUEUE + ".__point[1]") == "TOPLEFT" and ev(QUEUE + ".__point[3]") == "BOTTOMLEFT")
check("queue button above the tooltip area so it can be clicked",
      ev(QUEUE + ":GetFrameLevel()") > ev(SECTION + ".hover:GetFrameLevel()"))
run('__stub.createCount = 10')
run('VendorProfit.Panel.Hide()')
run(QUEUE + ':Click()')
check("queued 10 from the Create box", ev("VendorProfit.Order.Entries()[1].crafts") == 10)
check("Queue leaves the window shut: it only opens when you open it", not ev("VendorProfit.Panel.IsShown()"))
run('VendorProfit.Panel.Show("shopping")')
check("a window of its own: centered near the top, by its top left, not docked", ev("VendorProfitPanel.__point[1]") == "TOPLEFT" and ev("VendorProfitPanel.__point[2] == UIParent") and ev("VendorProfitPanel.__point[3]") == "TOP")

# --- The plan --------------------------------------------------------------------
plan = ev("VendorProfit.Shopper.Summary().plan")
buy = {l.itemID: l.quantity for l in plan.buyOrder.values()}
check("buys 24 copper ore and 29 tin bars", buy == {COPPER_ORE: 24, TIN_BAR: 29})
crafts = [(c.itemID, c.crafts) for c in plan.crafts.values()]
check("crafts deepest first: copper bars, bronze bars, cuirasses",
      crafts == [(COPPER_BAR, 24), (BRONZE_BAR, 29), (CUIRASS_ID, 10)])
check("uses the 12 bronze bars and 5 copper bars you have",
      plan.uses[BRONZE_BAR] == 12 and plan.uses[COPPER_BAR] == 5)
s_ = ev("VendorProfit.Shopper.Summary()")
check("estimate: 6000 - 1000 had - 3375 to buy = 1625", s_.revenue == 6000 and s_.ownedValue == 1000 and s_.remaining == 3375 and s_.profit == 1625)
check("panel lists what to buy", has_line(ev, "Copper Ore x24", "| auction  ") and has_line(ev, "Tin Bar x29"))
check("from your bags: 12 bronze bars, 3 copper bars",
      section(ev, "Already in your bags") == ["|Ticon2840:0|t Copper Bar x3", "|Ticon2841:0|t Bronze Bar x12"])
check("from your bank: the other 2 copper bars, to fetch", section(ev, "Take from bank") == ["|Ticon2840:0|t Copper Bar x2"])
check("no mailbox step with nothing in the mail", section(ev, "Collect from mailbox") is None)
check("layout: profit, the queues, then the To do steps in order, then what's in your bags",
      headings(ev) == ["Shopping List", "Profit", "Crafting Queue", "Post Queue", "To do",
                       "1. Buy | |cff8080802 items|r", "2. Take from bank | |cff8080801 item|r", "3. Craft | |cff8080803 recipes|r",
                       "Buy", "Take from bank", "Craft", "Already in your bags"])
# Cast times known: the Craft step says about how long its crafts take.
run('__stub.castTimes = { [2657] = 3000, [2659] = 3000, [2670] = 5000 }; VendorProfit.Panel.Refresh()')
check("Craft says how long: 24 + 29 smelts at 3s and 10 cuirasses at 5s, 209s, about 3 min",
      "3. Craft (3 min) | |cff8080803 recipes|r" in headings(ev))
run('__stub.castTimes = { [2670] = 1500 }; VendorProfit.Panel.Refresh()')
check("...never less than a minute, only counting the casts it knows (10 x 1.5s)", "3. Craft (1 min) | |cff8080803 recipes|r" in headings(ev))
run('__stub.castTimes = {}; VendorProfit.Panel.Refresh()')
check("To do: the steps with their counts and buttons stay at the top; their items scroll in a box below",
      ev("VendorProfit.ProductionPage._test.TodoScroll():IsShown()") and ev(BUY) is not None and ev(CRAFT) is not None
      and section(ev, "Buy") == ["|Ticon2770:0|t Copper Ore x24 | auction  |cffffffff12s|r", "|Ticon3576:0|t Tin Bar x29 | auction  |cffffffff21s 75c|r"])
run('VendorProfit.ProductionPage.TODO_ROWS = 7; VendorProfit.Panel.Refresh()')
check("a long To do list scrolls: the box stays at its most rows tall, the list inside as long as it needs",
      ev("VendorProfit.ProductionPage._test.TodoScroll():GetHeight()") == 7 * 15 and ev("VendorProfit.ProductionPage._test.TodoScroll():GetScrollChild():GetHeight()") > 7 * 15)
check("...with its scroll bar, even after the game's template shows or hides it on a range change",
      ev("VendorProfit.ProductionPage._test.TodoScroll().ScrollBar:IsShown()")
      and ev("(function() local s = VendorProfit.ProductionPage._test.TodoScroll(); s.ScrollBar:Hide(); s:GetScript('OnScrollRangeChanged')(s, 0, 30); return s.ScrollBar:IsShown() end)()"))
run('VendorProfit.ProductionPage.TODO_ROWS = 12; VendorProfit.Panel.Refresh()')
check("...a short one is as tall as its rows (9 here), no scroll bar with nothing to scroll",
      ev("VendorProfit.ProductionPage._test.TodoScroll():GetHeight()") == 9 * 15
      and ev("VendorProfit.ProductionPage._test.TodoScroll():GetScrollChild():GetHeight()") == 9 * 15
      and not ev("VendorProfit.ProductionPage._test.TodoScroll().ScrollBar:IsShown()")
      and not ev("(function() local s = VendorProfit.ProductionPage._test.TodoScroll(); s.ScrollBar:Show(); s:GetScript('OnScrollRangeChanged')(s, 0, 0); return s.ScrollBar:IsShown() end)()"))
check("the box is darker than the window, a little bigger than its items all round",
      ev("VendorProfit.ProductionPage._test.TodoScroll().back.__color[4]") > 0 and ev("VendorProfit.ProductionPage._test.TodoScroll().back:IsShown()")
      and ev("VendorProfit.ProductionPage._test.TodoScroll().back:GetHeight()") == ev("VendorProfit.ProductionPage._test.TodoScroll():GetHeight()") + 12
      and ev("VendorProfit.ProductionPage._test.TodoScroll().__point[4]") - ev("VendorProfit.ProductionPage._test.TodoScroll().back.__point[4]") == 6)
check("...its scroll bar the same 6 in from the box's right edge as the items are from its left",
      ev("VendorProfit.ProductionPage._test.TodoScroll().ScrollBar.__points.TOPRIGHT[2] == VendorProfit.ProductionPage._test.TodoScroll().back")
      and ev("VendorProfit.ProductionPage._test.TodoScroll().ScrollBar.__points.TOPRIGHT[4]") == -6)
check("profit rows: sell prices (auction after the AH cut), expenses (spent so far always shown, under what's left to buy), profits",
      section(ev, "Profit")[:7] == [
    "Vendor price | |cffffffff60s|r", "Auction price | |cffffffff1g 23s 50c|r",
    "Items you have | |cffff2020-10s|r", "Items to buy | |cffff2020-33s 75c|r",
    "|cff808080Spent on this order so far|r | |cff808080" + ev("VendorProfit.FormatCoins(0)") + "|r",
    "Vendor profit | |cffffffff16s 25c|r", "Auction profit | |cffffffff79s 75c|r"])
check("panel lists the crafts", has_line(ev, "Copper Bar x24", "Mining, 24 crafts")
      and has_line(ev, "Bronze Bar x58", "Mining, 29 crafts") and has_line(ev, "Rough Bronze Cuirass x10", "Blacksmithing, 10 crafts"))
check("no notes cluttering the panel", not has_line(ev, "Auctionator's last scan") and not has_line(ev, "loses money"))
check("Open AH says prices are Auctionator's until you scan", "Auctionator's last scan" in ev(BUY + ".tooltip"))
check("buy button waits for the auction house",
      ev(BUY + ".__text") == "Open AH" and not ev(BUY + ":IsEnabled()") and ev(BUY + ".tooltip").startswith("Talk to an auctioneer to buy."))

run('VendorProfit.Panel.Show("best")')
run(QUEUE + ':Click()')
check("queuing leaves the window on its tab", ev("VendorProfit.Panel.ActiveTab()") == "best")
run('VendorProfit.Panel.Show("shopping")')
check("queuing again adds to the same entry", ev("#VendorProfit.Order.Entries()") == 1 and ev("VendorProfit.Order.Entries()[1].crafts") == 20)
run('VendorProfit.Order.Entries()[1].crafts = 10; VendorProfit.Order.Changed()')

# --- At the auction house --------------------------------------------------------
run('''
    __stub.ah.listings[2770] = { { unitPrice = 50, quantity = 10 }, { unitPrice = 55, quantity = 20 }, { unitPrice = 80, quantity = 100 } }
    __stub.ah.listings[3576] = { { unitPrice = 75, quantity = 10 }, { unitPrice = 78, quantity = 30 } }
''')
run('VendorProfit.Panel.Hide(); __stub.OpenAH()')
check("the auction house doesn't open the window", not ev("VendorProfit.Panel.IsShown()"))
run('VendorProfit.Panel.Show("shopping")')
check("opened at the auction house: centered, not docked to it", ev("VendorProfit.Panel.IsShown()") and ev("VendorProfitPanel.__point[1]") == "TOPLEFT" and ev("VendorProfitPanel.__point[2] == UIParent") and ev("VendorProfitPanel.__point[3]") == "TOP")
check("Buy on before a scan: it scans first", ev("VendorProfit.Shopper.Status()") == "idle" and ev(BUY + ".__text") == "Buy"
      and ev(BUY + ":IsEnabled()") and ev(BUY + ".tooltip") == "Scans prices first. Then click Buy for each purchase, and confirm it.")
check("Scan is on the page's title line, as on Best Crafts", ev(SCAN + ".__text") == "Scan" and ev(SCAN + ":IsEnabled()"))
click(run, "scan")
check("scanning", ev("VendorProfit.Shopper.Status()") == "scanning")
run('__stub.Advance(2)')
check("scan done", ev("VendorProfit.Shopper.Status()") == "ready")
check("scanned the two auction items", list(ev("__stub.ah.searches").values()) == [COPPER_ORE, TIN_BAR])
s_ = ev("VendorProfit.Shopper.Summary()")
check("live cost walks the listings: 1270 + 2232", s_.remaining == 1270 + 2232)
check("live profit", abs(s_.profit - (6000 - (12 * (1270 / 24 + 2232 / 29) / 2 + 5 * 1270 / 24) - 3502)) < 1e-6)
check("buy button offers the first purchase",
      ev(BUY + ".__text") == "Buy" and ev(BUY + ":IsEnabled()") and ev(BUY + ".tooltip") == "Buy 24 Copper Ore for |cffffffff12s 70c|r")

# Buy: quote, then confirm.
click(run, "buy")
check("buy asks for a quote", list(ev("__stub.ah.starts[1]").values()) == [COPPER_ORE, 24] and ev("VendorProfit.Shopper.Status()") == "quoting")
check("no purchase without confirming", ev("#__stub.ah.confirms") == 0)
run('__stub.Advance(0.5)')
check("quote within budget: confirm offered",
      ev("VendorProfit.Shopper.Status()") == "confirm" and ev(BUY + ".__text") == "Confirm" and ev(BUY + ":IsEnabled()"))
ls_ = lines(ev)
check("the price to confirm shows under the Buy step, above the scroll box",
      ls_[[i for i, l in enumerate(ls_) if l.startswith("1. Buy")][0] + 1] == "|cffffd100Confirm: 24 Copper Ore for |cffffffff12s 70c|r|r")
check("cancel beside the price to confirm", ev('VendorProfit.ProductionPage._test.FindButton("Cancel")') is not None)
click(run, "buy")
run('__stub.Advance(0.5)')
check("bought: what it cost is recorded", ev("VendorProfit.Order.Spent()") == 1270)
check("went straight to the bags, so nothing counted as in the mail", ev("VendorProfit.Order.InMail(2770)") == 0)
check("ore in bags", ev("__stub.bags[2770]") == 24)
check("message says what was bought", has_line(ev, "Bought 24 Copper Ore for"))
check("copper ore off the list", ev("VendorProfit.Shopper.Summary().plan.buy[2770]") is None)
check("next purchase offered", ev(BUY + ".tooltip") == "Buy 29 Tin Bar for |cffffffff22s 32c|r")

# Price went up between scan and buy: the cheap tin bars sold.
run('__stub.ah.listings[3576][1].quantity = 0')
click(run, "buy")
run('__stub.Advance(0.5)')
check("quote above the scan: cancelled, nothing bought", ev("__stub.ah.cancels") == 1 and ev("#__stub.ah.confirms") == 1)
check("says the price went up", any("costs more than scanned" in l for l in lines(ev)))
run('__stub.Advance(2)')
check("rescanned at the new price", ev("VendorProfit.Shopper.Status()") == "ready"
      and ev(BUY + ".tooltip") == "Buy 29 Tin Bar for |cffffffff22s 62c|r")
click(run, "buy"); run('__stub.Advance(0.5)'); click(run, "buy"); run('__stub.Advance(0.5)')
check("tin bars bought", ev("__stub.bags[3576]") == 29 and ev("VendorProfit.Order.Spent()") == 1270 + 2262)
check("spent is shown but not taken off the profit", has_line(ev, "Spent on this order so far")
      and ev("VendorProfit.Shopper.Summary().profit") == ev("VendorProfit.Shopper.Summary().revenue") - ev("VendorProfit.Shopper.Summary().ownedValue"))
check("nothing left to buy: the Buy step is gone", ev(BUY) is None and section(ev, "Buy") is None
      and headings(ev)[4:6] == ["To do", "1. Take from bank | |cff8080801 item|r"])
check("crafts still listed", has_line(ev, "Bronze Bar x58", "29 crafts"))
# Bags changing while the Shopping List isn't showing: planned again when
# next needed, not on every bag update.
run('''
    __stub.plans = 0
    local plan = VendorProfit.Order.Plan
    VendorProfit.Order.Plan = function(...) __stub.plans = __stub.plans + 1; return plan(...) end
    VendorProfit.Panel.Show("best")
    __stub.Fire("BAG_UPDATE_DELAYED"); __stub.Fire("BAG_UPDATE_DELAYED")
''')
check("bags changing with the Shopping List not up: not planned on the spot", ev("__stub.plans") == 0)
run('VendorProfit.Shopper.Summary()')
check("...planned when next needed", ev("__stub.plans") > 0)
run('__stub.plans = 0; VendorProfit.Panel.Show("shopping"); __stub.plans = 0; __stub.Fire("BAG_UPDATE_DELAYED")')
check("...and on the spot while it's up", ev("__stub.plans") > 0)
check("no errors while shopping", ev("#__stub.errors") == 0)

# Crafting the copper bars changes the bags; the plan follows.
run('__stub.bags[2770] = 0; __stub.bags[2840] = 27; __stub.Fire("BAG_UPDATE_DELAYED")')
check("crafted copper bars: their step goes, nothing to buy",
      not has_line(ev, "Copper Bar x24") and ev("#VendorProfit.Shopper.Summary().plan.buyOrder") == 0)

# Moving the panel.
check("panel can be dragged", ev("VendorProfitPanel.__movable") and ev("VendorProfitPanel.__drag[1]") == "LeftButton")
run('__stub.Drag(VendorProfitPanel, 300, 700)')
check("moved position saved", ev("VendorProfitCharDB.panel.left") == 300 and ev("VendorProfitCharDB.panel.top") == 700)
check("not left in the game's layout cache", ev("VendorProfitPanel.__userPlaced") is False)
check("held by its top left corner right after the drag, so pages change height downward",
      ev("VendorProfitPanel.__point[1]") == "TOPLEFT" and ev("VendorProfitPanel.__point[2] == UIParent")
      and ev("VendorProfitPanel.__point[3]") == "BOTTOMLEFT" and ev("VendorProfitPanel.__point[4]") == 300
      and ev("VendorProfitPanel.__point[5]") == 700)
run('VendorProfit.Panel.Hide(); VendorProfit.Panel.Show()')
check("reopens where it was moved",
      ev("VendorProfitPanel.__point[1]") == "TOPLEFT" and ev("VendorProfitPanel.__point[2] == UIParent")
      and ev("VendorProfitPanel.__point[4]") == 300 and ev("VendorProfitPanel.__point[5]") == 700)

# Closing the auction house.
run('__stub.CloseAH()')
check("panel stays open when the auction house closes", ev("VendorProfit.Panel.IsShown()"))
run('VendorProfit.Panel.Hide(); __stub.OpenAH()')
check("...and stays shut when it opens again", not ev("VendorProfit.Panel.IsShown()"))
run('VendorProfit.Panel.Show()')
check("moved panel opens where it was left", ev("VendorProfit.Panel.IsShown()") and ev("VendorProfitPanel.__point[2] == UIParent")
      and ev("VendorProfitPanel.__point[4]") == 300)
run('SlashCmdList.VENDORPROFIT("reset")')
check("/vprofit reset puts it back near the top, centered", ev("VendorProfitCharDB.panel") is None and ev("VendorProfitPanel.__point[1]") == "TOPLEFT" and ev("VendorProfitPanel.__point[2] == UIParent") and ev("VendorProfitPanel.__point[3]") == "TOP")
run('__stub.CloseAH()')
check("...and it still stays open when the auction house closes", ev("VendorProfit.Panel.IsShown()"))
run('VendorProfit.Panel.Hide(); VendorProfit.Panel.Show()')
check("reopened: in the same place", ev("VendorProfitPanel.__point[1]") == "TOPLEFT" and ev("VendorProfitPanel.__point[2] == UIParent") and ev("VendorProfitPanel.__point[3]") == "TOP")
run("VendorProfit.Order.Clear()")
check("clear empties the order and its record", ev("VendorProfit.Order.IsEmpty()") and ev("VendorProfit.Order.Spent()") == 0)

# --- Queued rows: -, +, show, remove; red when nothing makes money; hover -------------
run, ev = shop_client()
run('__stub.createCount = 2'); run(QUEUE + ':Click()')
Q = 'VendorProfit.ProductionPage._test.FindRow("Rough Bronze Cuirass x2")'
check("queued row: cancel, +, - from the right; no Remove button",
      ev(Q + ".icons[1].icon.__texture") == "Interface\\RaidFrame\\ReadyCheck-NotReady"
      and ev(Q + ".icons[2].__text") == "+" and ev(Q + ".icons[3].__text") == "-"
      and not ev(Q + ".icons[4]") and not ev(Q + ".button:IsShown()") and ev('VendorProfit.ProductionPage._test.FindButton("Remove")') is None)
run(Q + '.icons[2]:Click()')
check("+ crafts one more", ev("VendorProfit.Order.Entries()[1].crafts") == 3 and has_line(ev, "Rough Bronze Cuirass x3"))
Q3 = 'VendorProfit.ProductionPage._test.FindRow("Rough Bronze Cuirass x3")'
run(Q3 + '.icons[3]:Click(); ' + 'VendorProfit.ProductionPage._test.FindRow("Rough Bronze Cuirass x2").icons[3]:Click()')
check("- crafts one fewer, down to one", ev("VendorProfit.Order.Entries()[1].crafts") == 1)
Q1 = 'VendorProfit.ProductionPage._test.FindRow("Rough Bronze Cuirass x1")'
check("...then - is off", not ev(Q1 + ".icons[3]:IsEnabled()"))
run('VendorProfit.Order.SetCrafts(1, 0)')
check("never below one", ev("VendorProfit.Order.Entries()[1].crafts") == 1)
run('__stub.shift = true; ' + Q1 + '.icons[2]:Click()')
check("shift-click +: five more", ev("VendorProfit.Order.Entries()[1].crafts") == 6)
run('VendorProfit.ProductionPage._test.FindRow("Rough Bronze Cuirass x6").icons[3]:Click()')
check("shift-click -: five fewer", ev("VendorProfit.Order.Entries()[1].crafts") == 1)
run('VendorProfit.Order.SetCrafts(1, 3); VendorProfit.ProductionPage._test.FindRow("Rough Bronze Cuirass x3").icons[3]:Click()')
check("...never below one", ev("VendorProfit.Order.Entries()[1].crafts") == 1)
run('__stub.shift = false')
run('__stub.openedRecipe = nil; __stub.selectedRecipe = nil; ' + Q1 + '.hit:GetScript("OnMouseUp")(' + Q1 + '.hit, "LeftButton")')
check("clicking the item shows its recipe in the professions window", ev("__stub.selectedRecipe") == 2670)
run(Q1 + '.hit:GetScript("OnEnter")(' + Q1 + '.hit)')
tip = [(l.left, l.right) for l in ev("GameTooltip.lines").values()]
check("hover: the item, a gap, then its cost and its vendor and auction profit, nothing more",
      [t[0] for t in tip[1:]] == [" ", "Cost (cheapest route)", "Vendor profit", "Auction profit"])
point = ev("GameTooltip.point")
check("...above the row, just past the end of the name",
      ev("GameTooltip.anchor") == "ANCHOR_NONE" and point[1] == "BOTTOMLEFT" and point[3] == "TOPLEFT" and point[5] == 0
      and point[4] == ev(Q1 + ".left:GetLeft() - " + Q1 + ".hit:GetLeft() + math.min(" + Q1 + ".left:GetStringWidth(), " + Q1 + ".left:GetWidth())")
      and point[4] < ev(Q1 + ".left:GetRight() - " + Q1 + ".hit:GetLeft()"))
check("makes money: name not red", not ev(Q1 + ".left:GetText()").startswith("|cffff2020"))
run('__stub.items["item:2866"].sellPrice = 1; __stub.auctionPrices[2866] = 1; VendorProfit.Order.Changed()')
check("neither vendor nor auction makes money: name in red", ev('VendorProfit.ProductionPage._test.FindRow("Rough Bronze Cuirass x1").left:GetText()').startswith("|cffff2020"))
run('VendorProfit.ProductionPage._test.FindRow("Rough Bronze Cuirass x1").icons[1]:Click()')
check("cancel removes it", ev("VendorProfit.Order.IsEmpty()"))
check("no errors", ev("#__stub.errors") == 0)

# --- Already in your bags: collapsible -------------------------------------------------
run, ev = shop_client()
run('__stub.createCount = 10'); run(QUEUE + ':Click()')
BAGS = 'VendorProfit.ProductionPage._test.FindRow("Already in your bags")'
check("expanded to start, with a minus sign", section(ev, "Already in your bags") == ["|Ticon2840:0|t Copper Bar x3", "|Ticon2841:0|t Bronze Bar x12"]
      and "UI-MinusButton-Up" in ev(BAGS + ".left:GetText()"))
run(BAGS + '.hit:GetScript("OnMouseUp")(' + BAGS + '.hit, "LeftButton")')
check("click the divider: collapsed, a plus sign and how many items", not has_line(ev, "Bronze Bar x12")
      and "UI-PlusButton-Up" in ev(BAGS + ".left:GetText()") and ev(BAGS + ".left:GetText()").endswith("Already in your bags (2)"))
check("remembered per character", ev("VendorProfitCharDB.collapsed.bags") == True)
run(BAGS + '.hit:GetScript("OnMouseUp")(' + BAGS + '.hit, "LeftButton")')
check("click again: back open", has_line(ev, "Bronze Bar x12") and ev("VendorProfitCharDB.collapsed.bags") is None)

# Divider lines one screen pixel tall (PixelUtil), set again when the UI scale
# or screen size changes: a line 1 high could round to no pixels and vanish.
LINES = 'VendorProfit.ProductionPage._test.FindRow("To do").lines'
check("divider lines sized in whole pixels, at least one, and never rounded away to none",
      ev("(function() local l = %s; return l[1].__pixelHeight[2] == 1 and l[2].__pixelHeight[2] == 1 end)()" % LINES)
      and ev("(function() local l = %s; return l[1].__snap == false and l[2].__snap == false and l[1].__texelBias == 0 end)()" % LINES))
run("(function() local l = %s; l[1].__pixelHeight, l[2].__pixelHeight = nil, nil end)()" % LINES)
run('__stub.Fire("UI_SCALE_CHANGED")')
check("...sized again when the UI scale changes",
      ev("(function() local l = VendorProfit.ProductionPage._test.FindRow('To do').lines; return l[1].__pixelHeight ~= nil and l[2].__pixelHeight ~= nil end)()"))

check("...both ends of both lines on the page at one height, either side of the title (not on the title itself)",
      ev("""(function()
          local row = VendorProfit.ProductionPage._test.FindRow('To do')
          local l, r = row.lines[1].__points, row.lines[2].__points
          local page = l.LEFT[2]
          local half = row.left:GetStringWidth() / 2 + 6
          return l.RIGHT[2] == page and r.LEFT[2] == page and r.RIGHT[2] == page
              and l.LEFT[5] == l.RIGHT[5] and r.LEFT[5] == r.RIGHT[5] and l.LEFT[5] == r.LEFT[5]
              and l.RIGHT[4] == -half and r.LEFT[4] == half
      end)()"""))

# Every section folds the same way.
def fold(name):
    row = 'VendorProfit.ProductionPage._test.FindRow("%s")' % name
    run(row + '.hit:GetScript("OnMouseUp")(' + row + '.hit, "LeftButton")')
fold("Crafting Queue")
check("Crafting Queue folds away, saying how many are queued", section(ev, "Crafting Queue (1)") == []
      and ev("VendorProfitCharDB.collapsed.queued") == True)
fold("Profit")
check("Profit folds away", not has_line(ev, "Vendor profit") and "Profit" in headings(ev))
fold("To do")
check("To do folds just its scroll box: the steps and their buttons stay",
      section(ev, "Buy") is None and ev(BUY) is not None and ev(CRAFT) is not None
      and not ev("VendorProfit.ProductionPage._test.TodoScroll():IsShown()")
      and headings(ev) == ["Shopping List", "Profit", "Crafting Queue (1)", "Post Queue", "To do", "1. Buy | |cff8080802 items|r",
                           "2. Take from bank | |cff8080801 item|r", "3. Craft | |cff8080803 recipes|r", "Already in your bags"])
check("Scan stays on the title line with everything folded", ev(SCAN + ".__text") == "Scan")
for name in ["Crafting Queue", "Profit", "To do"]:
    fold(name)
check("all open again", headings(ev)[:5] == ["Shopping List", "Profit", "Crafting Queue", "Post Queue", "To do"] and section(ev, "Take from bank") is not None)
run2, ev2 = shop_client(before_load="VendorProfitCharDB = { bagsCollapsed = true }")
run2('__stub.createCount = 10'); run2(QUEUE + ':Click()')
check("saved before every section folded: the bags fold carries over", ev2("VendorProfitCharDB.collapsed.bags") == True
      and ev2("VendorProfitCharDB.bagsCollapsed") is None and not has_line(ev2, "Bronze Bar x12"))

# --- Not profitable at live prices --------------------------------------------
run, ev = shop_client(sell=450)
run('__stub.createCount = 10'); run(QUEUE + ':Click()')
check("profitable on Auctionator's prices", ev("VendorProfit.Shopper.Summary().profit") > 0)
run('''
    __stub.ah.listings[2770] = { { unitPrice = 90, quantity = 100 } }
    __stub.ah.listings[3576] = { { unitPrice = 100, quantity = 100 } }
    __stub.ah.listings[2771] = { { unitPrice = 95, quantity = 100 } }
''')
run('__stub.OpenAH()'); click(run, "scan"); run('__stub.Advance(3)')
check("live prices: loses money selling to a vendor", ev("VendorProfit.Shopper.Summary().profit") < 0)
check("...but makes money at auction: plain Buy, no warning", ev("VendorProfit.Shopper.Summary().auctionProfit") > 0
      and ev(BUY + ".__text") == "Buy" and not has_line(ev, "makes money"))
check("vendor profit in red, label and all; auction profit not", has_line(ev, "|cffff2020Vendor profit|r", "|cffff2020-")
      and has_line(ev, "Auction profit") and not has_line(ev, "|cffff2020Auction profit|r"))
# The cuirass sells for little at auction too: neither makes money.
run('__stub.auctionPrices[2866] = 100; VendorProfit.Shopper.Recompute(); VendorProfit.Panel.Refresh()')
check("neither makes money", ev("VendorProfit.Shopper.Summary().auctionProfit") < 0)
check("buy turns into Buy anyway", ev(BUY + ".__text") == "Buy anyway" and ev(BUY + ":IsEnabled()") and ev(BUY + ".tooltip").startswith("Not profitable"))
run('VendorProfit.Shopper.Buy()')
check("even called directly, nothing is bought, and it says why", ev("#__stub.ah.starts") == 0
      and has_line(ev, "Neither selling to a vendor nor at auction makes money at these prices."))
click(run, "buy")
check("clicking Buy anyway buys", ev("#__stub.ah.starts") == 1 and ev("VendorProfit.Shopper.Status()") == "quoting")
run('__stub.Advance(0.5)'); click(run, "cancel")
check("after that, plain Buy", ev(BUY + ".__text") == "Buy" and ev(BUY + ".tooltip").startswith("Buy "))
click(run, "scan"); run('__stub.Advance(3)')
check("a new scan asks again", ev(BUY + ".__text") == "Buy anyway")

# --- Live prices change the route ------------------------------------------------
run, ev = shop_client()
run('__stub.createCount = 10'); run(QUEUE + ':Click()')
run('''
    __stub.ah.listings[2770] = { { unitPrice = 50, quantity = 100 } }
    __stub.ah.listings[3576] = { { unitPrice = 200, quantity = 100 } }  -- tin bars now dear
    __stub.ah.listings[2771] = { { unitPrice = 60, quantity = 100 } }   -- tin ore cheap
''')
run('__stub.OpenAH()'); click(run, "scan"); run('__stub.Advance(3)')
buy = {l.itemID: l.quantity for l in ev("VendorProfit.Shopper.Summary().plan.buyOrder").values()}
check("tin bars now smelted from tin ore", buy == {COPPER_ORE: 24, TIN_ORE: 29})
check("tin ore scanned too", TIN_ORE in list(ev("__stub.ah.searches").values()))
check("tin bar step added", has_line(ev, "Tin Bar x29", "Mining, 29 crafts"))

# --- Purchases that go to the mailbox -------------------------------------------
run, ev = shop_client()
run('__stub.createCount = 10'); run(QUEUE + ':Click()')
run('''
    __stub.ah.toMail = true
    __stub.ah.listings[2770] = { { unitPrice = 50, quantity = 100 } }
    __stub.ah.listings[3576] = { { unitPrice = 75, quantity = 100 } }
''')
run('__stub.OpenAH()'); click(run, "scan"); run('__stub.Advance(2)')
click(run, "buy"); run('__stub.Advance(0.5)'); click(run, "buy"); run('__stub.Advance(0.5)')
check("ore in the mail, not the bags", ev("__stub.bags[2770]") is None and ev("__stub.mail[2770]") == 24)
check("still counted: not bought twice", ev("VendorProfit.Shopper.Summary().plan.buy[2770]") is None
      and ev(BUY + ".tooltip").startswith("Buy 29 Tin Bar"))
check("counted as in the mail", ev("VendorProfit.Order.InMail(2770)") == 24
      and section(ev, "Collect from mailbox") == ["|Ticon2770:0|t Copper Ore x24"])
run('__stub.bags[2770] = 24; __stub.mail[2770] = 0; __stub.Fire("BAG_UPDATE_DELAYED")')
check("collected from the mail: no longer counted as in the mail", ev("VendorProfit.Order.InMail(2770)") == 0)
check("...and still counted once", ev("VendorProfit.Shopper.Summary().plan.buy[2770]") is None
      and ev("VendorProfit.Shopper.Summary().plan.uses[2770]") == 24)
click(run, "buy"); run('__stub.Advance(0.5)'); click(run, "buy"); run('__stub.Advance(0.5)')
check("tin bars in the mail", ev("VendorProfit.Order.InMail(3576)") == 29)
run('__stub.Fire("MAIL_INBOX_UPDATE")')
check("mailbox opened with them there: still counted", ev("VendorProfit.Order.InMail(3576)") == 29)
run('__stub.mail[3576] = 0; __stub.Fire("MAIL_INBOX_UPDATE")')
check("mailbox shows they're gone (used as they arrived): no longer counted, needed again",
      ev("VendorProfit.Order.InMail(3576)") == 0 and ev("VendorProfit.Shopper.Summary().plan.buy[3576].quantity") == 29)

# --- Things going wrong -----------------------------------------------------------
run, ev = shop_client()
run('__stub.createCount = 10'); run(QUEUE + ':Click()')
run('''
    __stub.ah.listings[2770] = { { unitPrice = 50, quantity = 3, own = 3 }, { unitPrice = 52, quantity = 10, own = 2 }, { unitPrice = 60, quantity = 100 } }
    __stub.ah.listings[3576] = { { unitPrice = 75, quantity = 100 } }
''')
run('__stub.OpenAH()')
run('__stub.ah.ready = false')
click(run, "scan"); run('__stub.Advance(2)')
check("waits for the auction house's throttle", ev("#__stub.ah.searches") == 0 and ev("VendorProfit.Shopper.Status()") == "scanning")
run('__stub.ah.ready = true; __stub.ah.dropSearches = 1'); run('__stub.Advance(2)')
check("a search with no reply...", ev("#__stub.ah.searches") == 1 and ev("VendorProfit.Shopper.Status()") == "scanning")
run('__stub.Advance(10)')
check("...is sent again after the timeout", ev("#__stub.ah.searches") >= 3 and ev("VendorProfit.Shopper.Status()") == "ready")
r = ev("VendorProfit.Shopper._test.Listing(2770)")
check("your own listings left out", r.rows[1].unitPrice == 52 and r.rows[1].quantity == 8)
check("priced without them: 8 x 52 + 16 x 60", ev("VendorProfit.Shopper.Summary().plan.buy[2770].total") == 8 * 52 + 16 * 60)

run('__stub.ah.failNext = true')
searches = ev("#__stub.ah.searches")
click(run, "buy"); run('__stub.Advance(0.5)'); click(run, "buy"); run('__stub.Advance(0.15)')
check("failed purchase: nothing recorded", ev("VendorProfit.Order.InMail(2770)") == 0 and ev("VendorProfit.Order.Spent()") == 0)
check("failed purchase: says so and rescans", any("failed" in l for l in lines(ev)) and ev("VendorProfit.Shopper.Status()") == "scanning")
run('__stub.Advance(2)')
check("...then ready again", ev("VendorProfit.Shopper.Status()") == "ready" and ev("#__stub.ah.searches") == searches + 1)

run('__stub.ah.noPurchaseReply = true')
click(run, "buy"); run('__stub.Advance(0.5)'); click(run, "buy"); run('__stub.Advance(16)')
check("no reply to a purchase: not recorded, rescanned",
      ev("VendorProfit.Order.Spent()") == 0 and any("No reply buying" in l for l in lines(ev)))
run('__stub.ah.noPurchaseReply = false; __stub.Advance(3)')
run('__stub.Fire("COMMODITY_PURCHASE_SUCCEEDED")')  # the timed-out purchase went through after all
check("a late success is still recorded", ev("VendorProfit.Order.Spent()") == 8 * 52 + 16 * 60 and ev("VendorProfit.Order.InMail(2770)") == 24)
run('VendorProfit.Order._test.ForgetPurchases()')

run('__stub.money = 10')
click(run, "buy")
check("not enough gold: no quote asked", any("Not enough gold" in l for l in lines(ev)) and ev("VendorProfit.Shopper.Status()") == "ready")
run('__stub.money = 1000000')

starts = ev("#__stub.ah.starts")
click(run, "buy"); run('__stub.Advance(0.5)')
click(run, "cancel")
check("cancel drops the quote", ev("VendorProfit.Shopper.Status()") == "ready" and ev("__stub.ah.cancels") >= 1)

cancels = ev("__stub.ah.cancels")
click(run, "buy"); run('__stub.Advance(0.5)')
run('__stub.CloseAH()')
check("closing the AH mid-purchase cancels it", ev("__stub.ah.cancels") == cancels + 1 and ev("VendorProfit.Shopper.Status()") == "closed")
check("no errors when things go wrong", ev("#__stub.errors") == 0)

# Not enough listed; more results; things that don't stack.
run, ev = shop_client()
run('__stub.createCount = 10'); run(QUEUE + ':Click()')
run('''
    __stub.ah.pageSize = 1
    __stub.ah.listings[2770] = { { unitPrice = 50, quantity = 5 }, { unitPrice = 51, quantity = 5 } }
    __stub.ah.nonCommodity[3576] = true
    __stub.ah.listings[3576] = { { unitPrice = 75, quantity = 40 } } -- what a browse shows of it
''')
run('__stub.OpenAH()'); click(run, "scan"); run('__stub.Advance(3)')
check("asks for more listings when the first page isn't enough", ev("__stub.ah.moreRequests") >= 1
      and ev("VendorProfit.Shopper.Summary().plan.buy[2770].listed") == 10)
check("only 10 listed: says so", has_line(ev, "Copper Ore x24", "only 10 listed"))
check("buys what's there", ev(BUY + ".tooltip").startswith("Buy 10 Copper Ore"))
check("item that doesn't stack, nothing up with a buyout: not left to buy yourself", not has_line(ev, "buy yourself")
      and not ev(BUY + ".tooltip").startswith("Buy 29 Tin Bar"))

# --- Nothing listed: planned another way, and remembered after leaving -----------
run, ev = shop_client()
run('__stub.createCount = 10'); run(QUEUE + ':Click()')
# Auctionator's last price makes bronze bars cheapest to buy...
run('__stub.auctionPrices[2841] = 10; VendorProfit.Order.Changed()')
buying = lambda: [(l.itemID, l.source) for l in ev("VendorProfit.Shopper.Summary().plan.buyOrder").values()]
check("on Auctionator's last price: bronze bars bought", buying() == [(BRONZE_BAR, "auction")])
# ...but there are none up now: smelted instead, from ore and tin that are.
run('__stub.ah.listings[2770] = { { unitPrice = 50, quantity = 100 } }; __stub.ah.listings[3576] = { { unitPrice = 75, quantity = 100 } }')
run('__stub.OpenAH()'); click(run, "scan"); run('__stub.Advance(3)')
check("none listed: smelted instead, buying the ore and tin, and it says why",
      buying() == [(COPPER_ORE, "auction"), (TIN_BAR, "auction")]
      and "Nothing listed for Bronze Bar" in ev("(VendorProfit.Shopper.Message())")
      and has_line(ev, "Bronze Bar x58", "Mining"))
run('__stub.CloseAH()')
check("leaving the auction house keeps the scan: still smelted, not back to Auctionator's last price",
      buying() == [(COPPER_ORE, "auction"), (TIN_BAR, "auction")])
run('__stub.Advance(%d); VendorProfit.Order.Changed()' % (60 * 60 + 1))
check("...for an hour: then back to Auctionator's prices until the next scan", buying() == [(BRONZE_BAR, "auction")])
check("no errors from kept scans", ev("#__stub.errors") == 0)


# --- Items that don't stack: single auctions, one click each -----------------------
run, ev = shop_client()
run('__stub.createCount = 4; __stub.bags[2840] = 20; __stub.auctionPrices[3576] = 80'); run(QUEUE + ':Click()')
run('''
    __stub.ah.nonCommodity[3576] = true
    __stub.ah.auctions[3576] = {
        { auctionID = 105, buyout = 95 }, { auctionID = 101, buyout = 70 }, { auctionID = 103, buyout = 80 },
        { auctionID = 200, bid = 10 },                -- bid only: never bought
        { auctionID = 300, buyout = 5, own = true },  -- yours: can't be bought
        { auctionID = 102, buyout = 75 }, { auctionID = 104, buyout = 90 }, { auctionID = 106, buyout = 99 },
        { auctionID = 107, buyout = 99 }, { auctionID = 108, buyout = 99 },
    }
''')
run('__stub.OpenAH()'); click(run, "scan"); run('__stub.Advance(3)')
tin = ev("VendorProfit.Shopper.Summary().plan.buy[3576]")
n = tin.quantity
cheapest = [70, 75, 80, 90, 95, 99, 99, 99][:n]
check("scanned as single auctions: priced at the cheapest buyouts (%d needed)" % n, n >= 2
      and tin.total == sum(cheapest) and tin.listed == n
      and has_line(ev, "Tin Bar x%d" % n, "auction") and not has_line(ev, "buy yourself"))
check("bid-only and your own auctions left out", [r.auctionID for r in ev("VendorProfit.Shopper._test.Listing(3576).rows").values()]
      == [101, 102, 103, 104, 105, 106, 107, 108])
check("Buy offers the cheapest auction", ev(BUY + ".__text") == "Buy"
      and ev(BUY + ".tooltip") == "Buy 1 Tin Bar for |cffffffff70c|r")
# Another item searched since (the scan's next item, Auctionator, the game's
# window): the game only sells from the latest search.
run('C_AuctionHouse.SendSearchQuery(C_AuctionHouse.MakeItemKey(2770), {}, false)'); run('__stub.Advance(0.5)')
searches = ev("#__stub.ah.searches")
click(run, "buy")
check("another item searched since: Buy searches Tin Bar again first, no bid (it would be 'not found')",
      ev("#__stub.ah.bids") == 0 and ev("__stub.ah.searches[%d]" % (searches + 1)) == 3576
      and "Finding Tin Bar's auctions again" in ev("(VendorProfit.Shopper.Message())"))
run('__stub.Advance(1)')
check("...then the next click buys", ev("VendorProfit.Shopper.Status()") == "ready"
      and ev("(VendorProfit.Shopper.Message())") == "Prices are in. Click Buy for Tin Bar."
      and ev(BUY + ".tooltip") == "Buy 1 Tin Bar for |cffffffff70c|r")
money = ev("__stub.money")
click(run, "buy")
check("one click buys it outright at its buyout: no quote, no Confirm", list(ev("__stub.ah.bids[1]").values()) == [101, 70]
      and ev("#__stub.ah.starts") == 0 and ev("VendorProfit.Shopper.Status()") == "buying")
run('__stub.Advance(0.5)')
check("won: recorded, and Buy moves to the next", ev("VendorProfit.Shopper.Status()") == "ready"
      and ev("VendorProfit.Order.Spent()") == 70 and ev("__stub.money") == money - 70 and ev("__stub.bags[3576]") == 1
      and ev("(VendorProfit.Shopper.Message())") == "Bought 1 Tin Bar for |cffffffff70c|r."
      and ev(BUY + ".tooltip") == "Buy 1 Tin Bar for |cffffffff75c|r")
check("one fewer to buy", ev("VendorProfit.Shopper.Summary().plan.buy[3576].quantity") == n - 1)
searches = ev("#__stub.ah.searches")
run('__stub.ah.goneNext = true'); click(run, "buy"); run('__stub.Advance(0.5)')
check("bought by someone else first: says so, and Buy goes on to the next cheapest without a new scan",
      "bought by someone else first" in ev("(VendorProfit.Shopper.Message())")
      and ev("VendorProfit.Shopper.Status()") == "ready" and ev("#__stub.ah.searches") == searches
      and ev(BUY + ".tooltip") == "Buy 1 Tin Bar for |cffffffff80c|r" and ev("VendorProfit.Order.Spent()") == 70)
run('__stub.ah.bidError = ERR_NOT_ENOUGH_MONEY'); click(run, "buy"); run('__stub.Advance(2)')
check("any other error: nothing recorded, and it scans the item again",
      ev("VendorProfit.Order.Spent()") == 70 and ev("#__stub.ah.searches") == searches + 1
      and ev("VendorProfit.Shopper.Status()") == "ready")
run('__stub.ah.noBidReply = true'); click(run, "buy"); run('__stub.Advance(16)')
check("no reply: not recorded, and says so", ev("VendorProfit.Order.Spent()") == 70
      and "No reply buying Tin Bar" in ev("(VendorProfit.Shopper.Message())"))
run('__stub.Advance(3); __stub.Fire("AUCTION_HOUSE_SHOW_NOTIFICATION", Enum.AuctionHouseNotification.AuctionWon)')
check("...a late win is still recorded", ev("VendorProfit.Order.Spent()") == 70 + 80)
run('__stub.Fire("AUCTION_HOUSE_SHOW_NOTIFICATION", Enum.AuctionHouseNotification.AuctionWon)')
check("...once", ev("VendorProfit.Order.Spent()") == 70 + 80)
run('__stub.ah.noBidReply = false; VendorProfit.Order._test.ForgetPurchases()')
run('__stub.Fire("UI_ERROR_MESSAGE", 0, ERR_ITEM_NOT_FOUND)')
check("an error while not buying is left alone", ev("VendorProfit.Shopper.Status()") == "ready")
check("no errors buying single auctions", ev("#__stub.errors") == 0)

# The game groups identical auctions into one row: quantity auctions of one
# item each, buyoutAmount the price of one (not of the row).
run, ev = shop_client()
run('__stub.createCount = 4; __stub.bags[2840] = 20; __stub.auctionPrices[3576] = 80'); run(QUEUE + ':Click()')
run('''
    __stub.ah.nonCommodity[3576] = true
    __stub.ah.auctions[3576] = { { auctionID = 201, buyout = 70, quantity = 3 }, { auctionID = 202, buyout = 90, quantity = 9 } }
''')
run('__stub.OpenAH()'); click(run, "scan"); run('__stub.Advance(3)')
tin = ev("VendorProfit.Shopper.Summary().plan.buy[3576]")
n = tin.quantity
check("a row of 3 auctions at 70c: 70c each, not 70c for all 3 (%d needed)" % n, n > 3
      and tin.total == 3 * 70 + (n - 3) * 90 and tin.listed == n)
check("Buy offers one of them at 70c", ev(BUY + ".tooltip") == "Buy 1 Tin Bar for |cffffffff70c|r")
click(run, "buy"); run('__stub.Advance(0.5)')
check("won: one bought for 70c, two left in the row, still 70c next", ev("__stub.ah.bids[1][2]") == 70
      and ev("__stub.bags[3576]") == 1 and ev("VendorProfit.Shopper._test.Listing(3576).rows[1].quantity") == 2
      and ev(BUY + ".tooltip") == "Buy 1 Tin Bar for |cffffffff70c|r")
searches = ev("#__stub.ah.searches")
run('__stub.ah.goneNext = true'); click(run, "buy"); run('__stub.Advance(2)')
check("'not found' with more in the row: searched again rather than dropping the rest",
      ev("#__stub.ah.searches") == searches + 1 and ev("VendorProfit.Shopper.Status()") == "ready")
check("no errors buying grouped auctions", ev("#__stub.errors") == 0)

# How the game says a single auction is bought varies: every way counts, once.
run, ev = shop_client()
run('__stub.createCount = 4; __stub.bags[2840] = 20; __stub.auctionPrices[3576] = 80'); run(QUEUE + ':Click()')
run('''
    __stub.ah.nonCommodity[3576] = true
    __stub.ah.auctions[3576] = { { auctionID = 401, buyout = 70, quantity = 9 } }
''')
run('__stub.OpenAH()'); click(run, "scan"); run('__stub.Advance(3)')
bought = lambda: ev("__stub.bags[3576] or 0")
spent = lambda: ev("VendorProfit.Order.Spent()")
for by in ["formatted", "completed", "bids", "chat", "accepted"]:
    before_b, before_s = bought(), spent()
    run('__stub.ah.wonBy = "%s"' % by); click(run, "buy"); run('__stub.Advance(0.5)')
    check("bought, said with %s: recorded once, Buy ready for the next" % by,
          bought() == before_b + 1 and spent() == before_s + 70 and ev("VendorProfit.Shopper.Status()") == "ready"
          and ev("(VendorProfit.Shopper.Message())") == "Bought 1 Tin Bar for |cffffffff70c|r.")
# Said twice (the notice and the bids list): still once.
run('''
    __stub.ah.wonBy = "notice"
    local fire = __stub.Fire
    __stub.Fire = function(event, ...)
        fire(event, ...)
        if event == "AUCTION_HOUSE_SHOW_NOTIFICATION" then fire("BIDS_UPDATED") end
    end
''')
before_s = spent()
click(run, "buy"); run('__stub.Advance(0.5)')
check("said two ways at once: recorded once", spent() == before_s + 70)
# Said only after the 15 seconds: recorded late, once.
run('__stub.ah.wonBy = "bids"; __stub.ah.wonLate = 20')
before_s = spent()
click(run, "buy"); run('__stub.Advance(16)')
check("no word in 15 seconds: says so, not recorded yet", spent() == before_s
      and "No reply buying Tin Bar" in ev("(VendorProfit.Shopper.Message())"))
run('__stub.Advance(6)')
check("...said late: recorded then, once", spent() == before_s + 70)
run('__stub.Fire("BIDS_UPDATED")')
check("...a bids update later on records nothing more", spent() == before_s + 70)
run('__stub.ah.wonLate = nil; __stub.ah.wonBy = nil')
check("no errors with every way of saying it's bought", ev("#__stub.errors") == 0)
# Said only by the auction going (AUCTION_CANCELED), the rest of the row
# under a new ID: bought, and the next buy uses the new ID.
run, ev = shop_client()
run('__stub.createCount = 4; __stub.bags[2840] = 20; __stub.auctionPrices[3576] = 80'); run(QUEUE + ':Click()')
run('''
    __stub.ah.nonCommodity[3576] = true
    __stub.ah.auctions[3576] = { { auctionID = 401, buyout = 70, quantity = 9 } }
''')
run('__stub.OpenAH()'); click(run, "scan"); run('__stub.Advance(3)')
run('__stub.ah.wonBy = "canceled"')
before_b, before_s = bought(), spent()
bids = ev("#__stub.ah.bids")
click(run, "buy"); run('__stub.Advance(0.5)')
check("bought, said only by the auction going: recorded once, no 'No reply'", bought() == before_b + 1
      and spent() == before_s + 70 and ev("VendorProfit.Shopper.Status()") == "ready"
      and ev("(VendorProfit.Shopper.Message())") == "Bought 1 Tin Bar for |cffffffff70c|r.")
check("...the row's new ID followed", ev("VendorProfit.Shopper._test.Listing(3576).rows[1].auctionID") == ev("__stub.ah.bids[%d][1]" % (bids + 1)) + 1000)
click(run, "buy"); run('__stub.Advance(0.5)')
check("...and the next buy uses it: bought too", bought() == before_b + 2 and spent() == before_s + 140
      and ev("__stub.ah.bids[%d][1]" % (bids + 2)) == ev("__stub.ah.bids[%d][1]" % (bids + 1)) + 1000)
run('__stub.Fire("AUCTION_CANCELED", 999)')
check("another auction going (one of yours): nothing recorded", spent() == before_s + 140)
run('__stub.ah.wonBy = nil')
check("no errors following an auction going", ev("#__stub.errors") == 0)
# The ID is read again from the game's results at the click: they can
# change after the scan without a word.
before_s = spent()
run('__stub.ah.auctions[3576][1].auctionID = 555')
bids = ev("#__stub.ah.bids")
click(run, "buy"); run('__stub.Advance(0.5)')
check("the results' ID changed since the scan: bought with the new one", ev("__stub.ah.bids[%d][1]" % (bids + 1)) == 555
      and spent() == before_s + 70)
check("...traced for reading from the saved file", any(line.split(" ")[1:3] == ["PlaceBid", "555"]
      for line in ev("VendorProfitCharDB.buyTrace").values()))
searches = ev("#__stub.ah.searches")
run('__stub.ah.auctions[3576][1].buyout = 75')
click(run, "buy"); run('__stub.Advance(0.1)')
check("nothing at that price in the results any more: no bid, searched again", ev("#__stub.ah.bids") == bids + 1
      and ev("#__stub.ah.searches") == searches + 1 and "changed since the scan" in ev("(VendorProfit.Shopper.Message())"))
run('__stub.Advance(3)')
# The game drops the buyout (busy): said at once, Buy offered again.
run('__stub.ah.noBidReply = true')
click(run, "buy")
run('__stub.Fire("AUCTION_HOUSE_THROTTLED_MESSAGE_DROPPED")')
check("a buyout the game drops: said at once, Buy ready again", ev("VendorProfit.Shopper.Status()") == "ready"
      and "busy and didn't buy" in ev("(VendorProfit.Shopper.Message())"))
run('__stub.ah.noBidReply = false; __stub.Advance(20)')
check("...no 'No reply' later", "No reply" not in (ev("(VendorProfit.Shopper.Message())") or ""))
run('__stub.ah.ready = false')
click(run, "buy")
check("clicked as the auction house got busy: nothing sent, the button shows it held", ev("#__stub.ah.bids") == bids + 2
      and not ev(BUY + ":IsEnabled()"))
run('__stub.ah.ready = true; __stub.Advance(0.5)')
check("...and comes back once it isn't", ev(BUY + ":IsEnabled()"))
check("no errors reading the auction at the click", ev("#__stub.errors") == 0)

# --- Queue the exact recipe (under Auctionator's Vendor Profit line) ---------------
run, ev = shop_client()
check("exact Queue under the Vendor Profit line, a small gap below it", ev(EXACT + ":IsShown()")
      and ev(EXACT + ".__point[2] == AuctionatorCraftingInfoProfessionsFrame.VendorProfitLine")
      and ev(EXACT + ".__point[5]") == -6 and ev(EXACT + ":GetHeight()") == 20 and ev(EXACT + ".__text") == "Queue")
run(EXACT + ':GetScript("OnEnter")(' + EXACT + ')')
check("its tooltip says it's the recipe as it is", "as it is" in ev("GameTooltip.lines[2].left")
      and "never crafted" in ev("GameTooltip.lines[2].left"))
run(QUEUE + ':GetScript("OnEnter")(' + QUEUE + ')')
check("...and the Cheapest Route one says it crafts where cheaper", "Cheapest Route" in ev("GameTooltip.lines[2].left"))
run("GameTooltip:Hide()")
run('__stub.createCount = 4; __stub.bags[2841] = 0'); run(EXACT + ':Click()')
entry = ev("VendorProfit.Order.Entries()[1]")
check("queues the exact recipe", entry.exact == True and entry.crafts == 4 and entry.recipeID == 2670)
plan = ev("VendorProfit.Order.Plan()")
check("...buying its reagents as they are: Bronze Bars, not smelted", plan.buy[2841] is not None
      and plan.buy[2841].quantity == 28 and plan.buy[2841].source == "auction"
      and [s.itemID for s in plan.crafts.values()] == [2866])
run(QUEUE + ':Click()')
check("the cheapest-route Queue adds its own entry", ev("#VendorProfit.Order.Entries()") == 2
      and ev("VendorProfit.Order.Entries()[2].exact") is None)
run(EXACT + ':Click()')
check("queuing the exact recipe again adds to its own entry", ev("#VendorProfit.Order.Entries()") == 2
      and ev("VendorProfit.Order.Entries()[1].crafts") == 8)
check("the exact one is marked in the Queued list", has_line(ev, "Rough Bronze Cuirass x8", "(exact)")
      and has_line(ev, "Rough Bronze Cuirass x4") and not has_line(ev, "Rough Bronze Cuirass x4", "(exact)"))
run('VendorProfit.ProductionPage._test.FindRow("Rough Bronze Cuirass x8").hit:GetScript("OnEnter")(VendorProfit.ProductionPage._test.FindRow("Rough Bronze Cuirass x8").hit)')
check("...its tooltip prices the exact recipe", any(l.left == "Cost (exact recipe)" for l in ev("GameTooltip.lines").values()))
run("GameTooltip:Hide(); VendorProfit.Order.Clear()")
run('__stub.items["item:2866"].sellPrice = 0; AuctionatorCraftingInfoProfessionsFrame:UpdateTotal()')
check("nothing a vendor buys: hidden, folded so no gap is left", not ev(EXACT + ":IsShown()")
      and ev(EXACT + ":GetHeight()") < 0.01 and ev(EXACT + ".__point[5]") == 0)
run('__stub.items["item:2866"].sellPrice = 600; AuctionatorCraftingInfoProfessionsFrame:UpdateTotal()')
check("...and back", ev(EXACT + ":IsShown()") and ev(EXACT + ":GetHeight()") == 20)
check("no errors queuing exact recipes", ev("#__stub.errors") == 0)

# --- Queue rules and saving -------------------------------------------------------
run, ev = shop_client()
run('__stub.items["item:2866"].sellPrice = 0; AuctionatorCraftingInfoProfessionsFrame:UpdateTotal()')
check("no queue button for items vendors won't buy", not ev(QUEUE + ":IsShown()"))
run('__stub.items["item:2866"].sellPrice = 600; AuctionatorCraftingInfoProfessionsFrame:UpdateTotal()')
run('__stub.createCount = 3'); run(QUEUE + ':Click()')
dump = run('''
    local function dump(v)
        if type(v) == "table" then
            local parts = {}
            for k, x in pairs(v) do
                local key = type(k) == "number" and ("[" .. k .. "]") or ("[" .. string.format("%q", k) .. "]")
                parts[#parts + 1] = key .. "=" .. dump(x)
            end
            return "{" .. table.concat(parts, ",") .. "}"
        elseif type(v) == "string" then
            return string.format("%q", v)
        end
        return tostring(v)
    end
    return dump(VendorProfitCharDB)
''')
run5, ev5 = route_client("VendorProfitCharDB = " + dump)
check("order saved across sessions", ev5("VendorProfit.Order.Entries()[1].crafts") == 3)
run5('__stub.OpenAH()')
check("the AH doesn't open the window, even with something queued", not ev5("VendorProfit.Panel.IsShown()"))
run5('SlashCmdList.VENDORPROFIT("")')
check("/vprofit opens the panel", ev5("VendorProfit.Panel.IsShown()"))
run5('SlashCmdList.VENDORPROFIT("")')
check("/vprofit toggles the panel", not ev5("VendorProfit.Panel.IsShown()"))
run5('VendorProfit.Order.Remove(1)')
check("removing the last entry clears the order", ev5("VendorProfit.Order.IsEmpty()"))


# --- Crafting counts the order down (the "profit changed" bug) ------------------
# Queue 2, buy everything, craft one: the order must give the same answer as
# clearing it and queuing 1 fresh.
def craft(run, recipe_id, used, made):
    """Crafts once: takes reagents from bags, adds the result, fires the events."""
    for item_id, n in used.items():
        run('__stub.bags[%d] = (__stub.bags[%d] or 0) - %d' % (item_id, item_id, n))
    for item_id, n in made.items():
        run('__stub.bags[%d] = (__stub.bags[%d] or 0) + %d' % (item_id, item_id, n))
    run('__stub.Fire("UNIT_SPELLCAST_SUCCEEDED", "player", "cast", %d)' % recipe_id)
    run('__stub.Fire("BAG_UPDATE_DELAYED")')

run, ev = shop_client()
run('__stub.bags[2841] = 0; __stub.bags[2840] = 0; __stub.bank[2840] = 0')
run('__stub.createCount = 2'); run(QUEUE + ':Click()')
run('''
    __stub.ah.listings[2770] = { { unitPrice = 50, quantity = 100 } }
    __stub.ah.listings[3576] = { { unitPrice = 75, quantity = 100 } }
''')
run('__stub.OpenAH()'); click(run, "scan"); run('__stub.Advance(2)')
for _ in range(2):
    click(run, "buy"); run('__stub.Advance(0.5)'); click(run, "buy"); run('__stub.Advance(0.5)')
check("bought 7 ore and 7 tin bars for 2 cuirasses (14 bronze bars)", ev("__stub.bags[2770]") == 7 and ev("__stub.bags[3576]") == 7)

# Craft the first cuirass all the way: 4 copper bars, 4 bronze smelts (making
# 8 bars), then the cuirass, leaving 1 bronze bar, 3 ore and 3 tin bars.
for _ in range(4):
    craft(run, 2657, {COPPER_ORE: 1}, {COPPER_BAR: 1})
check("crafting intermediates doesn't count the order down", ev("VendorProfit.Order.Entries()[1].crafts") == 2)
for _ in range(4):
    craft(run, 2659, {COPPER_BAR: 1, TIN_BAR: 1}, {BRONZE_BAR: 2})
craft(run, 2670, {BRONZE_BAR: 7}, {CUIRASS_ID: 1})
check("crafting the queued item counts it down", ev("VendorProfit.Order.Entries()[1].crafts") == 1)
run('__stub.bags[2866] = 0; __stub.Fire("BAG_UPDATE_DELAYED")')  # sold it
old = ev("VendorProfit.Shopper.Summary()")
old_profit, old_buy = old.profit, {l.itemID: l.quantity for l in old.plan.buyOrder.values()}
check("plan works from what's left: 1 bronze bar, 3 ore, 3 tin bars", ev("__stub.bags[2841]") == 1
      and old.plan.uses[BRONZE_BAR] == 1 and old.plan.uses[COPPER_ORE] == 3 and old.plan.uses[TIN_BAR] == 3)
check("nothing more to buy", old_buy == {})

run('VendorProfit.Order.Clear()')
run('__stub.createCount = 1'); run(QUEUE + ':Click()')
fresh = ev("VendorProfit.Shopper.Summary()")
check("same profit as clearing and queuing again", abs(fresh.profit - old_profit) < 1e-6)
check("same shopping list as queuing again", {l.itemID: l.quantity for l in fresh.plan.buyOrder.values()} == old_buy)

for _ in range(3):
    craft(run, 2657, {COPPER_ORE: 1}, {COPPER_BAR: 1})
craft(run, 2670, {BRONZE_BAR: 7}, {CUIRASS_ID: 1})
check("crafting the last one finishes the order", ev("VendorProfit.Order.IsEmpty()") and ev("VendorProfit.Order.Spent()") == 0)
run('''
    __crafted = {}
    VendorProfit.Events.Listen("Crafted", function(recipeID) table.insert(__crafted, recipeID) end)
    __stub.Fire("UNIT_SPELLCAST_SUCCEEDED", "party1", "cast", 2670)
''')
check("other people's casts ignored", ev("#__stub.errors") == 0 and ev("#__crafted") == 0)
run('''
    __stub.Fire("UNIT_SPELLCAST_SUCCEEDED", "player", "cast", 2670)
    __stub.Fire("UNIT_SPELLCAST_SUCCEEDED", "player", "cast", 12345)
''')
check("a cast of a recipe sends Crafted with its recipe ID; another spell sends nothing",
      list(ev("__crafted").values()) == [2670])
run('''
    __changed = 0
    VendorProfit.Events.Listen("RecipesChanged", function() __changed = __changed + 1 end)
    VendorProfit.Recipes.Scan()
''')
check("saving a profession's recipes sends RecipesChanged", ev("__changed") >= 1)

# Saved data from 1.2.x is tidied.
run6, ev6 = route_client("VendorProfitCharDB = { order = { entries = {}, snapshot = { [1] = 2 }, bought = { [1] = 3 }, spent = 5 } }")
run6('VendorProfit.Order.Entries()')
check("old snapshot and purchase record dropped", ev6("VendorProfitCharDB.order.snapshot") is None and ev6("VendorProfitCharDB.order.bought") is None)


# --- Opening a profession: one click ------------------------------------------------
run, ev = shop_client()
run('__stub.bags[2841] = 0; __stub.bags[2840] = 0; __stub.bank[2840] = 0')
run('__stub.createCount = 2'); run(QUEUE + ':Click()')
OPEN = "VendorProfitOpenProfessionButton"
COVERED = OPEN + " ~= nil and " + OPEN + ":IsShown()"
# The mouse onto the Craft button.
HOVER = '__stub.mouseFocus = %s; __stub.mouseFocus.__scripts.OnEnter(__stub.mouseFocus)' % CRAFT
check("before: Open Mining, not covered until the mouse is on it",
      ev(CRAFT + ".__text") == "Open Mining" and ev(CRAFT + ":IsEnabled()") and not ev(COVERED))
run(HOVER)
check("mouse on it: covered", ev(COVERED))
run(OPEN + ':Click()')
check("clicked: the cover goes, so a second click can't close the window it's opening",
      not ev(COVERED) and ev(CRAFT + ".__text") == "Opening..." and not ev(CRAFT + ":IsEnabled()")
      and ev(CRAFT + ".tooltip") == "Waiting for Mining to open.")
run(HOVER)
check("...and the mouse back on the plain button doesn't bring it back while it opens", not ev(COVERED))
# The window shows Mining but its data is still loading.
run('__stub.tradeSkill.ready = false; __stub.OpenProfession(186, "Mining", %s)' % MINING)
run('__stub.Advance(4)')
check("window showing Mining but still loading: still waiting, no cover", ev(CRAFT + ".__text") == "Opening..." and not ev(COVERED))
run('__stub.tradeSkill.ready = true; __stub.Fire("TRADE_SKILL_DATA_SOURCE_CHANGED")')
check("loaded (data source changed): ready to craft", ev(CRAFT + ".__text") == "Craft" and not ev(COVERED))
# A click that never opens anything: the cover comes back after a few seconds.
run('__stub.OpenProfession(164, "Blacksmithing", { %s })' % CUIRASS)
run('__stub.Advance(1)')
check("back on another profession: Open Mining again", ev(CRAFT + ".__text") == "Open Mining" and ev(COVERED))
run(OPEN + ':Click()')
run('__stub.Advance(4)')
check("nothing opened after a few seconds: the cover is back", ev(CRAFT + ".__text") == "Open Mining" and ev(COVERED))
fold("To do")
run(HOVER)
check("To do folded: Open Mining stays (only the box folds), and the mouse on it still covers it",
      ev(CRAFT + ".__text") == "Open Mining" and ev(COVERED))
fold("To do")
check("no errors", ev("#__stub.errors") == 0)


# --- A step moving up under the mouse --------------------------------------------
# 2 cuirasses: 14 bronze bars to smelt from 7 copper (3 in the bags, 4 from
# ore) and 7 tin; Blacksmithing is open, so the Craft step opens Mining.
run, ev = shop_client()
run('__stub.bags[2841] = 0; __stub.bank[2840] = 0')
run('__stub.createCount = 2'); run(QUEUE + ':Click()')
OPEN = "VendorProfitOpenProfessionButton"
COVERED = OPEN + " ~= nil and " + OPEN + ":IsShown()"
run('__stub.Advance(1); __stub.mouseFocus = ' + BUY)
# The ore and tin turn up (bought elsewhere): Buy is done, and Open Mining
# moves up into its place, right under the mouse.
run('__stub.bags[2770] = 4; __stub.bags[3576] = 7; __stub.Fire("BAG_UPDATE_DELAYED")')
check("Open Mining moved up under the mouse into the finished Buy step's place: not covered straight away",
      ev(BUY) is None and ev(CRAFT + ".__text") == "Open Mining" and ev("__stub.mouseFocus == " + CRAFT) and not ev(COVERED))
run('__stub.Advance(0.6)')
check("...covered half a second later, ready for a click meant for it", ev(COVERED))
check("no errors from steps moving", ev("#__stub.errors") == 0)


# --- Craft button ------------------------------------------------------------------
run, ev = shop_client()
run('__stub.bags[2841] = 0; __stub.bags[2840] = 0; __stub.bank[2840] = 0')
run('__stub.createCount = 2'); run(QUEUE + ':Click()')
OPEN = "VendorProfitOpenProfessionButton"
COVERED = OPEN + " ~= nil and " + OPEN + ":IsShown()"
check("blacksmithing open, first step is mining: offers to open it",
      ev(CRAFT + ".__text") == "Open Mining" and ev(CRAFT + ".tooltip") == "Open Mining to craft Copper Bar" and ev(CRAFT + ":IsEnabled()"))
check("next step marked on the left", any(l.startswith("|cffffd100\u00bb|r ") and "Copper Bar x7" in l for l in lines(ev)))
check("not covered while the mouse is elsewhere", not ev(COVERED) and ev(CRAFT + ":IsEnabled()"))
run(HOVER)
check("a secure button covers the craft button and casts Smelting (how Mining opens)",
      ev(COVERED) and ev(OPEN + ':GetAttribute("type")') == "spell" and ev(OPEN + ':GetAttribute("spell")') == "Smelting")
check("cover placed on the screen, not anchored to the panel",
      ev(OPEN + ".__point[2] == UIParent") and ev(OPEN + ".__point[4]") == ev(CRAFT + ":GetLeft()"))
check("cover above every window, so it's on top however the panel was raised", ev(OPEN + ".__strata") == "DIALOG")
run('__stub.mouseFocus = nil; ' + OPEN + '.__scripts.OnLeave(' + OPEN + ')')
check("mouse off it: the cover goes, so it can't sit over a window in front of the panel", not ev(COVERED))
run('VendorProfit.Panel.Refresh()')
check("...and a redraw doesn't bring it back", not ev(COVERED) and ev(CRAFT + ":IsEnabled()"))
run(HOVER)
run('__stub.mouseFocus = ' + OPEN + '; VendorProfit.Panel.Refresh()')
check("a redraw with the mouse on the cover keeps it", ev(COVERED))
run(HOVER)
run('__stub.inCombat = true; __stub.Fire("PLAYER_REGEN_DISABLED")')
check("combat starting hides the cover", not ev(COVERED))
run('VendorProfit.Panel.Refresh()')
check("in combat: says to open it after combat, not clickable",
      ev(CRAFT + ".tooltip") == "Open Mining after combat to craft Copper Bar" and not ev(CRAFT + ":IsEnabled()") and not ev(COVERED))
run('__stub.inCombat = false; __stub.Fire("PLAYER_REGEN_ENABLED")')
check("after combat the cover is back", ev(COVERED) and ev(CRAFT + ":IsEnabled()"))
run('VendorProfit.Panel.Hide()')
check("hiding the panel hides the cover", not ev(COVERED))
run('VendorProfit.Panel.Show()')
run('VendorProfitPanel.__scripts.OnDragStart(VendorProfitPanel)')
check("dragging the panel hides the cover", not ev(COVERED))
run('VendorProfitPanel.__scripts.OnDragStop(VendorProfitPanel)')
check("...and it's back after the drag", ev(COVERED))
run('__stub.OpenProfession(186, "Mining", %s)' % MINING)
check("mining open: no cover", not ev(COVERED))
check("mining open but no ore: missing materials",
      ev(CRAFT + ".__text") == "Craft" and ev(CRAFT + ".tooltip") == "Missing materials for Copper Bar" and not ev(CRAFT + ":IsEnabled()"))
run('__stub.bank[2770] = 7; __stub.Fire("BAG_UPDATE_DELAYED")')
check("ore only in the main bank: can't craft with it", ev(CRAFT + ".tooltip") == "Missing materials for Copper Bar")
run('__stub.bank[2770] = 0')
run('__stub.bags[2770] = 7; __stub.bags[3576] = 7; __stub.Fire("BAG_UPDATE_DELAYED")')
check("materials in the bags (the game's own count says 0): craft the copper bars", ev(CRAFT + ".tooltip") == "Craft Copper Bar, 7 times" and ev(CRAFT + ":IsEnabled()"))
run(CRAFT + ":Click()")
check("Craft just moved up into the finished Buy step's place: a click straight away is ignored (it was meant for Buy)",
      ev("__stub.crafted") is None)
run('__stub.Advance(0.6)')
run(CRAFT + ":Click()")
check("a click without a mouse down first crafts one (the game's quirk)", list(ev("__stub.crafted[1]").values()) == [2657, 1])
run(CRAFT + ".__scripts.OnMouseDown(" + CRAFT + ")")
run('__stub.Advance(0.05)')
run(CRAFT + ":Click()")
check("pressed then clicked: crafts all 7", list(ev("__stub.crafted[2]").values()) == [2657, 7])
run('__stub.casting = "Smelt Copper"; __stub.Fire("UNIT_SPELLCAST_START", "player")')
check("while casting: button waits", ev(CRAFT + ".__text") == "Crafting..." and not ev(CRAFT + ":IsEnabled()"))
run('__stub.casting = nil; __stub.bags[2770] = 0; __stub.bags[2840] = 7; __stub.Fire("BAG_UPDATE_DELAYED")')
check("copper bars made: next is bronze bars", ev(CRAFT + ".tooltip") == "Craft Bronze Bar, 7 times" and any(l.startswith("|cffffd100\u00bb|r ") and "Bronze Bar x14" in l for l in lines(ev)))
run('__stub.bags[2840] = 0; __stub.bags[3576] = 0; __stub.bags[2841] = 14; __stub.Fire("BAG_UPDATE_DELAYED")')
check("bronze made: the cuirass is in blacksmithing", ev(CRAFT + ".__text") == "Open Blacksmithing"
      and ev(CRAFT + ".tooltip") == "Open Blacksmithing to craft Rough Bronze Cuirass")
run(HOVER)
check("cover casts Blacksmithing", ev(OPEN + ':GetAttribute("spell")') == "Blacksmithing" and ev(COVERED))
# The window moves under the cover without a redraw: the mouse reaches the
# real button, which puts the cover back under it.
run(CRAFT + '.__left = 400')
run(HOVER)
check("cover left behind: hovering the button puts it back over it", ev(COVERED)
      and ev(OPEN + ".__point[4]") == 400 and ev(CRAFT + ":IsEnabled()"))
run(OPEN + ':Hide()')
run(HOVER)
check("...and when it was hidden without a redraw", ev(COVERED))
run(CRAFT + '.__left = 500')
run('__stub.Fire("DISPLAY_SIZE_CHANGED")')
check("the display changing (alt-tab) places it again", ev(OPEN + ".__point[4]") == 500)
run(CRAFT + '.__left = nil; VendorProfit.Panel.Refresh()')
# The panel moves under it with no redraw: the cover follows.
run(CRAFT + '.__left = 300; ' + CRAFT + '.__bottom = 200; VendorProfit.OpenButton.Follow()')
check("the button moves: the cover follows it", ev(OPEN + ".__point[4]") == 300 and ev(OPEN + ".__point[5]") == 200)
run(CRAFT + '.__left = nil; ' + CRAFT + '.__bottom = nil; VendorProfit.OpenButton.Follow()')
check("...back again", ev(OPEN + ".__point[4]") == ev(CRAFT + ":GetLeft()"))
run('__craft = ' + CRAFT + '; __craft:Hide(); VendorProfit.OpenButton.Follow()')
check("the button gone from view: the cover goes too", not ev(COVERED))
run('__craft:Show(); VendorProfit.Panel.Refresh()')
check("...and comes back with it", ev(COVERED))
run('__stub.requirements[2670] = { { name = "Anvil", met = false } }')
run('__stub.OpenProfession(164, "Blacksmithing", { %s })' % CUIRASS)
check("blacksmithing open away from an anvil: says so, not clickable", ev(CRAFT + ".__text") == "Craft"
      and ev(CRAFT + ".tooltip") == "Needs Anvil nearby to craft Rough Bronze Cuirass" and not ev(CRAFT + ":IsEnabled()"))
run('VendorProfit.ProductionPage.PollCraft()')
check("nothing changed: the check doesn't redraw", ev(CRAFT + ".tooltip") == "Needs Anvil nearby to craft Rough Bronze Cuirass")
# Walking up to an anvil: no event, but the panel notices within a second.
run('__stub.requirements[2670] = { { name = "Anvil", met = true } }; VendorProfit.ProductionPage.PollCraft()')
check("walked up to an anvil (no event): the panel notices, craft the cuirasses", ev(CRAFT + ".tooltip") == "Craft Rough Bronze Cuirass, 2 times"
      and ev(CRAFT + ":IsEnabled()"))
run('__stub.requirements[2670] = { { name = "Anvil", met = false } }; VendorProfit.ProductionPage.PollCraft()')
check("...and walking away", ev(CRAFT + ".tooltip") == "Needs Anvil nearby to craft Rough Bronze Cuirass")
run('__stub.requirements[2670] = { { name = "Anvil", met = true } }; VendorProfit.ProductionPage.PollCraft()')
run('__stub.requirements = {}')
run('VendorProfit.Order.Clear()')
check("empty order: no craft button", ev(CRAFT) is None)
check("no errors from crafting", ev("#__stub.errors") == 0)


# --- Crafting stations ---------------------------------------------------------------
# Which step the Craft button offers, by materials in hand and crafting stations.
run, ev = shop_client()
run('__stub.CloseProfession()')
# A fake order: smelting (no ore), the cuirass (bars in hand), cooking (meat in hand).
run('''
    __stub.realSummary = VendorProfit.Shopper.Summary
    VendorProfit.Shopper.Summary = function() return { plan = { crafts = {
        { recipeID = 2657, profession = "Mining", itemID = 2840, crafts = 7, reagents = { { items = { 2770 }, quantity = 1 } } },
        { recipeID = 2670, profession = "Blacksmithing", itemID = 2866, crafts = 1, reagents = { { items = { 2841 }, quantity = 7 } } },
        { recipeID = 9900, profession = "Cooking", itemID = 9901, crafts = 2, reagents = { { items = { 9902 }, quantity = 1 } } },
    } } } end
    __stub.bags[2770] = 0; __stub.bags[2841] = 7; __stub.bags[9902] = 2
    __stub.requirements[2657] = { { name = "Forge", met = false } }
    __stub.requirements[2670] = { { name = "Anvil", met = false } }
    __stub.requirements[9900] = { { name = "Cooking Fire", met = true } }
''')
nxt = lambda: dict(ev("VendorProfit.Crafter.Next()").items())
step = lambda n: ev("VendorProfit.Crafter.Next().step.recipeID")
check("by a cooking fire, nothing open: offers Cooking, not the Mining step you've no ore for",
      nxt().get("open") == "Cooking" and step(0) == 9900)
run('__stub.requirements[9900] = { { name = "Cooking Fire", met = false } }')
check("away from everything: a step you can make, not the first one", nxt().get("open") == "Blacksmithing")
run('__stub.requirements[2670] = { { name = "Anvil", met = true } }; __stub.requirements[9900] = { { name = "Cooking Fire", met = true } }')
check("at both: the first one you can make", nxt().get("open") == "Blacksmithing")
# Blacksmithing open.
run('__stub.profession = { professionID = 164, professionName = "Blacksmithing" }; ProfessionsFrame:Show()')
check("blacksmithing open at an anvil: crafts the cuirass", nxt().get("crafts") == 1 and step(0) == 2670)
run('__stub.requirements[2670] = { { name = "Anvil", met = false } }')
check("blacksmithing open, no anvil, a cooking fire here: offers Cooking", nxt().get("open") == "Cooking")
run('__stub.requirements[9900] = { { name = "Cooking Fire", met = false } }')
check("no anvil and no fire: says to find an anvil", nxt().get("station") == "Anvil" and step(0) == 2670)
run('__stub.requirements[9900] = nil')
check("a recipe needing no station counts as ready anywhere", nxt().get("open") == "Cooking")
run('__stub.bags[2841] = 0; __stub.bags[9902] = 0')
check("nothing you can make: the first step's profession", nxt().get("open") == "Mining")
run('VendorProfit.ProductionPage.PrintStations()')
printed = [p for p in ev("__stub.printed").values()][-3:]
check("/vprofit stations lists each step's station and what the game says",
      printed[0].endswith("(Mining): Forge, and you're not at one") and printed[2].endswith("(Cooking): needs no station"))
run('VendorProfit.Shopper.Summary = __stub.realSummary; __stub.requirements = {}')

# Stations are saved with the recipes, so a profession that isn't open still says what it needs.
run('__stub.requirements[2657] = { { name = "Forge", met = true } }')
run('__stub.OpenProfession(186, "Mining", %s)' % MINING)
check("saved with the recipe", list(ev("VendorProfit.Recipes.Get(2657).stations").values()) == ["Forge"])
run('__stub.requirements = {}')
station, at = ev("VendorProfit.Recipes.Station(2657)")
check("the game silent about it: its station is known, being at it isn't", station == "Forge" and at is None)
check("no errors from stations", ev("#__stub.errors") == 0)


# --- Search button -------------------------------------------------------------------
run, ev = shop_client()
SEARCH = "AuctionatorCraftingInfoProfessionsFrame.VendorProfitSearchButton"
check("search hidden while the auction house is closed", not ev(SEARCH + ":IsShown()"))
run('__stub.OpenAH()')
check("search shown at the auction house, top right of the section",
      ev(SEARCH + ":IsShown()") and ev(SEARCH + ".__point[1]") == "TOPRIGHT" and ev(SEARCH + ".__point[2] == " + SECTION + ".separator"))
check("search sized like Auctionator's: same template, 22 high, as wide as its text",
      ev(SEARCH + ".__h") == 22 and ev(SEARCH + ".__w") == 6 * 6 + 40)
check("search clickable over the tooltip area", ev(SEARCH + ":GetFrameLevel()") > ev(SECTION + ".hover:GetFrameLevel()"))
tree = list(ev("VendorProfit.Route.TreeItems(2866, VendorProfit.Recipes.ReagentsFromSchematic(VendorProfit.CraftingInfo.Calculate(ProfessionsFrame.CraftingPage.SchematicForm).recipeSchematic))").values())
check("tree: the item, then reagents before what they're made from, including options the route doesn't use",
      tree == [CUIRASS_ID, BRONZE_BAR, COPPER_BAR, TIN_BAR, COPPER_ORE, TIN_ORE])
run('__stub.items["item:2866"].bind = 1')  # the cuirass binds on pickup
run('''
    __stub.ah.listings[2841] = { { unitPrice = 40, quantity = 50 } }
    __stub.ah.listings[2840] = { { unitPrice = 70, quantity = 50 } }
    __stub.ah.auctionatorSaves = true
''')
toCraftBefore = ev(SECTION + ".toCraft:GetText()")
run(SEARCH + ':Click()')
check("click: looking up, button off until done", ev("VendorProfit.BestCrafts.Scanning()") == "items" and not ev(SEARCH + ":IsEnabled()"))
run('__stub.Advance(1)')
lookups = [list(x.values()) for x in ev("__stub.ah.itemKeySearches").values()]
check("one batch request for the whole tree, not a search per item",
      lookups == [[BRONZE_BAR, COPPER_BAR, TIN_BAR, COPPER_ORE, TIN_ORE]] and ev("__stub.searched") is None
      and ev("#__stub.ah.searches") == 0)
check("bind-on-pickup items left out", CUIRASS_ID not in lookups[0])
check("done: button back on", not ev("VendorProfit.BestCrafts.IsScanning()") and ev(SEARCH + ":IsEnabled()"))
check("route updates from the prices Auctionator saved", ev(SECTION + ".toCraft:GetText()") != toCraftBefore)
check("Best Crafts' message untouched", ev("VendorProfit.BestCrafts.Message() == nil"))
run('__stub.ah.auctionatorSaves = false')
run(SEARCH + ':GetScript("OnEnter")(' + SEARCH + ')')
check("tooltip says shift-click lists them in Auctionator", any("Shift-click" in (l.left or "") for l in ev("GameTooltip.lines").values()))

# No answer: says so in chat.
run('__stub.ah.dropBrowse = true; ' + SEARCH + ':Click(); __stub.Advance(16); __stub.ah.dropBrowse = false')
check("no answer: stops, button back on, says so", not ev("VendorProfit.BestCrafts.IsScanning()") and ev(SEARCH + ":IsEnabled()")
      and any("Try Search again" in str(m) for m in ev("__stub.printed or {}").values()))

# Shift-click: Auctionator's own search, listing every item.
run('__stub.shift = true')
run(SEARCH + ':Click()')
names = [t.searchString for t in ev("__stub.searched").values()]
check("shift-click searches Auctionator for every item in the tree, exact names", names == ["Bronze Bar", "Copper Bar", "Tin Bar", "Copper Ore", "Tin Ore"]
      and all(t.isExact for t in ev("__stub.searched").values()))
check("...leaving out bind-on-pickup items", "Rough Bronze Cuirass" not in names)
run('__stub.items["item:2771"].cached = false; __stub.searched = nil')
run(SEARCH + ':Click()')
check("waits for item names to load", ev("__stub.searched") is None)
run('__stub.LoadItem("item:2771")')
check("...then searches", len(list(ev("__stub.searched").values())) == 5)
run('__stub.shift = false')
run('__stub.CloseAH()')
check("search hides when the auction house closes", not ev(SEARCH + ":IsShown()"))
check("no errors from searching", ev("#__stub.errors") == 0)


# --- Buy before scanning: scans, then goes on to buy ----------------------------------
run, ev = shop_client()
run('__stub.SetRecipe(%s)' % CUIRASS)
run('__stub.createCount = 10'); run(QUEUE + ':Click()')
run('''
    __stub.ah.listings[2770] = { { unitPrice = 50, quantity = 10 }, { unitPrice = 55, quantity = 20 }, { unitPrice = 80, quantity = 100 } }
    __stub.ah.listings[3576] = { { unitPrice = 75, quantity = 10 }, { unitPrice = 78, quantity = 30 } }
''')
run('__stub.OpenAH()')
click(run, "buy")
check("Buy before a scan: scans", ev("VendorProfit.Shopper.Status()") == "scanning")
run('__stub.Advance(2)')
check("...then doesn't ask for a quote by itself (the game only gives one for a click): says Buy is ready",
      ev("VendorProfit.Shopper.Status()") == "ready" and ev("#__stub.ah.starts") == 0
      and any("Prices are in. Click Buy for Copper Ore." in l for l in lines(ev)))
click(run, "buy")
check("...one click asks for the quote", list(ev("__stub.ah.starts[1]").values()) == [COPPER_ORE, 24])
run('__stub.Advance(0.5)')
check("...and waits for you to confirm", ev("VendorProfit.Shopper.Status()") == "confirm" and ev("#__stub.ah.confirms") == 0)
run('VendorProfit.Shopper.Cancel()')
run('__stub.CloseAH(); __stub.ah.starts = {}')
# Losing money: the scan stops at Buy anyway.
run('__stub.ah.listings[2770] = { { unitPrice = 5000, quantity = 100 } }')
run('__stub.OpenAH()')
click(run, "buy")
run('__stub.Advance(2)')
check("order loses money: scanned, nothing quoted, Buy anyway offered", ev("VendorProfit.Shopper.Status()") == "ready"
      and ev("#__stub.ah.starts") == 0 and ev(BUY + ".__text") == "Buy anyway")
check("no errors", ev("#__stub.errors") == 0)


# --- Scan: one batch lookup first, then listings only for what's bought ---------------
def batch_client():
    run, ev = shop_client()
    run('__stub.SetRecipe(%s)' % CUIRASS)
    run('__stub.createCount = 10'); run(QUEUE + ':Click()')
    run('''
        __stub.ah.listings[2770] = { { unitPrice = 50, quantity = 10 }, { unitPrice = 55, quantity = 20 }, { unitPrice = 80, quantity = 100 } }
        __stub.ah.listings[3576] = { { unitPrice = 75, quantity = 10 }, { unitPrice = 78, quantity = 30 } }
        __stub.auctionPrices[2841] = 10 -- Auctionator remembers cheap bronze bars, but none are listed now
    ''')
    run('__stub.OpenAH()')
    return run, ev
run, ev = batch_client()
click(run, "scan")
check("scan starts with a batch lookup of the whole order", ev("VendorProfit.Shopper.IsLookingUp()")
      and ev(BUY + ".tooltip") == "Looking up prices for the whole order...")
run('__stub.Advance(3)')
lookups = [sorted(x.values()) for x in ev("__stub.ah.itemKeySearches").values()]
check("one batch request with every item in the order's tree", lookups == [sorted([CUIRASS_ID, BRONZE_BAR, COPPER_BAR, TIN_BAR, COPPER_ORE, TIN_ORE])])
check("then listings only for what's bought: nothing searched for the unlisted bronze bars",
      list(ev("__stub.ah.searches").values()) == [COPPER_ORE, TIN_BAR] and ev("VendorProfit.Shopper.Status()") == "ready")
check("bronze bars crafted, not bought at Auctionator's stale price", ev("VendorProfit.Shopper.Summary().plan.buy[2841]") is None)
check("purchases still priced from the listings", ev(BUY + ".tooltip") == "Buy 24 Copper Ore for |cffffffff12s 70c|r")
check("Best Crafts' message untouched", ev("VendorProfit.BestCrafts.Message() == nil"))

# The batch lookup gets no answer: the scan goes on without it.
run, ev = batch_client()
run('__stub.ah.dropBrowse = true')
click(run, "scan"); run('__stub.Advance(16)')
run('__stub.ah.dropBrowse = false; __stub.Advance(3)')
check("batch lookup unanswered: listings scanned anyway", ev("VendorProfit.Shopper.Status()") == "ready"
      and COPPER_ORE in list(ev("__stub.ah.searches").values()) and ev(BUY + ".tooltip").startswith("Buy 24 Copper Ore"))

# Best Crafts busy scanning: no batch lookup, same as before.
run, ev = batch_client()
run('__stub.ah.dropBrowse = true; VendorProfit.BestCrafts.Scan(VendorProfit.Recipes.OpenProfession())')
click(run, "scan")
check("Best Crafts busy: straight to the listings", not ev("VendorProfit.Shopper.IsLookingUp()"))
run('__stub.Advance(3)')
check("...and done", ev("VendorProfit.Shopper.Status()") == "ready" and ev(BUY + ".tooltip").startswith("Buy 24 Copper Ore"))
run('__stub.CloseAH()')
check("no errors", ev("#__stub.errors") == 0)

# Queued after a scan: Buy scans the new items, not "Nothing to buy".
run, ev = batch_client()
click(run, "scan"); run('__stub.Advance(3)')
run('''
    __stub.items["item:9901"] = { name = "Test Stew", cached = true, sellPrice = 500 }
    __stub.items["item:9902"] = { name = "Test Meat", cached = true }
    __stub.auctionPrices[9902] = 10
    __stub.ah.listings[9902] = { { unitPrice = 10, quantity = 50 } }
    __stub.ah.searches = {}
    VendorProfit.Order.AddRecipe({ itemID = 9901, recipeID = 9900, profession = "Cooking", count = 1,
        reagents = { { items = { 9902 }, quantity = 1 } }, sellPrice = 500 }, 2)
''')
# Everything from the first order already bought (it's in the bags).
run('__stub.bags[2770] = 24; __stub.bags[3576] = 29; __stub.Fire("BAG_UPDATE_DELAYED")')
check("queued after the scan: Buy offers to scan the new items, not 'Nothing to buy'",
      ev(BUY + ":IsEnabled()") and ev(BUY + ".tooltip") == "Scans prices for what was queued since the last scan. Then click Buy for each purchase.")
click(run, "buy"); run('__stub.Advance(2)')
check("...scans just those, then Buy is ready", list(ev("__stub.ah.searches").values()) == [9902]
      and ev("VendorProfit.Shopper.Status()") == "ready" and ev(BUY + ":IsEnabled()") and ev("#__stub.ah.starts") == 0)
run('__stub.CloseAH()')

# Another addon's browse replaces our batch lookup: sent again, not waited out.
run, ev = batch_client()
run('__stub.ah.dropBrowse = true')
click(run, "scan"); run('__stub.Advance(0.3)')
check("batch lookup sent", ev("#__stub.ah.itemKeySearches") == 1)
run('__stub.ah.dropBrowse = false; __stub.ah.browseResults = { { itemKey = { itemID = 99999 }, minPrice = 1, totalQuantity = 1 } }; __stub.Fire("AUCTION_HOUSE_BROWSE_RESULTS_UPDATED")')
run('__stub.Advance(1.5)')
check("another addon's browse replaced ours: sent again a second later, not after the 15 second timeout",
      ev("#__stub.ah.itemKeySearches") == 2 and not ev("VendorProfit.Shopper.IsLookingUp()"))
run('__stub.Advance(2)')
check("...and the scan finishes", ev("VendorProfit.Shopper.Status()") == "ready" and ev(BUY + ".tooltip").startswith("Buy 24 Copper Ore"))

# The game drops a search: sent again at once, not after the 10 second timeout.
run, ev = batch_client()
run('__stub.ah.dropSearches = 1')
click(run, "scan"); run('__stub.Advance(0.5)')
check("first listing search sent (and dropped)", list(ev("__stub.ah.searches").values()) == [COPPER_ORE])
run('__stub.Fire("AUCTION_HOUSE_THROTTLED_MESSAGE_DROPPED"); __stub.Advance(2)')
check("dropped search: sent again straight away, scan done in seconds",
      list(ev("__stub.ah.searches").values())[:2] == [COPPER_ORE, COPPER_ORE] and ev("VendorProfit.Shopper.Status()") == "ready")

# The server's search limit: 100 a minute, from every addon. Searches wait for room.
run, ev = batch_client()
run('for i = 1, 100 do C_AuctionHouse.SendSearchQuery(C_AuctionHouse.MakeItemKey(99000 + i), {}, false) end; __stub.Advance(1); __stub.ah.searches = {}')
click(run, "scan"); run('__stub.Advance(3)')
check("100 searches this minute already (anyone's): the scan waits for room, and says why",
      ev("#__stub.ah.searches") == 0 and ev("VendorProfit.Shopper.WaitingForLimit()")
      and "100 searches a minute" in ev(BUY + ".tooltip"))
run('__stub.Advance(60)')
check("...then carries on", ev("VendorProfit.Shopper.Status()") == "ready" and not ev("VendorProfit.Shopper.WaitingForLimit()"))

# Quotes are only ever asked for in a click. While the game is busy (it would drop the
# request), Buy and Confirm are held, so a click always counts.
run('__stub.ah.ready = false; __stub.ah.starts = {}; VendorProfit.Panel.Refresh()')
check("game busy: Buy held, saying why", not ev(BUY + ":IsEnabled()") and ev(BUY + ".tooltip") == "Waiting a moment for the auction house to be ready...")
click(run, "buy")
check("...a click does nothing", ev("#__stub.ah.starts") == 0 and ev("VendorProfit.Shopper.Status()") == "ready")
run('__stub.ah.ready = true; __stub.Advance(0.3)')
check("ready again: Buy back on by itself", ev(BUY + ":IsEnabled()") and ev(BUY + ".tooltip").startswith("Buy "))
click(run, "buy"); run('__stub.Advance(0.5)')
check("...and clicking it gets the quote", ev("#__stub.ah.starts") == 1 and ev("VendorProfit.Shopper.Status()") == "confirm")
run('__stub.ah.ready = false; VendorProfit.Panel.Refresh()')
check("Confirm held too while busy", not ev(BUY + ":IsEnabled()"))
run('__stub.ah.ready = true; __stub.Advance(0.3); VendorProfit.Shopper.Cancel()')
# The quote request dropped anyway: said at once, Buy offered again.
run('__stub.ah.dropQuotes = 1; __stub.ah.starts = {}'); click(run, "buy")
run('__stub.Advance(0.2); __stub.Fire("AUCTION_HOUSE_THROTTLED_MESSAGE_DROPPED")')
check("quote dropped: says so straight away, not after the timeout; not asked again by itself",
      ev("VendorProfit.Shopper.Status()") == "ready" and ev("#__stub.ah.starts") == 1
      and any("was busy and didn't price Copper Ore" in l for l in lines(ev)))
click(run, "buy"); run('__stub.Advance(0.5)')
check("...clicking Buy again works", ev("VendorProfit.Shopper.Status()") == "confirm")
run('VendorProfit.Shopper.Cancel()')
# Someone else's dropped request, well after ours: our quote is left alone.
run('__stub.ah.noQuoteReply = true'); click(run, "buy"); run('__stub.Advance(2); __stub.Fire("AUCTION_HOUSE_THROTTLED_MESSAGE_DROPPED")')
check("a drop long after asking isn't ours: still waiting for the quote", ev("VendorProfit.Shopper.Status()") == "quoting")
run('__stub.Advance(9)')
check("no quote at all: says so after the timeout", ev("VendorProfit.Shopper.Status()") == "ready"
      and any("Click Buy to try again" in l for l in lines(ev)))
run('__stub.ah.noQuoteReply = false; __stub.CloseAH()')

# The game blocking an action: says which, once.
run('__stub.Fire("ADDON_ACTION_BLOCKED", "VendorProfit", "C_AuctionHouse.StartCommoditiesPurchase()")')
run('__stub.Fire("ADDON_ACTION_BLOCKED", "VendorProfit", "C_AuctionHouse.StartCommoditiesPurchase()")')
blocked_lines = [p for p in ev("__stub.printed").values() if "the game blocked" in p]
check("a blocked action is named in chat, once", len(blocked_lines) == 1
      and "C_AuctionHouse.StartCommoditiesPurchase()" in blocked_lines[0] and "VendorProfit" in blocked_lines[0])
check("no errors recovering", ev("#__stub.errors") == 0)


# --- Profit history ---------------------------------------------------------------------
# Test Ring: one Copper Bar makes one, which sells to a vendor for 2s.
RING2 = """{ recipeID = 9201, itemLink = "item:2903", quantityMin = 1, reagents = { { itemID = 2840, quantity = 1 } } }"""
def history_client():
    run, ev = shop_client()
    run('__stub.items["item:2903"] = { name = "Test Ring", cached = true, sellPrice = 200 }')
    run('__stub.items["item:2840"].name = "Copper Bar"')
    run('__stub.bags[2840] = 0; __stub.bank[2840] = 0')
    run('__stub.OpenProfession(164, "Blacksmithing", { %s, %s }); __stub.Advance(1)' % (CUIRASS, RING2))
    return run, ev
craft = lambda run: run('__stub.Fire("UNIT_SPELLCAST_SUCCEEDED", "player", "cast", 9201)')
H = "VendorProfit.History"
run, ev = history_client()
run('VendorProfit.Panel.Show("history")')
check("history tab: empty to start, saying what it tracks", ev("VendorProfit.Panel.ActiveTab()") == "history"
      and ev("VendorProfit.HistoryPanel._test.Frame().empty:IsShown()") and ev("VendorProfitPanel.tabs.history.label") == "Profit History")

# Day 1: buy a Copper Bar at auction for 1s (taken from its mail), craft, sell to a vendor for 2s.
run('__stub.invoiceMails = { { itemID = 2840, n = 1, subject = "Auction won: Copper Bar", invoice = { type = "buyer", itemName = "Copper Bar", bid = 100, count = 1 } } }')
run('__stub.Fire("MAIL_INBOX_UPDATE"); TakeInboxItem(1); __stub.Advance(0.2)')
check("auction purchase recorded at what you paid, from its mail", ev(H + "._test.Recorded(2840)") == 1
      and ev("VendorProfit.History._test.Stock(2840)[1].cost") == 100)
run('TakeInboxItem(1); __stub.Advance(0.2)')
check("taking the same mail twice records it once", ev(H + "._test.Recorded(2840)") == 1)
craft(run)
check("craft: the bar's cost goes into the ring", ev(H + "._test.Recorded(2840)") == 0 and ev(H + "._test.Recorded(2903)") == 1
      and ev("VendorProfit.History._test.Stock(2903)[1].cost") == 100)
run('__stub.bags[2903] = 1; __stub.OpenMerchant({})')
run('__stub.SellItem(2903, 1)')
sales = lambda: [dict(sale.items()) for sale in ev(H + "._test.Sales()").values()]
check("vendor sale recorded from the buyback list: cost 1s, sold 2s", [(x["n"], x["how"], x["cost"], x["sold"], x["bought"]) for x in sales()]
      == [(1, "vendor", 100, 200, 100)])

# Day 2: the bar costs 1s 50c from a vendor; the ring sells at auction for 1s 90c less a 10c cut.
run('__stub.CloseMerchant(); __stub.OpenMerchant({ { itemID = 2840, price = 150 } })')
run('BuyMerchantItem(1, 1)')
check("vendor purchase recorded at what you paid", ev(H + "._test.Recorded(2840)") == 1 and ev("VendorProfit.History._test.Stock(2840)[1].cost") == 150)
run('__stub.CloseMerchant()')
craft(run)
run('__stub.invoiceMails = { { money = 180, subject = "Auction successful: Test Ring", invoice = { type = "seller", itemName = "Test Ring", bid = 190, consignment = 10, count = 1 } } }')
run('__stub.Fire("MAIL_INBOX_UPDATE"); TakeInboxMoney(1); __stub.Advance(0.2)')
check("auction sale recorded when its money is taken: 1s 90c less the 10c cut, against the 1s 50c it cost",
      [(x["how"], x["cost"], x["sold"]) for x in sales()] == [("auction", 150, 180), ("vendor", 100, 200)])

# A craft from your own bars: valued at market (Auctionator: 1s 20c), none of it bought.
run('__stub.auctionPrices[2840] = 120')
craft(run)
market = ev("VendorProfit.Route.UnitCost(2840)")
check("own reagents at market value (the cheapest way to get one now)", market > 0
      and ev("VendorProfit.History._test.Stock(2903)[1].cost") == market and ev("VendorProfit.History._test.Stock(2903)[1].bought") == 0)

# Selling and buying back: undone.
run('__stub.bags[2903] = 1; __stub.OpenMerchant({})')
run('__stub.SellItem(2903, 1)')
check("sold again", len(sales()) == 3)
run('BuybackItem(#__stub.buyback); __stub.Advance(0.1)')
check("bought back: that sale is gone, its cost back on the ring", len(sales()) == 2 and ev(H + "._test.Recorded(2903)") == 1)
check("...and gone from the item's totals", ev(H + ".ItemTotals()[2903].sales") == 2 and ev(H + ".ItemTotals()[2903].n") == 2)
run('__stub.SellItem(2903, 1)')
check("sold once more after the buyback: one new sale", len(sales()) == 3 and sales()[0]["cost"] == round(market))
run('__stub.bags[2903] = 1; __stub.SellItem(2903, 1)')
check("selling one with no recorded cost (made before tracking): left out", len(sales()) == 3)
run('__stub.CloseMerchant()')

# The tab: newest first, totals, a breakdown on hover.
run('VendorProfit.Panel.Show("history")')
check("opens on Sales, its button lit", ev("VendorProfit.HistoryPanel._test.View()") == "sales"
      and ev("VendorProfit.HistoryPanel._test.Frame().views.sales.__lit")
      and ev("VendorProfit.HistoryPanel._test.Frame().views.items.__text") == "Best Sellers")
rows = list(ev("VendorProfit.HistoryPanel._test.Lines()").values())
check("listed newest first: date (mm/dd), item, cost, sold for, profit; no Sold to column", len(rows) == 3
      and rows[1].endswith("|cffffffff1s 50c|r | |cffffffff1s 80c|r | |cffffffff30c|r")
      and rows[2].endswith("|cffffffff1s|r | |cffffffff2s|r | |cffffffff1s|r")
      and rows[0].split(" | ")[0] == ev('date("%m/%d", time())') and len(rows[0].split(" | ")) == 5)
total = ev('VendorProfit.FormatMoney(%d)' % (100 + 30 + 200 - round(market)))
check("totals: all of it and the last 7 days", ev("VendorProfit.HistoryPanel._test.Frame().total:GetText()")
      == "Profit: %s from 3 sales. Last 7 days: %s." % (total, total))
run('local r = VendorProfit.HistoryPanel._test.Row(2); r.hit.__left = 10; r.date.__left = 10; r.item.__left = 50; '
    'r.cost.__left = 340; r.sold.__left = 400; r.profit.__left = 460; __stub.cursorX = 350')
run('VendorProfit.HistoryPanel._test.Row(2).hit:GetScript("OnEnter")()')
tip = [(l.left, l.right) for l in ev("GameTooltip.lines").values()]
check("hover: how it sold, now in the tooltip", ("Sold at auction for (after the cut)", "|cffffffff1s 80c|r") in tip)
check("...above the row, from the top right of the column under the cursor", tooltip_at("VendorProfit.HistoryPanel._test.Row(2).hit", "VendorProfit.HistoryPanel._test.Row(2).cost"))
run('VendorProfit.HistoryPanel._test.Row(1).hit:GetScript("OnEnter")()')
tip = [(l.left, l.right) for l in ev("GameTooltip.lines").values()]
check("hover: what was bought and what was your own items at market value", ("Bought", "|cffffffff0c|r") in tip
      and ("Your own items, at market value", ev('VendorProfit.FormatMoney(%d)' % round(market))) in tip)
run('local r = VendorProfit.HistoryPanel._test.Row(1); r.hit.__left = 10; r.date.__left = 10; r.item.__left = 50; '
    'r.cost.__left = 340; r.sold.__left = 400; r.profit.__left = 460; __stub.cursorX = 90; r.hit:GetScript("OnUpdate")(r.hit)')
check("...moving along as the cursor crosses into another column", tooltip_at("VendorProfit.HistoryPanel._test.Row(1).hit", "VendorProfit.HistoryPanel._test.Row(1).item"))
run('GameTooltip:Hide(); VendorProfit.HistoryPanel._test.Row(1).hit:GetScript("OnUpdate")(VendorProfit.HistoryPanel._test.Row(1).hit)')
check("...and stops following once the tooltip's gone", ev('VendorProfit.HistoryPanel._test.Row(1).hit:GetScript("OnUpdate")') is None)
check("the sales in a scroll box filling the page (15 rows, as tall as Best Crafts'), no scroll bar with so few",
      ev("VendorProfit.HistoryPanel._test.Frame().scroll.back:IsShown()")
      and ev("VendorProfit.HistoryPanel._test.Frame().scroll.back.__color[4]") == 0.35
      and ev("VendorProfit.HistoryPanel._test.Frame().scroll:GetHeight()") == 15 * 22
      and ev("VendorProfit.HistoryPanel._test.Frame().list:GetHeight()") < 15 * 22
      and not ev("VendorProfit.HistoryPanel._test.Frame().scroll.ScrollBar:IsShown()"))
check("Sales columns never touch: values and headings a gap apart, inside the list",
      columns_apart("VendorProfit.HistoryPanel._test.Frame()", ["VendorProfit.HistoryPanel._test.Row(1)." + k for k in ["date", "item", "cost", "sold", "profit"]])
      and columns_apart("VendorProfit.HistoryPanel._test.Frame()", ["VendorProfit.HistoryPanel._test.Frame().headings[%d]" % i for i in range(1, 6)]))
# Every table follows Best Crafts': sortable headings, its row height, rows
# lit under the mouse.
SH = "VendorProfit.HistoryPanel._test.Frame().headings"
def sales_rows():
    return [ev("VendorProfit.HistoryPanel._test.Row(%d).sale" % i) for i in range(1, 9) if ev("VendorProfit.HistoryPanel._test.Row(%d) and VendorProfit.HistoryPanel._test.Row(%d).sale ~= nil" % (i, i))]
check("Sales sorted newest first to start, its Date heading in white with the arrow",
      ev("VendorProfit.HistoryPanel._test.SalesSort().key") == "date" and "Arrow-Down" in ev(SH + "[1].text:GetText()")
      and [r.time for r in sales_rows()] == sorted([r.time for r in sales_rows()], reverse=True))
run(SH + "[5]:Click()")
profits = [r.sold - r.cost for r in sales_rows()]
check("click Profit: the most profit first, saved per character", len(profits) >= 2 and profits == sorted(profits, reverse=True)
      and ev("VendorProfitCharDB.historySalesSort.key") == "profit" and "Arrow-Down" in ev(SH + "[5].text:GetText()")
      and "Arrow" not in ev(SH + "[1].text:GetText()"))
run(SH + "[5]:Click()")
check("...again: the least first", [r.sold - r.cost for r in sales_rows()] == sorted(profits))
run(SH + "[1]:Click()")
check("...Date: newest first again", ev("VendorProfit.HistoryPanel._test.SalesSort().ascending") is False
      and [r.time for r in sales_rows()] == sorted([r.time for r in sales_rows()], reverse=True))
run("VendorProfit.HistoryPanel._test.Row(1).hit:GetScript('OnLeave')()")
check("rows as tall as Best Crafts' (22), not lit with the mouse off, the quest log's highlight",
      ev("VendorProfit.HistoryPanel._test.Row(1).hit:GetHeight()") == 22
      and not ev("VendorProfit.HistoryPanel._test.Row(1).highlight:IsShown()")
      and "QuestTitleHighlight" in ev("VendorProfit.HistoryPanel._test.Row(1).highlight.__texture"))
run("VendorProfit.HistoryPanel._test.Row(1).hit:GetScript('OnEnter')()")
check("...lit", ev("VendorProfit.HistoryPanel._test.Row(1).highlight:IsShown()"))
run("VendorProfit.HistoryPanel._test.Row(1).hit:GetScript('OnLeave')()")
check("...and not once the mouse leaves", not ev("VendorProfit.HistoryPanel._test.Row(1).highlight:IsShown()"))
# Columns fit what's listed: a big sale widens them, and they narrow again
# when it's gone.
R1 = "VendorProfit.HistoryPanel._test.Row(1)"
narrow = ev(R1 + ".profit:GetWidth()"), ev("VendorProfitPanel:GetWidth()")
run('table.insert(VendorProfit.History._test.SalesList(), { item = 2903, n = 1, cost = 100, sold = 123456789, time = time(), how = "auction" }); '
    'VendorProfit.Panel.Refresh()')
check("a big sale widens its columns to fit, taking room from the item names",
      ev(R1 + ".profit:GetWidth()") > narrow[0] and ev("VendorProfitPanel:GetWidth()") == narrow[1]
      and "12345g" in ev(R1 + ".profit:GetText()")
      and columns_apart("VendorProfit.HistoryPanel._test.Frame()", [R1 + "." + k for k in ["date", "item", "cost", "sold", "profit"]])
      and columns_apart("VendorProfit.HistoryPanel._test.Frame()", ["VendorProfit.HistoryPanel._test.Frame().headings[%d]" % i for i in range(1, 6)]))
check("...sized as the same coins and digits, all nines, so it doesn't change at every new number",
      ev(R1 + ".profit:GetWidth()") == ev("__stub.TextWidth(VendorProfit.FormatMoney(999999999))"))
run('table.remove(VendorProfit.History._test.SalesList()); VendorProfit.Panel.Refresh()')
check("...and narrow again once it's gone", (ev(R1 + ".profit:GetWidth()"), ev("VendorProfitPanel:GetWidth()")) == narrow)
run('table.insert(VendorProfit.History._test.SalesList(), { item = 2903, n = 1, cost = 10000000000000, sold = 5000000000000, time = time(), how = "auction" }); '
    'VendorProfit.Panel.Refresh()')
check("no room left for the item names' minimum: the window widens instead",
      ev("VendorProfitPanel:GetWidth()") > narrow[1] and ev(R1 + ".item:GetWidth()") == ev("VendorProfit.Columns.FILL_MIN")
      and ev("VendorProfitPanel:GetWidth()") == ev("VendorProfit.HistoryPanel._test.Frame().list:GetWidth()") + 2 * 16 + 34
      and columns_apart("VendorProfit.HistoryPanel._test.Frame()", [R1 + "." + k for k in ["date", "item", "cost", "sold", "profit"]]))
run('table.remove(VendorProfit.History._test.SalesList()); VendorProfit.Panel.Refresh()')
check("...and back once it's gone", ev("VendorProfitPanel:GetWidth()") == narrow[1])

# Best Sellers: the three ring sales in one row.
HF = "VendorProfit.HistoryPanel._test.Frame()"
run(HF + ".views.items:Click()")
sellers = list(ev("VendorProfit.HistoryPanel._test.Lines()").values())
ring_profit = 100 + 30 + 200 - round(market)
# ROI: each sale's own return on its cost, averaged per unit (Avg ROI), and
# all the profit over all the cost (ROI).
ring_sales = [(s.n, s.cost, s.sold) for s in ev("VendorProfit.History._test.Sales()").values()]
avg_roi = sum((sold - cost) / cost * n for n, cost, sold in ring_sales) / sum(n for n, _, _ in ring_sales)
all_roi = sum(sold - cost for _, cost, sold in ring_sales) / sum(cost for _, cost, _ in ring_sales)
pct = lambda r: "%d%%" % int(r * 100 + 0.5)
check("Best Sellers: one row per item: units sold, average profit each, total, average ROI, ROI",
      ev("VendorProfit.HistoryPanel._test.View()") == "items" and len(sellers) == 1
      and sellers[0] == "|Ticon2903:0|t Test Ring | 3 | %s | %s | %s | %s" % (ev('VendorProfit.FormatMoney(%s)' % (ring_profit / 3)),
          ev('VendorProfit.FormatMoney(%d)' % ring_profit), pct(avg_roi), pct(all_roi))
      and avg_roi != all_roi
      and ev(HF + ".views.items.__lit") and not ev(HF + ".views.sales.__lit"))
check("...sorted by total profit by default, its heading marked", ev("VendorProfit.HistoryPanel._test.Sort().key") == "profit"
      and "Arrow-Down" in ev(HF + ".sellerHeadings.profit.text:GetText()") and not ev(HF + ".headings[1]:IsShown()"))
seller_keys = ["name", "n", "average", "profit", "averageRoi", "roi"]
check("Best Sellers columns never touch: values and headings a gap apart, inside the list",
      columns_apart(HF, ["VendorProfit.HistoryPanel._test.SellerRow(1)." + k for k in ["item"] + seller_keys[1:]])
      and columns_apart(HF, [HF + ".sellerHeadings." + k for k in seller_keys]))
check("...headings fit with their sort arrows", sorted_headings_fit([HF + ".sellerHeadings." + k for k in seller_keys]))
check("...the window fits the view's columns",
      ev(HF + ".list:GetWidth()") + 2 * 16 + 34 == ev("VendorProfitPanel:GetWidth()"))
run('VendorProfit.HistoryPanel._test.SellerRow(1).hit:GetScript("OnEnter")()')
tip = [(l.left, l.right) for l in ev("GameTooltip.lines").values()]
check("hover: how many in how many sales, the averages, vendor and auction counts, when it last sold",
      tip[1][0] == "3 sold in 3 sales" and ("Sold to vendors", "2") in tip and ("Sold at auction", "1") in tip
      and any(t[0] == "Average cost" for t in tip) and tip[-1][0].startswith("Last sold "))
run("GameTooltip:Hide()")
check("ROI headings, sortable", ev(HF + ".sellerHeadings.averageRoi.label") == "Avg ROI" and ev(HF + ".sellerHeadings.roi.label") == "ROI")
run(HF + ".sellerHeadings.averageRoi:Click()")
check("...by Avg ROI, highest first", ev("VendorProfit.HistoryPanel._test.Sort().key") == "averageRoi"
      and not ev("VendorProfit.HistoryPanel._test.Sort().ascending") and "Arrow-Down" in ev(HF + ".sellerHeadings.averageRoi.text:GetText()"))
run("VendorProfitCharDB.bestSellersSort = nil")
# Saved before the average ROI was kept: worked out from the sales list.
run('VendorProfitCharDB.history.roiTotals = nil; for _, i in pairs(VendorProfitCharDB.history.items) do i.roiSum, i.roiUnits = nil, nil end')
check("average ROI missing from the save: worked out from the sales list",
      abs(ev("VendorProfit.History.ItemTotals()[2903].roiSum") - avg_roi * 3) < 1e-9
      and ev("VendorProfit.History.ItemTotals()[2903].roiUnits") == 3 and ev("VendorProfitCharDB.history.roiTotals"))
run("VendorProfit.HistoryPanel.Refresh()")
check("...and Best Sellers shows it", list(ev("VendorProfit.HistoryPanel._test.Lines()").values())[0].endswith("| %s | %s" % (pct(avg_roi), pct(all_roi))))
# A second item, to sort and search.
run('local list = VendorProfitCharDB.history.sales; '
    'list[#list + 1] = { item = 2840, n = 5, cost = 500, sold = 1000, bought = 500, how = "auction", time = time() }; '
    'VendorProfitCharDB.history.items = nil; VendorProfit.HistoryPanel.Refresh()')
check("totals missing (saved before they were kept): rebuilt from the sales list",
      ev("VendorProfit.History.ItemTotals()[2840].n") == 5 and ev("VendorProfit.History.ItemTotals()[2903].n") == 3)
names = lambda: [l.split(" | ")[0].split("|t ")[-1] for l in ev("VendorProfit.HistoryPanel._test.Lines()").values()]
check("two items: most profit first", names() == ["Copper Bar", "Test Ring"])
run(HF + ".sellerHeadings.n:Click()")
check("sort by Sold: most first", names() == ["Copper Bar", "Test Ring"] and "Arrow-Down" in ev(HF + ".sellerHeadings.n.text:GetText()"))
run(HF + ".sellerHeadings.n:Click()")
check("again: reversed", names() == ["Test Ring", "Copper Bar"])
run(HF + ".sellerHeadings.name:Click()")
check("Item: A to Z first", names() == ["Copper Bar", "Test Ring"])
run('VendorProfitCharDB.bestSellersSort = nil')
run(HF + '.search:Type("ring")')
check("search filters Best Sellers by name as you type", names() == ["Test Ring"])
run(HF + ".views.sales:Click()")
check("...and Sales too, any case", len(list(ev("VendorProfit.HistoryPanel._test.Lines()").values())) == 3
      and all("Test Ring" in l for l in ev("VendorProfit.HistoryPanel._test.Lines()").values()))
run(HF + '.search:Type("zzz")')
check("nothing matching: says so", ev(HF + ".empty:IsShown()") and ev(HF + ".empty:GetText()") == "No sales match your search.")
run(HF + '.search:Type("")')
check("cleared: everything again", len(list(ev("VendorProfit.HistoryPanel._test.Lines()").values())) == 4)

# Range: narrows both views to recent sales. All time on Best Sellers is every sale ever.
run('VendorProfitCharDB.bestSellersSort = nil')
run(HF + ".views.items:Click()")
check("Range starts on All time", ev("VendorProfit.HistoryPanel._test.Range()") == "all" and ev(HF + ".range.__text") == "All time")
run(HF + ".range:Click()")
menu = list(ev("__stub.Menu()").values())
check("Range menu: all time, days, then sales, under the button", [m.text for m in menu] == ["All time", "Last 7 days", "Last 30 days",
      "Last 90 days", "Last 50 sales", "Last 100 sales", "Last 250 sales"] and menu[0].checked()
      and ev("__stub.menu.__point[1]") == "TOPLEFT" and ev("__stub.menu.__point[3]") == "BOTTOMLEFT")
run('local items = __stub.Menu(); for _, m in ipairs(items) do if m.text == "Last 50 sales" then m.toggle() end end')
check("picked: saved, and the button says so", ev("VendorProfitCharDB.historyRange") == "s50" and ev(HF + ".range.__text") == "Last 50 sales")
# Old sales: ten days ago, outside 7 days.
run('for _, sale in ipairs(VendorProfit.History._test.SalesList()) do if sale.item == 2903 then sale.time = time() - 10 * 24 * 60 * 60 end end')
run('VendorProfit.HistoryPanel.SetRange("d7")')
check("last 7 days: only what sold in them", names() == ["Copper Bar"])
run(HF + ".views.sales:Click()")
check("...in Sales too", len(list(ev("VendorProfit.HistoryPanel._test.Lines()").values())) == 1)
run('VendorProfit.HistoryPanel.SetRange("d30")')
check("last 30 days: both again", len(list(ev("VendorProfit.HistoryPanel._test.Lines()").values())) == 4)
run('VendorProfit.HistoryPanel.SetRange("s50"); ' + HF + '.search:Type("zzz")')
check("nothing found by search: says it's the search", ev(HF + ".empty:GetText()") == "No sales match your search.")
run(HF + '.search:Type(""); for _, sale in ipairs(VendorProfit.History._test.SalesList()) do sale.time = time() - 100 * 24 * 60 * 60 end; VendorProfit.HistoryPanel.SetRange("d90")')
check("nothing in the range: says so", ev(HF + ".empty:IsShown()") and ev(HF + ".empty:GetText()") == "No sales in this range.")
run('VendorProfit.HistoryPanel.SetRange("all")')

# The list keeps the newest sales; the totals keep every one.
run('VendorProfit.History.MAX_SALES = 3; VendorProfit.History.Bought(2840, 4, 400, "vendor")')
run('for i = 1, 4 do VendorProfit.History.Sold(2840, 1, 300, "auction") end')
check("over the cap: the oldest sales drop off the list", len(list(ev("VendorProfit.History._test.Sales()").values())) == 3)
check("...but every one stays in the item's totals", ev("VendorProfit.History.ItemTotals()[2840].n") == 9
      and ev("VendorProfit.History.ItemTotals()[2840].sales") == 5)
total_profit, total_count = ev("VendorProfit.History.Total()")
check("...and in the total at the top", total_count == 8)
run(HF + ".views.items:Click()")
check("Best Sellers over All time: every copper bar sold", any(l.split(" | ")[1] == "9" for l in ev("VendorProfit.HistoryPanel._test.Lines()").values()))
run('VendorProfit.HistoryPanel.SetRange("s50")')
check("...over a range: only the list's", [l.split(" | ")[1] for l in ev("VendorProfit.HistoryPanel._test.Lines()").values()] == ["3"])
run('VendorProfit.HistoryPanel.SetRange("all"); VendorProfit.History.MAX_SALES = 10000')
run('table.remove(VendorProfit.History._test.PurchaseList())')  # the copper bars bought for this

# Thousands of sales: only the rows that fit are built, refilled as the list scrolls.
run('''
    __stub.savedSales = VendorProfit.History._test.SalesList()
    local list = {}
    for i = 1, 10000 do
        list[i] = { item = 2840, n = 1, cost = 100, sold = 100 + i, bought = 100, how = "vendor", time = time() - (10000 - i) }
    end
    VendorProfit.History._test.SetSales(list)
    VendorProfit.HistoryPanel.SetRange("all")
''')
run(HF + ".views.sales:Click()")
check("10,000 sales: only the rows that fit on screen are built", ev("VendorProfit.HistoryPanel._test.Row(16) ~= nil")
      and ev("VendorProfit.HistoryPanel._test.Row(17) == nil") and len(list(ev("VendorProfit.HistoryPanel._test.Lines()").values())) == 16)
check("...newest first", ev("VendorProfit.HistoryPanel._test.Row(1).sale.sold") == 100 + 10000)
check("...the box at its 15 rows, with its scroll bar", ev(HF + ".scroll:GetHeight()") == 15 * 22
      and ev(HF + ".scroll.ScrollBar:IsShown()"))
run('local scroll = ' + HF + '.scroll; scroll:SetVerticalScroll(5000 * 22); scroll:GetScript("OnVerticalScroll")(scroll, 5000 * 22)')
check("scrolled half way: the rows show the 5,001st newest sale on", ev("VendorProfit.HistoryPanel._test.Row(1).sale.sold") == 100 + 5000
      and ev("VendorProfit.HistoryPanel._test.Row(17) == nil"))
run(HF + '.search:Type("zzz")')
check("searching back to the top, nothing matching: the box kept, empty, saying why inside it",
      ev(HF + ".scroll:GetVerticalScroll()") == 0 and ev(HF + ".empty:IsShown()") and ev(HF + ".scroll.back:IsShown()")
      and ev(HF + ".empty.__point[4]") == 16 + 6)
run(HF + '.search:Type("")')
run('VendorProfit.History._test.SetSales(__stub.savedSales); VendorProfit.HistoryPanel.Refresh()')

# Sales past the cap are added up per item per day: date ranges still reach them.
run('VendorProfit.History.MAX_SALES = 5; VendorProfit.History.Bought(2840, 8, 800, "vendor")')
run('for i = 1, 8 do VendorProfit.History.Sold(2840, 1, 300, "auction") end')
check("past the cap: the oldest sales added up by day", len(list(ev("VendorProfit.History._test.Sales()").values())) == 5
      and ev("(function() local n = 0; for _, items in pairs(VendorProfit.History._test.Daily()) do if items[2840] then n = n + items[2840].n end end; return n end)()") >= 3)
run('VendorProfit.HistoryPanel.SetRange("d7"); ' + HF + '.views.items:Click()')
bars = [l for l in ev("VendorProfit.HistoryPanel._test.Lines()").values() if "Copper Bar" in l]
recent = ev('''(function()
    local since, n = time() - 7 * 24 * 60 * 60, 0
    for _, sale in ipairs(VendorProfit.History._test.SalesList()) do if sale.item == 2840 and sale.time >= since then n = n + sale.n end end
    for day, items in pairs(VendorProfit.History._test.Daily()) do
        if day >= math.floor(since / VendorProfit.History.DAY) and items[2840] then n = n + items[2840].n end
    end
    return n end)()''')
check("Best Sellers over the last 7 days counts the added-up sales too", len(bars) == 1 and int(bars[0].split(" | ")[1]) == recent and recent >= 8)
week_profit, week_count = ev("VendorProfit.History.Total(time() - 7 * 24 * 60 * 60)")
check("...and so does the last 7 days total", week_count >= 8)
run('VendorProfit.HistoryPanel.SetRange("s50")')
bars = [l for l in ev("VendorProfit.HistoryPanel._test.Lines()").values() if "Copper Bar" in l]
check("a last-so-many-sales range only has the sales on the list", bars[0].split(" | ")[1] == "5")
run('VendorProfit.HistoryPanel.SetRange("all"); VendorProfit.History.MAX_SALES = 10000; table.remove(VendorProfit.History._test.PurchaseList())')
run(HF + ".views.sales:Click()")
check("window wider for the history's columns", ev("VendorProfitPanel:GetWidth()") == 540)
run('SlashCmdList.VENDORPROFIT("history")')
check("/vprofit history toggles it", not ev("VendorProfit.Panel.IsShown()"))

# Bought reagents that go some other way (mailed to an alt) stop counting, once things settle.
run('__stub.CloseMerchant(); __stub.OpenMerchant({ { itemID = 2840, price = 150 } }); BuyMerchantItem(1, 2); __stub.CloseMerchant()')
run('__stub.bags[2840] = 0; __stub.Advance(7); __stub.Fire("BAG_UPDATE_DELAYED"); __stub.Advance(7)')
check("reagents you no longer have stop counting", ev(H + "._test.Recorded(2840)") == 0)
craft(run)
run('__stub.bags[2903] = 0; __stub.Advance(7); __stub.Fire("BAG_UPDATE_DELAYED"); __stub.Advance(7)')
check("crafted items nowhere to be seen go missing (not stock, kept aside)", ev(H + "._test.Recorded(2903)") == 0
      and ev(H + "._test.Missing(2903)") == 1)
run('__stub.Fire("UNIT_SPELLCAST_SUCCEEDED", "player", "cast", 12345)')
check("other spells aren't crafts", ev(H + "._test.Recorded(2903)") == 0)
settle = '__stub.Advance(7); __stub.Fire("BAG_UPDATE_DELAYED"); __stub.Advance(7)'
ring_cost = ev("VendorProfit.History._test.MissingLots(2903)[1].cost")
run('__stub.ah.owned = { { itemID = 2903, quantity = 1 } }; __stub.Fire("OWNED_AUCTIONS_UPDATED"); ' + settle)
check("...up for auction (the list just didn't show it yet): back in stock", ev(H + "._test.Recorded(2903)") == 1
      and ev(H + "._test.Missing(2903)") == 0 and ev("VendorProfit.History._test.Stock(2903)[1].cost") == ring_cost)
run('__stub.ah.owned = { { itemID = 2903, quantity = 1, sold = true } }; __stub.Fire("OWNED_AUCTIONS_UPDATED"); ' + settle)
check("sold, its gold not sent yet: still counts", ev(H + "._test.Recorded(2903)") == 1
      and ev("VendorProfit.Auctions.Count(2903)") == 0)
run('__stub.ah.owned = {}; __stub.Fire("OWNED_AUCTIONS_UPDATED"); ' + settle)
check("its gold in the mail (gone from the list): missing", ev(H + "._test.Missing(2903)") == 1)
before = len(sales())
run('''
    __stub.invoiceMails = { { money = 900, subject = "Auction successful: Test Ring",
        invoice = { type = "seller", itemName = "Test Ring", bid = 950, consignment = 50, count = 1 } } }
    __stub.Fire("MAIL_INBOX_UPDATE"); TakeInboxMoney(1); __stub.Advance(0.5)
''')
check("...its sale from the mail gets its cost", len(sales()) == before + 1 and sales()[0]["cost"] == round(ring_cost)
      and ev(H + "._test.Missing(2903)") == 0)
craft(run)
run('__stub.bags[2903] = 0; ' + settle)
run('__stub.bags[2903] = 1; ' + settle)
check("missing, then back (an expired auction taken from the mail): back in stock", ev(H + "._test.Recorded(2903)") == 1
      and ev(H + "._test.Missing(2903)") == 0)
run('__stub.bags[2903] = 0; ' + settle)
run('VendorProfit.History._test.MissingLots(2903)[1].gone = time() - 32 * VendorProfit.History.DAY; ' + settle)
check("missing past when mail would expire: dropped", ev(H + "._test.Missing(2903)") == 0
      and ev("VendorProfit.History._test.MissingLots(2903)") is None)
run('__stub.ah.owned = { { itemID = 2840, quantity = 1 } }; __stub.Fire("OWNED_AUCTIONS_UPDATED")')
run('__stub.CloseMerchant(); __stub.OpenMerchant({ { itemID = 2840, price = 150 } }); BuyMerchantItem(1, 1); __stub.CloseMerchant()')
run('__stub.bags[2840] = __stub.bags[2840] - 1; ' + settle)
check("bought to sell again, then posted: still counts", ev(H + "._test.Recorded(2840)") == 1)
run('__stub.ah.owned = {}; __stub.Fire("OWNED_AUCTIONS_UPDATED"); ' + settle)
run('table.remove(VendorProfit.History._test.PurchaseList())')
check("no errors", ev("#__stub.errors") == 0)

# Purchase History: every purchase above, newest first, what each one cost.
run('VendorProfit.Panel.Show("purchases")')
bought = list(ev("VendorProfit.PurchasePanel._test.Lines()").values())
check("purchases listed newest first: date, item, from, each, total, now", len(bought) == 3
      and "|t Copper Bar x2 | Vendor | |cffffffff1s 50c|r | |cffffffff3s|r | " in bought[0]
      and "|t Copper Bar | Vendor | |cffffffff1s 50c|r | |cffffffff1s 50c|r | " in bought[1]
      and "|t Copper Bar | Auction | |cffffffff1s|r | |cffffffff1s|r | " in bought[2])
check("...with today's cheapest price to compare", bought[2].endswith(ev('VendorProfit.FormatMoney(math.min(150, %d))' % 120)))
check("window as wide as the columns need", ev("VendorProfitPanel:GetWidth()") >= 540 and ev("VendorProfitPanel.tabs.purchases.label") == "Purchase History")
PF = "VendorProfit.PurchasePanel._test.Frame()"
check("purchases in a scroll box filling the page (15 rows), no scroll bar with so few",
      ev(PF + ".scroll.back:IsShown()") and ev(PF + ".scroll:GetHeight()") == 15 * 22
      and not ev(PF + ".scroll.ScrollBar:IsShown()"))
check("Purchase columns never touch: values and headings a gap apart, inside the list",
      columns_apart(PF, ["VendorProfit.PurchasePanel._test.Row(1)." + k for k in ["date", "item", "from", "each", "total", "market"]])
      and columns_apart(PF, [PF + ".headings[%d]" % i for i in range(1, 7)]))
def purchase_totals():
    return [ev("VendorProfit.PurchasePanel._test.Row(%d).purchase.total" % i) for i in range(1, 9)
            if ev("VendorProfit.PurchasePanel._test.Row(%d) and VendorProfit.PurchasePanel._test.Row(%d).purchase ~= nil" % (i, i))]
check("purchases sorted newest first to start, its Date heading in white with the arrow",
      ev("VendorProfit.PurchasePanel._test.Sort().key") == "date" and "Arrow-Down" in ev(PF + ".headings[1].text:GetText()"))
run(PF + ".headings[5]:Click()")
totals = purchase_totals()
check("click Total: the most first, saved per character", len(totals) >= 2 and totals == sorted(totals, reverse=True)
      and ev("VendorProfitCharDB.purchasesSort.key") == "total")
run(PF + ".headings[5]:Click()")
check("...again: the least first", purchase_totals() == sorted(totals))
run(PF + ".headings[1]:Click()")
check("...Date: back to the newest first", ev("VendorProfit.PurchasePanel._test.Sort().ascending") is False
      and ev("VendorProfit.PurchasePanel._test.Sort().key") == "date")
run("VendorProfit.PurchasePanel._test.Row(1).hit:GetScript('OnEnter')()")
check("purchase rows 22 tall, lit under the mouse", ev("VendorProfit.PurchasePanel._test.Row(1).hit:GetHeight()") == 22
      and ev("VendorProfit.PurchasePanel._test.Row(1).highlight:IsShown()"))
run("VendorProfit.PurchasePanel._test.Row(1).hit:GetScript('OnLeave')()")
run('local r = VendorProfit.PurchasePanel._test.Row(1); r.hit.__left = 10; r.date.__left = 10; r.item.__left = 80; r.from.__left = 300; '
    'r.each.__left = 340; r.total.__left = 400; r.market.__left = 460; __stub.cursorX = 120')
run('VendorProfit.PurchasePanel._test.Row(1).hit:GetScript("OnEnter")()')
check("hover: what you paid each, and the cheapest now", ("You paid each", "|cffffffff1s 50c|r") in [(l.left, l.right) for l in ev("GameTooltip.lines").values()])
check("...above the row, from the top right of the column under the cursor", tooltip_at("VendorProfit.PurchasePanel._test.Row(1).hit", "VendorProfit.PurchasePanel._test.Row(1).item"))
run('VendorProfit.History._test.ClearPurchases(); VendorProfit.Panel.Refresh()')
check("none yet: says where they come from", ev("VendorProfit.PurchasePanel._test.Frame().empty:IsShown()"))
run('SlashCmdList.VENDORPROFIT("purchases")')
check("/vprofit purchases toggles it", not ev("VendorProfit.Panel.IsShown()"))
check("keeps up to 5,000 purchases, and 10,000 sales", ev("VendorProfit.History.MAX_PURCHASES") == 5000
      and ev("VendorProfit.History.MAX_SALES") == 10000)
run('VendorProfit.History.MAX_PURCHASES = 50; for i = 1, 60 do VendorProfit.History.Bought(2840, 1, 100, "vendor") end')
check("past the cap: the newest kept", ev("#VendorProfit.History._test.PurchaseList()") == 50)
run('VendorProfit.History.MAX_PURCHASES = 5000')
# Thousands of purchases: only the rows that fit are built.
run('for i = 1, 2000 do VendorProfit.History.Bought(2840, 1, i, "vendor") end; VendorProfit.Panel.Show("purchases")')
check("2,000 purchases: only the rows that fit on screen are built", ev("VendorProfit.PurchasePanel._test.Row(16) ~= nil")
      and ev("VendorProfit.PurchasePanel._test.Row(17) == nil") and len(list(ev("VendorProfit.PurchasePanel._test.Lines()").values())) == 16)
run('local scroll = VendorProfit.PurchasePanel._test.Frame().scroll; scroll:SetVerticalScroll(100 * 22); scroll:GetScript("OnVerticalScroll")(scroll, 100 * 22)')
check("...scrolling refills them", ev("VendorProfit.PurchasePanel._test.Row(1).purchase.total") == 2000 - 100)

# One auction purchase of 100 arrives as five mails of 20, each with the invoice for all 100.
run('''
    __stub.items["item:7912"] = { name = "Solid Stone", cached = true }
    __stub.invoiceMails = {}
    for i = 1, 5 do
        __stub.invoiceMails[i] = { itemID = 7912, n = 20, subject = "Auction won: Solid Stone",
            invoice = { type = "buyer", itemName = "Solid Stone", bid = 31500, count = 100 } }
    end
    __stub.Fire("MAIL_INBOX_UPDATE")
''')
run('TakeInboxItem(1); __stub.Advance(0.2)')
check("a stack's mail: its 20 at the price each (315c), not the whole purchase's 315s", ev(H + "._test.Recorded(7912)") == 20
      and ev("VendorProfit.History._test.Stock(7912)[1].cost") == 315)
run('for i = 1, 4 do __stub.Advance(0.2); TakeInboxItem(1) end; __stub.Advance(0.2)')
check("the other four mails, though they read the same: all 100 recorded, at 315c each, 315s in all",
      ev(H + "._test.Recorded(7912)") == 100 and ev("VendorProfit.History.Purchase(1).total") == 6300
      and ev('(function() local t = 0; for i = 1, 5 do t = t + VendorProfit.History.Purchase(i).total end; return t end)()') == 31500)
# The Mailbox's Open All: sales taken one after another at the top of the
# inbox, each emptied mail gone and the next moved up, the inbox's last update
# sometimes from before the emptied one went. Each is the mail really taken,
# not the last one seen there.
run('''
    __stub.mailLingers = true
    __stub.invoiceMails = {}
    for i, bid in ipairs({ 1000, 2000, 3000 }) do
        __stub.invoiceMails[i] = { money = bid, subject = "Auction successful: Solid Stone",
            invoice = { type = "seller", itemName = "Solid Stone", bid = bid, consignment = 0, count = 1 } }
    end
    __stub.Fire("MAIL_INBOX_UPDATE")
''')
before = len(sales())
run('for i = 1, 3 do TakeInboxMoney(1); __stub.Advance(0.2) end; __stub.mailLingers = false')
check("Open All, the inbox updated before each emptied mail went: each sale once, the one really taken (not the first three times)",
      sorted(x["sold"] for x in sales()[:len(sales()) - before]) == [1000, 2000, 3000] and len(sales()) == before + 3)
# Recorded from what arrives, not from the request: a mail asked for twice
# (TradeSkillMaster holds a take back until a name loads; Open All asks
# again) pays out once, and is recorded once.
run('''
    __stub.invoiceMails = { { money = 4000, subject = "Auction successful: Solid Stone",
        invoice = { type = "seller", itemName = "Solid Stone", bid = 4000, consignment = 0, count = 1 } } }
    __stub.Fire("MAIL_INBOX_UPDATE")
''')
before = len(sales())
run('TakeInboxMoney(1); TakeInboxMoney(1)')
check("a sale asked for twice: nothing recorded before its gold arrives", len(sales()) == before)
run('__stub.Advance(0.5)')
check("...its gold once: recorded once", len(sales()) == before + 1 and sales()[0]["sold"] == 4000)
run('__stub.Advance(11)')
check("...the second request, which brought nothing, dropped", len(sales()) == before + 1)
# Two sales' gold in one go: both.
run('''
    __stub.invoiceMails = {}
    for i, bid in ipairs({ 500, 700 }) do
        __stub.invoiceMails[i] = { money = bid, subject = "Auction successful: Solid Stone",
            invoice = { type = "seller", itemName = "Solid Stone", bid = bid, consignment = 0, count = 1 } }
    end
    __stub.Fire("MAIL_INBOX_UPDATE")
    __stub.mailMoneyQuiet = true
''')
before = len(sales())
run('TakeInboxMoney(1); TakeInboxMoney(2); __stub.Advance(0.5); __stub.mailMoneyQuiet = false; __stub.Fire("PLAYER_MONEY")')
check("two sales' gold arriving together: both recorded", sorted(x["sold"] for x in sales()[:2]) == [500, 700]
      and len(sales()) == before + 2)
run('__stub.money = __stub.money + 999; __stub.Fire("PLAYER_MONEY")')
check("gold from anything else records nothing", len(sales()) == before + 2)
# A purchase asked for twice: its items land once, recorded once.
run('''
    __stub.invoiceMails = { { itemID = 7912, n = 20, subject = "Auction won: Solid Stone",
        invoice = { type = "buyer", itemName = "Solid Stone", bid = 600, count = 20 } } }
    __stub.Fire("MAIL_INBOX_UPDATE")
''')
count = ev("VendorProfit.History.PurchaseCount()")
run('TakeInboxItem(1); TakeInboxItem(1); __stub.Advance(1.5)')
check("a purchase asked for twice: recorded once its items land", ev("VendorProfit.History.PurchaseCount()") == count + 1
      and ev("VendorProfit.History.Purchase(1).total") == 600)
# Refused (bags full): nothing arrives, nothing recorded.
run('''
    __stub.invoiceMails = { { itemID = 7912, n = 20, subject = "Auction won: Solid Stone",
        invoice = { type = "buyer", itemName = "Solid Stone", bid = 600, count = 20 } } }
    __stub.Fire("MAIL_INBOX_UPDATE")
    __stub.mailRefuse = true
''')
count = ev("VendorProfit.History.PurchaseCount()")
run('TakeInboxItem(1); __stub.Advance(12); __stub.mailRefuse = false')
check("a take the game refuses (bags full): nothing recorded", ev("VendorProfit.History.PurchaseCount()") == count)
run('TakeInboxItem(1); __stub.Advance(1.5)')
check("...taken later: recorded then, once", ev("VendorProfit.History.PurchaseCount()") == count + 1)
check("no errors recording mail from what arrives", ev("#__stub.errors") == 0)
# A sale of something with no recorded cost, its gold arriving with one that
# has: the mail watcher waits for both (it can't tell which the Ledger
# tracks), so the gold adds up and the tracked one is recorded.
run('''
    __stub.invoiceMails = {
        { money = 900, subject = "Auction successful: Mystery Box",
          invoice = { type = "seller", itemName = "Mystery Box", bid = 900, consignment = 0, count = 1 } },
        { money = 4000, subject = "Auction successful: Solid Stone",
          invoice = { type = "seller", itemName = "Solid Stone", bid = 4000, consignment = 0, count = 1 } },
    }
    __stub.Fire("MAIL_INBOX_UPDATE")
    __stub.mailMoneyQuiet = true
''')
before = len(sales())
run('TakeInboxMoney(1); TakeInboxMoney(2); __stub.Advance(0.5); __stub.mailMoneyQuiet = false; __stub.Fire("PLAYER_MONEY")')
check("an untracked sale's gold arriving with a tracked one's: the tracked one recorded, the other left out",
      len(sales()) == before + 1 and sales()[0]["sold"] == 4000)
# The watchers report; they record nothing themselves.
heard = run('''
    __heard = {}
    for _, name in ipairs({ "AuctionSold", "AuctionBought", "AuctionReturned" }) do
        VendorProfit.Events.Listen(name, function(...) table.insert(__heard, name .. ":" .. table.concat({ ... }, ",")) end)
    end
    __stub.invoiceMails = { { itemID = 7912, n = 5, subject = "Auction expired: Solid Stone" } }
    __stub.Fire("MAIL_INBOX_UPDATE")
    TakeInboxItem(1); __stub.Advance(1.5)
''')
check("the mail watcher sends AuctionReturned with the item and how many", list(ev("__heard").values()) == ["AuctionReturned:7912,5"])

# Vendor sales the buyback list can't show: it holds 12, and once it's full
# of one stack, selling another just like it reads the same as before.
# The sell itself is noted and confirmed by the bags.
run('''
    __stub.items["item:4000"] = { sellPrice = 10, cached = true, name = "Test Gem" }
    __stub.buyback = {}
    for i = 1, 12 do __stub.buyback[i] = { itemID = 4000, n = 1, price = 10 } end
    for slot = 1, 4 do __stub.PutInBags(0, slot, 4000, 1) end
    VendorProfit.History.Bought(4000, 4, 40, "vendor")
    __stub.OpenMerchant({})
''')
before = len(sales())
run('C_Container.UseContainerItem(0, 1); __stub.Advance(0.1)')
check("a 13th identical stack sold (the buyback list reads the same): recorded", len(sales()) == before + 1
      and sales()[0]["item"] == 4000 and sales()[0]["sold"] == 10 and sales()[0]["how"] == "vendor")
run('__stub.buyback = {}; __stub.CloseMerchant(); __stub.OpenMerchant({}); C_Container.UseContainerItem(0, 2); __stub.Advance(0.1)')
check("a sell the buyback list shows too: recorded once", len(sales()) == before + 2)
run('__stub.sellBagFirst = true; C_Container.UseContainerItem(0, 3); __stub.Advance(0.1); __stub.sellBagFirst = false')
check("...the bags updating before the list: still once", len(sales()) == before + 3)
run('__stub.sellLost = true; C_Container.UseContainerItem(0, 4); __stub.Advance(6); __stub.sellLost = false')
check("a sell nothing confirms: nothing recorded", len(sales()) == before + 3)
run('__stub.SellItem(4000, 1); __stub.Advance(0.1)')
check("...then dragged to the merchant (not noted): the list records it, once", len(sales()) == before + 4)
run('''
    __stub.items["item:4001"] = { sellPrice = 0, cached = true, name = "Keepsake" }
    __stub.PutInBags(0, 5, 4001, 1)
    C_Container.UseContainerItem(0, 5); __stub.Advance(0.1)
''')
check("something the merchant won't buy: nothing noted", len(sales()) == before + 4)
run('__stub.CloseMerchant()')
run('__stub.PutInBags(0, 6, 4000, 1); C_Container.UseContainerItem(0, 6); __stub.Advance(0.1)')
check("using an item away from a merchant isn't a sale", len(sales()) == before + 4)
check("no errors noting vendor sells", ev("#__stub.errors") == 0)


# --- Known vendor prices ---------------------------------------------------------------
run, ev = shop_client()
run('__stub.auctionPrices[2320] = 13')
check("Coarse Thread with no vendor price from Auctionator yet: the usual 10c", ev("(VendorProfit.GetBuyPrices(2320))") == 10
      and ev("select(2, VendorProfit.GetBuyPrices(2320))") == 13)
run('__stub.vendorPrices[2320] = 12')
check("...Auctionator's recorded price wins once it has one", ev("(VendorProfit.GetBuyPrices(2320))") == 12)
check("items vendors don't sell: no vendor price", ev("(VendorProfit.GetBuyPrices(2866))") is None)
# A vendor's own prices, recorded when its window opens.
run('__stub.OpenMerchant({ { itemID = 2320, price = 9 }, { itemID = 4400, price = 1800 }, '
    '{ itemID = 3466, price = 1800, numAvailable = 5 }, { itemID = 2880, price = 400, stackCount = 5 } })')
check("opening a vendor records what it charges (a reputation discount: Heavy Stock 18s, not the usual 20s)",
      ev("VendorProfitCharDB.vendorPrices[4400]") == 1800 and ev("(VendorProfit.GetBuyPrices(4400))") == 1800)
check("...ahead of Auctionator's recorded price and the usual one", ev("(VendorProfit.GetBuyPrices(2320))") == 9)
check("...per item, for items sold in batches", ev("VendorProfitCharDB.vendorPrices[2880]") == 80)
check("...not limited stock, which can't be counted on", ev("VendorProfitCharDB.vendorPrices[3466]") is None)
run('__stub.CloseMerchant(); __stub.OpenMerchant({ { itemID = 4400, price = 2000 } })')
check("a dearer vendor later (no discount there) keeps the cheapest seen", ev("VendorProfitCharDB.vendorPrices[4400]") == 1800)
run('__stub.CloseMerchant()')
check("...and it's kept after the window closes", ev("(VendorProfit.GetBuyPrices(4400))") == 1800)
# /vprofit prices: the open vendor's prices in the list's format, to paste in.
run('__stub.items["item:2321"] = { name = "Fine Thread", cached = true }')
run('__stub.items["item:2320"] = { name = "Coarse Thread", cached = true }')
run('__stub.items["item:99999"] = { name = "New Thing", cached = true }')
run('SlashCmdList.VENDORPROFIT("prices")')
check("/vprofit prices away from a vendor says to talk to one", ev("VendorProfitPriceExport") is None
      and any("talk to a vendor first" in m for m in ev("__stub.printed").values()))
run('''__stub.OpenMerchant({ { itemID = 2321, price = 120 }, { itemID = 2320, price = 50, stackCount = 5 },
    { itemID = 99999, price = 7 }, { itemID = 2880, price = 100, numAvailable = 3 }, { itemID = 2324, price = 25, extended = true } })''')
run('SlashCmdList.VENDORPROFIT("prices")')
text = ev("VendorProfitPriceExport.edit.__text")
check("lists the vendor's prices in the file's format, per item, sorted, marking new and changed",
      text.split("\n") == ["    [2320] = 10, -- Coarse Thread", "    [2321] = 120, -- Fine Thread (was 100)", "    [99999] = 7, -- New Thing (new)"])
check("...leaving out limited stock and items that cost more than gold", "2880" not in text and "2324" not in text)
check("in a scroll box as tall as its 3 lines, no scroll bar",
      ev("VendorProfitPriceExport.scroll:GetHeight()") == 3 * 14 + 4 and ev("VendorProfitPriceExport.scroll.back:IsShown()")
      and not ev("VendorProfitPriceExport.scroll.ScrollBar:IsShown()"))
check("ready to copy", ev("VendorProfitPriceExport:IsShown()") and ev("VendorProfitPriceExport.edit.__highlighted")
      and ev("VendorProfitPriceExport.note:GetText()") == "3 items, 2 new or changed. Copy (Ctrl+C) the lines you want into VendorPrices.lua.")
run('__stub.CloseMerchant()')
check("only Auctionator needed: the list is the addon's own", ev("VendorProfit.KNOWN_VENDOR_PRICES[2320]") == 10
      and ev("TSM_API") is None)


# --- Buying from a vendor ------------------------------------------------------------
# Bronze Shield: 2 Bronze Bars (in bags) and 1 Weak Flux (vendor only, 1s).
SHIELD = """{ recipeID = 9001, itemLink = "item:2900", quantityMin = 1,
    reagents = { { itemID = 2841, quantity = 2 }, { itemID = 2880, quantity = 1 } } }"""
run, ev = shop_client()
run('__stub.items["item:2900"] = { name = "Bronze Shield", cached = true, sellPrice = 900 }')
run('__stub.items["item:2880"] = { name = "Weak Flux", cached = true, sellPrice = 25 }')
run('__stub.vendorPrices[2880] = 100')
run('__stub.OpenProfession(164, "Blacksmithing", { %s, %s })' % (CUIRASS, SHIELD))
run('__stub.SetRecipe(%s)' % SHIELD)
run('__stub.createCount = 3'); run(QUEUE + ':Click()')
check("flux to buy from a vendor", section(ev, "Buy") == ["|Ticon2880:0|t Weak Flux x3 | vendor  |cffffffff3s|r"])
check("away from vendors: says to find one, not the auction house",
      ev(BUY + ".__text") == "Buy" and not ev(BUY + ":IsEnabled()") and "sold by vendors" in ev(BUY + ".tooltip"))
run('VendorProfit.Panel.Hide()')
run('__stub.OpenMerchant({ { itemID = 3371, price = 20, stackCount = 5 } })')
check("a vendor that doesn't sell it: no buying, window stays shut", not ev("VendorProfit.Panel.IsShown()"))
run('__stub.CloseMerchant()')
run('__stub.OpenMerchant({ { itemID = 3371, price = 20 }, { itemID = 2880, price = 90 } })')
check("a vendor that sells it: the window still stays shut", not ev("VendorProfit.Panel.IsShown()"))
run('VendorProfit.Panel.Show("shopping")')
check("opened at the vendor: not docked to it", ev("VendorProfitPanel.__point[2] == UIParent"))
check("Buy on, saying what it buys here", ev(BUY + ":IsEnabled()") and ev(BUY + ".__text") == "Buy"
      and ev(BUY + ".tooltip") == "Buy from this vendor: 3 Weak Flux, for |cffffffff2s 70c|r.")
money = ev("__stub.money")
run(BUY + ":Click()")
check("bought exactly what's needed in one go", [(b.itemID, b.quantity) for b in ev("__stub.merchantBuys").values()] == [(2880, 3)]
      and ev("__stub.money") == money - 270)
run('__stub.Fire("BAG_UPDATE_DELAYED")')
check("nothing left to buy: the Buy step is gone", ev(BUY) is None)
check("spent recorded", ev("VendorProfit.Order.Spent()") == 270)
check("says what it bought", any("bought 3 Weak Flux from the vendor" in m for m in ev("__stub.printed").values()))

# A double click: the second click finds the purchase on its way, not still needed.
run('__stub.Advance(0.1); __stub.bags[2880] = 0; __stub.merchantBuys = {}; __stub.merchantDelay = 0.5; VendorProfit.Order.Changed()')
run('__stub.CloseMerchant(); __stub.OpenMerchant({ { itemID = 2880, price = 90 } })')
run(BUY + ":Click()")
check("after buying, Buy waits for the purchase to arrive", ev(BUY + ".__text") == "Buying..." and not ev(BUY + ":IsEnabled()")
      and ev(BUY + ".tooltip") == "Waiting for your purchase to reach your bags.")
run(BUY + ":Click(); VendorProfit.Merchant.Buy(VendorProfit.Merchant.Offers(VendorProfit.Shopper.Summary().plan))")
check("double click (or a second call): bought once", len(list(ev("__stub.merchantBuys").values())) == 1)
check("nothing more offered while it's on its way", ev("#VendorProfit.Merchant.Offers(VendorProfit.Shopper.Summary().plan)") == 0)
run('__stub.Advance(1)')
check("arrived: nothing left to buy", ev(BUY) is None and ev("__stub.bags[2880]") == 3)
# Never arrives: Buy comes back after a while.
run('__stub.bags[2880] = 0; __stub.merchantBuys = {}; __stub.merchantLost = true; VendorProfit.Order.Changed()')
run(BUY + ":Click()")
check("lost purchase: waiting", ev(BUY + ".__text") == "Buying...")
run('__stub.Advance(11)')
check("...then Buy is back", ev(BUY + ".__text") == "Buy" and ev(BUY + ":IsEnabled()"))
run('__stub.merchantLost = false; __stub.merchantDelay = nil')

# Sold in batches of 5, and limited stock; short of gold.
run('__stub.Advance(0.1); __stub.bags[2880] = 0; __stub.merchantBuys = {}; VendorProfit.Order.Changed()')
run('__stub.CloseMerchant(); __stub.OpenMerchant({ { itemID = 2880, price = 400, stackCount = 5 } })')
check("batches: buys whole batches", ev(BUY + ".tooltip") == "Buy from this vendor: 5 Weak Flux, for |cffffffff4s|r.")
run(BUY + ":Click()")
check("one batch at a time (no quantity)", [(b.itemID, b.quantity) for b in ev("__stub.merchantBuys").values()] == [(2880, None)])
run('__stub.Advance(0.1); __stub.bags[2880] = 0; __stub.merchantBuys = {}; __stub.money = 150; VendorProfit.Order.Changed()')
run('__stub.CloseMerchant(); __stub.OpenMerchant({ { itemID = 2880, price = 100 } })')
run(BUY + ":Click()")
check("short of gold: buys what it can, and says so", [(b.itemID, b.quantity) for b in ev("__stub.merchantBuys").values()] == [(2880, 1)]
      and any("not enough gold" in m for m in ev("__stub.printed").values()))
run('__stub.money = 1000000; __stub.merchantBuys = {}')
run('__stub.CloseMerchant(); __stub.OpenMerchant({ { itemID = 2880, price = 100, extended = true } })')
check("items that cost more than gold aren't bought", not ev(BUY + ":IsEnabled()"))
run('__stub.CloseMerchant()')

# Something planned from the auction house that a vendor sells for less.
run('__stub.Advance(0.1); __stub.bags[2880] = 5; VendorProfit.Order.Clear()')
run('__stub.SetRecipe(%s)' % CUIRASS)
run('__stub.createCount = 10'); run(QUEUE + ':Click()')
run('__stub.OpenMerchant({ { itemID = 3576, price = 60 }, { itemID = 2770, price = 99 } })')
check("vendor sells tin bars cheaper than the auction house: bought here; copper ore dearer: left for the AH",
      ev(BUY + ".tooltip").startswith("Buy from this vendor: 29 Tin Bar,") and "Tin Bar" in ev(BUY + ".tooltip")
      and "Copper Ore" not in ev(BUY + ".tooltip"))
check("...and the list says so: tin bars from a vendor at its price, the plan's cost with it",
      has_line(ev, "Tin Bar x29", "vendor") and not has_line(ev, "Tin Bar x29", "auction")
      and ev("VendorProfit.Shopper.Summary().plan.buy[3576].source") == "vendor")
run('__stub.CloseMerchant()')
check("...the price is remembered once the window closes: still from a vendor", ev("VendorProfitCharDB.vendorPrices[3576]") == 60
      and ev("VendorProfit.Shopper.Summary().plan.buy[3576].source") == "vendor")
check("no errors at the vendor", ev("#__stub.errors") == 0)


# --- Taking things out of the bank --------------------------------------------------
# Need 7 copper bars and 7 tin bars for 2 cuirasses. Have none in bags; the
# bank has 5 copper bars in one tab slot and 4 + 10 in another tab, and 10 tin bars.
run, ev = shop_client()
run('__stub.bags[2841] = 0; __stub.bags[2840] = 0; __stub.bank[2840] = 0')
run('''
    __stub.PutInBank(6, 1, 2840, 5)
    __stub.PutInBank(7, 3, 2840, 4)
    __stub.PutInBank(7, 4, 2840, 10)
    __stub.PutInBank(8, 1, 3576, 10)
''')
run('__stub.createCount = 2'); run(QUEUE + ':Click()')
check("bank section lists what to fetch", section(ev, "Take from bank") == ["|Ticon2840:0|t Copper Bar x7", "|Ticon3576:0|t Tin Bar x7"])
TAKE = 'VendorProfit.ProductionPage._test.RowButton("Take from bank")'
check("take button on the bank heading, off until the bank opens",
      ev(TAKE + ":IsShown()") and ev(TAKE + ".__text") == "Take" and not ev(TAKE + ":IsEnabled()")
      and ev(TAKE + ".tooltip") == "Open your bank to take these out.")
run('VendorProfit.Panel.Hide()')
run('__stub.OpenBank()')
check("the bank doesn't open the window, even with something to fetch", not ev("VendorProfit.Panel.IsShown()"))
run('VendorProfit.Panel.Show("shopping")')
check("not docked to the bank", ev("VendorProfitPanel.__point[1]") == "TOPLEFT" and ev("VendorProfitPanel.__point[2] == UIParent") and ev("VendorProfitPanel.__point[3]") == "TOP")
moves = ev("(VendorProfit.Banker.PlanMoves({ { itemID = 2840, quantity = 7 }, { itemID = 3576, quantity = 7 } }))")
mv = [(m.bag, m.slot, m.itemID, m.quantity) for m in moves.values()]
check("plans exact amounts, smallest stacks first", mv == [(7, 3, 2840, 4), (6, 1, 2840, 3), (8, 1, 3576, 7)])
check("take button on once the bank is open", ev(TAKE + ":IsEnabled()"))
run(TAKE + ':Click()')
check("moving", ev("VendorProfit.Banker.IsMoving()") and ev(TAKE + ".__text") == "Taking...")
run('__stub.Advance(2)')
check("moved exactly: 7 copper bars and 7 tin bars into the bags", ev("__stub.bags[2840]") == 7 and ev("__stub.bags[3576]") == 7)
check("rest stays in the bank", ev("__stub.bank[2840]") == 12 and ev("__stub.bank[3576]") == 3)
check("split, not whole stacks", [tuple(x.values()) for x in ev("__stub.splits").values()] == [(7, 3, 4), (6, 1, 3), (8, 1, 7)])
check("says it's done", any("Took everything from the bank" in l for l in lines(ev)))
run('__stub.Fire("BAG_UPDATE_DELAYED")')
check("bank section gone, items now from bags", section(ev, "Take from bank") is None
      and section(ev, "Already in your bags")[:2] == ["|Ticon2840:0|t Copper Bar x7", "|Ticon3576:0|t Tin Bar x7"]
      and headings(ev)[4] == "To do" and headings(ev)[5].startswith("1. Craft"))
run('__stub.CloseBank()')
check("stays open when the bank closes", ev("VendorProfit.Panel.IsShown()"))
check("no errors from the bank", ev("#__stub.errors") == 0)

# Waiting for locks, full bags, missing items, bank closing.
run, ev = shop_client()
run('__stub.bags[2841] = 0; __stub.bags[2840] = 0; __stub.bank[2840] = 0')
run('__stub.PutInBank(6, 1, 2840, 3); __stub.PutInBank(6, 2, 2840, 3)')
run('__stub.OpenBank()')
run('__stub.lockMoves = true')
run('VendorProfit.Banker.Withdraw({ { itemID = 2840, quantity = 6 } })')
run('__stub.Advance(1)')
check("waits while the moved item is locked", ev("#__stub.splits") == 1 and ev("VendorProfit.Banker.IsMoving()"))
run('__stub.containers[0][1].locked = false; __stub.lockMoves = false; __stub.Advance(1)')
check("then does the next move", ev("#__stub.splits") == 2 and ev("__stub.bags[2840]") == 6)
run('__stub.Advance(1)')
check("into a different bag slot", ev("__stub.containers[0][2].count") == 3)

run, ev = shop_client()
run('__stub.PutInBank(6, 1, 2840, 3)')
run('__stub.FillBags(); __stub.OpenBank()')
run('VendorProfit.Banker.Withdraw({ { itemID = 2840, quantity = 3 } })'); run('__stub.Advance(1)')
check("full bags: stops and says so", not ev("VendorProfit.Banker.IsMoving()") and ev("(VendorProfit.Banker.Message())") == "Your bags are full.")

run, ev = shop_client()
run('__stub.PutInBank(6, 1, 2840, 2); __stub.OpenBank()')
run('VendorProfit.Banker.Withdraw({ { itemID = 2840, quantity = 5 } })'); run('__stub.Advance(1)')
check("takes what's there and says some wasn't", ev("__stub.bags[2840]") == 3 + 2
      and ev("(VendorProfit.Banker.Message())") == "Took what was there; some of it wasn't in the bank.")
run('VendorProfit.Banker.Withdraw({ { itemID = 9999, quantity = 1 } })')
check("nothing of it in the bank: says so", ev("(VendorProfit.Banker.Message())") == "None of these are in the bank.")

run, ev = shop_client()
run('__stub.PutInBank(6, 1, 2840, 2); __stub.PutInBank(6, 2, 2840, 2); __stub.OpenBank()')
run('VendorProfit.Banker.Withdraw({ { itemID = 2840, quantity = 4 } })')
run('__stub.CloseBank(); __stub.Advance(1)')
check("bank closing mid-way stops", not ev("VendorProfit.Banker.IsMoving()") and ev("#__stub.splits") == 1)
run('VendorProfit.Banker.Withdraw({ { itemID = 2840, quantity = 1 } })')
check("can't take with the bank closed", ev("#__stub.splits") == 1)
check("no errors from bank edge cases", ev("#__stub.errors") == 0)


# --- Auction profit without an auction price; dividers ------------------------------
run, ev = shop_client()
run('__stub.createCount = 10'); run(QUEUE + ':Click()')
run('__stub.auctionPrices[2866] = nil; VendorProfit.Order.Changed()')
check("no auction price for the item: auction price and profit say so",
      has_line(ev, "Auction price", "no auction price") and has_line(ev, "Auction profit", "no auction price"))


# --- Profit as a sum; Clear on Queued; one craft -------------------------------------
run, ev = shop_client()
run('__stub.createCount = 1'); run(QUEUE + ':Click()')
prof = section(ev, "Profit")
check("profit rows in order",
      [l.split(" | ")[0] for l in prof[:7]] == ["Vendor price", "Auction price", "Items you have", "Items to buy",
                                                "|cff808080Spent on this order so far|r", "Vendor profit", "Auction profit"])
check("one craft, not '1 crafts'", has_line(ev, "Rough Bronze Cuirass x1", "Blacksmithing, 1 craft") and not has_line(ev, "1 crafts"))
check("no Clear button on the Crafting Queue", ev('VendorProfit.ProductionPage._test.RowButton("Crafting Queue")') is None)
check("no buttons left at the bottom", ev('VendorProfit.ProductionPage._test.FindButton("Scan again")') is None)


# --- Money: two-digit silver and copper after a larger coin; silver kept between gold and copper
run, ev = client()
for copper, text in [(507, "5s 07c"), (570, "5s 70c"), (7, "7c"), (500, "5s"), (10507, "1g 05s 07c"),
                     (10007, "1g 00s 07c"), (10038, "1g 00s 38c"), (10000, "1g"), (10500, "1g 05s"),
                     (0, "0c"), (-507, "5s 07c")]:
    check("coins: %d -> %s" % (copper, text), ev("VendorProfit.FormatCoins(%d)" % copper) == text)
check("loss in red with a minus", ev("VendorProfit.FormatMoney(-507)") == "|cffff2020-5s 07c|r")


# --- Best Crafts ------------------------------------------------------------------------
# Blacksmithing: cuirass (7 bronze), shoulders (5 bronze), copper vest (8 copper bars).
SHOULDERS = """{ recipeID = 3328, itemLink = "item:2865", quantityMin = 1, reagents = { { itemID = 2841, quantity = 5 } } }"""
VEST = """{ recipeID = 2671, itemLink = "item:2867", quantityMin = 1, reagents = { { itemID = 2840, quantity = 8 } } }"""
run, ev = route_client()
run('__stub.items["item:2866"].sellPrice = 600')
run('__stub.items["item:2865"] = { name = "Rough Bronze Shoulders", cached = true, sellPrice = 400 }')
run('__stub.items["item:2867"] = { name = "Copper Chain Vest", cached = true, sellPrice = 150 }')
run('__stub.auctionPrices[2865] = 700; __stub.auctionPrices[2867] = 300')
run('__stub.OpenProfession(186, "Mining", %s)' % MINING)
run('__stub.OpenProfession(164, "Blacksmithing", { %s, %s, %s })' % (CUIRASS, SHOULDERS, VEST))
run('__stub.SetRecipe(%s)' % CUIRASS)
TITLEBTN = "VendorProfitProfessionsButton"
B = "VendorProfit.BestPanel._test.Frame()"
check("no Best Crafts button on the recipe", ev("AuctionatorCraftingInfoProfessionsFrame.VendorProfitBestButton") is None)
check("Vendor Profit button in the professions title bar, left of the close button (and TSM's)",
      ev(TITLEBTN + ".__text") == "Vendor Profit" and ev(TITLEBTN + ".__point[2] == ProfessionsFrame")
      and ev(TITLEBTN + ".__point[1]") == "TOPRIGHT" and ev(TITLEBTN + ".__point[4]") == -111)
check("...above the window's border art", ev(TITLEBTN + ":GetFrameLevel()") >= 502)
# Mining is saved too (routes smelt bars with it), so every profession shows
# at first; Blacksmithing alone, from here, is Mining unticked in Filter.
run('VendorProfit.BestPanel._test.SetFilter("prof:186", true)')
run(TITLEBTN + ":Click()")
check("opens the Vendor Profit window on its Best Crafts tab",
      ev("VendorProfit.Panel.IsShown()") and ev("VendorProfit.Panel.ActiveTab()") == "best"
      and ev("VendorProfit.BestPanel.IsShown()") and ev("VendorProfitPanel.__title") == "Vendor Profit"
      and ev(B + ".heading:GetText()") == "Best Crafts: Blacksmithing")
check("one window: Best Crafts is a page in it", ev(B + ":GetParent() == VendorProfitPanel") and ev("VendorProfitBestCrafts") is None)
check("side tabs on the window's right edge, Best Crafts checked",
      ev("VendorProfitPanel.tabs.best:GetChecked()") and not ev("VendorProfitPanel.tabs.shopping:GetChecked()")
      and ev("VendorProfitPanel.tabs.shopping.__point[3]") == "TOPRIGHT"
      and ev("VendorProfitPanel.tabs.shopping.label") == "Shopping List" and ev("VendorProfitPanel.tabs.best.label") == "Best Crafts")
check("only the Best Crafts page shows", ev(B + ":IsShown()") and not ev("VendorProfitPanel.tabs ~= nil and VendorProfit.ProductionPage._test.FindButton('Remove')"))
run('VendorProfit.Order.Clear()')
run("VendorProfitPanel.tabs.shopping:Click()")
check("window in the game's windows' strata, brought to the front when clicked and when opened",
      ev("VendorProfitPanel.__strata") == "MEDIUM" and ev("VendorProfitPanel.__toplevel") and ev("VendorProfitPanel.__raised") >= 1)
check("short page: the window is still tall enough for both side tabs",
      ev("VendorProfitPanel:GetHeight()") >= ev("VendorProfitPanel.tabs.best.__point[5] * -1") + 32)
check("Shopping List back to its own width", ev("VendorProfitPanel:GetWidth()") == 380)
check("Shopping List tab switches pages", ev("VendorProfit.Panel.ActiveTab()") == "shopping" and not ev(B + ":IsShown()")
      and ev("VendorProfitPanel.tabs.shopping:GetChecked()") and not ev("VendorProfit.BestPanel.IsShown()"))
run(TITLEBTN + ":Click()")
check("title button on another tab: switches to Best Crafts", ev("VendorProfit.Panel.ActiveTab()") == "best" and ev("VendorProfit.Panel.IsShown()"))
run(TITLEBTN + ":Click()")
check("...and again: closes the window", not ev("VendorProfit.Panel.IsShown()"))
run(TITLEBTN + ":Click()")
best = lambda: list(ev("VendorProfit.BestPanel._test.Lines()").values())
check("auction tab first, left of vendor", ev("VendorProfit.BestPanel._test.Tab()") == "auction"
      and ev(B + ".tabs.auction.__point[1]") == "TOPLEFT" and ev(B + ".tabs.vendor.__point[2] == " + B + ".tabs.auction"))
check("the search box fills the row up to Filter, and the red X ends it",
      ev(B + ".search.__points.RIGHT[2] == " + B + ".filter") and ev(B + ".filterReset.__point[3]") == "TOPRIGHT")
run(B + ".tabs.vendor:Click()")
ranked = best()
check("vendor tab first, ranked: cuirass 600 - 438, shoulders 400 - 313, then the losing vest in red",
      ev("VendorProfit.BestPanel._test.Tab()") == "vendor" and ranked[:2] == [
          "|Ticon2866:0|t Rough Bronze Cuirass | |cffffffff1s 62c|r",
          "|Ticon2865:0|t Rough Bronze Shoulders | |cffffffff87c|r"]
      and len(ranked) == 3 and ranked[2].startswith("|Ticon2867:0|t Copper Chain Vest | |cffff2020-"))
# Every saved recipe is listed: ones with no profit to rank go last, saying why.
HELM = """{ recipeID = 9101, itemLink = "item:2901", quantityMin = 1, reagents = { { itemID = 7777, quantity = 1 } } }"""
RING = """{ recipeID = 9102, itemLink = "item:2902", quantityMin = 1, reagents = { { itemID = 2841, quantity = 1 } } }"""
run('__stub.items["item:2901"] = { name = "Mystery Helm", cached = true, sellPrice = 900 }')
run('__stub.items["item:2902"] = { name = "Plain Ring", cached = true, sellPrice = 0 }')
run('__stub.items["item:7777"] = { name = "Strange Ore", cached = true }')
run('__stub.OpenProfession(164, "Blacksmithing", { %s, %s, %s, %s, %s }); __stub.Advance(1)' % (CUIRASS, SHOULDERS, VEST, HELM, RING))
every = best()
check("all recipes listed, not just the top 10: priced ones ranked, then the rest, no numbers",
      len(every) == 5 and every[0].startswith("|Ticon2866:0|t Rough Bronze Cuirass")
      and every[3] == "|Ticon2901:0|t Mystery Helm | |cff808080no price: Strange Ore|r"
      and every[4] == "|Ticon2902:0|t Plain Ring | |cff808080no vendor price|r")
check("investment column: what one craft's items cost along the cheapest route",
      ev("VendorProfit.BestPanel._test.Row(1).investment:GetText()") == "|cffffffff4s 38c|r"
      and ev("VendorProfit.BestPanel._test.Row(2).investment:GetText()") == "|cffffffff3s 13c|r"
      and ev(B + ".investmentHeading.label") == "Investment" and ev(B + ".profitHeading.label") == "Profit")
check("ROI column: profit as a share of the investment, losses in red",
      ev("VendorProfit.BestPanel._test.Row(1).roi:GetText()") == "37%" and ev("VendorProfit.BestPanel._test.Row(2).roi:GetText()") == "28%"
      and ev("VendorProfit.BestPanel._test.Row(3).roi:GetText()").startswith("|cffff2020-"))
check("+ to queue and - before it to unqueue, no Show button", ev("VendorProfit.BestPanel._test.Row(1).queue.__text") == "+"
      and ev("VendorProfit.BestPanel._test.Row(1).unqueue.__text") == "-" and ev("VendorProfit.BestPanel._test.Row(1).show") is None
      and ev("VendorProfit.BestPanel._test.Row(1).queue:GetWidth()") == 22 and ev("VendorProfit.BestPanel._test.Row(1).unqueue:GetWidth()") == 22)
check("Q column: a gray dash with nothing queued, and - off", ev("VendorProfit.BestPanel._test.Row(1).queued:GetText()") == "|cff808080-|r"
      and not ev("VendorProfit.BestPanel._test.Row(1).unqueue:IsEnabled()") and ev(B + ".queuedHeading.label") == "Q")
check("AH column: a gray dash before any auctions are seen", ev("VendorProfit.BestPanel._test.Row(1).auctions:GetText()") == "|cff808080-|r"
      and ev(B + ".auctionsHeading.label") == "AH")
check("sorted by profit, highest first, by default: its heading marked",
      ev("VendorProfit.BestPanel._test.Sort().key") == "profit" and "Arrow-Down" in ev(B + ".profitHeading.text:GetText()")
      and "Arrow" not in ev(B + ".investmentHeading.text:GetText()"))
run(B + ".investmentHeading:Click()")
order = lambda: [l.split(" | ")[0] for l in best()]
check("click Investment: biggest investment first; unpriced stay last",
      [o.split(" ")[-1] for o in order()[:4]] == ["Cuirass", "Vest", "Shoulders", "Helm"])
run(B + ".investmentHeading:Click()")
check("click again: reversed", [o.split(" ")[-1] for o in order()[:3]] == ["Shoulders", "Vest", "Cuirass"]
      and "Arrow-Up" in ev(B + ".investmentHeading.text:GetText()"))
run(B + ".nameHeading:Click()")
check("Recipe: A to Z first", [o.split("|t ")[-1] for o in order()[:3]] == ["Copper Chain Vest", "Rough Bronze Cuirass", "Rough Bronze Shoulders"])
run(B + ".roiHeading:Click()")
check("ROI: highest first", [o.split(" ")[-1] for o in order()[:3]] == ["Cuirass", "Shoulders", "Vest"])
check("the sort is saved", ev("VendorProfitCharDB.bestSort.key") == "roi")
run(B + ".profitHeading:Click()")
check("no investment where a reagent has no price; shown where only the sale price is missing",
      ev("VendorProfit.BestPanel._test.Row(4).investment:GetText()") == "" and ev("VendorProfit.BestPanel._test.Row(5).investment:GetText()") != "")
check("Best Crafts is wider than the Shopping List, for the columns", ev("VendorProfitPanel:GetWidth()") >= 520
      and ev("VendorProfitPanel:GetWidth()") == ev("VendorProfit.BestPanel._test.Frame().list:GetWidth()") + 2 * 16 + 34)
BF = "VendorProfit.BestPanel._test.Frame()"
best_keys = ["name", "investment", "profit", "roi", "auctions", "queued"]
check("Best Crafts columns never touch: values and headings a gap apart, inside the list",
      columns_apart(BF, ["VendorProfit.BestPanel._test.Row(1)." + k for k in ["left", "investment", "right", "roi", "auctions", "queued"]])
      and columns_apart(BF, [BF + ".%sHeading" % k for k in best_keys]))
check("...headings fit with their sort arrows", sorted_headings_fit([BF + ".%sHeading" % k for k in best_keys]))
check("...the widest money, ROI and counts fit their columns",
      ev("__stub.TextWidth(VendorProfit.FormatMoney(-9999999)) <= VendorProfit.BestPanel._test.Row(1).investment:GetWidth()")
      and ev("__stub.TextWidth(VendorProfit.FormatROI(99.99)) <= VendorProfit.BestPanel._test.Row(1).roi:GetWidth()")
      and ev("__stub.TextWidth('999') <= VendorProfit.BestPanel._test.Row(1).auctions:GetWidth()"))
run('__e = {}; for _, v in ipairs({ 120507, -507, 3 }) do VendorProfit.Columns.Track(__e, "m", v) end; '
    'VendorProfit.Columns.Track(__e, "r", 0.37); VendorProfit.Columns.Track(__e, "n", 12); VendorProfit.Columns.Track(__e, "x", nil)')
check("columns are sized for their widest values as nines: same coins and digits",
      list(ev('VendorProfit.Columns.Money(__e, "m")').values()) == [ev("VendorProfit.FormatMoney(999999)"), ev("VendorProfit.FormatMoney(-999)")]
      and list(ev('VendorProfit.Columns.Percent(__e, "r")').values()) == ["99%"]
      and list(ev('VendorProfit.Columns.Count(__e, "n")').values()) == ["99"]
      and len(list(ev('VendorProfit.Columns.Money(__e, "x")').values())) == 0)
check("...the + and - buttons right of Q, a gap away",
      ev("VendorProfit.BestPanel._test.Row(1).queued.__point[4]") <= -(2 * 22 + 4 + ev("VendorProfit.Columns.GAP")))
# Search: filters by name as you type, keeping each recipe's place.
run(B + '.search:Type("bronze")')
check("typing filters the list at once: only names containing it", [l.split(" | ")[0] for l in best()]
      == ["|Ticon2866:0|t Rough Bronze Cuirass", "|Ticon2865:0|t Rough Bronze Shoulders"])
run(B + '.search:Type("VEST")')
check("any case", [l.split(" | ")[0] for l in best()] == ["|Ticon2867:0|t Copper Chain Vest"])
run(B + '.search:Type("mystery")')
check("matches unpriced recipes too", [l.split(" | ")[0] for l in best()] == ["|Ticon2901:0|t Mystery Helm"])
run(B + '.search:Type("zzz")')
check("nothing matches: says so", best() == [] and 'No recipes match "zzz".' in ev(B + ".status:GetText()"))
run(B + '.search:Type("")')
check("cleared: everything again", len(best()) == 5)
# Minimum profit and ROI: exact amounts, typed into plain boxes on a row under
# the list, above the notes.
M = B + ".minimums"
shown = lambda: [l.split(" | ")[0].split("|t ")[-1] for l in best()]
check("minimums on the window's bottom row, the notes just above it: gold (up to 9999), silver and ROI boxes, 0 to start; no copper",
      [ev(M + "." + k + ":GetText()") for k in ["gold", "silver", "roi"]] == ["0", "0", "0"]
      and ev(M + ".copper") is None
      and ev(M + ".roi.__numeric") and ev(M + ".silver.__maxLetters") == 2
      and ev(M + ".gold.__maxLetters") == 4
      and ev(M + ".__point[1]") == "BOTTOMLEFT" and ev(M + ".__point[2] == " + B)
      and ev(B + ".status.__point[2] == " + M) and ev(B + ".status.__point[3]") == "TOPLEFT")
check("...each with its unit inside at the right (coin icons, %), the text stopping short of it, like the search box",
      all(ev(M + "." + k + ".unit.__point[2] == " + M + "." + k) and ev(M + "." + k + ".__insets[2]") >= 15
          for k in ["gold", "silver", "roi"])
      and "GoldIcon" in ev(M + ".gold.unit.__texture") and ev(M + ".roi.unit:GetText()") == "%")
# Profits: the cuirass 1s 62c, the shoulders 87c.
run(M + '.silver:Type("1")')
check("min. profit 1s: only recipes making at least that per craft; unpriced ones can't meet it", shown() == ["Rough Bronze Cuirass"]
      and ev("VendorProfitCharDB.bestMinimums.profit") == 100 and ev(B + ".filterReset:IsEnabled()"))
run(M + '.silver:Type("2")')
check("...2s: none", shown() == [])
run(M + '.gold:Type("1"); ' + M + '.silver:Type("0")')
check("...1g, gold and silver together: none", shown() == [] and ev("VendorProfitCharDB.bestMinimums.profit") == 10000)
run(M + '.gold:Type("")')
check("...an empty box counts as 0, and 0 is no minimum", len(best()) == 5 and ev("VendorProfitCharDB.bestMinimums") is None)
run(M + '.gold.__scripts.OnEditFocusLost(' + M + '.gold)')
check("...left empty, a box goes back to 0", ev(M + ".gold:GetText()") == "0")
run(M + '.roi:Type("37")')
check("min. ROI 37%: compared as shown, a whole percentage (162 / 438 shows 37%)", shown() == ["Rough Bronze Cuirass"]
      and ev("VendorProfitCharDB.bestMinimums.roi") == 37)
run(M + '.roi:Type("38")')
check("...38%: none", shown() == [])
run(M + '.silver:Type("1"); ' + M + '.roi:Type("30")')
check("both at once", shown() == ["Rough Bronze Cuirass"])
run(M + '.silver:Type("0"); ' + M + '.roi:Type("0")')
# Min profit/hr: gold and silver boxes between Min profit and Min ROI.
check("Min profit/hr: gold and silver boxes, after Min profit and before Min ROI",
      ev(M + ".hourGold.__point[2] ~= " + M + ".silver") and ev(M + ".hourSilver.__point[2] == " + M + ".hourGold")
      and ev(M + ".roi.__point[2] ~= " + M + ".hourSilver")
      and "GoldIcon" in ev(M + ".hourGold.unit.__texture") and "SilverIcon" in ev(M + ".hourSilver.unit.__texture"))
# Cast times for the crafts and the smelting on their routes: Profit/hr for each.
run('__stub.castTimes = { [2657] = 2000, [3304] = 2000, [2659] = 3000, [2670] = 5000, [3328] = 5000 }; __stub.PricesChanged(); VendorProfit.BestPanel.Refresh()')
ph = {ev("VendorProfit.BestPanel._test.Row(%d).hit.recipe.item" % i): ev("VendorProfit.BestPanel._test.Row(%d).hit.entry.perHour" % i) for i in range(1, 6)}
cuirass_ph, shoulders_ph = ph[2866], ph[2865]
at = int(shoulders_ph) // 100 * 100   # the shoulders' Profit/hr, down to the silver
run(M + '.hourGold:Type("%d"); ' % (at // 10000) + M + '.hourSilver:Type("%d")' % (at // 100 % 100))
check("min profit/hr at the shoulders' (to the silver): the cuirass and the shoulders; recipes with no cast time can't meet it",
      cuirass_ph > shoulders_ph and shown() == ["Rough Bronze Cuirass", "Rough Bronze Shoulders"]
      and ev("VendorProfitCharDB.bestMinimums.perHour") == at and ev(B + ".filterReset:IsEnabled()"))
above = at + 100
run(M + '.hourGold:Type("%d"); ' % (above // 10000) + M + '.hourSilver:Type("%d")' % (above // 100 % 100))
check("...a silver more: not the shoulders", shown() == ["Rough Bronze Cuirass"])
# and / or between the minimums.
J = M + ".joiners"
check("'and' between the minimums, on small red buttons like the page's others",
      [ev(J + "[%d].__text" % i) for i in (1, 2)] == ["and", "and"]
      and ev(J + "[1].__template") == "UIPanelButtonTemplate" and ev(J + "[1]:GetHeight()") == 20
      and ev(J + "[1].__point[2] == " + M + ".silver") and ev(M + ".hourGold.__point[2] ~= " + J + "[1]"))
run(M + '.silver:Type("1")')
check("and: min profit 1s and min profit/hr above the shoulders': just the cuirass", shown() == ["Rough Bronze Cuirass"])
run(M + '.hourGold:Type("9999")')
check("...and a min profit/hr nothing meets: none", shown() == [])
run(J + '[2]:Click()')
check("clicking either switches both to 'or', saved", [ev(J + "[%d].__text" % i) for i in (1, 2)] == ["or", "or"]
      and ev("VendorProfitCharDB.bestMinimumsAny") == True)
check("or: the recipes meeting either (the cuirass makes 1s; nothing makes that an hour)", shown() == ["Rough Bronze Cuirass"])
run(M + '.silver:Type("0"); ' + M + '.roi:Type("1")')
check("...min ROI 1% or an hourly minimum nothing meets: the two with an ROI; the box at 0 is no minimum (else all 5 would pass it)",
      shown() == ["Rough Bronze Cuirass", "Rough Bronze Shoulders"])
run(M + '.roi:Type("0"); ' + M + '.hourGold:Type("0"); ' + M + '.hourSilver:Type("0")')
check("...no minimums set: everything, or or not", len(best()) == 5 and ev(J + "[1].__text") == "or")
run(J + '[1].__scripts.OnEnter(' + J + '[1])')
check("its tooltip says what it does", "any one" not in ev("GameTooltip.lines[1].left") and "one of the minimums" in ev("GameTooltip.lines[1].left"))
run("GameTooltip:Hide(); " + J + "[1]:Click()")
check("...and back to 'and'", ev(J + "[2].__text") == "and" and ev("VendorProfitCharDB.bestMinimumsAny") is None)
run(J + "[1]:Click(); " + M + '.hourGold:Type("%d"); ' % (above // 10000) + M + '.hourSilver:Type("%d")' % (above // 100 % 100))
run('__stub.castTimes = {}; __stub.PricesChanged()')
run(B + '.filterReset:Click()')
check("the red X clears the minimums too, boxes back to 0, 'and' again (with the other filters: Mining ticked again)",
      len(best()) == 8 and ev("VendorProfitCharDB.bestMinimums") is None
      and ev("VendorProfitCharDB.bestMinimumsAny") is None and ev(J + "[1].__text") == "and"
      and [ev(M + "." + k + ":GetText()") for k in ["gold", "silver", "hourGold", "hourSilver", "roi"]] == ["0"] * 5
      and not ev(B + ".filterReset:IsEnabled()"))
run('VendorProfit.BestPanel._test.SetFilter("prof:186", true)')
run_m, ev_m = route_client("VendorProfitCharDB = { bestMinimums = { profit = 12345, roi = 25, perHour = 123400 } }")
run_m('VendorProfit.Panel.Show("best")')
check("minimums are saved per character, shown in their boxes next time (copper saved before the box went: left out)",
      [ev_m("VendorProfit.BestPanel._test.Frame().minimums." + k + ":GetText()") for k in ["gold", "silver", "hourGold", "hourSilver", "roi"]]
      == ["1", "23", "12", "34", "25"] and ev_m("({ (function() return VendorProfit.BestPanel.Minimums() end)() })[1]") == 12300)
JOINED = 8 + 2 + max(ev_m('VendorProfit.Columns.Measure("and", "GameFontNormal")'), ev_m('VendorProfit.Columns.Measure("or", "GameFontNormal")')) + 18 + 8
check("the window is wide enough for the bottom row and the size grip, however narrow the columns",
      ev_m("VendorProfitPanel:GetWidth()") - 2 * 16 >=
      ev_m('VendorProfit.Columns.Measure(VendorProfit.L.BEST_MIN_PROFIT, "GameFontNormalSmall")') + 10 + 47 + 9 + 36
      + JOINED + ev_m('VendorProfit.Columns.Measure(VendorProfit.L.BEST_MIN_PER_HOUR, "GameFontNormalSmall")') + 10 + 47 + 9 + 36
      + JOINED + ev_m('VendorProfit.Columns.Measure(VendorProfit.L.BEST_MIN_ROI, "GameFontNormalSmall")') + 10 + 47 + 16)
check("the minimum boxes as wide as 4 digits (or 2) and their unit",
      ev_m("VendorProfit.BestPanel._test.Frame().minimums.gold:GetWidth()") == 47
      and ev_m("VendorProfit.BestPanel._test.Frame().minimums.silver:GetWidth()") == 36
      and ev_m("VendorProfit.BestPanel._test.Frame().minimums.roi:GetWidth()") == 47)
# Filters: profitable only, and skill-up colors, from the game's filter dropdown.
run('__stub.recipes[2670].difficulty = 0; __stub.recipes[3328].difficulty = 1; __stub.recipes[2671].difficulty = 2; __stub.recipes[9102].difficulty = 3')
run('if __stub.recipe and __stub.recipe.recipeID == 2670 then __stub.recipe.difficulty = 0 end')
run('VendorProfit.BestPanel.Refresh()')
F = B + ".filter"
def menu():
    run(F + ':Click()')
    items = [(i.text, i.title or False) for i in ev("__stub.Menu(nil)").values()]
    run('__stub.menu:Hide(); __stub.Advance(1)')
    return items
check("a Filter button in the page's style (not the game's dropdown) opens the menu: profitable only, hot only, skill-up colors, professions",
      ev(F + ".__text") == "Filter (1)" and [t for t, _ in menu()] ==
      ["Profitable only", "Hot only", "Skill up", "|cffff8040Guaranteed|r", "|cffffff00Likely|r", "|cff40bf40Unlikely|r",
       "|cff808080Closed professions:|r", "|cff808080colors as last seen.|r",
       "Professions", "Blacksmithing", "Mining"])
run(F + ':Click()')
check("...the shown professions ticked: Mining was unticked", [i.checked() for i in ev("__stub.Menu(nil)").values() if i.checked][-2:] == [True, False])
run('__stub.menu:Hide(); __stub.Advance(1)')
check("names in their skill-up color, as the professions window shows them",
      "|cffff8040Rough Bronze Cuirass|r" in best()[0] and "|cffffff00Rough Bronze Shoulders|r" in best()[1])
check("no skill up: left white, not gray", "|Ticon2902:0|t Plain Ring |" in best()[4])
check("an unticked profession counts as a filter: the reset X is on", ev(B + ".filterReset:IsShown()")
      and ev(B + ".filterReset:IsEnabled()") and not ev(B + ".filterReset.icon.__desaturated"))
run(F + ':Click()')
check("the menu opens under the button, not at the mouse", ev("__stub.menu.__point[1]") == "TOPLEFT"
      and ev("__stub.menu.__point[2] == " + F) and ev("__stub.menu.__point[3]") == "BOTTOMLEFT")
run(F + ':Click()')
check("clicking Filter again closes it", not ev("__stub.menu:IsShown()"))
run('__stub.Advance(1); ' + F + ':Click(); __stub.menu:Hide(); ' + F + ':Click()')
check("a click that the game already used to close the menu doesn't reopen it", not ev("__stub.menu:IsShown()"))
run('__stub.Advance(1)')
check("Scan sits on the heading's line, apart from the list controls", ev(B + ".scan.__point[5]") == -38)
def toggle(n):
    run(F + ':Click()')
    run('local items = __stub.Menu(nil); items[%d].toggle()' % n)
    run('__stub.menu:Hide(); __stub.Advance(1)')
toggle(1)
check("profitable only: the losing vest and the unpriced ones go, places kept",
      [l.split(" | ")[0].split("|t ")[0] for l in best()] == ["|Ticon2866:0", "|Ticon2865:0"])
run(F + ':Click()')
check("the checkbox shows it's on, and it's saved", ev("__stub.Menu(nil)[1].checked()") and ev("VendorProfitCharDB.bestFilters.profitable"))
run('__stub.menu:Hide(); __stub.Advance(1)')
check("the button says how many are on, and the reset X is on", ev(F + ".__text") == "Filter (2)" and ev(B + ".filterReset:IsEnabled()"))
toggle(1)
toggle(4)
check("guaranteed only: just the orange recipe", len(best()) == 1 and "Rough Bronze Cuirass" in best()[0])
toggle(6)
check("guaranteed or unlikely: orange and green", [("Cuirass" in l, "Vest" in l) for l in best()] == [(True, False), (False, True)])
run(B + '.filterReset:Click()')
check("the red X resets them all, every profession ticked again, and grays out", len(best()) == 5 + 3
      and ev("VendorProfitCharDB.bestFilters") is None
      and not ev(B + ".filterReset:IsEnabled()") and ev(F + ".__text") == "Filter")
check("...two professions shown: a plain title", ev(B + ".heading:GetText()") == "Best Crafts")
def reset_filters():
    run(B + '.filterReset:Click()')
    run('VendorProfit.BestPanel._test.SetFilter("prof:186", true)')
run('VendorProfit.BestPanel._test.SetFilter("prof:186", true)')
toggle(1); toggle(6); run(B + '.search:Type("cuirass")')
check("nothing passes: says so", best() == [] and 'No recipes match "cuirass".' in ev(B + ".status:GetText()"))
run(B + '.search:Type("")')
check("...and with no search text, that it's the filters", best() == [] and "No recipes pass the filters." in ev(B + ".status:GetText()"))
reset_filters()
run('__stub.recipes[3328].difficulty = nil; VendorProfitCharDB.professions[164].recipes[3328].skillUp = nil; VendorProfit.BestPanel.Refresh()')
toggle(5)
check("a recipe whose color isn't known (live or saved) can't pass a skill-up filter, and it says why",
      best() == [] and "no skill-up color yet: open their profession once" in ev(B + ".status:GetText()"))
reset_filters()
run('for _, id in ipairs({ 2670, 3328, 2671, 9102 }) do if __stub.recipes[id] then __stub.recipes[id].difficulty = nil end end')
run('if __stub.recipe then __stub.recipe.difficulty = nil end; VendorProfit.BestPanel.Refresh()')
check("unpriced ones can still be queued and shown", ev("VendorProfit.BestPanel._test.Row(4).queue:IsShown()") and ev("VendorProfit.BestPanel._test.Row(4).hit:IsShown()"))
# The room for 14 rows (and the favorites' divider) however few are listed, so
# the window doesn't jump as you search or filter; the box as tall as its rows.
check("the list scrolls: a scroll box filling the page, 14 rows tall with 5 listed, no scroll bar",
      ev(B + ".scroll.__scrollChild == " + B + ".list")
      and ev(B + ".scroll:GetHeight()") == 14 * 22 + 7 and ev(B + ".list:GetHeight()") == 5 * 22
      and ev(B + ".scroll.back:GetHeight()") == 14 * 22 + 7 + 12 and ev(B + ".scroll.back.__color[4]") == 0.35
      and not ev(B + ".scroll.ScrollBar:IsShown()"))
# The bar's range left at an older, longer list's (the game doesn't always
# update it), as in game: the wheel scrolled on into nothing.
run(B + ".scroll.ScrollBar:SetMinMaxValues(0, 500); VendorProfit.BestPanel.Refresh(); " + B + ".scroll:MouseWheel(-5)")
check("...and the mouse wheel can't scroll it past its end into nothing", ev(B + ".scroll:GetVerticalScroll()") == 0)
# The game's template, on a range change, setting the bar to an older,
# longer list's range and showing it (as after a filter cut the list short).
run('''
    local s = VendorProfit.BestPanel._test.Frame().scroll
    s.ScrollBar:SetMinMaxValues(0, 500); s.ScrollBar:Show()
    s:GetScript("OnScrollRangeChanged")(s, 0, 500)
    s:MouseWheel(-5)
''')
check("...nor after the game's template sets the bar to an older list's range: no bar, no scrolling",
      not ev(B + ".scroll.ScrollBar:IsShown()") and ev(B + ".scroll:GetVerticalScroll()") == 0)
run(B + '.scroll:SetVerticalScroll(40)')
run(B + '.tabs.auction:Click()')
check("auction tab: no auction price for the ring; scrolled back to the top", best()[4].endswith("no auction price|r")
      and ev(B + ".scroll:GetVerticalScroll()") == 0)
run(B + '.tabs.vendor:Click()')
# Many recipes: the list shows 14 at a time.
many = ", ".join('{ recipeID = %d, itemLink = "item:2866", quantityMin = 1, reagents = { { itemID = 2841, quantity = 7 } } }' % (20000 + i) for i in range(20))
run('__stub.OpenProfession(164, "Blacksmithing", { %s }); __stub.Advance(1)' % many)
R18 = "VendorProfit.BestPanel._test.Row(18)"
check("only the rows in view are filled in (setting hundreds of rows' text on every redraw made crafting stutter)",
      "Rough Bronze Cuirass" in ev("VendorProfit.BestPanel._test.Row(1).left:GetText()") and ev(R18 + ".left:GetText()") == ""
      and ev(R18 + ".entry") is not None)
run(B + '.scroll:SetVerticalScroll(6 * 22); ' + B + '.scroll.__scripts.OnVerticalScroll(' + B + '.scroll, 6 * 22)')
check("...the rest as they scroll into view", "Rough Bronze Cuirass" in ev(R18 + ".left:GetText()")
      and ev(R18 + ".queue:IsShown()"))
run(B + '.scroll:SetVerticalScroll(0)')
check("20 recipes: all there, 14 rows tall, the rest scrolls", len(best()) == 20
      and ev(B + ".scroll:GetHeight()") == 14 * 22 + 7 and ev(B + ".list:GetHeight()") == 20 * 22)

# The size grip: drag it down for more rows, up for fewer, a whole row at a time.
GRIP = B + ".grip"
run(B + '.__top = 800; __stub.cursorY = 500')
panel_height = lambda: ev("VendorProfitPanel:GetHeight()")
before = panel_height()
check("a size grip in the bottom right corner", ev(GRIP + ".__point[1]") == "BOTTOMRIGHT"
      and "SizeGrabber" in ev(GRIP + ".__normal"))
run(GRIP + '.__scripts.OnMouseDown(' + GRIP + ', "LeftButton")')
run('__stub.cursorY = 500 - 30; ' + GRIP + '.__scripts.OnUpdate(' + GRIP + ')')
check("dragged down a row and a bit: one more row, the window a row taller", ev("VendorProfitCharDB.bestRows") == 15
      and ev(B + ".scroll:GetHeight()") == 15 * 22 + 7 and panel_height() == before + 22)
run('__stub.cursorY = 500 + 2000; ' + GRIP + '.__scripts.OnUpdate(' + GRIP + ')')
chrome = 94 + 7 + 8 + 20 + 8 + 12 + 16
fewest = -(-(ev("VendorProfit.Panel.MinHeight()") - chrome) // 22)
check("dragged far up: no shorter than the side tabs need", ev("VendorProfitCharDB.bestRows") == fewest
      and panel_height() >= ev("VendorProfit.Panel.MinHeight()") and panel_height() - ev("VendorProfit.Panel.MinHeight()") < 22)
run('__stub.cursorY = 500 - 5000; ' + GRIP + '.__scripts.OnUpdate(' + GRIP + ')')
check("dragged far down: no lower than the bottom of the screen", ev("VendorProfitCharDB.bestRows") == (800 - chrome) // 22)
run(GRIP + '.__scripts.OnMouseUp(' + GRIP + ', "LeftButton")')
check("let go: the drag stops", ev(GRIP + '.__scripts.OnUpdate') is None)
run('VendorProfitCharDB.bestRows = nil; VendorProfit.BestPanel.Refresh()')
check("...back to 14", ev(B + ".scroll:GetHeight()") == 14 * 22 + 7)
run('__stub.OpenProfession(164, "Blacksmithing", { %s, %s, %s }); __stub.Advance(1)' % (CUIRASS, SHOULDERS, VEST))
check("vendor tab lit", ev(B + ".tabs.vendor.__lit") and not ev(B + ".tabs.auction.__lit"))
run(B + ".tabs.auction:Click()")
check("auction tab: after the cut, 1235 - 438 and 665 - 313",
      best()[:2] == ["|Ticon2866:0|t Rough Bronze Cuirass | |cffffffff7s 97c|r",
                     "|Ticon2865:0|t Rough Bronze Shoulders | |cffffffff3s 52c|r"])
run(B + ".tabs.vendor:Click()")
check("says prices are Auctionator's", "Prices from Auctionator's last scan." in ev(B + ".status:GetText()"))

# Favorites: a star before the name; favorites first, sorted among themselves.
item_order = lambda: [ev("VendorProfit.BestPanel._test.Row(%d).hit.recipe.item" % i) for i in range(1, len(best()) + 1)]
star = lambda i: "VendorProfit.BestPanel._test.Row(%d).favorite" % i
check("no favorites: the stars are hidden, the auction house's star", item_order() == [2866, 2865, 2867]
      and ev(star(1) + ":GetAlpha()") == 0 and ev(star(1) + ".icon.__atlas") == "auctionhouse-icon-favorite")
run('local hit = VendorProfit.BestPanel._test.Row(1).hit; hit:GetScript("OnEnter")(hit)')
check("...shown, faded, while the mouse is on the row", ev(star(1) + ":GetAlpha()") == 1 and ev(star(1) + ".icon.__desaturated"))
run('local hit = VendorProfit.BestPanel._test.Row(1).hit; hit:GetScript("OnLeave")(hit)')
check("...and hidden again when it leaves", ev(star(1) + ":GetAlpha()") == 0)
check("the star leads the name column, under the heading's start, centered on the name's line",
      ev(star(1) + ".__point[1]") == "RIGHT" and ev(star(1) + ".__point[2] == VendorProfit.BestPanel._test.Row(1).left")
      and ev(star(1) + ".__point[3]") == "LEFT" and ev(star(1) + ".__point[5]") == 0
      and ev("VendorProfit.BestPanel._test.Row(1).left.__point[4]") - 4 - ev(star(1) + ":GetWidth()") == 0
      and ev(B + ".nameHeading.__point[4]") == ev(B + ".scroll.__point[4]"))
check("no favorites: no divider", not ev(B + ".favoritesDivider:IsShown()"))
check("the star is as tall as the item icon (the font's height), in the atlas's shape",
      ev(star(1) + ":GetHeight()") == 10 and ev(star(1) + ":GetWidth()") == 11)
run(star(3) + ':GetScript("OnEnter")(' + star(3) + ')')
check("hovering a star says what it does", ev("GameTooltip.lines[1].left") == "Favorite: keep it at the top of the list.")
run(star(3) + ':Click()')
check("starring the losing vest: it goes to the top, saved per character", item_order() == [2867, 2866, 2865]
      and ev("VendorProfitCharDB.bestFavorites[2671]") and ev(star(1) + ":GetAlpha()") == 1
      and not ev(star(1) + ".icon.__desaturated"))
run(star(3) + ':Click()')
check("two favorites: sorted by profit among themselves, above the rest", item_order() == [2865, 2867, 2866])
check("...with a gold line between them and the rest", ev(B + ".favoritesDivider:IsShown()")
      and ev(B + ".favoritesDivider.__point[5]") == -46)
# Row 2's buttons end 20 down its 22 (at -42); then 4, the line (-46), 4, and row 3 at -51.
check("...with as much room above it as below, the rows after it pushed down",
      ev("VendorProfit.BestPanel._test.Row(3).queue.__point[5]") == -51 and ev("VendorProfit.BestPanel._test.Row(2).queue.__point[5]") == -22
      and ev("VendorProfit.BestPanel._test.Row(3).left.__point[5]") == -55 and ev(B + ".list:GetHeight()") == 3 * 22 + 7)
run(star(3) + ':Click()')
check("everything a favorite: no line, no gap", not ev(B + ".favoritesDivider:IsShown()")
      and ev("VendorProfit.BestPanel._test.Row(3).queue.__point[5]") == -44)
run(star(1) + ':Click()')
run(B + '.profitHeading:Click()')
check("sorting the other way: favorites still first, each group reversed", item_order() == [2867, 2865, 2866])
run('VendorProfitCharDB.bestSort = nil; VendorProfit.BestPanel.Refresh()')
run(star(1) + ':GetScript("OnEnter")(' + star(1) + ')')
check("a favorite's star offers to remove it", ev("GameTooltip.lines[1].left") == "Remove from favorites.")
run("GameTooltip:Hide()")
run(star(1) + ':Click(); ' + star(1) + ':Click()')
check("unstarred: back in profit order, nothing saved", item_order() == [2866, 2865, 2867]
      and ev("VendorProfitCharDB.bestFavorites") is None)

# Ctrl on a row: priced as the exact recipe (reagents bought, never crafted),
# in place: the order doesn't change.
ROW = lambda i: "VendorProfit.BestPanel._test.Row(%d)" % i
def mouse_on(i):
    run('for _, row in ipairs({ %s }) do row.area.__mouseOver = false end' % ", ".join(ROW(n) for n in (1, 2, 3)))
    if i:
        run(ROW(i) + '.area.__mouseOver = nil')
    run(B + '.__scripts.OnUpdate(' + B + ')')
exact = lambda i: ev("VendorProfit.BestCrafts.PriceRecipe(%s.entry.recipe, 'vendor', nil, true)" % ROW(i))
cheapest = [ev(ROW(i) + ".investment:GetText()") for i in (1, 2, 3)]
mouse_on(2)
check("Ctrl not held: nothing changes", [ev(ROW(i) + ".investment:GetText()") for i in (1, 2, 3)] == cheapest)
lit = lambda: [i for i in (1, 2, 3) if ev(ROW(i) + ".highlight:IsShown()")]
check("the row under the mouse is lit, with the game's list highlight, under its text and buttons",
      lit() == [2] and ev(ROW(2) + ".highlight.__texture") == "Interface\\QuestFrame\\UI-QuestTitleHighlight"
      and ev(ROW(2) + ".highlight.__blend") == "ADD" and ev(ROW(2) + ".highlight.__parent == " + B + ".list"))
mouse_on(3)
check("...the light follows the mouse", lit() == [3])
run(B + '.scroll.__mouseOver = false; ' + B + '.__scripts.OnUpdate(' + B + ')')
check("...and goes off the list with it", lit() == [])
run(B + '.scroll.__mouseOver = nil')
run('__stub.ctrl = true')
mouse_on(1)
e = exact(1)
check("Ctrl on the cuirass: its exact cost (7 bronze bars bought, 12s 39c, not smelted for 4s 38c), profit and ROI",
      e.cost == 1239 and ev(ROW(1) + ".investment:GetText()") == ev("VendorProfit.FormatMoney(1239)")
      and ev(ROW(1) + ".right:GetText()") == ev("VendorProfit.FormatMoney(%d)" % e.profit)
      and ev(ROW(1) + ".roi:GetText()") == ev("VendorProfit.FormatROI(%s)" % repr(e.roi))
      and ev(ROW(1) + ".left:GetText()").endswith(" |cff808080(exact)|r"))
check("...in place: the order doesn't change, the other rows don't either", item_order() == [2866, 2865, 2867]
      and [ev(ROW(i) + ".investment:GetText()") for i in (2, 3)] == cheapest[1:])
mouse_on(2)
check("moving to the next row: it shows its exact cost, the first goes back",
      ev(ROW(2) + ".investment:GetText()") == ev("VendorProfit.FormatMoney(885)")
      and ev(ROW(1) + ".investment:GetText()") == cheapest[0] and "(exact)" not in ev(ROW(1) + ".left:GetText()"))
run(B + '.scroll.__mouseOver = false; ' + B + '.__scripts.OnUpdate(' + B + ')')
check("off the list: back to the cheapest route", [ev(ROW(i) + ".investment:GetText()") for i in (1, 2, 3)] == cheapest)
run(B + '.scroll.__mouseOver = nil')
mouse_on(1)
run('__stub.ctrl = false; ' + B + '.__scripts.OnUpdate(' + B + ')')
check("Ctrl let go: back to the cheapest route", [ev(ROW(i) + ".investment:GetText()") for i in (1, 2, 3)] == cheapest)

# Ctrl-click +: queues the exact recipe; Ctrl-click -: takes it off that one.
run('VendorProfit.Order.Clear(); __stub.ctrl = true')
run(ROW(1) + '.queue:Click()')
run('__stub.ctrl = false')
run(ROW(1) + '.queue:Click()')
entries = lambda: [(x.recipeID, x.exact or False, x.crafts) for x in ev("VendorProfit.Order.Entries()").values()]
check("Ctrl-click + queues the exact recipe; a plain click the cheapest route, separately",
      entries() == [(2670, True, 1), (2670, False, 1)] and ev(ROW(1) + ".queued:GetText()") == "2")
run('__stub.ctrl = true')
run(ROW(1) + '.unqueue:Click()')
check("Ctrl-click - takes it off the exact recipe", entries() == [(2670, False, 1)])
run(ROW(1) + '.unqueue:Click()')
check("...and does nothing with no exact one queued", entries() == [(2670, False, 1)])
run('__stub.ctrl = false; VendorProfit.Order.Clear(); ' + B + '.__scripts.OnUpdate(' + B + ')')

# Cheapest or Exact: how the whole list prices crafts, beside Auction and Vendor.
MODES = B + ".modes"
check("Cheapest and Exact buttons after Vendor, the search after them; Cheapest lit to start",
      ev(MODES + ".cheapest.__point[2] == " + B + ".tabs.vendor") and ev(MODES + ".exact.__point[2] == " + MODES + ".cheapest")
      and ev(B + ".search.__point[2] == " + MODES + ".exact")
      and ev(MODES + ".cheapest.__lit") and not ev(MODES + ".exact.__lit"))
run(MODES + '.exact:Click()')
by_item = lambda: {ev(ROW(i) + ".hit.recipe.item"): ev(ROW(i) + ".investment:GetText()") for i in (1, 2, 3)}
check("Exact: every row priced as the exact recipe (the cuirass's bars bought: 12s 39c), saved per character",
      by_item()[2866] == ev("VendorProfit.FormatMoney(1239)") and ev("VendorProfitCharDB.bestExact") == True
      and ev(MODES + ".exact.__lit") and not ev(MODES + ".cheapest.__lit")
      and "(exact)" not in ev(ROW(1) + ".left:GetText()"))
row_of = lambda item: next(i for i in (1, 2, 3) if ev(ROW(i) + ".hit.recipe.item") == item)
c = row_of(2866)
run('__stub.ctrl = true')
mouse_on(c)
check("...Ctrl shows the other way: the cheapest route, marked so", ev(ROW(c) + ".investment:GetText()") == cheapest[0]
      and ev(ROW(c) + ".left:GetText()").endswith(" |cff808080(cheapest)|r"))
run('__stub.ctrl = false; ' + B + '.__scripts.OnUpdate(' + B + ')')
run(ROW(c) + '.hit:GetScript("OnEnter")(' + ROW(c) + '.hit)')
check("...and the name's tooltip says so", [l.left for l in ev("GameTooltip.lines").values()][-1]
      == "Hold Ctrl on a row to price it along its cheapest route: its reagents crafted where that's cheaper.")
run("GameTooltip:Hide()")
run(ROW(c) + '.queue:Click(); __stub.ctrl = true')
run(ROW(c) + '.queue:Click(); __stub.ctrl = false')
check("+ queues the exact recipe; Ctrl-click +, the cheapest route", entries() == [(2670, True, 1), (2670, False, 1)])
run('__stub.ctrl = true')
run(ROW(c) + '.unqueue:Click()')
check("Ctrl-click - takes off the one queued the other way (the cheapest route)", entries() == [(2670, True, 1)])
run('__stub.ctrl = false; VendorProfit.Order.Clear(); ' + B + '.__scripts.OnUpdate(' + B + ')')
run(MODES + '.cheapest:Click()')
check("Cheapest again: back to the cheapest routes, nothing saved", ev("VendorProfitCharDB.bestExact") is None
      and by_item()[2866] == cheapest[0])

# Rankings are kept until what they're worked out from changes: a craft's burst
# of events (the cast ending, bags, money, the profession's list) doesn't rank
# every recipe again. A ranking kept is the same list as before.
run('local f = VendorProfit.BestCrafts.Rank; VendorProfit.BestCrafts.Rank = function(...) local r, l = f(...); __ranking = r; return r, l end')
def ranked_again(action):
    run('VendorProfit.BestPanel.Refresh(); __before = __ranking')
    run(action)
    run('VendorProfit.BestPanel.Refresh()')
    return not ev("__ranking == __before")
run('__redraws = 0; local f = VendorProfit.Panel.Refresh; VendorProfit.Panel.Refresh = function(...) __redraws = __redraws + 1 return f(...) end')
run('for _, e in ipairs({ "UNIT_SPELLCAST_START", "UNIT_SPELLCAST_STOP", "BAG_UPDATE_DELAYED", "PLAYER_MONEY", "TRADE_SKILL_LIST_UPDATE" }) do __stub.Fire(e, "player") end')
check("a craft's casts, bags, money and list updates don't redraw Best Crafts at all (they're for the Shopping List)",
      ev("__redraws") == 0)
run('VendorProfit.Order.AddRecipe({ itemID = 2866, recipeID = 2670, profession = "Blacksmithing", count = 1, reagents = {} }, 1)')
check("...the order changing does, once (Q)", ev("__redraws") == 1 and ev(ROW(1) + ".queued:GetText()") == "1")
run('VendorProfit.Order.Clear(); __redraws = 0')
run('VendorProfit.History.Bought(4444, 1, 100, "vendor")')
check("...the history changing without a sale (a purchase, a craft's costs) doesn't", ev("__redraws") == 0)
run('VendorProfit.History.Sold(4444, 1, 500, "auction")')
check("...a sale does, once (7d)", ev("__redraws") == 1 and ev("VendorProfit.History.Heat()[4444].sold") == 1)
# The recipes saved again after a craft (the profession's list updating):
# only the skill-up colors are read again, and only a change redraws.
run('__schematics = 0; local f = C_TradeSkillUI.GetRecipeSchematic; C_TradeSkillUI.GetRecipeSchematic = function(...) __schematics = __schematics + 1 return f(...) end')
run('__stub.Advance(1); __redraws = 0; __schematics = 0; __stub.Fire("TRADE_SKILL_LIST_UPDATE"); __stub.Advance(1)')
check("after a craft with no skill-up: saved again from the colors alone, and nothing redrawn",
      ev("__redraws") == 0 and ev("__schematics") == 0 and ev("VendorProfit.Recipes.LastScan()") is not None)
run('__stub.recipes[2670].difficulty = 0; __stub.recipe.difficulty = 0; __redraws = 0; __stub.Fire("TRADE_SKILL_LIST_UPDATE"); __stub.Advance(1)')
# (One schematic read is the professions window's own Vendor Profit line
# redrawing for the selected recipe, not the save.)
check("...a skill-up changing a color: redrawn once, in the new color", ev("__redraws") == 1 and ev("__schematics") <= 1
      and "|cffff8040Rough Bronze Cuirass|r" in ev(ROW(row_of(2866)) + ".left:GetText()"))
run('__stub.recipes[2670].difficulty = nil; __stub.recipe.difficulty = nil; __redraws = 0; __stub.Fire("TRADE_SKILL_SHOW"); __stub.Advance(1)')
check("opening the window saves in full (what each recipe makes and uses) and redraws", ev("__schematics") > 0 and ev("__redraws") >= 1)
check("crafting's events redraw Best Crafts without ranking every recipe again",
      not ranked_again('for _, e in ipairs({ "UNIT_SPELLCAST_START", "UNIT_SPELLCAST_STOP", "BAG_UPDATE_DELAYED", "PLAYER_MONEY" }) do __stub.Fire(e, "player") end')
      and len(best()) == 3)
check("...nor the profession's list updating after a craft, its recipes the same",
      not ranked_again('__stub.Fire("TRADE_SKILL_LIST_UPDATE"); __stub.Advance(1)'))
before = ev(ROW(1) + ".investment:GetText()")
check("...nor a price changing with nothing to say so",
      not ranked_again('__stub.auctionPrices[2770] = 1; __stub.auctionPrices[2771] = 1'))
check("Auctionator's prices changing (its scans say so): ranked again at the new prices",
      ranked_again('__stub.PricesChanged()') and ev(ROW(1) + ".investment:GetText()") != before)
check("a vendor opening (its prices): ranked again", ranked_again('__stub.OpenMerchant({})'))
run('__stub.CloseMerchant()')
check("a minute on, in case a price changed with nothing to say so: ranked again", ranked_again('__stub.Advance(61)'))
check("a recipe gone from the profession: ranked again",
      ranked_again('__stub.OpenProfession(164, "Blacksmithing", { %s, %s }); __stub.Advance(1)' % (CUIRASS, SHOULDERS))
      and len(best()) == 2)
run('__stub.OpenProfession(164, "Blacksmithing", { %s, %s, %s }); __stub.Advance(1)' % (CUIRASS, SHOULDERS, VEST))
check("scan off away from the auction house", not ev(B + ".scan:IsEnabled()")
      and ev(B + ".scan.tooltip") == "Open the auction house to look up live prices.")

# Show and Queue.
run('__stub.professionsTab = 2; VendorProfit.BestPanel._test.Row(2).hit:GetScript("OnMouseUp")(VendorProfit.BestPanel._test.Row(2).hit, "LeftButton")')
check("clicking the name selects the recipe in the professions window directly, on its recipes tab, without asking the server",
      ev("__stub.selectedRecipe") == 3328 and ev("__stub.professionsTab") == 1 and ev("__stub.openedRecipe") is None)
run('ProfessionsFrame.CraftingPage.SelectRecipe = nil; VendorProfit.BestPanel._test.Row(2).hit:GetScript("OnMouseUp")(VendorProfit.BestPanel._test.Row(2).hit, "LeftButton")')
check("...falling back to opening it through the game", ev("__stub.openedRecipe") == 3328)
run("function ProfessionsFrame.CraftingPage:SelectRecipe(info) __stub.selectedRecipe = info.recipeID end; __stub.openedRecipe = nil")
run("VendorProfit.BestPanel._test.Row(1).queue:Click()")
check("Queue adds one craft to the shopping order",
      ev("VendorProfit.Order.Entries()[1].recipeID") == 2670 and ev("VendorProfit.Order.Entries()[1].crafts") == 1
      and ev("VendorProfit.Order.Entries()[1].profession") == "Blacksmithing")
check("...shown in its Q column, with - on", ev("VendorProfit.BestPanel._test.Row(1).queued:GetText()") == "1"
      and ev("VendorProfit.BestPanel._test.Row(1).unqueue:IsEnabled()"))
run("VendorProfit.BestPanel._test.Row(1).queue:Click(); VendorProfit.BestPanel._test.Row(1).queue:Click()")
check("+ counts up", ev("VendorProfit.BestPanel._test.Row(1).queued:GetText()") == "3" and ev("VendorProfit.Order.Entries()[1].crafts") == 3)
run("VendorProfit.BestPanel._test.Row(1).unqueue:Click()")
check("- takes one off", ev("VendorProfit.BestPanel._test.Row(1).queued:GetText()") == "2" and ev("VendorProfit.Order.Entries()[1].crafts") == 2)
run("__stub.shift = true; VendorProfit.BestPanel._test.Row(1).queue:Click()")
check("shift-click +: five more", ev("VendorProfit.Order.Entries()[1].crafts") == 7
      and any("queued 5 x Rough Bronze Cuirass" in p for p in ev("__stub.printed").values()))
run("VendorProfit.BestPanel._test.Row(1).unqueue:Click()")
check("shift-click -: five fewer", ev("VendorProfit.Order.Entries()[1].crafts") == 2)
run("VendorProfit.BestPanel._test.Row(1).unqueue:Click(); __stub.shift = false")
check("...fewer than five left: the recipe comes off", ev("#VendorProfit.Order.Entries()") == 0)
run("VendorProfit.BestPanel._test.Row(1).queue:Click(); VendorProfit.BestPanel._test.Row(1).queue:Click()")
check("recipes not queued show a dash", ev("VendorProfit.BestPanel._test.Row(2).queued:GetText()") == "|cff808080-|r")
# Sorting by Q: every recipe, priced or not; ties keep the ranking.
run("VendorProfit.BestPanel._test.Row(3).queue:Click()")
run(B + ".queuedHeading:Click()")
check("sort by Q: most queued first, ties in ranking order",
      [l.split(" | ")[0].split("|t ")[-1] for l in best()][:3] == ["Rough Bronze Cuirass", "Copper Chain Vest", "Rough Bronze Shoulders"]
      and "Arrow-Down" in ev(B + ".queuedHeading.text:GetText()"))
run(B + ".queuedHeading:Click()")
check("again: fewest first", [l.split(" | ")[0].split("|t ")[-1] for l in best()][-1] == "Rough Bronze Cuirass")
run('VendorProfitCharDB.bestSort = nil; VendorProfit.BestPanel.Refresh()')
run("VendorProfit.Order.Clear(); VendorProfit.BestPanel._test.Row(1).queue:Click(); VendorProfit.BestPanel._test.Row(1).unqueue:Click()")
check("- on the last craft takes the recipe off the order", ev("#VendorProfit.Order.Entries()") == 0
      and ev("VendorProfit.BestPanel._test.Row(1).queued:GetText()") == "|cff808080-|r" and not ev("VendorProfit.BestPanel._test.Row(1).unqueue:IsEnabled()"))

# AH: your own auctions of what each recipe makes, read at the auction house.
run('__stub.ah.owned = { { itemID = 2866, quantity = 3 }, { itemID = 2866, quantity = 2 }, { itemID = 2865, quantity = 4, sold = true } }')
run('__stub.OpenAH(); __stub.Advance(1)')
check("opening the auction house reads your auctions: active ones added up, sold ones left out",
      ev("__stub.ah.ownedQueries") == 1 and ev("VendorProfit.BestPanel._test.Row(1).auctions:GetText()") == "5" and ev("VendorProfit.BestPanel._test.Row(2).auctions:GetText()") == "|cff808080-|r")
run('__stub.ah.owned[#__stub.ah.owned + 1] = { itemID = 2865, quantity = 1 }; __stub.Fire("AUCTION_HOUSE_AUCTION_CREATED"); __stub.Advance(1)')
check("posting reads them again", ev("__stub.ah.ownedQueries") == 2 and ev("VendorProfit.BestPanel._test.Row(2).auctions:GetText()") == "1")
run('__stub.Fire("AUCTION_HOUSE_AUCTION_CREATED"); __stub.Fire("AUCTION_CANCELED"); __stub.Advance(1)')
check("...once for changes close together", ev("__stub.ah.ownedQueries") == 3)
run('for i = 1, 4 do __stub.Fire("AUCTION_HOUSE_AUCTION_CREATED"); __stub.Advance(0.3) end')
check("...a multisell (auctions created one at a time): once, after the last", ev("__stub.ah.ownedQueries") == 3)
run('__stub.Advance(1)')
check("...then read", ev("__stub.ah.ownedQueries") == 4)
check("no hold on the auction house when nothing's posting", not ev("VendorProfit.AuctionHouse.IsHeld()"))
run('''
    __stub.__held = true
    VendorProfit.AuctionHouse.AddHold(function() return __stub.__held end)
    __stub.Fire("AUCTION_HOUSE_AUCTION_CREATED")
''')
run('__stub.Advance(3)')
check("...not while something holds the auction house (the Post step posting needs its requests)",
      ev("__stub.ah.ownedQueries") == 4)
run('__stub.__held = false; __stub.Advance(1)')
check("...but once it's done", ev("__stub.ah.ownedQueries") == 5)
run(B + ".auctionsHeading:Click()")
check("sort by AH: most up for auction first", [l.split(" | ")[0].split("|t ")[-1] for l in best()][:2] == ["Rough Bronze Cuirass", "Rough Bronze Shoulders"]
      and "Arrow-Down" in ev(B + ".auctionsHeading.text:GetText()"))
run('VendorProfitCharDB.bestSort = nil; __stub.CloseAH(); __stub.ah.owned = {}; VendorProfit.BestPanel.Refresh()')
check("away from the auction house: the last counts seen", ev("VendorProfit.BestPanel._test.Row(1).auctions:GetText()") == "5" and ev("VendorProfit.Auctions._test.Time()") is not None)
check("...and stays on Best Crafts", ev("VendorProfit.BestPanel.IsShown()"))
run("VendorProfit.Order.Clear()")

# Every unique item across the profession's trees.
items = list(ev("VendorProfit.BestCrafts.Items(164)").values())
check("unique items of every recipe's tree, merged",
      items == [CUIRASS_ID, BRONZE_BAR, COPPER_BAR, TIN_BAR, COPPER_ORE, TIN_ORE, 2867, 2865])

# Scan at the auction house: bronze bars listed at 40c (cheaper than smelting).
run('''
    __stub.ah.listings[2841] = { { unitPrice = 40, quantity = 50 }, { unitPrice = 45, quantity = 50 } }
    __stub.ah.listings[2840] = { { unitPrice = 70, quantity = 50 } }
    __stub.ah.listings[3576] = { { unitPrice = 75, quantity = 50 } }
    __stub.ah.listings[2770] = { { unitPrice = 50, quantity = 50 } }
    __stub.ah.listings[2866] = { { unitPrice = 1300, quantity = 3 } }
    __stub.items["item:2865"].bind = 1
''')
check("batches stay within the server's 100 item limit", ev("VendorProfit.AuctionHouse.BATCH") <= 100)
run("VendorProfit.AuctionHouse.BATCH = 3")
run('__stub.OpenAH()')
check("scan on at the auction house", ev("" + B + ".scan:IsEnabled()"))
run("" + B + ".scan:Click()")
check("scanning", ev("VendorProfit.BestCrafts.IsScanning()") and ev("" + B + ".scan.__text") == "Scanning...")
run('__stub.Advance(2)')
lookups = [list(x.values()) for x in ev("__stub.ah.itemKeySearches").values()]
check("looked up in batches, not one search per item", lookups == [[2866, 2841, 2840], [3576, 2770, 2771], [2867]])
check("bind-on-pickup items not looked up", 2865 not in sum(lookups, []))
check("no per-item searches", ev("#__stub.ah.searches") == 0)
check("done", not ev("VendorProfit.BestCrafts.IsScanning()")
      and "Live prices from" in ev("" + B + ".status:GetText()")
      and "Live prices updated." in ev("" + B + ".status:GetText()"))
check("re-ranked with live prices: bronze bars at 40c, so cuirass 600 - 280 and shoulders 400 - 200",
      best()[:2] == ["|Ticon2866:0|t Rough Bronze Cuirass | |cffffffff3s 20c|r",
                 "|Ticon2865:0|t Rough Bronze Shoulders | |cffffffff2s|r"])
check("items with nothing listed have no auction price now", ev("select(2, VendorProfit.BestCrafts.Prices(2771))") is None)

# Results that aren't ours are ignored; no answer times out; closing the AH stops it.
run('__stub.ah.dropBrowse = true; ' + B + '.scan:Click(); __stub.Advance(1)')
run('__stub.ah.browseResults = { { itemKey = { itemID = 99999 }, minPrice = 1, totalQuantity = 1 } }; __stub.Fire("AUCTION_HOUSE_BROWSE_RESULTS_UPDATED")')
check("someone else's browse results ignored", ev("VendorProfit.BestCrafts.IsScanning()"))
run('__stub.Advance(16)')
check("no answer: stops and says so", not ev("VendorProfit.BestCrafts.IsScanning()")
      and "didn't answer" in ev("" + B + ".status:GetText()"))
run(B + '.scan:Click(); __stub.Advance(1); __stub.CloseAH()')
check("closing the auction house stops a scan", not ev("VendorProfit.BestCrafts.IsScanning()")
      and "closed before the scan finished" in ev("" + B + ".status:GetText()"))
run('__stub.ah.dropBrowse = false')

# At the auction house with something queued, the window stays on Best Crafts,
# and closing the auction house leaves it open.
run('VendorProfit.Order.Clear()')
run('__stub.CloseAH()')
check("open away from the auction house on Best Crafts", ev("VendorProfit.BestPanel.IsShown()"))
run('VendorProfit.BestPanel._test.Row(1).queue:Click(); __stub.OpenAH()')
check("auction house opens with an order: stays on Best Crafts", ev("VendorProfit.Panel.ActiveTab()") == "best" and ev("VendorProfit.Panel.IsShown()"))
run('__stub.CloseAH()')
check("auction house closes: Best Crafts stays open", ev("VendorProfit.BestPanel.IsShown()"))
run('VendorProfit.Panel.Hide(); __stub.OpenAH()')
check("window closed, auction house opens with an order: stays shut", not ev("VendorProfit.Panel.IsShown()"))
run('__stub.CloseAH()')
check("...and when it closes", not ev("VendorProfit.Panel.IsShown()"))
run('VendorProfit.Order.Clear(); VendorProfit.Panel.Show("best")')

# Closing the professions window leaves it open; /vprofit best toggles it.
run('__stub.CloseProfession()')
check("stays open when the professions window closes", ev("VendorProfit.BestPanel.IsShown()"))
check("...still listing the last profession's best crafts", len(best()) == 3)
run('__stub.openedRecipe = nil; VendorProfit.BestPanel._test.Row(1).hit:GetScript("OnMouseUp")(VendorProfit.BestPanel._test.Row(1).hit, "LeftButton")')
check("clicking a name does nothing with the professions window closed", ev("__stub.openedRecipe") is None and ev("__stub.selectedRecipe") == 3328)
check("Queue still works", ev("VendorProfit.BestPanel._test.Row(1).queue:IsEnabled()"))
run('__stub.OpenProfession(164, "Blacksmithing", { %s, %s, %s })' % (CUIRASS, SHOULDERS, VEST))
run('VendorProfit.BestPanel._test.Row(1).hit:GetScript("OnMouseUp")(VendorProfit.BestPanel._test.Row(1).hit, "LeftButton")')
check("reopening the profession: clicking a name shows it again", ev("__stub.selectedRecipe") == 2670)
run('SlashCmdList.VENDORPROFIT("best")')
check("/vprofit best closes it", not ev("VendorProfit.Panel.IsShown()"))
run('SlashCmdList.VENDORPROFIT("best")')
check("...and opens it", ev("VendorProfit.BestPanel.IsShown()"))
run('__stub.tradeSkill.linked = true; VendorProfit.BestPanel.Refresh()')
check("someone else's profession open: still your own saved crafts", len(best()) == 3)
run('__stub.tradeSkill.linked = false')
# Hovering a recipe: what you've made selling its item, all time.
run('''
    local list = VendorProfit.History._test.SalesList()
    list[#list + 1] = { item = 2866, n = 2, cost = 1000, sold = 3000, bought = 1000, how = "auction", time = time() - 60 }
    list[#list + 1] = { item = 2866, n = 1, cost = 200, sold = 300, bought = 200, how = "vendor", time = time() }
    VendorProfit.History._test.SetSales(list)
    VendorProfit.BestPanel.Refresh()
''')
def best_row(item):
    for i in range(1, 10):
        if ev("VendorProfit.BestPanel._test.Row(%d) and VendorProfit.BestPanel._test.Row(%d).hit.recipe and VendorProfit.BestPanel._test.Row(%d).hit.recipe.item" % (i, i, i)) == item:
            return "VendorProfit.BestPanel._test.Row(%d)" % i
R = best_row(2866)
run(R + '.hit:GetScript("OnEnter")(' + R + '.hit)')
tip = [(l.left, l.right) for l in ev("GameTooltip.lines").values()]
check("hovering a recipe: its sales, all time, with profit and ROIs",
      ev("GameTooltip.shown") and "Rough Bronze Cuirass" in tip[0][0] and tip[1][0] == "Blacksmithing"
      and tip[2][0] == "Last 7 days at auction: 2 sold in 1 sale"
      and tip[3][0] == "Your sales, all time" and tip[4][0] == "3 sold in 2 sales" and ("Avg profit", ev("VendorProfit.FormatMoney(700)")) in tip
      and ("Profit", ev("VendorProfit.FormatMoney(2100)")) in tip
      and ("Avg ROI", "150%") in tip and ("ROI", "175%") in tip  # (200% x 2 + 50%) / 3; 2100 / 1200
      and ("Sold to vendors", "1") in tip and ("Sold at auction", "2") in tip and tip[-2][0].startswith("Last sold ")
      and tip[-1][0] == "Hold Ctrl on a row to price it as the exact recipe: its reagents bought, never crafted.")
check("...placed like an item's tooltip, past the end of its name", ev("GameTooltip.anchor") == "ANCHOR_NONE"
      and ev("GameTooltip.point[1]") == "BOTTOMLEFT")
run(R + '.hit:GetScript("OnLeave")(' + R + '.hit)')
check("...gone when the mouse leaves", not ev("GameTooltip.shown"))
R = best_row(2865)
run(R + '.hit:GetScript("OnEnter")(' + R + '.hit)')
check("a recipe whose item hasn't sold: says so", [l.left for l in ev("GameTooltip.lines").values()][2] == "No sales of it recorded yet.")
run("GameTooltip:Hide()")

# --- Hot crafts: selling well at auction lately ---------------------------------------
# Heat: auction profit, halving every 7 days. Hot: the top fifth with any heat
# that also sold 2+ at auction in the last 7 days.
HEAT = "VendorProfit.History.Heat()"
def add_sales(*sales):
    # Oldest first, as the history keeps them; the newest stays last.
    run('local list = VendorProfit.History._test.SalesList(); local new = {' + ",".join(sales) + '}'
        ' for _, sale in ipairs(new) do table.insert(list, 1, sale) end'
        ' table.sort(list, function(a, b) return a.time < b.time end)')
DAYS = lambda d: "time() - %d" % (d * 86400)
check("the cuirass: 2 sold at auction a minute ago, 20s profit; the vendor sale doesn't count",
      ev(HEAT + "[2866].sold") == 2 and round(ev(HEAT + "[2866].heat")) == 2000)
add_sales('{ item = 2865, n = 1, cost = 100, sold = 1100, bought = 100, how = "auction", time = %s }' % DAYS(7))
check("a sale a week old counts half", round(ev(HEAT + "[2865].heat")) == 500 and ev(HEAT + "[2865].sold") == 1)
check("profit a day: heat x ln 2 / 7", abs(ev(HEAT + "[2866].perDay") - 2000 * 0.693147 / 7) < 0.1)
check("the cuirass leads, but its 2 went to one buyer: not hot (one sale isn't enough)",
      ev(HEAT + "[2866].sales") == 1 and not ev(HEAT + "[2866].hot") and not ev(HEAT + "[2865].hot"))
add_sales('{ item = 2866, n = 1, cost = 500, sold = 1500, bought = 500, how = "auction", time = %s }' % DAYS(2))
check("a second buyer: hot, the top fifth of two rounded up; the shoulders aren't",
      ev(HEAT + "[2866].hot") and ev(HEAT + "[2866].sales") == 2 and ev(HEAT + "[2866].sold") == 3
      and not ev(HEAT + "[2865].hot"))
# Five more sellers: the top fifth of seven is two, but the shoulders sold just
# once this week, so only the cuirass is hot.
add_sales(*['{ item = %d, n = 1, cost = 0, sold = 10, bought = 0, how = "auction", time = %s }' % (30000 + i, DAYS(1)) for i in range(5)])
add_sales('{ item = 2867, n = 5, cost = 0, sold = 50000, bought = 0, how = "auction", time = %s }' % DAYS(80))
check("past 8 half-lives: not read", ev(HEAT + "[2867]") is None)
check("top fifth, but one sale this week isn't enough", ev(HEAT + "[2866].hot") and not ev(HEAT + "[2865].hot")
      and not ev(HEAT + "[30000].hot"))
add_sales('{ item = 2865, n = 1, cost = 100, sold = 1100, bought = 100, how = "auction", time = %s }' % DAYS(3))
check("a second sale this week: hot", ev(HEAT + "[2865].hot") and ev(HEAT + "[2865].sold") == 2)

# On Best Crafts: a 7d column, orange for hot ones, a tooltip line, a filter.
run("VendorProfit.BestPanel.Refresh()")
R = best_row(2866)
check("7d: items sold at auction this week, in orange for hot ones", ev(R + ".sold:GetText()") == "|cffff80003|r"
      and ev(best_row(2867) + ".sold:GetText()") == ev("GRAY_FONT_COLOR:WrapTextInColorCode('-')"))
check("...with a heading between ROI and AH", ev(B + ".soldHeading.label") == "7d"
      and columns_apart(B, [R + ".roi", R + ".sold", R + ".auctions"]))
run(R + '.hit:GetScript("OnEnter")(' + R + '.hit)')
tip = [l.left for l in ev("GameTooltip.lines").values()]
check("hovering a hot one says so, with its profit a day, and the week's items and sales",
      tip[2] == "Hot: about " + ev("VendorProfit.FormatMoney(%d)" % round(ev(HEAT + "[2866].perDay"))) + " profit a day lately."
      and tip[3] == "Last 7 days at auction: 3 sold in 2 sales")
run("GameTooltip:Hide()")
run('VendorProfit.BestPanel._test.SetFilter("hot", true)')
check("Hot only: just the hot ones", sorted(ev("VendorProfit.BestPanel._test.Row(%d).hit.recipe.item" % i) for i in (1, 2)) == [2865, 2866]
      and len(best()) == 2)
run(B + '.filterReset:Click()')
run(B + '.soldHeading:Click()')
check("sorting by 7d: most sold first, every recipe", ev("VendorProfit.BestPanel._test.Row(1).hit.recipe.item") in (2865, 2866)
      and ev("VendorProfit.BestPanel._test.Row(3).sold:GetText()") == ev("GRAY_FONT_COLOR:WrapTextInColorCode('-')"))
run('VendorProfitCharDB.bestSort = nil; VendorProfit.BestPanel.Refresh()')
run("GameTooltip:Hide()")
check("money per item under half a copper (a craft of 200 worth under 1s) shows as <1c, not 0c",
      ev("VendorProfit.BestPanel.PerItemMoney(0.3)") == "<" + ev("VendorProfit.FormatMoney(1)")
      and ev("VendorProfit.BestPanel.PerItemMoney(-0.3)") == ">" + ev("VendorProfit.FormatMoney(-1)")
      and ev("VendorProfit.BestPanel.PerItemMoney(15.2)") == ev("VendorProfit.FormatMoney(15)"))
FM = lambda c: ev("VendorProfit.FormatMoney(%d)" % c)
check("the list's money: two coins at most, gold amounts cut to the silver (never rounded up)",
      ev("VendorProfit.BestPanel.ListMoney(12094)") == FM(12000) == "|cffffffff1g 20s|r"
      and ev("VendorProfit.BestPanel.ListMoney(-12094)") == FM(-12000)
      and ev("VendorProfit.BestPanel.ListMoney(1305099)") == FM(1305000)
      and ev("VendorProfit.BestPanel.ListMoney(2014)") == FM(2014) == "|cffffffff20s 14c|r"
      and ev("VendorProfit.BestPanel.ListMoney(10005)") == FM(10000))
# A craft worth gold: its columns lose the copper, and are sized for that.
run('__stub.items["item:2866"].sellPrice = 1234567; __stub.PricesChanged(); VendorProfit.BestPanel.Refresh()')
R = best_row(2866)
check("...in the rows, and the column sized to fit them",
      ev(R + ".right:GetText()") == ev("VendorProfit.BestPanel.ListMoney(%d)" % ev(R + ".hit.entry.profit"))
      and "c|r" not in ev(R + ".right:GetText()") and columns_apart(B, [R + ".investment", R + ".right", R + ".roi"]))
run('__stub.items["item:2866"].sellPrice = 600; __stub.PricesChanged(); VendorProfit.BestPanel.Refresh()')

# Profit/hr: a craft's profit times the casts that fit in an hour.
run('__stub.castTimes = { [2670] = 5000, [3328] = 1000 }; __stub.PricesChanged(); VendorProfit.BestPanel.Refresh()')
R = best_row(2866)
profit = ev(R + ".hit.entry.profit")
check("Profit/hr: the cuirass casts in 5s (its bronze bars bought, so no smelting), 720 an hour, at its profit each",
      ev(R + ".hit.entry.perHour") == profit * 720
      and ev(R + ".perHour:GetText()") == ev("VendorProfit.BestPanel.ListMoney(%d)" % (profit * 720)))
check("...a dash for a recipe the game gives no cast time",
      ev(best_row(2867) + ".perHour:GetText()") == ev("GRAY_FONT_COLOR:WrapTextInColorCode('-')"))
check("...between Profit and ROI", ev(B + ".perHourHeading.label") == "Profit/hr"
      and columns_apart(B, [R + ".right", R + ".perHour", R + ".roi"]))
run(B + '.perHourHeading:Click()')
check("...and it sorts, highest first: the shoulders, less a craft but cast in 1s, above the cuirass",
      ev("VendorProfit.BestPanel._test.Row(1).hit.recipe.item") == 2865 and ev("VendorProfit.BestPanel._test.Row(2).hit.recipe.item") == 2866
      and ev("VendorProfit.BestPanel._test.Row(1).hit.entry.profit") < profit)
run('VendorProfitCharDB.bestSort = nil; __stub.castTimes = {}; __stub.PricesChanged(); VendorProfit.BestPanel.Refresh()')
check("no errors from Best Crafts", ev("#__stub.errors") == 0)

# --- Best Crafts with the professions window closed: every saved profession ------
DUMP_DB = '''
    local function dump(v)
        if type(v) == "table" then
            local parts = {}
            for k, x in pairs(v) do
                local key = type(k) == "number" and ("[" .. k .. "]") or ("[" .. string.format("%q", k) .. "]")
                parts[#parts + 1] = key .. "=" .. dump(x)
            end
            return "{" .. table.concat(parts, ",") .. "}"
        elseif type(v) == "string" then
            return string.format("%q", v)
        end
        return tostring(v)
    end
    return dump(VendorProfitCharDB)
'''
run, ev = route_client()
run('__stub.OpenProfession(186, "Mining", %s)' % MINING)
run('__stub.OpenProfession(164, "Blacksmithing", { %s })' % CUIRASS.replace("quantityMin = 1,", "quantityMin = 1, difficulty = 0,"))
check("a profession's skill-up colors are saved when its window is open",
      ev("VendorProfitCharDB.professions[164].recipes[2670].skillUp") == "optimal")
saved = run(DUMP_DB)
# A new session: no professions window opened at all.
run, ev = route_client("VendorProfitCharDB = " + saved)
run('VendorProfit.Panel.Show("best")')
B2 = "VendorProfit.BestPanel._test.Frame()"
names = lambda: [l.split(" | ")[0].split("|t ")[-1] for l in ev("VendorProfit.BestPanel._test.Lines()").values()]
check("no professions window open: every saved profession's recipes, ranked together", ev("VendorProfit.Recipes.OpenProfession()") is None
      and "|cffff8040Rough Bronze Cuirass|r" in names() and "Copper Bar" in names() and "Bronze Bar" in names()
      and ev(B2 + ".heading:GetText()") == "Best Crafts")
check("...the saved skill-up color shown", "|cffff8040Rough Bronze Cuirass|r" in names())
row = next(i for i in range(1, 10) if "Cuirass" in ev("VendorProfit.BestPanel._test.Row(%d).left:GetText()" % i))
R2 = "VendorProfit.BestPanel._test.Row(%d)" % row
run(R2 + '.hit:GetScript("OnEnter")(' + R2 + '.hit)')
tip = [l.left for l in ev("GameTooltip.lines").values()]
check("hover: its profession, and that the color is as of the last opening",
      tip[1] == "Blacksmithing" and tip[2] == "Skill-up color as of when you last opened Blacksmithing.")
run("GameTooltip:Hide()")
# A recipe making more than one: the columns are per craft; the tooltip says how
# many it makes and its figures per item.
row = next(i for i in range(1, 10) if "Bronze Bar" in ev("VendorProfit.BestPanel._test.Row(%d).left:GetText()" % i))
R2 = "VendorProfit.BestPanel._test.Row(%d)" % row
entry = ev(R2 + ".hit.entry")
run(R2 + '.hit:GetScript("OnEnter")(' + R2 + '.hit)')
lines_ = [(l.left, l.right) for l in ev("GameTooltip.lines").values()]
check("making 2 a craft: the tooltip says so, with investment and profit per item",
      ("Makes 2 per craft", None) in lines_ and entry.profit is not None
      and ("Investment per item", ev("VendorProfit.FormatMoney(%s)" % repr(entry.cost / 2))) in lines_
      and ("Profit per item", ev("VendorProfit.FormatMoney(%s)" % repr(entry.profit / 2))) in lines_)
run("GameTooltip:Hide()")
# Profit/hr counts every craft on the route: the cuirass's own cast, and the
# smelting of the bars it's made from, as a share where a smelt makes 2.
run('__stub.castTimes = { [2657] = 2000, [3304] = 2000, [2659] = 3000, [2670] = 5000 }; __stub.PricesChanged(); VendorProfit.BestPanel.Refresh()')
row = next(i for i in range(1, 10) if "Cuirass" in ev("VendorProfit.BestPanel._test.Row(%d).left:GetText()" % i))
E = "VendorProfit.BestPanel._test.Row(%d).hit.entry" % row
CAST = {2657: 2, 3304: 2, 2659: 3, 2670: 5}
def route_seconds(children, per_top):
    total, crafted = 0, 0
    for c in children.values():
        n = c.node
        if n.source == "craft":
            amount = c.perUnit * per_top
            total += CAST[n.recipe.recipeID] * amount / n.recipe.count
            sub, subcrafted = route_seconds(n.children or ev("{}"), amount)
            total, crafted = total + sub, crafted + 1 + subcrafted
    return total, crafted
below, crafted = route_seconds(ev(E + ".route.children"), 1)
check("Profit/hr takes in the crafts below it on the route (smelting the bars): their casts added to its own",
      crafted > 0 and abs(ev(E + ".seconds") - (5 + below)) < 1e-9
      and abs(ev(E + ".perHour") - ev(E + ".profit") * 3600 / (5 + below)) < 1e-6)
run('__stub.castTimes[2659] = nil; __stub.PricesChanged(); VendorProfit.BestPanel.Refresh()')
check("...and a dash if a craft on the route has no cast time, rather than leaving it out",
      ev(E + ".perHour") is None and ev("VendorProfit.BestPanel._test.Row(%d).perHour:GetText()" % row) == ev("GRAY_FONT_COLOR:WrapTextInColorCode('-')"))
run('__stub.castTimes = {}; __stub.PricesChanged(); VendorProfit.BestPanel.Refresh()')
run('VendorProfit.BestPanel._test.SetFilter("prof:186", true)')
check("Mining unticked: Blacksmithing alone, named in the title", names() == ["|cffff8040Rough Bronze Cuirass|r"]
      and ev(B2 + ".heading:GetText()") == "Best Crafts: Blacksmithing")
run('VendorProfit.BestPanel._test.Row(1).queue:Click()')
check("+ queues it with its profession closed", ev("VendorProfit.Order.Entries()[1].recipeID") == 2670
      and ev("VendorProfit.Order.Entries()[1].profession") == "Blacksmithing")
run('VendorProfit.BestPanel._test.SetFilter("prof:164", true)')
check("nothing ticked: says it's the filters", names() == [] and "No recipes pass the filters." in ev(B2 + ".status:GetText()")
      and ev(B2 + ".heading:GetText()") == "Best Crafts" and not ev(B2 + ".scan:IsEnabled()"))
check("live prices: a scan covers the professions it looked up", ev("VendorProfit.BestCrafts.LiveTime({ 164 })") is None)
run, ev = client()
run('VendorProfit.Panel.Show("best")')
check("no profession opened yet: says to open each once", "Open each of your professions once"
      in ev("VendorProfit.BestPanel._test.Frame().status:GetText()"))
check("no errors listing saved professions", ev("#__stub.errors") == 0)

# --- Best Crafts' Professions button: opens each profession in turn ---------------
run, ev = route_client()
run('__stub.playerProfessions = { { name = "Blacksmithing", skillLine = 164 }, { name = "Herbalism", skillLine = 182 }, '
    '[5] = { name = "Cooking", skillLine = 185 } }')
run('VendorProfit.Panel.Show("best")')
PB = "VendorProfit.BestPanel._test.Frame().professions"
OPEN = "VendorProfitOpenProfessionButton"
COVERED = OPEN + " ~= nil and " + OPEN + ":IsShown()"
PHOVER = '__stub.mouseFocus = %s; __stub.mouseFocus.__scripts.OnEnter(__stub.mouseFocus)' % PB
check("your professions with a window, in the game's order: no Herbalism (or Skinning)",
      [p.name for p in ev("VendorProfit.Recipes.PlayerProfessions()").values()] == ["Blacksmithing", "Cooking"])
run('__stub.playerProfessions = { { name = "Blacksmithing", skillLine = 164 }, { name = "Mining", skillLine = 186 }, '
    '[5] = { name = "Cooking", skillLine = 185 } }; VendorProfit.Panel.Refresh()')
check("a Professions button left of Scan, in the page's style",
      ev(PB + ".__text") == "Professions" and ev(PB + ":IsEnabled()")
      and ev(PB + ".__point[1]") == "RIGHT" and ev(PB + ".__point[2] == VendorProfit.BestPanel._test.Frame().scan")
      and ev(PB + ".__point[3]") == "LEFT" and ev(PB + ".__point[4]") == -4)
check("...saying what it does: Blacksmithing first", "Opens Blacksmithing (1 of 3)" in ev(PB + ".tooltip") and not ev(COVERED))
run(PHOVER)
check("mouse on it: the secure cover over it casts Blacksmithing, with the button's tooltip",
      ev(COVERED) and ev(OPEN + ':GetAttribute("spell")') == "Blacksmithing" and ev(OPEN + ".tooltip") == ev(PB + ".tooltip"))
run(OPEN + ':Click()')
check("clicked: waits for it to open, the cover gone", ev(PB + ".__text") == "Opening..." and not ev(PB + ":IsEnabled()")
      and not ev(COVERED) and ev(PB + ".tooltip") == "Waiting for Blacksmithing to open.")
run(PHOVER)
run(PB + ':Click()')
check("clicking on while it opens does nothing: nothing skipped", not ev(COVERED) and ev(PB + ".__text") == "Opening...")
run('__stub.OpenProfession(164, "Blacksmithing", { %s })' % CUIRASS)
check("Blacksmithing open and saved: the next click opens Mining (with Smelting), the mouse still on it",
      ev(PB + ".__text") == "Next 2/3" and ev(COVERED) and ev(OPEN + ':GetAttribute("spell")') == "Smelting"
      and ev("VendorProfitCharDB.professions[164] ~= nil"))
run(OPEN + ':Click()')
run('__stub.OpenProfession(186, "Mining", %s)' % MINING)
check("...then Cooking", ev(PB + ".__text") == "Next 3/3" and ev(OPEN + ':GetAttribute("spell")') == "Cooking")
run(OPEN + ':Click()')
run('__stub.OpenProfession(185, "Cooking", {})')
check("all open and saved: the last click closes the window, no cover",
      ev(PB + ".__text") == "Close" and ev(PB + ":IsEnabled()") and not ev(COVERED) and ev("ProfessionsFrame:IsShown()"))
run(PB + ':Click()')
check("closed, and the button rests a second, so a click too many doesn't start again",
      not ev("ProfessionsFrame:IsShown()") and ev(PB + ".__text") == "Professions" and not ev(PB + ":IsEnabled()")
      and ev(PB + ".tooltip") == "All saved. Ready again in a moment.")
run(PB + ':Click()'); run(PHOVER)
check("...clicks then do nothing", not ev("ProfessionsFrame:IsShown()") and not ev(COVERED))
run('__stub.Advance(1.1)')
check("...then it's ready again, from the first", ev(PB + ":IsEnabled()") and "Opens Blacksmithing (1 of 3)" in ev(PB + ".tooltip"))
# Started with a profession already open: it's saved already, so skipped.
run('__stub.OpenProfession(164, "Blacksmithing", { %s })' % CUIRASS)
check("a profession already open is skipped: casting it again would close it",
      "Opens Mining (1 of 2)" in ev(PB + ".tooltip") and ev(OPEN + ':GetAttribute("spell")') == "Smelting")
run(OPEN + ':Click()')
run('__stub.Advance(3.2)')
check("didn't open within a few seconds: the same click again", ev(PB + ".__text") == "Next 1/2" and ev(PB + ":IsEnabled()")
      and "Opens Mining (1 of 2)" in ev(PB + ".tooltip"))
run('__stub.CloseProfession()')
check("the window closed by hand part way through: it starts over", ev(PB + ".__text") == "Professions"
      and "Opens Blacksmithing (1 of 3)" in ev(PB + ".tooltip"))
run('__stub.mouseFocus = nil; ' + OPEN + '.__scripts.OnLeave(' + OPEN + ')')
run('__stub.inCombat = true; __stub.Fire("PLAYER_REGEN_DISABLED"); VendorProfit.Panel.Refresh()')
run(PHOVER)
check("in combat: off, saying so, no cover", not ev(PB + ":IsEnabled()") and ev(PB + ".tooltip") == "Open your professions after combat."
      and not ev(COVERED))
run('__stub.inCombat = false; __stub.Fire("PLAYER_REGEN_ENABLED")')
check("after combat: back on, covered with the mouse on it", ev(PB + ":IsEnabled()") and ev(COVERED))
run('VendorProfit.Panel.Show("shopping")')
check("off Best Crafts: the cover over its button goes once out of view",
      run('VendorProfit.OpenButton.Follow()') is None and not ev(COVERED))
run('__stub.playerProfessions = { [4] = { name = "Fishing", skillLine = 356 } }; VendorProfit.Panel.Show("best")')
check("Fishing has a window on Forever (Camping): opened with Bait and Tackle, not Fishing, which casts a line",
      "Opens Fishing (1 of 1)" in ev(PB + ".tooltip") and ev('VendorProfit.OpenButton.SpellFor("Fishing")') == "Bait and Tackle")
run('__stub.playerProfessions = { [1] = { name = "Herbalism", skillLine = 182 } }; VendorProfit.Panel.Show("best")')
check("no profession with a window: off, saying so", not ev(PB + ":IsEnabled()")
      and ev(PB + ".tooltip") == "None of your professions has a window to open.")
check("no errors from the Professions button", ev("#__stub.errors") == 0)


# --- Items the game hasn't sent yet: asked for once, redrawn once per batch ---------
# Each arrival used to redraw Best Crafts, and each redraw asked again for every
# item still missing, so the redraws doubled with each item: a profession with
# many recipes froze the game the first time it was shown.
run, ev = client()
run('__stub.items["item:2840"] = { name = "Copper Bar", cached = true, sellPrice = 5 }; __stub.auctionPrices[2840] = 50')
many = []
for i in range(30):
    run('__stub.items["item:%d"] = { name = "Thing %d", cached = false, sellPrice = 300 }; __stub.auctionPrices[%d] = 400' % (20000 + i, i, 20000 + i))
    many.append('{ recipeID = %d, itemLink = "item:%d", quantityMin = 1, reagents = { { itemID = 2840, quantity = 2 } } }' % (30000 + i, 20000 + i))
run('''
    __ranks = 0
    local rank = VendorProfit.BestCrafts.Rank
    VendorProfit.BestCrafts.Rank = function(...) __ranks = __ranks + 1 return rank(...) end
''')
run('__stub.OpenProfession(164, "Blacksmithing", { %s })' % ",".join(many))
run('VendorProfit.Panel.Show("best")')
run('VendorProfit.BestPanel.Refresh(); VendorProfit.BestPanel.Refresh()')
waiting = lambda: ev("(function() local n = 0 for _, l in pairs(__stub.loadCallbacks) do n = n + #l end return n end)()")
# Only the rows in view (14, and one to spare either side) are filled in, so
# only their items are asked for.
check("names not sent yet: shown as placeholders, each item in view asked for once however often it redraws",
      "item 20000" in ev("VendorProfit.BestPanel._test.Row(1).left:GetText()") and waiting() == 16)
ranks = ev("__ranks")
run(";".join('__stub.LoadItem("item:%d")' % (20000 + i) for i in range(30)))
check("a batch arriving doesn't redraw at once", ev("__ranks") == ranks)
run('__stub.Advance(0.3)')
check("...but once, a moment later, with the names", ev("__ranks") == ranks + 1
      and "Thing" in ev("VendorProfit.BestPanel._test.Row(1).left:GetText()") and waiting() == 0)
check("no errors loading item names", ev("#__stub.errors") == 0)

# --- Posting: the Post Queue and the Post step --------------------------------------
# What the order crafts (and auctions that come back) queued to post; posted at
# the lowest price listed, one click an item.
P = "VendorProfit.Poster"
POST = 'VendorProfit.ProductionPage._test.RowButton("Post")'
check("prices with nothing listed: x + min(x, x^0.7) gold, cut to the gold (1g->2g, 3g->5g, 10g->15g, 30g->40g)",
      [ev("%s.Guess(%d)" % (P, g * 10000)) // 10000 for g in (1, 3, 10, 30)] == [2, 5, 15, 40]
      and ev("%s.Guess(1000)" % P) == 2000 and ev("%s.Guess(1000000)" % P) == 1250000)
# Smooth: no jump between price bands (9g 99s and 10g land a few silver apart, not gold).
check("...a smooth formula: no jumps between price bands",
      ev("%s.Guess(100000)" % P) - ev("%s.Guess(99900)" % P) <= 10000)
groups = lambda *pairs: "{" + ",".join("{ price = %d, quantity = %d }" % p for p in pairs) + "}"
check("matching the lowest price", ev("(%s.Choose(%s))" % (P, groups((100, 50), (110, 20)))) == 100)
check("3 or fewer at a price 20% below the next: suspicious, the next one up",
      ev("(%s.Choose(%s))" % (P, groups((50, 3), (100, 40), (110, 20)))) == 100
      and ev("(%s.Choose(%s))" % (P, groups((50, 4), (100, 40)))) == 50
      and ev("(%s.Choose(%s))" % (P, groups((90, 2), (100, 40)))) == 90)
check("...at most two prices up", ev("(%s.Choose(%s))" % (P, groups((10, 1), (30, 1), (60, 1), (100, 50)))) == 60)

run, ev = client()
run('''
    __stub.items["item:50001"] = { name = "Test Shells", cached = true, sellPrice = 1 }
    __stub.items["item:50002"] = { name = "Test Sword", cached = true, sellPrice = 100 }
    __stub.items["item:50003"] = { name = "Vendor Mace", cached = true, sellPrice = 500 }
    VendorProfit.Order.AddRecipe({ itemID = 50001, recipeID = 60001, profession = "Engineering", count = 200, reagents = {} }, 1)
    VendorProfit.Order.AddRecipe({ itemID = 50002, recipeID = 60002, profession = "Blacksmithing", count = 1, reagents = {} }, 2)
    VendorProfit.Order.AddRecipe({ itemID = 50003, recipeID = 60003, profession = "Blacksmithing", count = 1, reagents = {}, vendor = true }, 1)
    __stub.PutInBags(0, 1, 50001, 250)
    __stub.PutInBags(0, 2, 50002, 1)
    __stub.PutInBags(0, 3, 50002, 1)
    __stub.PutInBags(0, 4, 50003, 1)
''')
run('VendorProfit.Order.Crafted(60001); VendorProfit.Order.Crafted(60002); VendorProfit.Order.Crafted(60002); VendorProfit.Order.Crafted(60003)')
queue = lambda: [(e.itemID, e.count) for e in ev("VendorProfit.Poster._test.Queue()").values()]
check("crafted by the order: queued to post, as many as made, in order; the one queued from the Vendor tab isn't",
      queue() == [(50001, 200), (50002, 2)])
run('VendorProfit.Panel.Show("shopping")')
check("the order done, its items still to post: the Post Queue, and To do with just Post",
      ev("VendorProfit.Order.IsEmpty()") and "Post Queue" in headings(ev) and "1. Post | |cff8080802 items|r" in headings(ev)
      and section(ev, "Post Queue") == ["|Ticon50001:0|t Test Shells x200 |cff808080(250 in bags)|r", "|Ticon50002:0|t Test Sword x2"])
ROW = lambda text: 'VendorProfit.ProductionPage._test.FindRow("%s")' % text
icon = lambda text, n: ROW(text) + ".icons[%d]" % n   # 1 = x, 2 = +, 3 = -
run(icon("Test Shells", 2) + ':Click()')
check("+ posts one more, up to what's in your bags", queue()[0] == (50001, 201))
run('__stub.shift = true; ' + icon("Test Shells", 2) + ':Click(); __stub.shift = false')
run('for i = 1, 20 do local r = VendorProfit.ProductionPage._test.FindRow("Test Shells"); if r.icons[2]:IsEnabled() then __stub.shift = true; r.icons[2]:Click(); __stub.shift = false end end')
check("...never more than you have", queue()[0] == (50001, 250) and not ev(icon("Test Shells", 2) + ":IsEnabled()"))
run('__stub.shift = true; ' + icon("Test Shells", 3) + ':Click(); __stub.shift = false')
check("- (five with Shift) posts fewer", queue()[0] == (50001, 245))
run(icon("Test Sword", 3) + ':Click()')
check("...never fewer than one: x takes it off", queue()[1] == (50002, 1) and not ev(icon("Test Sword", 3) + ":IsEnabled()"))
run(icon("Test Sword", 2) + ':Click()')
run('local r = VendorProfit.ProductionPage._test.FindRow("Test Shells"); for i = 1, 45 do VendorProfit.Poster.SetCount(50001, 200) end')
check("auction house closed: Post says to open it", ev(POST + ".__text") == "Open AH" and not ev(POST + ":IsEnabled()"))
check("just a Post step, nothing priced yet: no box, with nothing to put in it",
      ev("VendorProfit.ProductionPage._test.TodoScroll() == nil or not (VendorProfit.ProductionPage._test.TodoScroll():IsShown() or VendorProfit.ProductionPage._test.TodoScroll().back:IsShown())"))
# Shells: 3 at 40c (bait), then 100c; the sword: 2 auctions at 5g.
run('''
    __stub.ah.listings[50001] = { { unitPrice = 40, quantity = 3 }, { unitPrice = 100, quantity = 600 }, { unitPrice = 105, quantity = 200 } }
    __stub.ah.nonCommodity[50002] = true
    __stub.ah.auctions[50002] = { { auctionID = 9001, buyout = 50000, quantity = 4 }, { auctionID = 9002, buyout = 52000, quantity = 1 } }
''')
run('__stub.OpenAH()')
check("open: Post looks up the first item's price", ev(POST + ":IsEnabled()") and ev(POST + ".__text") == "Post")
run(POST + ':Click()')
check("...looking it up", ev("%s.Status()" % P) == "pricing" and ev(POST + ".__text") == "Pricing...")
run('__stub.Advance(0.5)')
check("priced: the 3 at 40c passed over as bait; matching 1s; the queued 200, not all 250",
      ev("%s.Status()" % P) == "ready" and ev("%s.Current().price" % P) == 100
      and has_line(ev, "Post 200 Test Shells at", "skipping a few suspiciously cheap"))
check("...and the cheapest prices found listed in To do's box, the bait marked", section(ev, "Listed now: Test Shells")[:3] == [
      ev("VendorProfit.FormatMoney(40)") + " | x3 |cff808080(skipped)|r",
      ev("VendorProfit.FormatMoney(100)") + " | x600", ev("VendorProfit.FormatMoney(105)") + " | x200"])
check("no Skip any more: the Post Queue's x keeps an item", ev('VendorProfit.ProductionPage._test.FindButton("Skip")') is None)
run(POST + ':Click()')
posts = lambda: [(p.kind, p.itemID, p.duration, p.quantity, p.price) for p in ev("__stub.ah.posts").values()]
check("Post: the queued 200 in one post, the shortest duration, at that price", posts() == [("commodity", 50001, 1, 200, 100)]
      and ev("%s.Status()" % P) == "posting")
run('__stub.Advance(0.5)')
check("posted: said so, off the queue (50 stay in the bags), the next item priced by itself (the sword at 5g: a row of 4 auctions at 5g is 5g each)",
      "Posted 200 Test Shells" in " ".join(lines(ev)) and queue() == [(50002, 2)] and ev("__stub.bags[50001]") == 50
      and ev("%s.Current().itemID" % P) == 50002 and ev("%s.Current().price" % P) == 50000)
run(POST + ':Click(); __stub.Advance(0.5)')
check("items that don't stack: both swords in one post, one click", posts()[1] == ("item", 50002, 1, 2, 50000)
      and queue() == [])
check("everything posted: the Post step goes, the Post Queue stays, saying what it's for",
      section(ev, "Post Queue") == ["|cff808080" + ev("VendorProfit.L.EMPTY_POST_QUEUE") + "|r"]
      and not any(h.startswith("1. Post") for h in headings(ev)))

# Below what it cost: red, and the first click only arms it.
run('''
    __stub.items["item:50004"] = { name = "Pricey Gem", cached = true, sellPrice = 1 }
    __stub.PutInBags(0, 5, 50004, 2)
    VendorProfit.History._test.SetStock(50004, { { n = 2, cost = 10000, bought = 10000, crafted = true, time = time() } })
    __stub.ah.listings[50004] = { { unitPrice = 9000, quantity = 30 } }
    VendorProfit.Poster.Crafted(50004, 2)
''')
run(POST + ':Click(); __stub.Advance(0.5)')
check("below cost (90s less the cut, against 1g each): the note's in red, Post is red", ev("VendorProfit.Poster.BelowCost()")
      and has_line(ev, "|cffff", "Below what they cost you") and "|cffff" in ev(POST + ".__text"))
n = len(posts())
run(POST + ':Click()')
check("...the first click only arms it", len(posts()) == n and ev(POST + ".__text").find("Post anyway") >= 0)
run(POST + ':Click(); __stub.Advance(0.5)')
check("...the second posts", len(posts()) == n + 1 and posts()[-1][1] == 50004)

# Nothing listed: up from the last known price; never seen: off the queue.
run('''
    __stub.items["item:50005"] = { name = "Rare Thing", cached = true, sellPrice = 1 }
    __stub.items["item:50006"] = { name = "Unknown Thing", cached = true, sellPrice = 1 }
    __stub.PutInBags(0, 6, 50005, 1); __stub.PutInBags(0, 7, 50006, 1)
    __stub.auctionPrices[50005] = 30000
    VendorProfit.Poster.Crafted(50005, 1); VendorProfit.Poster.Crafted(50006, 1)
''')
run(POST + ':Click(); __stub.Advance(0.5)')
check("nothing listed: priced up from the last known (3g -> 5g), and it says so", ev("%s.Current().price" % P) == 50000
      and has_line(ev, "nothing listed: up from the last known"))
run(icon("Rare Thing", 1) + ':Click()')
check("x on the Post Queue: off it, to keep (even while it's priced)", queue() == [(50006, 1)] and ev("%s.Current()" % P) is None)
run(POST + ':Click(); __stub.Advance(0.5)')
check("never seen and nothing listed: off the queue, saying so", queue() == [] and has_line(ev, "No price known for Unknown Thing"))

# Auctions that come back by mail, expired or cancelled: queued again once taken.
run('''
    __stub.items["item:50008"] = { name = "Unsold Ring", cached = true, sellPrice = 1 }
    __stub.items["item:50009"] = { name = "Cancelled Gem", cached = true, sellPrice = 1 }
    __stub.items["item:50010"] = { name = "Gift", cached = true, sellPrice = 1 }
    __stub.invoiceMails = {
        { itemID = 50008, n = 3, subject = "Auction expired: Unsold Ring" },
        { itemID = 50009, n = 1, subject = "Auction cancelled: Cancelled Gem" },
        { itemID = 50010, n = 1, subject = "Here, have this" },
    }
''')
run('__stub.Fire("MAIL_INBOX_UPDATE"); TakeInboxItem(1); __stub.Advance(0.2); AutoLootMailItem(1); __stub.Advance(0.2); TakeInboxItem(1); __stub.Advance(0.2)')
check("expired and cancelled auctions taken from the mail: queued to post again, as many as came back; other mail isn't",
      queue() == [(50008, 3), (50009, 1)])
# Auctions of one item that come back together come in one mail, a stack or
# an item to each attachment slot, each slot taken by itself (the game's Open
# All takes slot after slot): every slot counts, not just the first.
run('''
    VendorProfit.Poster._test.SetQueue({})
    __stub.items["item:18631"] = { name = "Truesilver Transformer", cached = true, sellPrice = 1 }
    __stub.items["item:10548"] = { name = "Sniper Scope", cached = true, sellPrice = 1 }
    __stub.items["item:279989"] = { name = "Anarchist's Workbench", cached = true, sellPrice = 1 }
    local scopes, benches = {}, {}
    for i = 1, 7 do scopes[i] = { itemID = 10548, n = 1 } end
    for i = 1, 12 do benches[i] = { itemID = 279989, n = 1 } end
    __stub.invoiceMails = {
        { subject = "Auction expired: Truesilver Transformer",
          attachments = { { itemID = 18631, n = 20 }, { itemID = 18631, n = 18 } } },
        { subject = "Auction expired: Sniper Scope", attachments = scopes },
        { subject = "Auction expired: Anarchist's Workbench", attachments = benches },
    }
    __stub.Fire("MAIL_INBOX_UPDATE")
''')
for slot in (1, 2):
    run('TakeInboxItem(1, %d); __stub.Advance(0.2)' % slot)
for slot in range(1, 8):
    run('TakeInboxItem(1, %d); __stub.Advance(0.2)' % slot)
run('AutoLootMailItem(1); __stub.Advance(1.5)')
check("several attachments in one returned mail, taken slot by slot or all at once: every one queued",
      sorted(queue()) == [(10548, 7), (18631, 38), (279989, 12)])

# No answer: asked again after 3 seconds, then gives up for a click.
run('''
    VendorProfit.Poster._test.SetQueue({})
    __stub.items["item:50007"] = { name = "Quiet Thing", cached = true, sellPrice = 1 }
    __stub.PutInBags(0, 8, 50007, 5)
    VendorProfit.Poster.Crafted(50007, 5)
    __stub.ah.dropSearches = 5
''')
before = len(ev("__stub.ah.searches"))
run(POST + ':Click(); __stub.Advance(3.5)')
check("no answer in 3 seconds: asked again", len(ev("__stub.ah.searches")) == before + 2)
run('__stub.Advance(7)')
check("...three tries, then says so and offers Post again", has_line(ev, "didn't answer for Quiet Thing")
      and ev("%s.Status()" % P) == "idle" and ev(POST + ":IsEnabled()"))
run('__stub.ah.dropSearches = 0; __stub.ah.listings[50007] = { { unitPrice = 77, quantity = 9 } }')
run(POST + ':Click(); __stub.Advance(0.5)')
run('__stub.ah.postError = "Not enough money for the deposit."')
run(POST + ':Click(); __stub.Advance(0.5)')
check("a post the game refuses: says why, Post offered again", has_line(ev, "Couldn't post Quiet Thing", "Not enough money")
      and ev("%s.Status()" % P) == "ready")
run('__stub.CloseAH()')
check("auction house closed: what's left stays queued", queue() == [(50007, 5)] and ev("%s.Status()" % P) == "closed")
# A slow post: a multisell of things that don't stack posts one auction at a
# time, and can take longer than the 15 seconds a post is given to answer.
run('''
    VendorProfit.Poster._test.SetQueue({})
    __stub.items["item:50012"] = { name = "Slow Sword", cached = true, sellPrice = 1 }
    __stub.PutInBags(0, 9, 50012, 5)
    __stub.ah.nonCommodity[50012] = true
    __stub.ah.auctions[50012] = { { auctionID = 9101, buyout = 40000, quantity = 2 } }
    VendorProfit.Poster.Crafted(50012, 5)
    __stub.ah.postStep = 6
''')
run('__stub.OpenAH()')
run(POST + ':Click(); __stub.Advance(0.5)')
run(POST + ':Click(); __stub.Advance(16)')
check("a slow multisell, still going after 15 seconds: still posting, not cut short", ev("%s.Status()" % P) == "posting"
      and queue() == [(50012, 5)] and ev("__stub.bags[50012]") == 2)
check("...holding the auction house while it posts", ev("VendorProfit.AuctionHouse.IsHeld()"))
run('__stub.Advance(30)')
check("...done once all 5 have left: posted as one, off the queue, not offered again to post 0",
      "Posted 5 Slow Sword" in " ".join(lines(ev)) and queue() == [] and ev("%s.Status()" % P) == "idle"
      and not any(h.startswith("1. Post") for h in headings(ev)))
check("...and letting it go", not ev("VendorProfit.AuctionHouse.IsHeld()"))
# A stray error mid-post (it may not even be about the post): if the rest
# leaves anyway, that's the post done.
run('''
    __stub.PutInBags(0, 9, 50012, 3)
    VendorProfit.Poster.Crafted(50012, 3)
    __stub.ah.postStep = 1
''')
run(POST + ':Click(); __stub.Advance(0.5)')
run(POST + ':Click(); __stub.Advance(0.15); __stub.Fire("UI_ERROR_MESSAGE", 0, "You can\'t do that yet.")')
check("an error mid-post: says so", ev("%s.Status()" % P) == "ready" and has_line(ev, "Couldn't post Slow Sword"))
run('__stub.Advance(3)')
check("...the rest left anyway: posted, off the queue, on to the next", queue() == [] and ev("%s.Status()" % P) == "idle"
      and "Posted 3 Slow Sword" in " ".join(lines(ev)))
# No reply at all: given up on after 15 quiet seconds.
run('''
    __stub.ah.postStep = nil
    __stub.ah.noPostReply = true
    __stub.PutInBags(0, 9, 50012, 2)
    VendorProfit.Poster.Crafted(50012, 2)
''')
run(POST + ':Click(); __stub.Advance(0.5)')
run(POST + ':Click(); __stub.Advance(14)')
check("no reply: still waiting at 14 seconds", ev("%s.Status()" % P) == "posting")
run('__stub.Advance(2)')
check("...says so at 15, Post offered again, still queued", ev("%s.Status()" % P) == "ready"
      and has_line(ev, "No word that Slow Sword posted") and queue() == [(50012, 2)])
run('__stub.ah.noPostReply = false; __stub.CloseAH()')
# Saved data from before the Post Queue: a set of items to post all of.
run2, ev2 = client('VendorProfitCharDB = { toPost = { [50011] = true } }; __stub.bags[50011] = 7')
# Durations: posted longer by hand (Sell tab, Auctionator), the Post step
# posts it the same way; posted at the default again, it forgets.
run('''
    VendorProfit.Poster._test.SetQueue({})
    __stub.items["item:50030"] = { name = "Long Helm", cached = true, sellPrice = 1 }
    __stub.PutInBags(0, 11, 50030, 3)
    __stub.ah.nonCommodity[50030] = true
    __stub.ah.auctions[50030] = { { auctionID = 9301, buyout = 30000, quantity = 1 } }
''')
run('__stub.OpenAH()')
run('C_AuctionHouse.PostItem(ItemLocation:CreateFromBagAndSlot(0, 11), 2, 1, nil, 31000); __stub.Advance(0.5)')
check("an item posted by hand for longer: remembered (8 hours)", ev("VendorProfitCharDB.postDurations[50030]") == 2
      and ev("VendorProfit.Poster.Duration(50030)") == 2)
run('VendorProfit.Poster.Returned(50030, 2); ' + POST + ':Click(); __stub.Advance(0.5)')
check("...back by mail: the Post step says it'll post for 8 hours", has_line(ev, "Post 2 Long Helm at", ", for 8 hours"))
run(POST + ':Click(); __stub.Advance(0.5)')
check("...and posts it so", posts()[-1] == ("item", 50030, 2, 2, 30000))
run('__stub.PutInBags(0, 11, 50030, 1); C_AuctionHouse.PostItem(ItemLocation:CreateFromBagAndSlot(0, 11), 1, 1, nil, 31000); __stub.Advance(0.5)')
check("posted at the default again: forgotten, so 2 hours sticks", ev("VendorProfitCharDB.postDurations[50030]") is None
      and ev("VendorProfit.Poster.Duration(50030)") == 1)
run('__stub.CloseAH()')
check("an older save's items to post: queued at what's in the bags", [(e.itemID, e.count) for e in ev2("(function() VendorProfit.Poster.Items() return VendorProfitCharDB.postQueue end)()").values()] == [(50011, 7)]
      and ev2("VendorProfitCharDB.toPost") is None)
check("no errors from posting", ev("#__stub.errors") == 0)

# Posting early, with steps still to do: the prices go first in To do's box,
# titled with the item.
run, ev = shop_client()
run('__stub.createCount = 4'); run(QUEUE + ':Click()')
run('''
    __stub.items["item:50020"] = { name = "Early Thing", cached = true, sellPrice = 1 }
    __stub.PutInBags(0, 10, 50020, 3)
    __stub.ah.listings[50020] = { { unitPrice = 500, quantity = 10 } }
    VendorProfit.Poster.Crafted(50020, 3)
''')
run('__stub.OpenAH()')
run(POST + ':Click(); __stub.Advance(0.5)')
h = headings(ev)
check("posting before buying and crafting: the prices first in the box, titled with the item",
      "Listed now: Early Thing" in h and "Buy" in h and h.index("Listed now: Early Thing") < h.index("Buy")
      and section(ev, "Listed now: Early Thing") == [ev("VendorProfit.FormatMoney(500)") + " | x10"])
check("no errors posting early", ev("#__stub.errors") == 0)

# --- An empty Shopping List: every section, saying what it's for ---------------------
run, ev = client()
run('VendorProfit.Panel.Show("shopping")')
check("nothing queued: every section still shows, in order", headings(ev) ==
      ["Shopping List", "Profit", "Crafting Queue", "Post Queue", "To do", "Already in your bags"])
check("...each saying what it's for and when it fills", all(section(ev, name) == ["|cff808080" + ev("VendorProfit.L.%s" % key) + "|r"] for name, key in [
      ("Profit", "EMPTY_PROFIT"), ("Crafting Queue", "EMPTY_QUEUED"), ("Post Queue", "EMPTY_POST_QUEUE"),
      ("To do", "EMPTY_TODO"), ("Already in your bags", "EMPTY_BAGS")]))
check("...no Scan with nothing to scan, no box under To do with no steps", ev(SCAN) is None
      and ev("VendorProfit.ProductionPage._test.TodoScroll() == nil or not VendorProfit.ProductionPage._test.TodoScroll():IsShown()"))
row = 'VendorProfit.ProductionPage._test.FindRow("Post Queue")'
run(row + '.hit:GetScript("OnMouseUp")(' + row + '.hit, "LeftButton")')
check("folded: nothing under it, saying it holds 0", section(ev, "Post Queue (0)") == [])
run(row + '.hit:GetScript("OnMouseUp")(' + row + '.hit, "LeftButton")')
check("no errors with nothing queued", ev("#__stub.errors") == 0)

# --- The Post Queue follows your bags ---------------------------------------------
# Queued items that leave your bags some other way come off the queue, so they
# don't turn up to post the next time you have some as a reagent.
run, ev = client()
queue = lambda: [(e.itemID, e.count) for e in ev("VendorProfit.Poster._test.Queue()").values()]
run('''
    VendorProfit.Poster._test.SetQueue({ { itemID = 50040, count = 200 }, { itemID = 50041, count = 5 }, { itemID = 50042, count = 1000 } })
    __stub.bags[50040] = 200; __stub.bags[50041] = 5; __stub.bags[50042] = 0
    __stub.Fire("PLAYER_ENTERING_WORLD")
''')
run('__stub.Advance(5)')
check("just logged in (bags may still be loading): nothing taken off", queue() == [(50040, 200), (50041, 5), (50042, 1000)])
run('__stub.Advance(6)')
check("...once they're in: a count left from items long gone comes off", queue() == [(50040, 200), (50041, 5)])
run('__stub.bags[50040] = 120; __stub.Fire("BAG_UPDATE_DELAYED"); __stub.Advance(2)')
check("used some (crafted into something else): not at once, while things settle", queue()[0] == (50040, 200))
run('__stub.Advance(4)')
check("...then the queue down to what's left in your bags", queue()[0] == (50040, 120))
run('__stub.bags[50041] = 0; __stub.Fire("BAG_UPDATE_DELAYED"); __stub.Advance(6)')
check("all of one gone (sold to a vendor, handed in): off the queue", queue() == [(50040, 120)])
run('VendorProfit.Poster.Crafted(50043, 3); __stub.Fire("BAG_UPDATE_DELAYED"); __stub.Advance(4)')
check("just crafted, not in your bags yet: left queued", (50043, 3) in queue())
run('__stub.bags[50043] = 3; __stub.Fire("BAG_UPDATE_DELAYED"); __stub.Advance(6)')
check("...and once it lands, it stays", (50043, 3) in queue())
run('__stub.bags[50040] = 300; __stub.Fire("BAG_UPDATE_DELAYED"); __stub.Advance(6)')
check("more in your bags than queued (bought as a reagent): the queue doesn't grow", queue()[0] == (50040, 120))
check("no errors following the bags", ev("#__stub.errors") == 0)
# A loading screen (into a battleground): the bags read empty for a while,
# and a queue trimmed then lost everything for good.
run('VendorProfit.Poster._test.SetQueue({ { itemID = 50040, count = 120 } }); VendorProfit.History.Bought(50040, 120, 12000, "vendor")')
run('__stub.Advance(6)')
run('__stub.Fire("PLAYER_LEAVING_WORLD"); __stub.bags[50040] = 0; __stub.Fire("BAG_UPDATE_DELAYED"); __stub.Advance(30)')
check("loading screen, bags read empty: the Post Queue kept", queue() == [(50040, 120)]
      and ev("VendorProfit.History._test.Missing(50040)") == 0)
run('__stub.Fire("PLAYER_ENTERING_WORLD"); __stub.Advance(3)')
check("...still kept just after, while the bags come back", queue() == [(50040, 120)])
run('__stub.bags[50040] = 120; __stub.Fire("BAG_UPDATE_DELAYED"); __stub.Advance(12)')
check("...and once they're back, still all there, nothing gone missing from Profit History", queue() == [(50040, 120)]
      and ev("VendorProfit.History._test.Missing(50040)") == 0 and ev("VendorProfit.Inventory.IsReady()"))
run('__stub.Fire("PLAYER_LEAVING_WORLD"); __stub.Fire("PLAYER_ENTERING_WORLD"); __stub.bags[50040] = 0; __stub.Advance(11)')
check("gone for real across a loading screen (mailed, then zoned): off once the bags can be believed", queue() == [])
check("no errors across loading screens", ev("#__stub.errors") == 0)

# --- Turn-ins: Thorium Shells for Thorium Headed Arrows ----------------------------
# 200 shells handed in for 200 arrows, priced on Best Crafts like a recipe under
# its own Turn-ins heading, for anyone of the level. Shells: 200 a craft from 2
# Thorium Bars (1s each), 3c each at auction; arrows 5c each at auction.
SHELLS, ARROWS, THORIUM_BAR = 15997, 18042, 12359
SHELLS_RECIPE = '{ recipeID = 19800, itemLink = "item:15997", quantityMin = 200, reagents = { { itemID = 12359, quantity = 2 } } }'
TURNIN_SETUP = """
    __stub.items["item:15997"] = { name = "Thorium Shells", cached = true, sellPrice = 0 }
    __stub.items["item:18042"] = { name = "Thorium Headed Arrow", cached = true, sellPrice = 0 }
    __stub.items["item:12359"] = { name = "Thorium Bar", cached = true, sellPrice = 0 }
    __stub.auctionPrices[15997], __stub.auctionPrices[18042], __stub.auctionPrices[12359] = 3, 5, 100
    __stub.castTimes = { [19800] = 3000 }
"""
def turnin_client(level, faction="Alliance"):
    run, ev = client('__stub.level, __stub.faction = %d, "%s"' % (level, faction))
    run(TURNIN_SETUP)
    run('__stub.OpenProfession(202, "Engineering", { %s }); __stub.Advance(1)' % SHELLS_RECIPE)
    run('VendorProfit.Panel.Show("best")')
    return run, ev
def turnin_row(ev):
    for i in range(1, 6):
        r = "VendorProfit.BestPanel._test.Row(%d)" % i
        if ev(r + " and " + r + ".entry and " + r + ".entry.recipe.item") == ARROWS:
            return r
run, ev = turnin_client(51)
check("turn-ins: not below the quest's level", turnin_row(ev) is None
      and all(p.key != "turnins" for p in ev("VendorProfit.BestCrafts.Professions()").values()))
run, ev = turnin_client(52)
R = turnin_row(ev)
check("level 52, Alliance: Thorium Headed Arrow listed, under Turn-ins", R is not None
      and ev(R + ".entry.recipe.profession") == "Turn-ins" and ev(R + ".entry.recipe.count") == 200
      and [p.name for p in ev("VendorProfit.BestCrafts.Professions()").values()] == ["Engineering", "Turn-ins"])
check("cheapest: 200 shells crafted (2 bars, 2s), not bought (6s); 200 arrows at 5c less the cut: 9s 50c, so 7s 50c profit",
      ev(R + ".entry.cost") == 200 and ev(R + ".entry.profit") == 750)
check("Profit/hr: the shells' casting only (3s a craft), the turn-in itself none", ev(R + ".entry.perHour") == 750 * 1200)
# Queued like a recipe: the plan works out the shells, To do says where to
# hand them in, and handing in counts it down.
run(R + '.queue:Click()')
E = "VendorProfit.Order.Entries()[1]"
check("+ queues the arrows like a recipe", ev(E + ".recipeID") == -ARROWS and ev(E + ".itemID") == ARROWS
      and ev(E + ".count") == 200 and ev(E + ".profession") == "Turn-ins")
plan = ev("VendorProfit.Shopper.Summary().plan")
check("the plan: the shells crafted (cheaper), the bars bought, and one hand-in, not a craft",
      [(c.itemID, c.crafts) for c in plan.crafts.values()] == [(SHELLS, 1)]
      and [(h.itemID, h.crafts) for h in plan.handIns.values()] == [(ARROWS, 1)]
      and [(b.itemID, b.quantity) for b in plan.buyOrder.values()] == [(THORIUM_BAR, 2)])
run('VendorProfit.Panel.Show("shopping")')
check("Crafting Queue: marked as a turn-in", has_line(ev, "Thorium Headed Arrow x200", "(turn-in)"))
check("To do: Buy, Craft (the shells, 1 recipe), then Hand in",
      [h for h in headings(ev) if re.match(r"^\d\.", h)] == ["1. Buy | |cff8080801 item|r", "2. Craft (1 min) | |cff8080801 recipe|r",
       "3. Hand in | |cff8080801 time|r"])
check("...under the step what to bring and to whom; in the box, like a craft, what it makes, where and how many times; no button",
      has_line(ev, "Thorium Shells x200", "Artilleryman Sheldonore, Ironforge")
      and section(ev, "Hand in") == ["|Ticon18042:0|t Thorium Headed Arrow x200 | |cff808080Ironforge, 1 time|r"]
      and ev('VendorProfit.ProductionPage._test.RowButton("Hand in")') is None)
check("a long right side cuts the left short instead of running under it", ev('''(function()
    local row = VendorProfit.ProductionPage._test.FindRow("Thorium Shells x200", "Artilleryman")
    return row.left:GetWidth() + row.right:GetStringWidth() <= 380 - 2 * 16 and row.left:GetWidth() < 380 * 0.55
end)()'''))
# Crafting the shells: a step on the way, not posted.
run('__stub.bags[12359] = 2; __stub.Fire("UNIT_SPELLCAST_SUCCEEDED", "player", "cast", 19800); __stub.bags[12359] = 0; __stub.bags[15997] = 200')
check("crafting the shells on the way: not queued to post (only the order's arrows are)",
      len(ev("VendorProfit.Poster._test.Queue()")) == 0 and ev("VendorProfit.History._test.Stock(15997)[1].n") == 200)
shell_cost = ev("VendorProfit.History._test.Stock(15997)[1].cost")
run('__stub.bags[15997] = 0; __stub.bags[18042] = 200; __stub.Fire("QUEST_TURNED_IN", 7342, 0, 0)')
check("handing in (the quest's ID): the order counts down, the 200 arrows queued to post",
      ev("VendorProfit.Order.IsEmpty()") and [(e.itemID, e.count) for e in ev("VendorProfit.Poster._test.Queue()").values()] == [(ARROWS, 200)])
check("...and the shells' cost passed on to the arrows, as a craft's", ev("VendorProfit.History._test.Stock(15997)") is None
      or len(ev("VendorProfit.History._test.Stock(15997)")) == 0)
check("...each arrow costing what a shell did", abs(ev("VendorProfit.History._test.Stock(18042)[1].cost") - shell_cost) < 1e-9
      and ev("VendorProfit.History._test.Stock(18042)[1].n") == 200)
# Handed in without queuing the arrows: shells waiting to post become arrows.
run('VendorProfit.Poster._test.SetQueue({ { itemID = 15997, count = 300 } }); __stub.Fire("QUEST_TURNED_IN", 7342, 0, 0)')
check("handed in without queuing it: the shells waiting to post swapped for arrows",
      [(e.itemID, e.count) for e in ev("VendorProfit.Poster._test.Queue()").values()] == [(SHELLS, 100), (ARROWS, 200)])
run('__stub.Fire("QUEST_TURNED_IN", 12345, 0, 0)')
check("another quest: nothing", [(e.itemID, e.count) for e in ev("VendorProfit.Poster._test.Queue()").values()] == [(SHELLS, 100), (ARROWS, 200)])
run('VendorProfit.Poster._test.SetQueue({}); VendorProfit.Panel.Show("best")')
run('__stub.selectedRecipe = nil; ' + R + '.hit:GetScript("OnMouseUp")(' + R + '.hit, "LeftButton")')
check("clicking its name shows nothing in the professions window", ev("__stub.selectedRecipe") is None)
run(R + '.hit:GetScript("OnEnter")(' + R + '.hit)')
tip = [l.left for l in ev("GameTooltip.lines").values()]
check("hovering: where to hand them in, and what crafting the shells makes for the same 200",
      tip[1] == "Turn-ins" and "Hand in 200 Thorium Shells to Artilleryman Sheldonore, Ironforge." in tip
      and "Thorium Shells: " + ev("VendorProfit.FormatMoney(370)") + " profit per 200" in tip)
run("GameTooltip:Hide()")
run('VendorProfit.BestPanel._test.Frame().modes.exact:Click()')
R = turnin_row(ev)
check("Exact: the 200 shells bought (6s), and no Profit/hr: nothing's cast",
      ev(R + ".entry.cost") == 600 and ev(R + ".entry.profit") == 350 and ev(R + ".entry.perHour") is None
      and ev(R + ".perHour:GetText()") == ev("GRAY_FONT_COLOR:WrapTextInColorCode('-')"))
run('VendorProfit.BestPanel._test.SetFilter("prof:turnins", true)')
check("Turn-ins unticked in the Filter menu: hidden", turnin_row(ev) is None)
run, ev = turnin_client(52, "Horde")
check("Horde: Orgrimmar's turn-in needs level 60", turnin_row(ev) is None)
run, ev = turnin_client(60, "Horde")
R = turnin_row(ev)
run(R + '.hit:GetScript("OnEnter")(' + R + '.hit)')
check("...at 60: handed in to Bounty Hunter Kolark, Orgrimmar",
      "Hand in 200 Thorium Shells to Bounty Hunter Kolark, Orgrimmar." in [l.left for l in ev("GameTooltip.lines").values()])
check("no errors from turn-ins", ev("#__stub.errors") == 0)

# --- Minimap button ------------------------------------------------------------------
import math
run, ev = client()
MB = "VendorProfitMinimapButton"
r = 70 + 5
check("a minimap button on the minimap's edge, lower left to start", ev(MB + ":GetParent() == Minimap")
      and ev(MB + ".__point[1]") == "CENTER" and ev(MB + ".__point[2] == Minimap")
      and abs(ev(MB + ".__point[4]") - r * math.cos(math.radians(225))) < 1e-6
      and abs(ev(MB + ".__point[5]") - r * math.sin(math.radians(225))) < 1e-6 and ev(MB + ":IsShown()"))
check("...with the addon's coin icon", ev(MB + ".icon.__texture") == "Interface\\Icons\\INV_Misc_Coin_02")
run(MB + ':GetScript("OnEnter")(' + MB + ')')
check("hover: what clicking and dragging do", [l.left for l in ev("GameTooltip.lines").values()] ==
      ["Vendor Profit", "Click: open or close the window.", "Drag: move this button.", "/vprofit minimap hides it."])
run(MB + ':GetScript("OnLeave")(' + MB + ')')
run(MB + ':Click()')
check("click opens the window", ev("VendorProfit.Panel.IsShown()"))
run(MB + ':Click()')
check("...and closes it", not ev("VendorProfit.Panel.IsShown()"))
run('VendorProfit.Panel.Show("gold"); VendorProfit.Panel.Hide()')
run(MB + ':Click()')
check("...on the tab last used", ev("VendorProfit.Panel.ActiveTab()") == "gold")
run(MB + ':Click()')
# Dragging: the button follows the cursor around the edge.
run('__stub.cursorX, __stub.cursorY = 1000, 900; ' + MB + ':GetScript("OnDragStart")(' + MB + ')')
check("dragging follows the cursor while the button is held", ev(MB + ':GetScript("OnUpdate")') is not None)
run(MB + ':GetScript("OnUpdate")(' + MB + ')')
check("...cursor straight above the minimap: the button at the top", abs(ev(MB + ".__point[4]")) < 1e-6
      and abs(ev(MB + ".__point[5]") - r) < 1e-6)
run('__stub.cursorX, __stub.cursorY = 1100, 700; ' + MB + ':GetScript("OnDragStop")(' + MB + ')')
check("dropped to the right: stays there, saved for the account", ev(MB + ':GetScript("OnUpdate")') is None
      and abs(ev("VendorProfitDB.minimap.angle")) < 1e-6 and abs(ev(MB + ".__point[4]") - r) < 1e-6)
run('GetMinimapShape = function() return "SQUARE" end; VendorProfitDB.minimap.angle = 45; VendorProfit.MinimapButton.Place()')
check("a square minimap: out to its corner", abs(ev(MB + ".__point[4]") - r) < 1e-6 and abs(ev(MB + ".__point[5]") - r) < 1e-6)
run('GetMinimapShape = nil')
run('SlashCmdList.VENDORPROFIT("minimap")')
check("/vprofit minimap hides it, saved, and says how to undo it", not ev(MB + ":IsShown()")
      and ev("VendorProfitDB.minimap.hide") == True and "/vprofit minimap shows it again" in ev("__stub.printed[#__stub.printed]"))
run('SlashCmdList.VENDORPROFIT("minimap")')
check("...again: shown", ev(MB + ":IsShown()") and ev("VendorProfitDB.minimap.hide") is None)
run2, ev2 = client("VendorProfitDB = { minimap = { angle = 90, hide = true } }")
check("a new session: where it was left, hidden if it was", not ev2(MB + ":IsShown()")
      and abs(ev2(MB + ".__point[5]") - r) < 1e-6)
check("no errors from the minimap button", ev("#__stub.errors") == 0 and ev2("#__stub.errors") == 0)

# --- Gold ------------------------------------------------------------------------------

# A clock the tests move (time() is fixed otherwise), with local dates.
CLOCK = '''
__stub.clock = 1800000000
time = function(t) if t then return os.time(t) end return __stub.clock end
__stub.playerName, __stub.realm, __stub.surname = "Josten", "Realm 2 PvP", "Blackwolf"
'''
G = "VendorProfit.Gold"
GP = "VendorProfit.GoldPanel"
KEY = "Josten-Realm 2 PvP"
MIN0 = 1800000000 // 60


run, ev = client(CLOCK)
check("login: this character's gold is recorded", ev('%s.Characters()[1].key' % G) == KEY
      and ev('%s.Characters()[1].copper' % G) == 1000000 and ev('%s.Characters()[1].name' % G) == "Josten")
check("saved for the whole account", ev('VendorProfitDB.gold["%s"].realm' % KEY) == "Realm 2 PvP")
run('__stub.money = 1200000; __stub.Fire("PLAYER_MONEY")')
check("changed again within the minute: the last value wins, one point",
      ev('%s.ValueAt("%s", __stub.clock)' % (G, KEY)) == 1200000)
run('__stub.clock = __stub.clock + 120; __stub.money = 1500000; __stub.Fire("PLAYER_MONEY")')
run('__stub.Fire("PLAYER_LOGOUT")')
check("logout writes the log as one string", ev('VendorProfitDB.gold["%s"].log' % KEY)
      == "%d:1200000;%d:1500000" % (MIN0, MIN0 + 2))
run('__stub.money = 1200000; __stub.Fire("PLAYER_MONEY"); __stub.Fire("PLAYER_LOGOUT")')
check("changed back within the minute: as if it never changed",
      ev('VendorProfitDB.gold["%s"].log' % KEY) == "%d:1200000" % MIN0)
run('__stub.clock = __stub.clock + 120; __stub.Fire("PLAYER_MONEY"); __stub.Fire("PLAYER_LOGOUT")')
check("no change, no point", ev('VendorProfitDB.gold["%s"].log' % KEY) == "%d:1200000" % MIN0)
run('__stub.clock = __stub.clock + 120; __stub.Fire("PLAYER_LEAVING_WORLD"); __stub.money = 0; __stub.Fire("PLAYER_MONEY"); __stub.Fire("PLAYER_LOGOUT")')
check("logout and /reload: the 0 the game reports then isn't recorded",
      ev('VendorProfitDB.gold["%s"].log' % KEY) == "%d:1200000" % MIN0)
run('__stub.Fire("PLAYER_ENTERING_WORLD"); __stub.Advance(2); __stub.money = 1300000; __stub.Advance(2)')
check("back from a loading screen: gold read again, a 0 retried first",
      ev('%s.ValueAt("%s", __stub.clock)' % (G, KEY)) == 1300000)
run('__stub.money = 1200000; __stub.Fire("PLAYER_MONEY")')
check("before the first point: counts at its first value",
      ev('%s.ValueAt("%s", 0)' % (G, KEY)) == 1200000)

# Reload: the saved string is read back, and thinned. Points from 100 days
# ago every 10 minutes keep only each hour's last.
old = 1800000000 // 60 - 100 * 24 * 60
old = old - old % 60
seeded = ";".join("%d:%d" % (old + 10 * i, 100 + i) for i in range(18)) + ";%d:5000;%d:6000" % (MIN0 - 30, MIN0 - 20)
run('VendorProfitDB.gold["%s"].log = "%s"; %s._test.Reload(); __stub.money = 6000; __stub.Fire("PLAYER_LOGIN")' % (KEY, seeded, G))
run('__stub.Fire("PLAYER_LOGOUT")')
check("older than 90 days: thinned to each hour's lowest, highest and last; recent points kept",
      ev('VendorProfitDB.gold["%s"].log' % KEY) == "%d:100;%d:105;%d:106;%d:111;%d:112;%d:117;%d:5000;%d:6000"
      % (old, old + 50, old + 60, old + 110, old + 120, old + 170, MIN0 - 30, MIN0 - 20))
dip = "%d:100;%d:900;%d:50;%d:300" % (old, old + 10, old + 20, old + 30)
run('VendorProfitDB.gold["%s"].log = "%s;%d:6000"; %s._test.Reload(); __stub.Fire("PLAYER_LOGIN"); __stub.Fire("PLAYER_LOGOUT")'
    % (KEY, dip, MIN0 - 20, G))
check("...a peak and a dip inside one old hour are kept", ev('VendorProfitDB.gold["%s"].log' % KEY)
      == "%d:900;%d:50;%d:300;%d:6000" % (old + 10, old + 20, old + 30, MIN0 - 20))

# No realm name at login (the game reported "" once on Forever): the gold was
# logged as a second "Josten-", counted at his first value all the way back,
# so the graph showed far more than ever was. Asked again until it comes.
run5, ev5 = client(CLOCK + '__stub.realm = ""')
check("no realm at login: nothing recorded yet, no second Josten", ev5('%s.Characters()[1]' % G) is None
      and ev5('VendorProfitDB.gold["Josten-"]') is None)
run5('__stub.realm = "Realm 2 PvP"; __stub.Advance(2)')
check("...recorded under the right realm once the game says it",
      [c.key for c in ev5('%s.Characters()' % G).values()] == [KEY])
# The realm never comes: the one this name was last seen on is used.
run6, ev6 = client(CLOCK + '__stub.realm = ""; VendorProfitDB = { gold = { ["Josten-Realm 2 PvP"] = { name = "Josten", realm = "Realm 2 PvP", log = "%d:500" } } }' % (MIN0 - 60))
run6('__stub.Advance(31)')
check("...never: the realm this name was last seen on", [c.key for c in ev6('%s.Characters()' % G).values()] == [KEY]
      and ev6('%s.ValueAt("%s", __stub.clock)' % (G, KEY)) == 1000000)
# A new player whose client never gives a realm: recorded with none after the
# retries (nothing at all was recorded before), and folded into the
# character's own log once a realm comes.
run8, ev8 = client(CLOCK + '__stub.realm = ""')
run8('__stub.Advance(31)')
check("new, and the realm never comes: recorded anyway, with no realm",
      [c.key for c in ev8('%s.Characters()' % G).values()] == ["Josten-"]
      and ev8('%s.ValueAt("Josten-", __stub.clock)' % G) == 1000000)
run8('__stub.money = 1500000; __stub.Fire("PLAYER_MONEY")')
check("...and every change after", ev8('%s.ValueAt("Josten-", __stub.clock)' % G) == 1500000)
run8('__stub.Fire("PLAYER_LOGOUT"); %s._test.Reload(); __stub.realm = "Realm 2 PvP"; __stub.Fire("PLAYER_LOGIN")' % G)
check("...folded into the character's own once the realm comes", [c.key for c in ev8('%s.Characters()' % G).values()] == [KEY]
      and ev8('%s.ValueAt("%s", __stub.clock)' % (G, KEY)) == 1500000)
# Forever's UnitName and UnitFullName give the surname, not the realm:
# v1.42.2 took it for one and logged a second Josten, "Josten-Blackwolf".
run9, ev9 = client(CLOCK + '__stub.realm = ""')
run9('__stub.Advance(31)')
check("no realm from the game: the surname isn't taken for one", [c.key for c in ev9('%s.Characters()' % G).values()] == ["Josten-"])
BOGUS = '["Josten-Blackwolf"] = { name = "Josten", realm = "Blackwolf", log = "%d:4935235;%d:4562570" }' % (MIN0 - 20, MIN0 - 10)
run9, ev9 = client(CLOCK + 'VendorProfitDB = { gold = { ["%s"] = { name = "Josten", realm = "Realm 2 PvP", log = "%d:5785959" }, %s } }'
                   % (KEY, MIN0 - 60, BOGUS))
check("logged under the surname: folded into the character's own log, the second Josten gone",
      [c.key for c in ev9('%s.Characters()' % G).values()] == [KEY] and ev9('VendorProfitDB.gold["Josten-Blackwolf"]') is None
      and ev9('VendorProfitDB.gold["%s"].log' % KEY).startswith("%d:5785959;%d:4935235;%d:4562570" % (MIN0 - 60, MIN0 - 20, MIN0 - 10))
      and ev9('%s.Total(%s.Characters(), __stub.clock)' % (G, G)) == 1000000)
run9, ev9 = client(CLOCK + '__stub.realm = ""; VendorProfitDB = { gold = { ["%s"] = { name = "Josten", realm = "Realm 2 PvP", log = "%d:5785959" }, %s } }'
                   % (KEY, MIN0 - 60, BOGUS))
run9('__stub.Advance(31)')
check("...and with no realm from the game, the surname isn't a second realm: the one last seen",
      [c.key for c in ev9('%s.Characters()' % G).values()] == [KEY] and ev9('VendorProfitDB.gold["Josten-Blackwolf"]') is None)
# Gold already logged as "Josten-" is folded into Josten-Realm 2 PvP at login.
run7, ev7 = client(CLOCK + 'VendorProfitDB = { gold = { ["Josten-Realm 2 PvP"] = { name = "Josten", realm = "Realm 2 PvP", log = "%d:500;%d:900" }, ["Josten-"] = { name = "Josten", realm = "", log = "%d:900;%d:2000" } } }'
                   % (MIN0 - 60, MIN0 - 50, MIN0 - 40, MIN0 - 30))
check("gold logged under no realm: folded into the character's own log, the second Josten gone",
      [c.key for c in ev7('%s.Characters()' % G).values()] == [KEY] and ev7('VendorProfitDB.gold["Josten-"]') is None
      and ev7('VendorProfitDB.gold["%s"].log' % KEY).startswith("%d:500;%d:900;%d:2000" % (MIN0 - 60, MIN0 - 50, MIN0 - 30)))

# Gold read as 0 just after login is asked again before it's believed.
run2, ev2 = client(CLOCK + '__stub.money = 0')
check("0 at login: not believed yet", ev2('%s.Characters()[1]' % G) is None)
run2('__stub.money = 4200; __stub.Advance(3)')
check("...recorded once the game reports it", ev2('%s.Characters()[1].copper' % G) == 4200)
run3, ev3 = client(CLOCK + '__stub.money = 0')
run3('__stub.Advance(31)')
check("...really 0 after 30 seconds: recorded", ev3('%s.Characters()[1].copper' % G) == 0)
run4, ev4 = client(CLOCK + '__stub.money = 0')
run4('__stub.money = 0; __stub.Fire("PLAYER_MONEY")')
check("a real change to 0 is recorded at once", ev4('%s.Characters()[1].copper' % G) == 0)

# Two characters: Slysten's log (another realm-mate) from the save.
DAY = 86400
slysten = "%d:20000;%d:30000" % (MIN0 - 10 * 24 * 60, MIN0 - 3 * 24 * 60)
josten = "%d:100000;%d:150000;%d:250000" % (MIN0 - 20 * 24 * 60, MIN0 - 9 * 24 * 60, MIN0 - 60)
run, ev = client(CLOCK + '''
__stub.money = 250000
VendorProfitDB = { gold = {
    ["Josten-Realm 2 PvP"] = { name = "Josten", realm = "Realm 2 PvP", log = "%s" },
    ["Slysten-Realm 2 PvP"] = { name = "Slysten", realm = "Realm 2 PvP", log = "%s" },
} }''' % (josten, slysten))
check("characters listed by name", ev('%s.Characters()[1].name' % G) == "Josten" and ev('%s.Characters()[2].name' % G) == "Slysten")
check("totals add the characters up", ev('%s.Total(%s.Shown(), __stub.clock)' % (G, G)) == 280000
      and ev('%s.Total(%s.Shown(), __stub.clock - 8 * 86400)' % (G, G)) == 170000)

run('SlashCmdList.VENDORPROFIT("gold")')
GF = GP + "._test.Frame()"
check("/vprofit gold opens the Gold tab", ev("VendorProfit.Panel.ActiveTab()") == "gold" and ev("VendorProfit.Panel.IsShown()"))
check("its heading", ev(GF + ".heading:GetText()") == "Gold")
check("total and the last 7 days' change, across the characters",
      ev(GF + ".total:GetText()") == "Gold: |cffffffff28g|r across 2 characters. Last 7 days: +|cffffffff11g|r.")
graph = GP + "._test.Graph()"
check("all time: from the first point to now", ev(graph + ".start") == (MIN0 - 20 * 24 * 60) * 60
      and ev(graph + ".finish") == 1800000000)
check("drawn as one line through the samples", len(ev(GP + "._test.Segments()")) == ev("#" + graph + ".values") - 1
      and ev("#" + graph + ".values") == 100)
# 100 points, evenly spaced from the start to now.
point_times = list(ev(graph + ".times").values())
gaps = [b - a for a, b in zip(point_times, point_times[1:])]
check("100 points, evenly spaced, the last at now", len(point_times) == 100
      and max(gaps) - min(gaps) < 1e-6 and point_times[-1] == 1800000000)
check("green: ends higher than it starts", ev(GP + "._test.Segments()[1].__vertexColor[2]") == 1)
check("a soft, thin line, our own texture, not snapped to pixels", ev(GP + "._test.Segments()[1].__thickness") == 2.5
      and ev(GP + "._test.Segments()[1].__snap") == False and ev(GP + "._test.Segments()[1].__snapBias") == 0
      and ev(GP + "._test.Segments()[1].__texture") == "Interface\\AddOns\\VendorProfit\\Media\\GraphLine.png"
      and (ADDON / "Media" / "GraphLine.png").exists() and (ADDON / "Media" / "GraphDot.png").exists())
check("gold labels down the side, round amounts", list(ev(GP + "._test.YLabels()").values())[:2] == ["10g", "15g"])
check("dates along the bottom", len(ev(GP + "._test.XLabels()")) >= 2
      and all(re.match(r"^\d\d/\d\d$", t) for t in ev(GP + "._test.XLabels()").values()))
check("the hint under the graph", "Drag across the graph" in ev(GF + ".help:GetText()"))

# Peaks and dips between two buckets still show: a 2-minute spike to 90g and
# a 3-minute dip to 2g, over 20 days.
spiky = "%d:100000;%d:900000;%d:100000;%d:20000;%d:100000" % (MIN0 - 20 * 24 * 60, MIN0 - 5 * 24 * 60 + 7,
    MIN0 - 5 * 24 * 60 + 9, MIN0 - 3 * 24 * 60 + 11, MIN0 - 3 * 24 * 60 + 14)
run5, ev5 = client(CLOCK + '''
__stub.money = 100000
VendorProfitDB = { gold = { ["Josten-Realm 2 PvP"] = { name = "Josten", realm = "Realm 2 PvP", log = "%s" } } }''' % spiky)
run5('SlashCmdList.VENDORPROFIT("gold")')
spiky_values = list(ev5(graph + ".values").values())
bands = [dict(b.items()) for b in ev5(graph + ".bands").values()]
check("the line, read at evenly spaced moments as TradeSkillMaster's is, steps over a 2-minute spike and dip",
      max(spiky_values) == 100000 and min(spiky_values) == 100000)
check("...the faint band behind it still reaches the spike and the dip",
      max(b["high"] for b in bands) == 900000 and min(b["low"] for b in bands) == 20000)
spike_band = [b for b in bands if b["from"] <= (MIN0 - 5 * 24 * 60 + 7) * 60 <= b["to"]][0]
check("...in the bucket where it happened", spike_band["high"] == 900000)
check("...drawn: a piece only where the gold moved, under the line, in the line's color",
      len(ev5(GP + "._test.BandPieces()")) == sum(1 for b in bands if b["high"] > b["low"])
      and ev5(GP + "._test.BandPieces()[1].__vertexColor[4]") == 0.18
      and ev5(GP + "._test.BandPieces()[1].__vertexColor[2]") == ev5(GP + "._test.Segments()[1].__vertexColor[2]"))
check("...and the gold axis reaches them", ev5(graph + ".high") >= 900000 and ev5(graph + ".low") <= 20000)
check("the line ends at the gold now", spiky_values[-1] == 100000)

# Range.
run('VendorProfit.Panel.Refresh(); ' + GF + '.range:Click()')
items = ev('__stub.Menu()')
check("Range menu: seven ranges, All time ticked", len(items) == 7 and items[1].text == "All time" and items[1].checked())
check("...with TSM's spans", [items[i].text for i in range(1, 8)] == ["All time", "Last 24 hours", "Last 7 days",
      "Last 30 days", "Last 3 months", "Last 6 months", "Last year"])
items[3].toggle()
check("last 7 days: starts a week ago, saved per character", ev(graph + ".start") == 1800000000 - 7 * DAY
      and ev("VendorProfitCharDB.goldRange") == "d7" and ev(GF + ".range:GetText()") == "Last 7 days")
run(GP + '.SetRange("d1")')
check("last 24 hours: times along the bottom", all(re.match(r"^\d\d:\d\d$", t) for t in ev(GP + "._test.XLabels()").values()))
run(GP + '.SetRange("y1")')
check("a range never starts before the first point", ev(graph + ".start") == (MIN0 - 20 * 24 * 60) * 60)
run(GP + '.SetRange("all")')

# Characters menu.
run(GF + '.characters:Click()')
items = ev('__stub.Menu()')
check("Characters menu: a checkbox each, with their gold", len(items) == 2
      and items[1].text == "Josten  |cffffffff25g|r" and items[2].text == "Slysten  |cffffffff3g|r"
      and items[1].checked() and items[2].checked())
check("the X is grayed out while everyone's shown", not ev(GF + ".charactersReset:IsEnabled()"))
run(GF + '.characters:Click()')
check("clicking the button again closes the menu", not ev("__stub.menu:IsShown()"))
items[2].toggle()
check("unticked: left out of the graph and totals", ev(GF + ".characters:GetText()") == "Characters (1 of 2)"
      and ev(GF + ".total:GetText()") == "Gold: |cffffffff25g|r on one character. Last 7 days: +|cffffffff10g|r.")
check("...saved for the account", ev('VendorProfitDB.goldHidden["Slysten-Realm 2 PvP"]') == True)
check("...and the X lights up", ev(GF + ".charactersReset:IsEnabled()"))
items[1].toggle()
check("nothing ticked: says so instead of a flat line", ev(GF + ".empty:IsShown()")
      and "No characters selected" in ev(GF + ".empty:GetText()") and ev(GF + ".empty.__parent == " + GF + ".plot") and len(ev(GP + "._test.Segments()")) == 0
      and ev(GF + ".total:GetText()") == "")
run(GF + '.charactersReset:Click()')
check("the X shows everyone again", ev(GF + ".characters:GetText()") == "Characters"
      and ev('VendorProfitDB.goldHidden') is None and len(ev(GP + "._test.Segments()")) > 60)

# Realms: the realm only shows when there's more than one.
run('__stub.Advance(1); VendorProfitDB.gold["Kasten-Other"] = { name = "Kasten", realm = "Other", log = "%d:5" }; %s.ShowAll()' % (MIN0 - 5, G))
run(GF + '.characters:Click()')
items = ev('__stub.Menu()')
check("characters on two realms: names with their realm", items[1].text.startswith("Josten-Realm 2 PvP")
      and items[2].text.startswith("Kasten-Other"))
run(GF + '.characters:Click(); VendorProfitDB.gold["Kasten-Other"] = nil; %s.ShowAll()' % G)

# Hover.
PLOT = GF + ".plot"
run(PLOT + '.__left = 100; __stub.cursorX = 100 + 432; ' + PLOT + ':GetScript("OnEnter")(' + PLOT + ')')
check("hover: the gold then at the top of the guide line, no tooltip",
      ev(GF + ".value:IsShown()") and ev(GF + ".value:GetText()") == "28g"
      and ev(GF + ".value.__point[1]") == "BOTTOM" and not ev("GameTooltip.shown"))
check("...its time beside the title", re.match(r"^\w\w\w \d\d, \d\d:\d\d$", ev(GF + ".when:GetText()")))
check("...with the guide line and dot", ev(GF + ".guide:IsShown()") and ev(GF + ".dot:IsShown()"))
check("...and the line gold", ev(GP + "._test.Segments()[1].__vertexColor[1]") == 1
      and ev(GP + "._test.Segments()[1].__vertexColor[2]") == 0.82)
check("...the amount kept over the graph at its right edge", ev(GF + ".value.__point[4]") < 432)
run(PLOT + ':GetScript("OnLeave")(' + PLOT + ')')
check("leaving the graph hides it all, and the line's green again", not ev(GF + ".guide:IsShown()")
      and not ev(GF + ".value:IsShown()") and ev(GF + ".when:GetText()") == ""
      and ev(GP + "._test.Segments()[1].__vertexColor[2]") == 1)

# Hovered when the page hides (the game may not say the mouse left): shown
# again, it's not hovered.
run(PLOT + ':GetScript("OnEnter")(' + PLOT + ')')
run(GF + ':GetScript("OnShow")(' + GF + ')')
check("reopened while hovered: the hover is gone and the line's green",
      not ev(GF + ".guide:IsShown()") and ev(PLOT + ':GetScript("OnUpdate")') is None
      and ev(GP + "._test.Segments()[1].__vertexColor[2]") == 1)

# The window refreshes on every bag and gold change: the graph is only
# drawn again when something it shows changed.
run('__seg = %s._test.Segments()[1].__start; __stub.Fire("BAG_UPDATE_DELAYED"); VendorProfit.Panel.Refresh()' % GP)
check("a refresh that changes nothing doesn't redraw", ev('%s._test.Segments()[1].__start == __seg' % GP))
run('__stub.clock = __stub.clock + 60; VendorProfit.Panel.Refresh()')
check("...a minute later it does (the graph runs to now)", ev('%s._test.Segments()[1].__start ~= __seg' % GP))
run('__stub.clock = __stub.clock - 60; VendorProfit.Panel.Refresh()')

# Drag to zoom; right-click zooms out.
run('__stub.cursorX = 100 + 216; ' + PLOT + ':GetScript("OnMouseDown")(' + PLOT + ', "LeftButton")')
run('__stub.cursorX = 100 + 324; ' + PLOT + ':GetScript("OnMouseUp")(' + PLOT + ', "LeftButton")')
start = (MIN0 - 20 * 24 * 60) * 60
span = 1800000000 - start
check("dragging across zooms into that stretch", ev(GP + "._test.Zoom()") is not None
      and abs(ev(graph + ".start") - (start + span / 2)) < 1 and abs(ev(graph + ".finish") - (start + span * 3 / 4)) < 1)
check("...and the hint says how to zoom out", "Right-click" in ev(GF + ".help:GetText()") and "Zoomed" in ev(GF + ".help:GetText()"))
run(PLOT + ':GetScript("OnMouseUp")(' + PLOT + ', "RightButton")')
check("right-click zooms back out", ev(GP + "._test.Zoom()") is None and ev(graph + ".start") == start)
run('__stub.cursorX = 100 + 216; ' + PLOT + ':GetScript("OnMouseDown")(' + PLOT + ', "LeftButton")')
run('__stub.cursorX = 100 + 218; ' + PLOT + ':GetScript("OnMouseUp")(' + PLOT + ', "LeftButton")')
check("a click isn't a zoom", ev(GP + "._test.Zoom()") is None)
run('__stub.cursorX = 100 + 428; ' + PLOT + ':GetScript("OnMouseDown")(' + PLOT + ', "LeftButton")')
run('__stub.cursorX = 100 + 432; ' + PLOT + ':GetScript("OnMouseUp")(' + PLOT + ', "LeftButton")')
run('__stub.cursorX = 100 + 100; ' + PLOT + ':GetScript("OnMouseDown")(' + PLOT + ', "LeftButton")')
run('__stub.cursorX = 100 + 104; ' + PLOT + ':GetScript("OnMouseUp")(' + PLOT + ', "LeftButton")')
check("zoomed in to minutes: at least 10 minutes shown, still labeled",
      abs(ev(graph + ".finish - " + graph + ".start") - 600) < 1 and len(ev(GP + "._test.XLabels()")) >= 1)
run(PLOT + ':GetScript("OnMouseUp")(' + PLOT + ', "RightButton")')

# Gold going down draws red; a new change redraws.
run('__stub.clock = __stub.clock + 120; __stub.money = 10000; __stub.Fire("PLAYER_MONEY")')
check("red: ends lower than it starts", ev(GP + "._test.Segments()[1].__vertexColor[1]") == 1 and ev(GP + "._test.Segments()[1].__vertexColor[2]") < 1)
check("...and the totals follow the change", ev(GF + ".total:GetText()").startswith("Gold: |cffffffff4g|r"))

check("no errors from the graph", ev("#__stub.errors") == 0)

# A gold axis starting at nothing reads 0g, not 0c.
run, ev = client(CLOCK + '__stub.money = 200000; VendorProfitDB = { gold = { ["Josten-Realm 2 PvP"] = { name = "Josten", realm = "Realm 2 PvP", log = "%d:0" } } }' % (MIN0 - 100))
run('VendorProfit.Panel.Show("gold")')
check("the zero line reads 0g on a gold axis", list(ev(GP + "._test.YLabels()").values())[0] == "0g")

# Escape closes it, as the game's own windows close, in combat too.
run('VendorProfit.Panel.Show("gold")')
check("Escape closes the window", ev("VendorProfit.Panel.IsShown()") and run('__stub.PressEscape()') is None
      and not ev("VendorProfit.Panel.IsShown()"))
run('VendorProfit.Panel.Show("gold"); __stub.inCombat = true; __stub.PressEscape(); __stub.inCombat = false')
check("...in combat too", not ev("VendorProfit.Panel.IsShown()"))
check("...registered once, however often it opens", ev("#UISpecialFrames") == 1)
run('VendorProfit.Panel.Show("gold")')
# Closing the window in combat: the template's close button can't, ours can.
run('__stub.inCombat = true; VendorProfitPanel.CloseButton:Click()')
check("the close button closes the window in combat", not ev("VendorProfit.Panel.IsShown()"))
run('__stub.inCombat = false')

# One point just now still draws a line.
run, ev = client(CLOCK)
run('VendorProfit.Panel.Show("gold")')
check("a single point: a flat line over the last hour", len(ev(GP + "._test.Segments()")) >= 30
      and ev(GP + "._test.Graph().finish - " + GP + "._test.Graph().start") == 3600)
check("no errors from Gold", ev("#__stub.errors") == 0)

# --- Architecture (docs/architecture.md) ---------------------------------------
# Every call one file makes into another module is checked against the rules:
# calls go down the layers, across between features only along the allowed
# links, never up; and only to names on the target module's list of public
# APIs, read from the architecture document. A file that's added must be given
# its module by its folder; a folder that's added needs its module here (and in
# the architecture document).
MODULE_FOLDER = {"Core": "Core", "UI": "UI kit", "Crafting": "Crafting", "CraftingScreen": "Crafting Screen",
                 "Production": "Production", "BestCrafts": "Best Crafts", "Ledger": "Ledger", "Gold": "Gold"}
MODULE_OF = {name: MODULE_FOLDER[name.split("/")[0]] for name in FILES
             if "/" in name and name.split("/")[0] in MODULE_FOLDER}
LAYER = {"Core": 0, "UI kit": 1, "Crafting": 2, "Crafting Screen": 3, "Production": 3, "Best Crafts": 3,
         "Ledger": 3, "Gold": 3}
# Feature to feature (the architecture document's rule 2).
ALLOWED_ACROSS = {("Best Crafts", "Production"), ("Best Crafts", "Ledger"), ("Production", "Ledger"),
                  ("Crafting Screen", "Production")}
ARCHITECTURE = (ADDON.parent / "docs" / "architecture.md").read_text()

def public_apis():
    """{ module: { "Table.name" or "Table.*" } }, from the document's list."""
    section = ARCHITECTURE.split("## Public APIs", 1)[1].split("\n## ", 1)[0]
    apis = {}
    for module, names in re.findall(r"^- \*\*(.+?)\*\*: (.+)$", section, re.M):
        apis[module] = set(re.findall(r"`([\w.*]+)`", names))
    return apis

def module_tables():
    """{ table: file } for every module table (VendorProfit.X = X)."""
    owner = {}
    for name in FILES:
        for table in re.findall(r"^VendorProfit\.([A-Z]\w*)\s*=\s*\1\s*$", (ADDON / name).read_text(), re.M):
            owner.setdefault(table, name)
    return owner

def module_calls():
    """{ (from file, to file, "Table.name") }: every use a file makes of another
    file's module table, directly (VendorProfit.X.f) or through a local alias."""
    owner = module_tables()
    calls = set()
    for name in FILES:
        code = re.sub(r"--[^\n]*", "", (ADDON / name).read_text())
        uses = re.findall(r"VendorProfit\.([A-Z]\w+)[.:](\w+)", code)
        for alias, table in re.findall(r"local\s+(\w+)\s*=\s*VendorProfit\.([A-Z]\w+)\b(?![.:])", code):
            uses += [(table, field) for field in re.findall(r"(?<![\w.])" + alias + r"[.:](\w+)", code)]
        for table, field in uses:
            if table in owner and owner[table] != name:
                calls.add((name, owner[table], table + "." + field))
    return calls

def breaks_rules(source, target, used, apis):
    a, b = MODULE_OF[source], MODULE_OF[target]
    if a == b:
        return None
    if LAYER[b] > LAYER[a]:
        return "upward"
    if LAYER[b] == LAYER[a] and (a, b) not in ALLOWED_ACROSS:
        return "across without an allowed link"
    api = apis.get(b, set())
    if used not in api and used.split(".")[0] + ".*" not in api:
        return "not in %s's public API" % b
    return None

unplaced = [name for name in FILES if name not in MODULE_OF]
check("every file is in a module's folder" + (" (not placed: %s)" % ", ".join(unplaced) if unplaced else ""), not unplaced)
apis = public_apis()
check("the architecture document lists every module's public API", set(apis) == set(LAYER))
if not unplaced:
    broken = sorted("%s>%s (%s: %s)" % (source, used, target, why) for source, target, used in module_calls()
                    for why in [breaks_rules(source, target, used, apis)] if why)
    check("no calls that break the module rules" + (" (%s)" % "; ".join(broken) if broken else ""), not broken)
    # Every name on the list is one its module defines.
    owner = module_tables()
    sources = {module: "".join((ADDON / f).read_text() for f in FILES if MODULE_OF[f] == module) for module in LAYER}
    def defines(module, name):
        return re.search(r"(?:function\s+%s\s*\(|^%s\s*=)" % (re.escape(name), re.escape(name)), sources[module], re.M)
    stale = sorted(name for module, names in apis.items() for name in names
                   if name.startswith("VendorProfit.") and not (module == "Core" and defines(module, name))
                   or not name.endswith(".*") and not name.startswith("VendorProfit.") and not (name.split(".")[0] in owner
                   and MODULE_OF[owner[name.split(".")[0]]] == module
                   and re.search(r"(?:function\s+%s\s*\(|^%s\s*=)" % (re.escape(name), re.escape(name)),
                                 sources[module], re.M)))
    check("every name on the public API lists is defined by its module" + (" (%s)" % ", ".join(stale) if stale else ""),
          not stale)
    # The addon's own table (VendorProfit.X that isn't a module table) is
    # Core's: only Core puts things there, and another module uses only what
    # Core's list names, as VendorProfit.X.
    root = {}
    for name in FILES:
        code = re.sub(r"--[^\n]*", "", (ADDON / name).read_text())
        for field in re.findall(r"^function\s+VendorProfit\.(\w+)\s*\(", code, re.M) + re.findall(r"^VendorProfit\.(\w+)\s*=", code, re.M):
            if field not in owner:
                root.setdefault(field, set()).add(name)
    outside = sorted("%s (%s)" % (field, ", ".join(sorted(files))) for field, files in root.items()
                     if any(MODULE_OF[f] != "Core" for f in files))
    check("only Core puts things on the addon's own table" + (" (%s)" % "; ".join(outside) if outside else ""), not outside)
    unlisted = sorted({"%s>VendorProfit.%s" % (name, field) for name in FILES if MODULE_OF[name] != "Core"
                       for field in re.findall(r"VendorProfit\.(\w+)", re.sub(r"--[^\n]*", "", (ADDON / name).read_text()))
                       if field in root and "VendorProfit." + field not in apis["Core"]})
    check("other modules use only the names Core lists on the addon's own table" + (" (%s)" % "; ".join(unlisted) if unlisted else ""),
          not unlisted)

# No global table: the addon's own is private (rule 5). Its globals are only
# what the game needs by name: saved variables, the slash command, frames.
check("the addon defines no global VendorProfit", "VendorProfit" not in ADDED_GLOBALS)
stray = sorted(g for g in ADDED_GLOBALS if g not in ("VendorProfitDB", "VendorProfitCharDB")
               and not re.match(r"^SLASH_VENDORPROFIT\d$", g) and not re.match(r"^VendorProfit\w+(Button|Frame|Panel)$", g))
check("its only globals are saved variables, the slash command and named frames" + (" (%s)" % ", ".join(stray) if stray else ""),
      not stray)

# Test-only helpers live under Module._test (rule 7): the addon itself never
# reaches them, and none is left behind that no test uses.
helpers, misuse = set(), []
for name in FILES:
    code = re.sub(r"--[^\n]*", "", (ADDON / name).read_text())
    helpers |= set(re.findall(r"^function\s+(\w+\._test\.\w+)\s*\(", code, re.M))
    rest = re.sub(r"^\w+\._test = \{\}$|^function\s+\w+\._test\.\w+\s*\(", "", code, flags=re.M)
    misuse += ["%s:%d" % (name, rest.count("\n", 0, m.start()) + 1) for m in re.finditer(r"\b_test\b", rest)]
check("the addon never uses its test-only helpers" + (" (%s)" % ", ".join(misuse) if misuse else ""), not misuse)
tests = pathlib.Path(__file__).read_text()
unused = sorted(h for h in helpers if not re.search(r"\b%s\." % re.escape(h.split(".")[0]) + r"_test\.%s\b" % h.split(".")[2], tests)
                and not re.search(r'\+ "\._test\.%s\b|%%s\._test\.%s\b' % (h.split(".")[2], h.split(".")[2]), tests))
check("every test-only helper is used by a test" + (" (unused: %s)" % ", ".join(unused) if unused else ""), not unused)

# The events bus.
run, ev = client()
run('''
    __got = {}
    VendorProfit.Events.Listen("AuctionReturned", function(item, n) table.insert(__got, "a" .. item .. "x" .. n) end)
    VendorProfit.Events.Listen("AuctionReturned", function() error("listener broke") end)
    VendorProfit.Events.Listen("AuctionReturned", function(item, n, extra) table.insert(__got, "b" .. tostring(extra)) end)
    VendorProfit.Events.Send("AuctionReturned", 18631, 18, nil)
''')
check("an event reaches every listener, in order, with its arguments, a broken one reported but not stopping the rest",
      list(ev("__got").values()) == ["a18631x18", "bnil"] and ev("#__stub.errors") == 1)
check("sent with no listeners: nothing happens", run('VendorProfit.Events.Send("Crafted", 1, 2, 3)') is None)
misspelt = ev('(function() return select(2, pcall(VendorProfit.Events.Send, "AuctionsReturned")) end)()')
check("a misspelt event name is an error, not silence", "unknown event AuctionsReturned" in str(misspelt))
run('''
    __n = 0
    local function count() __n = __n + 1 end
    VendorProfit.Events.Listen("Crafted", count)
    VendorProfit.Events.Send("Crafted")
    VendorProfit.Events.Unlisten("Crafted", count)
    VendorProfit.Events.Send("Crafted")
''')
check("a listener that stops listening hears nothing more", ev("__n") == 1)
# Recorded vendor prices (VendorPrices.lua owns them): the cheapest seen,
# VendorPricesChanged only when one changed, and they come first.
run('''
    __pricesChanged = 0
    VendorProfit.Events.Listen("VendorPricesChanged", function() __pricesChanged = __pricesChanged + 1 end)
    __first = VendorProfit.VendorPrices.Record({ [2320] = 9 })
    __again = VendorProfit.VendorPrices.Record({ [2320] = 12 })
''')
check("a vendor price recorded: the cheapest kept, VendorPricesChanged sent only when one changed",
      ev("__first") and not ev("__again") and ev("__pricesChanged") == 1 and ev("VendorProfit.VendorPrices.Recorded(2320)") == 9
      and ev("VendorProfitCharDB.vendorPrices[2320]") == 9)
check("...and it comes first", ev("(VendorProfit.GetBuyPrices(2320))") == 9)
known = set(re.findall(r"^    (\w+) = true,", (ADDON / "Core" / "Events.lua").read_text(), re.M))
documented = set(re.findall(r"^\| `(\w+)` \|", (ADDON.parent / "docs" / "architecture.md").read_text(), re.M))
check("the events the bus knows are the ones the architecture document lists", known == documented and len(known) == 10)
code = "".join(re.sub(r"--[^\n]*", "", (ADDON / name).read_text()) for name in FILES)
silent = sorted(e for e in known if not re.search(r'Send\("%s"' % e, code))
unheard = sorted(e for e in known if not re.search(r'Listen\("%s"' % e, code))
check("every event is sent somewhere and heard somewhere" + (" (never sent: %s; never heard: %s)" % (silent, unheard)
      if silent or unheard else ""), not silent and not unheard)

# Every string in L is used somewhere.
sources = "".join((ADDON / name).read_text() for name in FILES)
keys = re.findall(r"^    ([A-Z][A-Z0-9_]+) = ", (ADDON / "Core" / "Core.lua").read_text(), re.M)
unused = [k for k in keys if not re.search(r"L\.%s\b" % k, sources)]
check("every string in L is used" + (" (unused: %s)" % ", ".join(unused) if unused else ""), not unused)


print()
failed = [label for label, ok in results if not ok]
print("%d passed, %d failed" % (len(results) - len(failed), len(failed)))
sys.exit(1 if failed else 0)
