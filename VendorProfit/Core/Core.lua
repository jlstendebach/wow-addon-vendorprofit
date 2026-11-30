-- Vendor Profit for Auctionator: adds to Auctionator's crafting info (To Craft
-- / Profit) in the professions window, leaving Auctionator's own lines as
-- they are:
--
--     To Craft: ...                Auctionator
--     Profit: ...                  Auctionator
--     Vendor Profit: ...           sold to a vendor, at Auctionator's To Craft
--                                  cost (VendorLine.lua)
--     ----- Cheapest Route -----   crafting reagents yourself where that's
--     To Craft: ...                cheaper (RouteSection.lua, using
--     Profit: ...                  Recipes.lua and Route.lua)
--     Vendor Profit: ...
--     [Queue]                      QueueButton.lua, for the shopping panel
--
-- This file holds what they share: prices, working out the recipe being
-- shown, and attaching to Auctionator's frame. The addon only reads from
-- Auctionator. It adds its own regions to Auctionator's crafting info frame
-- and post-hooks that frame's UpdateTotal to know when to refresh. It never
-- changes Auctionator's text, settings or data.

local ADDON_NAME, ns = ...

-- The addon's table, private to its files (each gets it from ns): no global,
-- so no other addon or macro can reach into it (docs/architecture.md, rule
-- 5). The only globals are what the game needs by name: the saved
-- variables, the slash command and named frames.
local VendorProfit = {}
ns.VendorProfit = VendorProfit

VendorProfit.VERSION = C_AddOns.GetAddOnMetadata(ADDON_NAME, "Version")

-- The frame Auctionator puts under a recipe's reagents in the professions
-- window. It's created the first time the professions window opens.
VendorProfit.AUCTIONATOR_FRAME = "AuctionatorCraftingInfoProfessionsFrame"

VendorProfit.L = {
    VENDOR_PROFIT = "Vendor Profit:",
    TO_CRAFT = "To Craft:",
    PROFIT_COLON = "Profit:",
    NO_SELL_PRICE = "can't be sold to vendors",
    NO_AUCTION_PRICE = "no auction price",
    MISSING_PRICES = "(missing reagent prices)",
    ROUTE_TITLE = "Cheapest Route",
    SOURCE_VENDOR = "buy (vendor)",
    SOURCE_AUCTION = "buy (auction)",
    SOURCE_CRAFT = "craft",
    MAKES = "makes %d",
    SAVES_STEP = "saves %s",
    SOURCE_NONE = "no price",
    AUCTIONATOR_COST = "Auctionator's To Craft",
    SAVES = "Saves",
    RECIPES_FROM = "Uses your recipes from: %s.",
    NO_RECIPES = "No recipes saved yet.",
    OPEN_PROFESSIONS = "Open each profession once to add its recipes.",

    -- Search button
    SEARCH_TREE = "Search",
    SEARCH_TREE_HELP = "Looks up live lowest prices for every item in this recipe's crafting tree (the item, its reagents and everything they could be crafted from) in one request. Auctionator saves them, so the Cheapest Route updates.",
    SEARCH_TREE_SHIFT = "Shift-click to list them in Auctionator's search instead.",
    SEARCH_BUSY = "Looking up prices...",
    SEARCH_NOTHING = "Nothing in this recipe's tree can be listed on the auction house.",
    SEARCH_FAILED = "|cffffd100Vendor Profit:|r %s",
    SEARCH_NO_ANSWER = "The auction house didn't answer. Try Search again.",

    -- Best Crafts
    BEST_BUTTON = "Vendor Profit",
    BEST_BUTTON_HELP = "Shows your best crafts from every profession you've opened (the Filter menu picks which), each along its cheapest route, in the Vendor Profit window. Your shopping list is on its other tab.",
    BEST_TITLE = "Best Crafts: %s",
    BEST_TITLE_ALL = "Best Crafts",
    BEST_TAB_VENDOR = "Vendor",
    BEST_TAB_AUCTION = "Auction",
    TURN_INS = "Turn-ins",
    TURN_IN_SHELDONORE = "Artilleryman Sheldonore",
    TURN_IN_IRONFORGE = "Ironforge",
    TURN_IN_KOLARK = "Bounty Hunter Kolark",
    TURN_IN_ORGRIMMAR = "Orgrimmar",
    BEST_TURN_IN = "Hand in %d %s to %s, %s.",
    BEST_TURN_IN_VERSUS = "%s: %s profit per %d",
    BEST_MODE_CHEAPEST = "Cheapest",
    BEST_MODE_EXACT = "Exact",
    BEST_MODE_CHEAPEST_HELP = "Price each craft along its cheapest route: its reagents crafted where that's cheaper than buying them.",
    BEST_MODE_EXACT_HELP = "Price each craft as the exact recipe, as Auctionator does: its reagents bought, never crafted.",
    BEST_CHEAPEST_MARK = "(cheapest)",
    BEST_RECIPE = "Recipe",
    BEST_ROI = "ROI",
    BEST_SORT_HELP = "Click to sort by this column; again to reverse.",
    BEST_SORT_UP = "|TInterface\\Buttons\\Arrow-Up-Up:10:10|t",
    BEST_SORT_DOWN = "|TInterface\\Buttons\\Arrow-Down-Up:10:10|t",
    BEST_INVESTMENT = "Investment",
    BEST_PROFIT = "Profit",
    BEST_PER_HOUR = "Profit/hr",
    BEST_PER_HOUR_HELP = "A craft's profit times how many you can cast in an hour: just the casting, not walking to an anvil or the moment between crafts, and not whether that many would sell.",
    BEST_QUEUE_HELP = "Adds one craft to your shopping order, priced the way the list is. Shift-click: five. Ctrl-click: the other way (exact recipe or cheapest route).",
    BEST_RESIZE_HELP = "Drag up or down to show fewer or more recipes.",
    BEST_FAVORITE_HELP = "Favorite: keep it at the top of the list.",
    BEST_UNFAVORITE_HELP = "Remove from favorites.",
    BEST_UNQUEUE_HELP = "Removes one craft from your shopping order. Shift-click: five. Ctrl-click: only from the one queued the other way.",
    BEST_EXACT_HINT = "Hold Ctrl on a row to price it as the exact recipe: its reagents bought, never crafted.",
    BEST_CHEAPEST_HINT = "Hold Ctrl on a row to price it along its cheapest route: its reagents crafted where that's cheaper.",
    BEST_QUEUED_HEADING = "Q",
    BEST_AUCTIONS_HEADING = "AH",
    BEST_SOLD_HEADING = "7d",
    BEST_SOLD_HELP = "How many you sold at auction in the last 7 days: items, not crafts.\nIn orange: a hot craft, one of your top sellers lately, by profit at auction, recent sales counting most.",
    BEST_HOT_TOOLTIP = "Hot: about %s profit a day lately.",
    BEST_SOLD_RECENT = "Last 7 days at auction: %s",
    BEST_MAKES = "Makes %d per craft",
    BEST_INVESTMENT_EACH = "Investment per item",
    BEST_PROFIT_EACH = "Profit per item",
    BEST_AUCTIONS_HELP = "How many you have up for auction, as of your last visit to the auction house.",
    BEST_QUEUED_HELP = "Crafts in your shopping order.",
    BEST_SCAN_HELP = "Looks up live lowest prices for every item in the shown professions' recipes, in a few batches. Auctionator saves them too.",
    BEST_SCAN_OPEN_AH = "Open the auction house to look up live prices.",
    BEST_SCANNING = "Looking up prices: batch %d of %d",
    BEST_SCANNED = "Live prices updated.",
    BEST_SCAN_FAILED = "The auction house didn't answer. Try Scan again.",
    BEST_AH_CLOSED = "The auction house closed before the scan finished.",
    BEST_NOTHING_TO_SCAN = "Nothing in these recipes can be listed on the auction house.",
    BEST_OPEN_PROFESSION = "Open each of your professions once to list its recipes here. After that, they show here with the professions window closed.",
    BEST_NONE = "No saved recipes for these professions yet.",
    BEST_NO_MATCH = "No recipes match \"%s\".",
    BEST_NO_MATCH_FILTERS = "No recipes pass the filters.",
    BEST_FILTER = "Filter",
    BEST_FILTER_ON = "Filter (%d)",
    BEST_FILTER_RESET = "Clear the filters and minimums.",
    BEST_FILTER_PROFITABLE = "Profitable only",
    BEST_FILTER_HOT = "Hot only",
    BEST_FILTER_SKILL_UP = "Skill up",
    BEST_SKILL_OPTIMAL = "Guaranteed",
    BEST_SKILL_MEDIUM = "Likely",
    BEST_SKILL_EASY = "Unlikely",
    BEST_SKILL_UNKNOWN = "Some recipes have no skill-up color yet: open their profession once.",
    BEST_SKILL_SAVED = "Skill-up color as of when you last opened %s.",
    -- Two short lines: the menu is as wide as its widest line.
    BEST_SKILL_SAVED_NOTE = "Closed professions:\ncolors as last seen.",
    BEST_MIN_PROFIT = "Min profit:",
    BEST_MIN_PROFIT_HELP = "Hides recipes that make less than this per craft (on the Auction or Vendor tab you're on). 0: no minimum.",
    BEST_MIN_PER_HOUR = "Min profit/hr:",
    BEST_MIN_PER_HOUR_HELP = "Hides recipes that make less than this an hour of crafting (Profit/hr), and those with no Profit/hr. 0: no minimum.",
    BEST_MIN_ROI = "Min ROI:",
    BEST_MIN_ROI_HELP = "Hides recipes whose return on investment is below this percentage. 0: no minimum.",
    BEST_MIN_AND = "and",
    BEST_MIN_OR = "or",
    BEST_MIN_AND_HELP = "Recipes must meet every minimum that's set. Click to show those meeting any one of them instead.",
    BEST_MIN_OR_HELP = "Recipes need only meet one of the minimums that are set. Click to require all of them instead.",
    BEST_FILTER_PROFESSIONS = "Professions",
    BEST_NO_PRICE_FOR = "no price: %s",
    BEST_NO_VENDOR_PRICE = "no vendor price",
    BEST_NO_AUCTION_PRICE = "no auction price",
    BEST_LIVE_PRICES = "Live prices from %s.",
    BEST_AUCTIONATOR_PRICES = "Prices from Auctionator's last scan.",

    -- Queue button
    QUEUE = "Queue",
    QUEUE_HELP = "Adds %d crafts of this recipe (the number in the Create box) to your shopping order, along the Cheapest Route: reagents are crafted yourself where that's cheaper.",
    QUEUE_EXACT_HELP = "Adds %d crafts of this recipe (the number in the Create box) to your shopping order as it is: its reagents are bought or taken from what you have, never crafted.",
    QUEUED = "|cffffd100Vendor Profit:|r queued %d x %s. Shop for it on the Shopping List (/vprofit).",

    -- Shopping panel
    PANEL_TITLE = "Vendor Profit",
    MINIMAP_CLICK = "Click: open or close the window.",
    MINIMAP_DRAG = "Drag: move this button.",
    MINIMAP_HIDE = "/vprofit minimap hides it.",
    MINIMAP_HIDDEN = "|cffffd100Vendor Profit:|r minimap button hidden. /vprofit minimap shows it again.",
    MINIMAP_SHOWN = "|cffffd100Vendor Profit:|r minimap button shown.",
    TAB_SHOPPING = "Shopping List",
    TAB_BEST = "Best Crafts",
    TAB_HISTORY = "Profit History",
    TAB_PURCHASES = "Purchase History",
    PURCHASES_EMPTY = "No purchases yet. What you buy from vendors shows up here straight away; auction house purchases when you take them out of the mailbox.",
    PURCHASES_FROM = "From",
    PURCHASES_EACH = "Each",
    PURCHASES_TOTAL = "Total",
    PURCHASES_NOW = "Now",
    PURCHASES_EACH_LONG = "You paid each",
    PURCHASES_NOW_LONG = "Cheapest now (vendor or auction)",
    HISTORY_TOTAL = "Profit: %s from %d sales. Last 7 days: %s.",
    HISTORY_EMPTY = "No sales yet. Crafts you make from now on are tracked, with what their materials cost you. Their sales show up here when you sell to a vendor, or take an auction's payment from the mailbox.",
    HISTORY_DATE = "Date",
    HISTORY_ITEM = "Item",
    HISTORY_COST = "Cost",
    HISTORY_SOLD = "Sold for",
    HISTORY_VENDOR = "Vendor",
    HISTORY_AUCTION = "Auction",
    HISTORY_DATE_FORMAT = "%m/%d",
    HISTORY_TIME_FORMAT = "%b %d, %H:%M",
    HISTORY_BOUGHT = "Bought",
    HISTORY_OWN = "Your own items, at market value",
    HISTORY_SOLD_VENDOR = "Sold to a vendor for",
    HISTORY_SOLD_AUCTION = "Sold at auction for (after the cut)",
    HISTORY_VIEW_SALES = "Sales",
    HISTORY_VIEW_ITEMS = "Best Sellers",
    HISTORY_NO_MATCH = "No sales match your search.",
    HISTORY_NO_RANGE = "No sales in this range.",
    HISTORY_RANGE_ALL = "All time",
    HISTORY_RANGE_DAYS = "Last %d days",
    HISTORY_RANGE_SALES = "Last %d sales",
    HISTORY_RANGE_HELP = "Which sales to show and add up. All time counts every sale; the rest look back over your last %d.",
    HISTORY_SOLD_UNITS = "Sold",
    HISTORY_AVERAGE = "Avg profit",
    HISTORY_SOLD_COUNT = "%d sold in %d sales",
    HISTORY_SOLD_COUNT_ONE = "%d sold in 1 sale",
    HISTORY_AVERAGE_COST = "Average cost",
    HISTORY_AVERAGE_SOLD = "Average sold for",
    HISTORY_TO_VENDORS = "Sold to vendors",
    HISTORY_AT_AUCTION = "Sold at auction",
    HISTORY_LAST_SOLD = "Last sold %s",
    HISTORY_AVERAGE_ROI = "Avg ROI",
    BEST_SALES_TITLE = "Your sales, all time",
    BEST_NO_SALES = "No sales of it recorded yet.",
    TAB_GOLD = "Gold",
    GOLD_TOTAL = "Gold: %s across %d characters. Last 7 days: %s.",
    GOLD_TOTAL_ONE = "Gold: %s on one character. Last 7 days: %s.",
    GOLD_EMPTY = "No gold recorded yet. Each character's gold is saved from its next login on.",
    GOLD_NONE_SELECTED = "No characters selected. Tick some in the Characters menu.",
    GOLD_CHARACTERS = "Characters",
    GOLD_CHARACTERS_SOME = "Characters (%d of %d)",
    GOLD_SHOW_ALL = "Show every character.",
    GOLD_RANGE_HELP = "How far back the graph goes.",
    GOLD_RANGE_DAY = "Last 24 hours",
    GOLD_RANGE_MONTHS = "Last %d months",
    GOLD_RANGE_YEAR = "Last year",
    GOLD_HELP = "Drag across the graph to zoom in. Right-click to zoom back out.",
    GOLD_ZOOMED = "Zoomed in. Right-click the graph to zoom back out.",
    GOLD_HOUR_FORMAT = "%H:%M",
    GOLD_MONTH_FORMAT = "%b '%y",
    HEAD_QUEUED = "Crafting Queue",
    HEAD_POST_QUEUE = "Post Queue",
    POST_QUEUE_IN_BAGS = "(%d in bags)",
    POST_QUEUE_REMOVE = "Take %s off the Post Queue (keep them).",
    POST_QUEUE_MORE = "Post one more. Shift-click: five more.",
    POST_QUEUE_FEWER = "Post one fewer. Shift-click: five fewer.",
    HEAD_TODO = "To do",
    STEP_BUY = "Buy",
    STEP_MAIL = "Collect from mailbox",
    STEP_BANK = "Take from bank",
    STEP_CRAFT = "Craft",
    STEP_CRAFT_TIME = "Craft (%d min)",
    STEP_POST = "Post",
    STEP_HAND_IN = "Hand in",
    TODO_HAND_IN = "1 time",
    TODO_HAND_INS = "%d times",
    QUEUED_TURN_IN_MARK = "(turn-in)",
    POST_POST = "Post",
    POST_ANYWAY = "Post anyway",
    POST_POSTING = "Posting...",
    POST_OPEN_AH = "Talk to an auctioneer to post what the order crafted.",
    POST_PRICE_HELP = "Looks up the lowest price of %s, then the next click posts it.",
    POST_PRICING = "Looking up the lowest price of %s...",
    POST_POSTING_HELP = "Waiting for the auction house to take them.",
    POST_HELP = "Posts %d %s at %s each, for the shortest time.",
    POST_BELOW_COST_HELP = "That's below what they cost you (%s each, after the auction house's cut). Click to post anyway.",
    POST_ANYWAY_HELP = "Below what they cost you (%s each). Click again to post anyway.",
    POST_AT = "Post %d %s at %s each",
    POST_FOR = ", for %s",
    POST_DURATION_N = "duration %d",
    POST_GUESSED = "(nothing listed: up from the last known %s)",
    POST_SKIPPED_CHEAP = "(skipping a few suspiciously cheap)",
    POST_LISTED_SKIPPED = "(skipped)",
    POST_LISTED_TITLE = "Listed now: %s",
    POST_BELOW_COST = "Below what they cost you (%s each).",
    POST_NO_PRICE = "No price known for %s, and nothing listed: post it yourself.",
    POST_NO_ANSWER = "The auction house didn't answer for %s. Click Post to try again.",
    POST_NO_REPLY = "No word that %s posted. Check your auctions, then click Post to try again.",
    POSTED = "Posted %d %s at %s each.",
    POST_FAILED = "Couldn't post %s: %s",
    HEAD_BAGS = "Already in your bags",
    HEAD_PROFIT = "Profit",
    EMPTY_PROFIT = "What the queued crafts sell for, cost and make. Shows once something's queued.",
    EMPTY_QUEUED = "Recipes to craft. Queue one with + on Best Crafts, or Queue in a recipe's Cheapest Route section in the professions window.",
    EMPTY_POST_QUEUE = "Items to post at the auction house. What the queue crafts comes here, and so do auctions that come back by mail.",
    EMPTY_TODO = "Steps to buy, craft, hand in and post, in order. Shows once something's queued.",
    EMPTY_BAGS = "What the order uses from your bags. Shows once something's queued.",
    QUEUED_REMOVE = "Remove from the order.",
    QUEUED_MORE = "Craft one more. Shift-click: five more.",
    QUEUED_FEWER = "Craft one fewer. Shift-click: five fewer.",
    QUEUED_COST = "Cost (cheapest route)",
    QUEUED_COST_EXACT = "Cost (exact recipe)",
    QUEUED_EXACT_MARK = "(exact)",
    QUEUED_NO_VENDOR = "can't be sold to vendors",
    NOT_SCANNED = "not scanned",
    ONLY_LISTED = "only %d listed",
    TODO_ITEM = "1 item",
    TODO_ITEMS = "%d items",
    TODO_RECIPE = "1 recipe",
    TODO_RECIPES = "%d recipes",
    CRAFTS = "%d crafts",
    CRAFTS_ONE = "%d craft",
    NEXT_MARK = "\194\187",
    VENDOR_PRICE = "Vendor price",
    AUCTION_PRICE = "Auction price",
    SPENT = "Spent on this order so far",
    ITEMS_YOU_HAVE = "Items you have",
    ITEMS_TO_BUY = "Items to buy",
    VENDOR_PROFIT_ROW = "Vendor profit",
    AUCTION_PROFIT_ROW = "Auction profit",
    BUY_OPEN_AH = "Open AH",
    VENDOR_BUY_HELP = "Buy from this vendor: %s, for %s.",
    VENDOR_BOUGHT = "|cffffd100Vendor Profit:|r bought %s from the vendor for %s.",
    VENDOR_SHORT = "|cffffd100Vendor Profit:|r not enough gold for all of: %s.",
    VENDOR_FIND = "The rest is sold by vendors. Talk to one that sells it to buy it here.",
    VENDOR_BUYING = "Waiting for your purchase to reach your bags.",
    PRICES_NO_VENDOR = "|cffffd100Vendor Profit:|r talk to a vendor first, then /vprofit prices lists its prices.",
    PRICES_TITLE = "Vendor prices",
    PRICES_NOTE = "%d items, %d new or changed. Copy (Ctrl+C) the lines you want into VendorPrices.lua.",
    BUY_OPEN_AH_HELP = "Talk to an auctioneer to buy. Until you scan there, prices are from Auctionator's last scan.",
    BUY_SCAN_HELP = "Scans the auction house for live prices of what's left to buy.",
    BUY_SCANNING = "Scanning...",
    SCAN_LIMIT_WAIT = "Waiting: the auction house answers %d searches a minute, from all addons together.",
    ACTION_BLOCKED = "|cffffd100Vendor Profit:|r the game blocked %s (it blamed %s). Please report this line.",
    BUY_PRICING = "Pricing...",
    BUY_BUY = "Buy",
    BUY_CONFIRM = "Confirm",
    BUY_BUYING = "Buying...",
    BUTTON_SCANNING = "Scanning %d of %d...",
    BUTTON_LOOKING_UP = "Looking up prices for the whole order...",
    BUTTON_NOTHING = "Nothing to buy here",
    BUTTON_NOT_PROFITABLE = "Not profitable: at these prices, neither selling to a vendor nor at auction makes money.",
    BUTTON_BUY = "Buy %d %s for %s",
    BUTTON_QUOTING = "Getting the price from the auction house...",
    BUTTON_CONFIRM = "Confirm: %d %s for %s",
    BUTTON_BUYING = "Buying...",
    CRAFT_LABEL = "Craft",
    OPENING_LABEL = "Opening...",
    OPENING_HELP = "Waiting for %s to open.",
    OPEN_LABEL = "Open %s",
    CRAFT_ONCE = "Craft %s",
    CRAFT_TIMES = "Craft %s, %d times",
    OPEN_TO_CRAFT = "Open %s to craft %s",
    OPEN_AFTER_COMBAT = "Open %s after combat to craft %s",
    OPEN_PROFESSION_HELP = "Opens %s.",
    PROFESSIONS_BUTTON = "Professions",
    PROFESSIONS_NEXT = "Next %d/%d",
    PROFESSIONS_CLOSE = "Close",
    PROFESSIONS_OPEN_HELP = "Opens %s (%d of %d) to save its recipes and skill-up colors. Keep clicking: each click opens the next profession, and the last one closes the window.",
    PROFESSIONS_CLOSE_HELP = "Closes the professions window: every profession is saved.",
    PROFESSIONS_COMBAT = "Open your professions after combat.",
    PROFESSIONS_REST = "All saved. Ready again in a moment.",
    PROFESSIONS_NONE = "None of your professions has a window to open.",
    NEED_MATERIALS = "Missing materials for %s",
    NEED_STATION = "Needs %s nearby to craft %s",
    STATIONS_NONE = "|cffffd100Vendor Profit:|r nothing to craft.",
    STATIONS_LINE = "|cffffd100Vendor Profit:|r %s (%s): %s",
    STATIONS_NEEDS_NONE = "needs no station",
    STATIONS_HERE = "%s, and you're at one",
    STATIONS_AWAY = "%s, and you're not at one",
    STATIONS_UNKNOWN = "%s, the game doesn't say if you're at one",
    CRAFTING = "Crafting...",
    SCAN = "Scan",
    CANCEL = "Cancel",
    BUY_ANYWAY = "Buy anyway",
    BUY_ANYWAY_HELP = "Click to buy anyway, until the next scan.",
    ORDER_DONE = "|cffffd100Vendor Profit:|r order done: everything queued is crafted.",
    BUY_SCAN_FIRST = "Scans prices first. Then click Buy for each purchase, and confirm it.",
    BUY_SCAN_NEW = "Scans prices for what was queued since the last scan. Then click Buy for each purchase.",
    SCAN_OPEN_AH = "Open the auction house to scan live prices.",
    FROM_AUCTION = "auction",
    FROM_VENDOR = "vendor",
    BANK_TAKE = "Take",
    BANK_TAKING = "Taking...",
    BANK_OPEN_FIRST = "Open your bank to take these out.",
    BANK_TAKE_HELP = "Moves exactly these from your bank into your bags.",
    BANK_DONE = "Took everything from the bank.",
    BANK_SOME_MISSING = "Took what was there; some of it wasn't in the bank.",
    BANK_NOTHING_FOUND = "None of these are in the bank.",
    BANK_CHANGED = "The bank changed while moving. Click Take from bank again.",
    BANK_CLOSED_MID = "The bank closed before everything was moved.",
    BANK_MOVE_STUCK = "An item didn't finish moving. Click Take from bank again.",
    BAGS_FULL = "Your bags are full.",

    -- Shopping messages
    SCAN_FAILED = "Couldn't scan %s. Scan again to retry.",
    NOT_PROFITABLE_STOPPED = "Neither selling to a vendor nor at auction makes money at these prices. Scan again, or choose Buy anyway.",
    NOT_ENOUGH_GOLD = "Not enough gold for the next purchase.",
    NO_QUOTE = "The auction house didn't give a price for %s. Click Buy to try again.",
    SCANNED_CLICK_BUY = "Prices are in. Click Buy for %s.",
    SCAN_NONE_LISTED = "Nothing listed for %s: planned without the auction house (crafted, where you can).",
    QUOTE_BUSY = "The auction house was busy and didn't price %s. Click Buy again.",
    BUTTON_AH_BUSY = "Waiting a moment for the auction house to be ready...",
    NO_PURCHASE_REPLY = "No reply buying %s. Scanning it again: check your mailbox before buying more.",
    PRICE_WENT_UP = "%s costs more than scanned (%s, now %s). Scanning it again.",
    PRICE_UNAVAILABLE = "%s isn't available at that price any more. Scanning it again.",
    BOUGHT = "Bought %d %s for %s.",
    PURCHASE_FAILED = "Buying %s failed. Scanning it again.",
    AUCTION_SEARCH_AGAIN = "Finding %s's auctions again: the auction house only sells from the latest search.",
    AUCTION_GONE = "%s was bought by someone else first. Buy goes on to the next cheapest.",
    AUCTION_CHANGED = "%s's auctions changed since the scan. Finding them again.",
    BID_BUSY = "The auction house was busy and didn't buy %s. Click Buy again.",
}

-- Prices ---------------------------------------------------------------------

-- What it costs to buy one: from a vendor (Auctionator only knows vendor
-- prices for items it has seen at a vendor) and on the auction house.
function VendorProfit.GetBuyPrices(itemID)
    local api = Auctionator.API.v1
    -- What this character has seen a vendor charge (VendorPrices.lua: the
    -- cheapest, reputation discounts and all); otherwise Auctionator's vendor
    -- price once it has seen a vendor sell the item; until then, the usual
    -- price (VendorPrices.lua too).
    local vendor = VendorProfit.VendorPrices.Recorded(itemID) or api.GetVendorPriceByItemID(ADDON_NAME, itemID)
    if vendor == nil and VendorProfit.KNOWN_VENDOR_PRICES then
        vendor = VendorProfit.KNOWN_VENDOR_PRICES[itemID]
    end
    return vendor, api.GetAuctionPriceByItemID(ADDON_NAME, itemID)
end

-- Price of one reagent the way Auctionator prices reagents: the vendor price
-- if there is one, otherwise the auction price.
function VendorProfit.GetReagentPrice(itemID)
    local vendor, auction = VendorProfit.GetBuyPrices(itemID)
    return vendor or auction
end

-- What a seller keeps of an auction sale: Auctionator's figure, or 95%.
function VendorProfit.GetAfterAHCut()
    local constants = Auctionator.Constants
    return constants and constants.AfterAHCut or 0.95
end

-- Auctionator's auction price for a crafted item, or nil.
function VendorProfit.GetOutputAuctionPrice(itemLink)
    return Auctionator.API.v1.GetAuctionPriceByItemLink(ADDON_NAME, itemLink)
end

-- Walks the required reagents. Returns their total cost, cheapest option per
-- slot, and whether any slot has no price at all (Auctionator counts those as
-- free, which makes a craft look more profitable than it is).
local function ScanReagents(recipeSchematic)
    local total, missing = 0, false
    for _, slot in ipairs(recipeSchematic.reagentSlotSchematics) do
        if slot.reagentType == Enum.CraftingReagentType.Basic and #slot.reagents > 0 then
            local cheapest
            for _, reagent in ipairs(slot.reagents) do
                local price = reagent.itemID and VendorProfit.GetReagentPrice(reagent.itemID)
                if price and price > 0 and (cheapest == nil or price < cheapest) then
                    cheapest = price
                end
            end
            if cheapest then
                total = total + cheapest * slot.quantityRequired
            else
                missing = true
            end
        end
    end
    return total, missing
end

-- What it costs to craft once. Auctionator's figure when available, so it
-- matches the To Craft line; otherwise the reagent scan's own total.
local function GetCraftCost(recipeSchematic, transaction, scannedTotal)
    local calculate = Auctionator.CraftingInfo and Auctionator.CraftingInfo.CalculateCraftCost
    if calculate then
        return calculate(recipeSchematic, transaction)
    end
    return scannedTotal
end

-- The recipe being shown ----------------------------------------------------

-- Works out what the lines need for the recipe a schematic form is showing.
-- Returns a result table, or nil when the recipe makes no item (enchants).
--   status "loading":  item info isn't cached yet; only itemLink is set
--   status "noSell":   the item has no vendor price; profit is nil
--   status "ok":       profit is the vendor profit
-- Every status but "loading" also has itemID, sellPrice, count, cost (the To
-- Craft cost), missingPrices and recipeSchematic.
function VendorProfit.Calculate(schematicForm)
    local recipeInfo = schematicForm:GetRecipeInfo()
    if recipeInfo == nil or recipeInfo.isEnchantingRecipe then
        return nil
    end

    local recipeID = recipeInfo.recipeID
    local recipeSchematic = C_TradeSkillUI.GetRecipeSchematic(recipeID, false, schematicForm:GetCurrentRecipeLevel())
    local transaction = schematicForm:GetTransaction()
    if recipeSchematic == nil or transaction == nil then
        return nil
    end

    local outputData = C_TradeSkillUI.GetRecipeOutputItemData(
        recipeID,
        transaction:CreateCraftingReagentInfoTbl(),
        transaction:GetAllocationItemGUID()
    )
    local itemLink = outputData and outputData.hyperlink
    if itemLink == nil then
        return nil
    end

    local sellPrice = select(11, C_Item.GetItemInfo(itemLink))
    if sellPrice == nil then
        return { status = "loading", itemLink = itemLink }
    end

    local scannedTotal, missing = ScanReagents(recipeSchematic)
    local cost = GetCraftCost(recipeSchematic, transaction, scannedTotal)
    -- Same count Auctionator's Profit line uses: the guaranteed minimum.
    local count = math.max(recipeSchematic.quantityMin or 1, 1)

    local result = {
        status = sellPrice > 0 and "ok" or "noSell",
        itemLink = itemLink,
        itemID = recipeSchematic.outputItemID or C_Item.GetItemInfoInstant(itemLink),
        sellPrice = sellPrice,
        count = count,
        cost = cost,
        missingPrices = missing,
        recipeSchematic = recipeSchematic,
    }
    if sellPrice > 0 then
        result.profit = sellPrice * count - cost
    end
    return result
end

-- Item info -------------------------------------------------------------------

-- Items whose info the game hasn't sent yet (the first time a list shows
-- them, say): each is asked for once, and the views waiting on them are
-- redrawn once per batch, a moment after items start arriving, not once per
-- item. Asking again on every redraw multiplied: each arrival redrew, every
-- redraw asked again for every item still missing, and the redraws doubled
-- with each item (10 items, 1,024 redraws), freezing the game.
VendorProfit.ITEM_REDRAW_DELAY = 0.2
local waitingItems = {}   -- itemID -> { [redraw] = true }
local dueRedraws = {}     -- redraw -> true
local redrawScheduled = false

local function RunRedraws()
    redrawScheduled = false
    local redraws = dueRedraws
    dueRedraws = {}
    for redraw in pairs(redraws) do
        xpcall(redraw, geterrorhandler())
    end
end

-- Calls redraw (always the same function for a view, so it's only queued
-- once) after the item's info arrives.
function VendorProfit.RedrawWhenLoaded(itemID, redraw)
    local redraws = waitingItems[itemID]
    if redraws then
        redraws[redraw] = true
        return
    end
    waitingItems[itemID] = { [redraw] = true }
    Item:CreateFromItemID(itemID):ContinueOnItemLoad(function()
        local waiting = waitingItems[itemID] or {}
        waitingItems[itemID] = nil
        for fn in pairs(waiting) do
            dueRedraws[fn] = true
        end
        if not redrawScheduled then
            redrawScheduled = true
            C_Timer.After(VendorProfit.ITEM_REDRAW_DELAY, RunRedraws)
        end
    end)
end

-- Coin icons, as the game draws them in money text.
VendorProfit.COINS = {
    gold = "|TInterface\\MoneyFrame\\UI-GoldIcon:0:0:2:0|t",
    silver = "|TInterface\\MoneyFrame\\UI-SilverIcon:0:0:2:0|t",
    copper = "|TInterface\\MoneyFrame\\UI-CopperIcon:0:0:2:0|t",
}

-- Makes a thin line (a texture 1 high) always draw. The game rounds a
-- texture's edges to whole screen pixels, so at a UI scale where 1 is less
-- than a pixel (a smaller window or resolution), a line could round to no
-- pixels at all and vanish, depending on where it fell: some dividers drew,
-- others didn't. Sized to one pixel (PixelUtil) wasn't enough in a resized
-- window, where the game's idea of a pixel can be off, so the rounding is
-- also turned off for it: a line between two pixel rows is blended across
-- them, a touch softer, rather than dropped (as the gold graph's line is).
-- Called again whenever it's laid out, since the scale can change (the
-- panel redraws when it does).
function VendorProfit.HairLine(texture)
    if PixelUtil and PixelUtil.SetHeight then
        PixelUtil.SetHeight(texture, 1, 1)
    else
        texture:SetHeight(1)
    end
    if texture.SetSnapToPixelGrid then
        texture:SetSnapToPixelGrid(false)
        texture:SetTexelSnappingBias(0)
    end
end

-- Money as coins, like the game's own money text, except that silver and
-- copper are always two digits after a larger coin: 5s 07c, not 5s 7c, so it
-- can't be misread as 5s 70c. Coins that are zero are left out, except silver
-- between gold and copper (1g 00s 38c). Gold gets thousands separators.
function VendorProfit.FormatCoins(copper)
    copper = math.floor(math.abs(copper) + 0.5)
    local gold = math.floor(copper / 10000)
    local silver = math.floor(copper / 100) % 100
    local cop = copper % 100
    local coins = VendorProfit.COINS
    local parts = {}
    if gold > 0 then
        parts[#parts + 1] = (BreakUpLargeNumbers and BreakUpLargeNumbers(gold) or tostring(gold)) .. coins.gold
    end
    -- Between gold and copper, silver shows even when it's zero: 1g 00s 38c,
    -- not 1g 38c, which reads as 1g 38s at a glance.
    if silver > 0 or (gold > 0 and cop > 0) then
        parts[#parts + 1] = string.format(gold > 0 and "%02d" or "%d", silver) .. coins.silver
    end
    if cop > 0 or #parts == 0 then
        parts[#parts + 1] = string.format(#parts > 0 and "%02d" or "%d", cop) .. coins.copper
    end
    return table.concat(parts, " ")
end

-- A return on investment as a whole percentage: red with a minus for a
-- loss, a gray dash when there's none (nothing was spent).
function VendorProfit.FormatROI(roi)
    if roi == nil then
        return GRAY_FONT_COLOR:WrapTextInColorCode("-")
    end
    local text = string.format("%d%%", math.floor(roi * 100 + (roi >= 0 and 0.5 or -0.5)))
    if roi < 0 then
        return RED_FONT_COLOR:WrapTextInColorCode(text)
    end
    return text
end

-- A recipe's cast time in seconds, or nil if the game doesn't say. A
-- recipe's ID is its spell's (TradeSkillMaster times its queue the same
-- way, from the spell's castTime, on Forever too).
function VendorProfit.CastSeconds(recipeID)
    if recipeID == nil then
        return nil
    end
    local castTime
    if C_Spell and C_Spell.GetSpellInfo then
        local info = C_Spell.GetSpellInfo(recipeID)
        castTime = info and info.castTime
    elseif GetSpellInfo then
        castTime = select(4, GetSpellInfo(recipeID))
    end
    return castTime and castTime > 0 and castTime / 1000 or nil
end

-- How many crafts a + or - click on a queue adds or takes off: one, or
-- SHIFT_STEP with Shift held.
VendorProfit.SHIFT_STEP = 5
function VendorProfit.QueueStep()
    return IsShiftKeyDown() and VendorProfit.SHIFT_STEP or 1
end

-- Money text styled like Auctionator's Profit line: white, or red with a
-- minus for a loss.
function VendorProfit.FormatMoney(copper)
    copper = math.floor(copper + 0.5)
    if copper >= 0 then
        return WHITE_FONT_COLOR:WrapTextInColorCode(VendorProfit.FormatCoins(copper))
    end
    return RED_FONT_COLOR:WrapTextInColorCode("-" .. VendorProfit.FormatCoins(-copper))
end

-- Starts a list row's tooltip where the game puts an item's: just above the
-- row, past the end of its name (text). The row's hover area is wider than
-- the name, so the usual ANCHOR_RIGHT on it would put the tooltip too far out.
function VendorProfit.SetNameTooltipOwner(owner, text)
    GameTooltip:SetOwner(owner, "ANCHOR_NONE")
    GameTooltip:ClearAllPoints()
    local x = 0
    local textLeft, ownerLeft = text:GetLeft(), owner:GetLeft()
    if textLeft and ownerLeft then
        -- A long name is cut off at its column's width.
        local width = text:GetStringWidth()
        local column = text:GetWidth()
        if column and column > 0 then
            width = math.min(width, column)
        end
        x = textLeft - ownerLeft + width
    end
    GameTooltip:SetPoint("BOTTOMLEFT", owner, "TOPLEFT", x, 0)
end

-- Starts a list row's tooltip where the game puts one for a button: its
-- bottom left at the top right of the column (one of columns, the row's text
-- regions) under the cursor. It moves along as the cursor crosses into
-- another column.
function VendorProfit.SetRowTooltipOwner(owner, columns)
    GameTooltip:SetOwner(owner, "ANCHOR_NONE")
    local placedAt
    local function Place()
        local ownerLeft = owner:GetLeft()
        if ownerLeft == nil then
            return
        end
        local cursor = GetCursorPosition() / owner:GetEffectiveScale()
        -- The rightmost column starting left of the cursor; left of them
        -- all, the first.
        local column, first
        for _, region in ipairs(columns) do
            local left = region:GetLeft()
            if left then
                if left <= cursor and (column == nil or left > column:GetLeft()) then
                    column = region
                end
                if first == nil or left < first:GetLeft() then
                    first = region
                end
            end
        end
        column = column or first
        local x = column and column:GetRight() - ownerLeft or 0
        if x ~= placedAt then
            placedAt = x
            GameTooltip:ClearAllPoints()
            GameTooltip:SetPoint("BOTTOMLEFT", owner, "TOPLEFT", x, 0)
        end
    end
    Place()
    owner:SetScript("OnUpdate", function(self)
        if not GameTooltip:IsOwned(self) then
            self:SetScript("OnUpdate", nil)
            return
        end
        Place()
    end)
end

-- Lines -----------------------------------------------------------------------

-- Each line module has:
--   Create(frame, anchor)  adds its regions to Auctionator's frame under
--                          anchor (the region above it); returns its bottom
--                          region for the next line to anchor to
--   Refresh(frame, result) updates from VendorProfit.Calculate's result, or
--                          hides when result is nil
-- Lines appear in the order they're added.
local lines = {}
function VendorProfit.AddLine(line)
    lines[#lines + 1] = line
end

local attachedFrame     -- Auctionator's frame, once the lines are added to it
local pendingItemLink   -- output item whose info is loading, to refresh once

local function Refresh(frame)
    local result = VendorProfit.Calculate(frame:GetParent())

    if result and result.status == "loading" then
        -- Hide until the item's info arrives, then refresh once.
        local itemLink = result.itemLink
        result = nil
        if pendingItemLink ~= itemLink then
            pendingItemLink = itemLink
            Item:CreateFromItemLink(itemLink):ContinueOnItemLoad(function()
                if pendingItemLink == itemLink then
                    pendingItemLink = nil
                    VendorProfit.Refresh()
                end
            end)
        end
    end

    for _, line in ipairs(lines) do
        line.Refresh(frame, result)
    end
end

-- Refreshes the lines now. Errors are reported but never passed back up into
-- Auctionator's or Blizzard's code that triggered the refresh.
function VendorProfit.Refresh()
    local frame = attachedFrame
    if frame == nil or not frame:IsVisible() then
        return
    end
    xpcall(function() Refresh(frame) end, geterrorhandler())
end

local function Attach(frame)
    attachedFrame = frame

    -- Lines sit under Auctionator's text, in the same font, so they read as
    -- more lines of it. As children of Auctionator's frame they show and hide
    -- with it.
    local anchor = frame.Total
    for _, line in ipairs(lines) do
        anchor = line.Create(frame, anchor)
    end

    -- Auctionator calls UpdateTotal whenever the recipe, its reagents or its
    -- prices change, so refreshing right after it keeps both in step.
    hooksecurefunc(frame, "UpdateTotal", VendorProfit.Refresh)
    VendorProfit.Refresh()
end

function VendorProfit.TryAttach()
    if attachedFrame then
        return true
    end
    local frame = _G[VendorProfit.AUCTIONATOR_FRAME]
    if frame == nil or frame.Total == nil or type(frame.UpdateTotal) ~= "function" then
        return false
    end
    Attach(frame)
    return true
end

function VendorProfit.IsAttached()
    return attachedFrame ~= nil
end

-- Auctionator makes its frame on TRADE_SKILL_SHOW. Hooking the function that
-- makes it attaches right after, whichever addon sees the event first. The
-- event is a backup in case Auctionator renames that function. Attaching only
-- happens at these events, after every file of the addon has loaded.
if Auctionator.CraftingInfo and Auctionator.CraftingInfo.InitializeProfessionsFrame then
    hooksecurefunc(Auctionator.CraftingInfo, "InitializeProfessionsFrame", VendorProfit.TryAttach)
end

local events = CreateFrame("Frame")
events:RegisterEvent("PLAYER_LOGIN")
events:RegisterEvent("TRADE_SKILL_SHOW")
events:SetScript("OnEvent", function(self, event)
    if VendorProfit.TryAttach() then
        self:UnregisterAllEvents()
    elseif event == "TRADE_SKILL_SHOW" then
        -- Auctionator may handle this same event after us.
        C_Timer.After(0, VendorProfit.TryAttach)
    end
end)

-- When the game blocks an action ("Interface action failed because of an
-- AddOn"), its message doesn't say what was blocked. Say it once per action,
-- so a report can name it. The game blames whichever addon touched things
-- last, which isn't always the one at fault, so every block is reported.
local blocked = CreateFrame("Frame")
local reported = {}
for _, event in ipairs({ "ADDON_ACTION_BLOCKED", "ADDON_ACTION_FORBIDDEN" }) do
    pcall(blocked.RegisterEvent, blocked, event)
end
blocked:SetScript("OnEvent", function(_, _, addon, action)
    local key = tostring(addon) .. "/" .. tostring(action)
    if not reported[key] then
        reported[key] = true
        print(string.format(VendorProfit.L.ACTION_BLOCKED, tostring(action), tostring(addon)))
    end
end)
