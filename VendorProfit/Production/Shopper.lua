-- Shopping for the order at the auction house: scanning listings, pricing
-- the order with them, and buying one item at a time.
--
-- Scanning starts with one batch lookup of every item in the order's
-- crafting trees (the same as Best Crafts' Scan), which gives each item's
-- lowest listed price, or that nothing is listed. The order is planned with
-- those, so the route settles before the slow part. Then it reads every
-- listing of each item the plan buys at auction, one search per item, so a
-- purchase of 24 is priced by walking up the cheapest listings, not at the
-- single lowest price; those are the prices purchases are checked against.
-- With them the order is planned again: if crafting something has become
-- cheaper than buying it, or the other way round, the plan changes and any
-- new items are scanned too. If the batch lookup can't run (Best Crafts is
-- scanning) or fails, the scan goes on without it.
--
-- Buying stackable items ("commodities", such as ore, bars and cloth) takes
-- two clicks, the same flow as Auctionator's and Blizzard's own:
--   Buy      asks the game for a price quote for the amount
--   Confirm  buys at that quote
-- The game only gives a quote, and only buys, as part of a click, so neither
-- is ever done by itself (not after a scan, not as a retry). Before Confirm is
-- offered, the quote is checked against the scanned price; if it's higher,
-- the purchase is cancelled and the item scanned again. Each purchase also
-- needs finishing the order to still be profitable, unless you choose Buy
-- anyway.
--
-- Items that don't stack (gear and the like) are sold as separate auctions,
-- each with its own buyout, not pooled. The game groups identical ones into
-- one search result: quantity auctions of one item each, all at buyoutAmount
-- (TradeSkillMaster reads them the same way), so buyoutAmount is the price
-- of one item, not of the row. Their scan reads every row with a buyout
-- (bid-only ones are skipped: the panel never bids), cheapest first, and one
-- click buys one item outright at its buyout (C_AuctionHouse.PlaceBid, as
-- Auctionator does). There's no quote to
-- confirm: an auction's buyout is fixed and already on the button. It's
-- bought when the game says so, which it can do several ways (see
-- OnAuctionWon); if someone else bought it first it says the item wasn't
-- found, and that auction is dropped so Buy goes on to the next.
-- The auction house only sells an auction from the latest search, though
-- (anyone's: the scan's next item, Auctionator, the game's own window): an
-- auction from an older search is "not found" too. So when another search
-- came since the item's, Buy searches the item again first, and the click
-- after that buys (TradeSkillMaster searches again before every buy).

local _, ns = ...
local VendorProfit = ns.VendorProfit
local Order = VendorProfit.Order
local AuctionHouse = VendorProfit.AuctionHouse
local L = VendorProfit.L

local Shopper = {}
VendorProfit.Shopper = Shopper
-- For the tests only (docs/architecture.md, rule 7): never used by the addon.
Shopper._test = {}

Shopper.SEARCH_TIMEOUT = 10
-- How long a scan's results are trusted, after the auction house closes too:
-- an item found with nothing listed stays unavailable, so the plan keeps
-- crafting it instead of going back to Auctionator's last price for it.
Shopper.KEEP_SCAN = 60 * 60
Shopper.SEARCH_RETRIES = 3
Shopper.MORE_RESULTS_REQUESTS = 3
Shopper.QUOTE_TIMEOUT = 10
-- A dropped request reported this soon after asking for a quote was the
-- quote: say so at once rather than wait out the timeout.
Shopper.QUOTE_DROP_WINDOW = 1
Shopper.PURCHASE_TIMEOUT = 15
-- An error message during a buyout is only taken as its answer this long
-- after the bid, if no win came first. The game's errors don't say what
-- they're about, and Forever answers a buyout 0.4 to 1.8 seconds after the
-- bid (buy trace, 2026-12-04): calling it failed sooner could miss a win
-- and offer the same purchase again.
Shopper.BID_SETTLE = 3
Shopper.THROTTLE_POLL = 0.2
-- Searches wait for room under the server's search limit
-- (AuctionHouse.SearchWait) rather than wait out a timeout.
-- A search the game reports dropped (its throttle) is sent again this soon.
Shopper.RESEND_DELAY = 0.5
-- Planning passes with live prices before settling.
Shopper.PLAN_PASSES = 4

local SORTS = { { sortOrder = 0, reverseSort = false } } -- by price, cheapest first

-- State ----------------------------------------------------------------------

-- status:
--   "closed"    auction house not open
--   "idle"      open, not scanned yet
--   "scanning"  reading listings
--   "ready"     scanned; Buy is available if there's something to buy
--   "quoting"   waiting for the game's price quote
--   "confirm"   quote is within budget; waiting for Confirm
--   "buying"    waiting for the purchase to go through
local status = "closed"
local buyAfterScan = false   -- Buy clicked before scanning: say to click it again once scanned
local message, messageIsError, messageAt
-- itemID -> { commodity = bool, rows = { { unitPrice, quantity }, ... } },
-- cheapest first; rows of items that don't stack are quantity auctions of
-- one item each and also have auctionID and buyout (the price of one).
local listings = {}
local scanQueue = {}    -- itemIDs waiting to be scanned
local scanTotal = 0     -- items in this scan, for "Scanning 2 of 5"
local scanDone = 0
local scanning          -- { itemID, tries, moreRequests }; callbacks for an older scan see it changed
local failed = {}       -- itemIDs whose scan failed this time, so they aren't retried in a loop
local batch             -- the scan's first, batch lookup: { prices, checked, time } (see AuctionHouse.LookUp)
local buyingBefore = {}  -- itemIDs planned from the auction house when this scan started
local lookup            -- that lookup while it runs
local purchase          -- { itemID, quantity, budget, quote, auctionID (single auctions) }
local unanswered        -- a confirmed purchase that timed out; recorded if it succeeds late
local override = false  -- Buy anyway: buy even when the order isn't profitable
local summary           -- see Shopper.Summary

local listeners = {}
function Shopper.OnChange(fn)
    listeners[#listeners + 1] = fn
end
local function Changed()
    for _, fn in ipairs(listeners) do
        fn()
    end
end

local function SetMessage(text, isError)
    message, messageIsError = text, isError or false
    messageAt = GetTime()
end

-- Buy trace (temporary) ---------------------------------------------------------

-- What the game actually says around a purchase: each PlaceBid, quote
-- request and commodity purchase (anyone's), and every auction house event
-- and search in the TRACE_WINDOW seconds after it, are written to
-- VendorProfitCharDB.buyTrace (the last TRACE_MAX lines), to read from the
-- saved file. Not shown in game. It found the gear buyout problem
-- (2026-12-04); now also commodities, for Runecloth's repeated "failed"
-- (2026-12-05), and posts (PostItem, PostCommodity) for Lionheart Helm's
-- "Internal auction error" (2026-12-15). To come out once those are known.
Shopper.TRACE_MAX = 400
Shopper.TRACE_WINDOW = 20
local lastBuyAt = -math.huge

local function TraceArg(value)
    if not VendorProfit.CanRead(value) then
        return "<secret>"
    end
    if type(value) == "table" then
        -- A bag slot (a post's ItemLocation): which item it is there, and
        -- whether it's bound (Lionheart Helm, 2026-12-15).
        local okSlot, bag, slot = pcall(function()
            if value.GetBagAndSlot then
                return value:GetBagAndSlot()
            end
            return value.bag, value.slot
        end)
        if okSlot and bag and slot then
            local link = C_Container.GetContainerItemLink and C_Container.GetContainerItemLink(bag, slot)
            local okBound, bound = pcall(C_Item.IsBound, value)
            return string.format("bag%s:%s %s bound=%s", bag, slot, tostring(link), okBound and tostring(bound) or "?")
        end
        return value.itemID and ("item" .. value.itemID) or "{}"
    end
    return tostring(value)
end

local function Trace(what, ...)
    local parts = { string.format("%.2f", GetTime()), what }
    for index = 1, select("#", ...) do
        parts[#parts + 1] = TraceArg((select(index, ...)))
    end
    VendorProfitCharDB = VendorProfitCharDB or {}
    local trace = VendorProfitCharDB.buyTrace
    if type(trace) ~= "table" then
        trace = {}
        VendorProfitCharDB.buyTrace = trace
    end
    trace[#trace + 1] = table.concat(parts, " ")
    while #trace > Shopper.TRACE_MAX do
        table.remove(trace, 1)
    end
end

local function Tracing()
    return GetTime() - lastBuyAt <= Shopper.TRACE_WINDOW
end

for _, name in ipairs({ "PlaceBid", "StartCommoditiesPurchase", "ConfirmCommoditiesPurchase", "PostItem",
    "PostCommodity" }) do
    if C_AuctionHouse[name] then
        hooksecurefunc(C_AuctionHouse, name, function(...)
            lastBuyAt = GetTime()
            local args = { ... }
            args[#args + 1] = "ready=" .. tostring(C_AuctionHouse.IsThrottledMessageSystemReady())
            args[#args + 1] = "status=" .. status
            Trace(name, unpack(args))
        end)
    end
end

function Shopper.Status()
    return status
end

-- The message, whether it's an error, and when it was said or cleared (the
-- page shows only the newest of its features' messages: a newer clear
-- clears the line too, so an old message doesn't come back).
function Shopper.Message()
    return message, messageIsError, messageAt
end

function Shopper.IsOpen()
    return status ~= "closed"
end

function Shopper.ScanProgress()
    return scanDone, scanTotal
end

function Shopper.Purchase()
    return purchase
end

-- Listings -------------------------------------------------------------------

-- Walks the cheapest listings for up to quantity. Returns the total cost,
-- how many are listed (at most quantity), and how many that buys.
function Shopper.Walk(listing, quantity)
    local total, got = 0, 0
    for _, row in ipairs(listing.rows) do
        if got >= quantity then
            break
        end
        local take = math.min(row.quantity, quantity - got)
        total = total + take * row.unitPrice
        got = got + take
    end
    return total, math.min(got, quantity), got
end

local function ListedQuantity(listing)
    local n = 0
    for _, row in ipairs(listing.rows) do
        n = n + row.quantity
    end
    return n
end

local function FindAuction(listing, auctionID)
    for index, row in ipairs(listing.rows) do
        if row.auctionID == auctionID then
            return row, index
        end
    end
end

-- Takes one item's auction out of the listings (bought): the rest of its
-- row is still up.
local function TakeAuction(listing, auctionID)
    local row, index = FindAuction(listing, auctionID)
    if row then
        row.quantity = row.quantity - 1
        if row.quantity <= 0 then
            table.remove(listing.rows, index)
        end
    end
end

-- Takes a whole row out of the listings (gone).
local function RemoveAuction(listing, auctionID)
    local _, index = FindAuction(listing, auctionID)
    if index then
        table.remove(listing.rows, index)
    end
end

-- Removes what was just bought from the front of the listings.
local function ConsumeListings(listing, quantity)
    while quantity > 0 and #listing.rows > 0 do
        local row = listing.rows[1]
        local take = math.min(row.quantity, quantity)
        row.quantity = row.quantity - take
        quantity = quantity - take
        if row.quantity <= 0 then
            table.remove(listing.rows, 1)
        end
    end
end

function Shopper._test.Listing(itemID)
    return listings[itemID]
end

-- Prices for planning: the vendor price as usual, and for scanned items the
-- average price of buying `need` of them now (nil if none listed, so the
-- plan crafts or uses a vendor instead). Items only in the batch lookup
-- count at their lowest listed price (nil if none listed).
-- Whether scan results from time are still trusted (KEEP_SCAN).
local function Fresh(time)
    return time ~= nil and GetTime() - time < Shopper.KEEP_SCAN
end

-- An item's scanned listings while they're trusted, or nil.
local function FreshListing(itemID)
    local listing = listings[itemID]
    return listing and Fresh(listing.time) and listing or nil
end

local function LivePrices(need)
    return function(itemID)
        local vendor, auction = VendorProfit.GetBuyPrices(itemID)
        local listing = FreshListing(itemID)
        if listing then
            local total, _, got = Shopper.Walk(listing, need[itemID] or 1)
            auction = got > 0 and total / got or nil
        elseif batch and Fresh(batch.time) and batch.checked[itemID] then
            auction = batch.prices[itemID]
        end
        return vendor, auction
    end
end

-- Planning and pricing -------------------------------------------------------

-- Summary of the order at the best prices known (live where scanned):
--   plan           Order.Plan's plan
--   revenue        vendor sale value of everything still queued
--   ownedValue     what the items you have that the plan uses are worth
--   remaining      cost of what's left to buy
--   profit         revenue - ownedValue - remaining: what finishing the
--                  order makes from here. Items you have count at what they'd
--                  cost to get now, whether you had them or bought them for
--                  this order; what was paid before is spent either way.
--   auctionRevenue what everything queued sells for at auction: Auctionator's
--                  price after the auction house cut; nil if a queued item
--                  has no auction price
--   auctionProfit  auctionRevenue - ownedValue - remaining
--   spent          what the panel has spent on this order, for reference
--   unscanned      auction items not scanned yet
--   short          auction items with fewer listed than needed
-- Each auction buy line also gets: total (cost now), listed (how many can be
-- bought), unscanned.
function Shopper.Recompute()
    local need = {}
    local plan
    for _ = 1, Shopper.PLAN_PASSES do
        plan = Order.Plan(LivePrices(need))
        local newNeed, same = {}, true
        for _, line in ipairs(plan.buyOrder) do
            newNeed[line.itemID] = line.quantity
            if need[line.itemID] ~= line.quantity then
                same = false
            end
        end
        for itemID in pairs(need) do
            if newNeed[itemID] == nil then
                same = false
            end
        end
        if same then
            break
        end
        need = newNeed
    end

    local remaining, unscanned, short = 0, {}, {}
    for _, line in ipairs(plan.buyOrder) do
        local listing = FreshListing(line.itemID)
        if line.source == "auction" and listing then
            line.total, line.listed = Shopper.Walk(listing, line.quantity)
            if line.listed < line.quantity then
                short[#short + 1] = line
            end
        else
            line.total = (line.unitPrice or 0) * line.quantity
            line.listed = nil
            if line.source == "auction" then
                line.unscanned = true
                unscanned[#unscanned + 1] = line.itemID
            end
        end
        remaining = remaining + line.total
    end

    -- What everything queued sells for at auction (Auctionator's price, after
    -- the auction house cut), if every queued item has an auction price.
    local auctionRevenue = 0
    for _, entry in ipairs(Order.Entries()) do
        local _, auction = VendorProfit.GetBuyPrices(entry.itemID)
        if auction == nil then
            auctionRevenue = nil
            break
        end
        auctionRevenue = auctionRevenue + auction * entry.count * entry.crafts
    end
    local auctionProfit
    if auctionRevenue then
        auctionRevenue = math.floor(auctionRevenue * VendorProfit.GetAfterAHCut())
        auctionProfit = auctionRevenue - plan.ownedValue - remaining
    end

    local spent = Order.Spent()
    summary = {
        plan = plan,
        revenue = plan.revenue,
        spent = spent,
        ownedValue = plan.ownedValue,
        remaining = remaining,
        profit = plan.revenue - plan.ownedValue - remaining,
        auctionRevenue = auctionRevenue,
        auctionProfit = auctionProfit,
        unscanned = unscanned,
        short = short,
    }
    return summary
end

function Shopper.Summary()
    return summary or Shopper.Recompute()
end

-- Forgets the summary, to be worked out again when next asked for: for
-- changes while nothing is showing it (planning the whole order is the
-- costly part, and bags change often).
function Shopper.Invalidate()
    summary = nil
end

-- The next purchase: the first auction item still needed. A stackable item
-- as much as is listed; one that doesn't stack, one of its cheapest.
-- Returns { itemID, quantity, budget, auctionID (single auctions) } or nil.
function Shopper.NextPurchase()
    local s = Shopper.Summary()
    for _, line in ipairs(s.plan.buyOrder) do
        local listing = listings[line.itemID]
        if line.source == "auction" and listing and not listing.commodity and line.quantity > 0 then
            local row = listing.rows[1]
            if row then
                return { itemID = line.itemID, quantity = 1, budget = row.buyout, auctionID = row.auctionID }
            end
        elseif line.source == "auction" and listing and listing.commodity and line.quantity > 0 then
            local quantity = math.min(line.quantity, ListedQuantity(listing))
            if quantity > 0 then
                local budget = Shopper.Walk(listing, quantity)
                return { itemID = line.itemID, quantity = quantity, budget = budget }
            end
        end
    end
    return nil
end

function Shopper.CanBuy()
    return status == "ready" and Shopper.NextPurchase() ~= nil
end

-- Whether finishing the order makes money one way or the other: selling to
-- a vendor or at auction. Buying only stops (for "Buy anyway") when neither
-- does.
function Shopper.IsProfitable()
    local s = Shopper.Summary()
    return s.profit > 0 or (s.auctionProfit ~= nil and s.auctionProfit > 0)
end

function Shopper.IsOverridden()
    return override
end

function Shopper.SetOverride(value)
    override = value and true or false
    Changed()
end

-- Scanning -------------------------------------------------------------------

local ScanNext

local function ItemName(itemID)
    return C_Item.GetItemInfo(itemID) or ("item " .. itemID)
end

-- Notes what the plan buys at auction as a scan starts, to say afterwards
-- which of it had nothing listed and was planned another way.
local function RememberBuying()
    buyingBefore = {}
    for _, line in ipairs(Shopper.Summary().plan.buyOrder) do
        if line.source == "auction" then
            buyingBefore[#buyingBefore + 1] = line.itemID
        end
    end
end

local function FinishScanItem(itemID, listing)
    if listing then
        listing.time = GetTime()
    end
    listings[itemID] = listing
    if listing == nil then
        failed[itemID] = true
    end
    scanning = nil
    scanDone = scanDone + 1
    ScanNext()
end

-- Reads the commodity results for the item being scanned. Asks for more
-- results when not all are loaded and they may be needed.
local function ReadCommodityResults(itemID)
    local rows = {}
    for index = 1, C_AuctionHouse.GetNumCommoditySearchResults(itemID) do
        local info = C_AuctionHouse.GetCommoditySearchResultInfo(itemID, index)
        if info and info.unitPrice and info.quantity then
            -- Your own listings can't be bought.
            local own = info.numOwnerItems or ((info.containsOwnerItem or info.containsAccountItem) and info.quantity) or 0
            local quantity = info.quantity - own
            if quantity > 0 then
                rows[#rows + 1] = { unitPrice = info.unitPrice, quantity = quantity }
            end
        end
    end
    table.sort(rows, function(a, b) return a.unitPrice < b.unitPrice end)
    return rows
end

-- Every search while the auction house is open goes in the buy trace:
-- which one came last before a buy matters. (The search limit and the
-- latest search are Core's: AuctionHouse.lua.)
if C_AuctionHouse.SendSearchQuery then
    hooksecurefunc(C_AuctionHouse, "SendSearchQuery", function(itemKey)
        if status ~= "closed" then
            Trace("SendSearchQuery", itemKey)
        end
    end)
end

local function SendSearch()
    local current = scanning
    if current == nil then
        return
    end
    if not C_AuctionHouse.IsThrottledMessageSystemReady() then
        C_Timer.After(Shopper.THROTTLE_POLL, function()
            if scanning == current then SendSearch() end
        end)
        return
    end
    local wait = AuctionHouse.SearchWait()
    if wait > 0 then
        current.waitingForLimit = true
        Changed()
        C_Timer.After(wait + Shopper.THROTTLE_POLL, function()
            if scanning == current then SendSearch() end
        end)
        return
    end
    if current.waitingForLimit then
        current.waitingForLimit = nil
        Changed()
    end
    current.tries = current.tries + 1
    C_AuctionHouse.SendSearchQuery(C_AuctionHouse.MakeItemKey(current.itemID), SORTS, false)
    local tries = current.tries
    C_Timer.After(Shopper.SEARCH_TIMEOUT, function()
        if scanning == current and current.tries == tries then
            if current.tries < Shopper.SEARCH_RETRIES then
                SendSearch()
            else
                SetMessage(string.format(L.SCAN_FAILED, ItemName(current.itemID)), true)
                FinishScanItem(current.itemID, nil)
            end
        end
    end)
end

function ScanNext()
    if status ~= "scanning" then
        return
    end
    local itemID = table.remove(scanQueue, 1)
    if itemID == nil then
        -- Planning with the new prices may need items not scanned yet.
        local s = Shopper.Recompute()
        for _, id in ipairs(s.unscanned) do
            if not failed[id] then
                scanQueue[#scanQueue + 1] = id
                scanTotal = scanTotal + 1
            end
        end
        if #scanQueue > 0 then
            ScanNext()
            return
        end
        status = "ready"
        -- Items with nothing listed drop off the Buy list (crafted instead,
        -- where you can): say why, so they don't seem to vanish.
        local notes = {}
        local names = {}
        local buying = {}
        for _, line in ipairs(Shopper.Summary().plan.buyOrder) do
            if line.source == "auction" then
                buying[line.itemID] = true
            end
        end
        for _, id in ipairs(buyingBefore) do
            local listing = listings[id]
            local none = (listing and #listing.rows == 0)
                or (listing == nil and batch ~= nil and batch.checked[id] and batch.prices[id] == nil)
            if none and not buying[id] then
                names[#names + 1] = ItemName(id)
            end
        end
        if #names > 0 then
            notes[1] = string.format(L.SCAN_NONE_LISTED, table.concat(names, ", "))
        end
        -- Buy was clicked before a scan. The first quote can't follow by
        -- itself (the game only gives one for a click), so say it's ready.
        if buyAfterScan then
            buyAfterScan = false
            local nextPurchase = Shopper.NextPurchase()
            if nextPurchase and (Shopper.IsProfitable() or override) then
                notes[#notes + 1] = string.format(L.SCANNED_CLICK_BUY, ItemName(nextPurchase.itemID))
            end
        end
        if #notes > 0 then
            SetMessage(table.concat(notes, " "))
        end
        Changed()
        return
    end

    scanning = { itemID = itemID, tries = 0, moreRequests = 0 }
    Changed()
    local current = scanning
    -- The game ignores searches for items it hasn't loaded yet.
    Item:CreateFromItemID(itemID):ContinueOnItemLoad(function()
        if scanning == current and current.tries == 0 then
            SendSearch()
        end
    end)
    -- Its info never came: search anyway rather than stall the scan.
    C_Timer.After(Shopper.SEARCH_TIMEOUT, function()
        if scanning == current and current.tries == 0 and not current.waitingForLimit then
            SendSearch()
        end
    end)
end

-- Whether the scan is waiting for room under the server's search limit.
function Shopper.WaitingForLimit()
    return scanning ~= nil and scanning.waitingForLimit == true
end

-- Whether the plan buys something at auction that hasn't been scanned: it
-- was queued after the last scan.
function Shopper.HasUnscanned()
    return #Shopper.Summary().unscanned > 0
end

-- Buy with newly queued items not scanned yet: scans just those (not the
-- whole order again); then Buy is ready for the first purchase.
function Shopper.ScanMissing()
    if status ~= "ready" then
        return
    end
    local s = Shopper.Recompute()
    if #s.unscanned == 0 then
        return
    end
    scanQueue = {}
    for _, itemID in ipairs(s.unscanned) do
        failed[itemID] = nil
        scanQueue[#scanQueue + 1] = itemID
    end
    scanTotal, scanDone = #scanQueue, 0
    RememberBuying()
    status = "scanning"
    buyAfterScan = true
    SetMessage(nil)
    Changed()
    ScanNext()
end

-- Buy before a scan: scans first; then Buy is ready for the first purchase.
function Shopper.ScanAndBuy()
    if status == "idle" then
        buyAfterScan = true
        Shopper.Scan()
    end
end

-- The listings scan: every item the order buys at auction, planned with
-- the batch lookup's prices when there are some.
local function ScanListings()
    local s = Shopper.Recompute()
    scanQueue = {}
    for _, line in ipairs(s.plan.buyOrder) do
        if line.source == "auction" then
            scanQueue[#scanQueue + 1] = line.itemID
        end
    end
    scanTotal, scanDone = #scanQueue, 0
    ScanNext()
end

-- Every item in the order's crafting trees.
local function OrderItems()
    local Route, Recipes = VendorProfit.Route, VendorProfit.Recipes
    local items, seen = {}, {}
    for _, entry in ipairs(Order.Entries()) do
        for _, itemID in ipairs(Route.TreeItems(entry.itemID, entry.reagents)) do
            if not seen[itemID] then
                seen[itemID] = true
                items[#items + 1] = itemID
            end
        end
    end
    return items
end

function Shopper.IsLookingUp()
    return lookup ~= nil
end

-- Scans: a batch lookup of the whole order, then every item it buys at
-- auction.
function Shopper.Scan()
    if status ~= "idle" and status ~= "ready" then
        return
    end
    listings = {}
    failed = {}
    batch = nil
    override = false
    SetMessage(nil)
    scanQueue = {}
    scanTotal, scanDone = 0, 0
    RememberBuying()
    status = "scanning"

    local current = {}
    lookup = current
    Changed()
    local started = VendorProfit.AuctionHouse.LookUp(OrderItems(), function(outcome, live)
        if lookup ~= current then
            return
        end
        lookup = nil
        -- Closed: the scan ends with the auction house (Closed, below).
        if outcome == "closed" then
            return
        end
        if live then
            batch = { prices = live.prices, checked = live.checked, time = GetTime() }
        end
        if status == "scanning" then
            ScanListings()
        end
    end)
    if not started and lookup == current then
        lookup = nil
        ScanListings()
    end
end

-- Scans one item again (after a price change or failed purchase).
local function Rescan(itemID)
    listings[itemID] = nil
    failed[itemID] = nil
    scanQueue = { itemID }
    scanTotal, scanDone = 1, 0
    RememberBuying()
    status = "scanning"
    ScanNext()
end

-- Buying ---------------------------------------------------------------------

local function EndPurchase(newStatus)
    purchase = nil
    status = newStatus or "ready"
    Shopper.Recompute()
    Changed()
end

-- Asks the game for a quote. Only ever from a click (Buy): the game only
-- answers a quote request made as part of one, and ignores any other, which
-- is why a quote is never asked for again by itself.
local function RequestQuote(current)
    current.quotes = (current.quotes or 0) + 1
    current.askedAt = GetTime()
    C_AuctionHouse.StartCommoditiesPurchase(current.itemID, current.quantity)
end

-- Whether the game will take a quote or purchase now. Just after one (or
-- while other addons are busy) it won't, and drops the request without a
-- word, so the panel holds Buy and Confirm until it will (see WatchThrottle).
function Shopper.ThrottleReady()
    return C_AuctionHouse.IsThrottledMessageSystemReady()
end

-- Redraws the panel once the game is ready again.
local watchingThrottle = false
function Shopper.WatchThrottle()
    if watchingThrottle then
        return
    end
    watchingThrottle = true
    C_Timer.After(Shopper.THROTTLE_POLL, function()
        watchingThrottle = false
        if Shopper.ThrottleReady() then
            Changed()
        else
            Shopper.WatchThrottle()
        end
    end)
end

-- The game dropped a request: the search waiting on one is sent again (a
-- few times at most), rather than waiting out its timeout. (A dropped quote
-- can't be asked for again without a click; it times out and says so.)
--
-- Never for a buyout: the dropped message isn't necessarily ours. Guardian
-- Gloves (2026-12-04): dropped 0.3s after the bid, and the bid went through
-- 1.3s later, after the addon had already said it hadn't and offered
-- another pair. A buyout waits for its answer (or the timeout).
local function OnMessageDropped()
    -- Our quote request, just sent: it won't come, so Buy is offered again.
    local quoting = purchase
    if quoting and status == "quoting" and quoting.askedAt
        and GetTime() - quoting.askedAt <= Shopper.QUOTE_DROP_WINDOW then
        C_AuctionHouse.CancelCommoditiesPurchase()
        SetMessage(string.format(L.QUOTE_BUSY, ItemName(quoting.itemID)), true)
        EndPurchase("ready")
    end
    local current = scanning
    if current and current.tries > 0 and current.tries < Shopper.SEARCH_RETRIES then
        local tries = current.tries
        C_Timer.After(Shopper.RESEND_DELAY, function()
            if scanning == current and current.tries == tries then
                SendSearch()
            end
        end)
    end
end

-- The auction to buy as the game's results hold it now. They can change
-- after the scan read them (a row of identical auctions gets a new ID when
-- one of them sells, and the game sends the new one with a results
-- update), and an ID they no longer hold buys nothing: so the ID is read
-- again at the click. Returns the ID (the one from the scan if it's still
-- there, else another auction at the same price), or nil if there's none.
local function LiveAuction(current)
    local key = C_AuctionHouse.MakeItemKey(current.itemID)
    local other
    for index = 1, C_AuctionHouse.GetNumItemSearchResults(key) do
        local info = C_AuctionHouse.GetItemSearchResultInfo(key, index)
        if info and info.auctionID and info.buyoutAmount == current.budget
            and not info.containsOwnerItem and not info.containsAccountItem then
            if info.auctionID == current.auctionID then
                return info.auctionID
            end
            other = other or info.auctionID
        end
    end
    return other
end

-- Buys a single auction outright at its buyout: straight from the click,
-- which is the only way the game allows it. Nothing to confirm.
local function BuyAuction(current)
    status = "buying"
    current.askedAt = GetTime()
    current.quote = current.budget
    C_AuctionHouse.PlaceBid(current.auctionID, current.budget)
    C_Timer.After(Shopper.PURCHASE_TIMEOUT, function()
        if purchase == current and status == "buying" then
            Trace("NoReply", current.auctionID)
            SetMessage(string.format(L.NO_PURCHASE_REPLY, ItemName(current.itemID)), true)
            unanswered = current
            purchase = nil
            Rescan(current.itemID)
        end
    end)
    Changed()
end

-- Buy click: asks for a price quote for the next purchase, or buys the next
-- single auction.
function Shopper.Buy()
    if status ~= "ready" then
        return
    end
    local nextPurchase = Shopper.NextPurchase()
    if nextPurchase == nil then
        return
    end
    if not Shopper.IsProfitable() and not override then
        SetMessage(L.NOT_PROFITABLE_STOPPED, true)
        Changed()
        return
    end
    if GetMoney() < nextPurchase.budget then
        SetMessage(L.NOT_ENOUGH_GOLD, true)
        Changed()
        return
    end
    -- A single auction from an older search would be "not found": search
    -- its item again; the next click buys.
    if nextPurchase.auctionID and AuctionHouse.LastSearched() ~= nextPurchase.itemID then
        SetMessage(string.format(L.AUCTION_SEARCH_AGAIN, ItemName(nextPurchase.itemID)))
        buyAfterScan = true
        Rescan(nextPurchase.itemID)
        return
    end
    if nextPurchase.auctionID then
        local live = LiveAuction(nextPurchase)
        Trace("Buy", nextPurchase.itemID, nextPurchase.auctionID, nextPurchase.budget, "live=" .. tostring(live),
            "lastSearched=" .. tostring(AuctionHouse.LastSearched()))
        if live == nil then
            SetMessage(string.format(L.AUCTION_CHANGED, ItemName(nextPurchase.itemID)))
            Rescan(nextPurchase.itemID)
            return
        end
        if live ~= nextPurchase.auctionID then
            local listing = listings[nextPurchase.itemID]
            local row = listing and FindAuction(listing, nextPurchase.auctionID)
            if row then
                row.auctionID = live
            end
            nextPurchase.auctionID = live
        end
    end
    purchase = nextPurchase
    SetMessage(nil)
    Order.BeforePurchase(purchase.itemID)
    if purchase.auctionID then
        BuyAuction(purchase)
        return
    end
    status = "quoting"
    RequestQuote(purchase)
    local current = purchase
    C_Timer.After(Shopper.QUOTE_TIMEOUT, function()
        if purchase == current and status == "quoting" then
            C_AuctionHouse.CancelCommoditiesPurchase()
            SetMessage(string.format(L.NO_QUOTE, ItemName(current.itemID)), true)
            EndPurchase("ready")
        end
    end)
    Changed()
end

-- Confirm click: buys at the quote.
function Shopper.Confirm()
    if status ~= "confirm" or purchase == nil then
        return
    end
    status = "buying"
    C_AuctionHouse.ConfirmCommoditiesPurchase(purchase.itemID, purchase.quantity)
    local current = purchase
    C_Timer.After(Shopper.PURCHASE_TIMEOUT, function()
        if purchase == current and status == "buying" then
            -- No answer yet: not recorded, but remembered in case the
            -- success arrives late. Scanning again shows what's left.
            SetMessage(string.format(L.NO_PURCHASE_REPLY, ItemName(current.itemID)), true)
            unanswered = current
            purchase = nil
            Rescan(current.itemID)
        end
    end)
    Changed()
end

-- Cancel click: drops the quote.
function Shopper.Cancel()
    if status ~= "quoting" and status ~= "confirm" then
        return
    end
    C_AuctionHouse.CancelCommoditiesPurchase()
    SetMessage(nil)
    EndPurchase("ready")
end

local function OnPriceUpdated(unitPrice, totalPrice)
    if purchase == nil or (status ~= "quoting" and status ~= "confirm") then
        return
    end
    if totalPrice <= purchase.budget then
        purchase.quote = totalPrice
        status = "confirm"
        Changed()
        return
    end
    -- More than scanned: someone bought the cheap ones first.
    C_AuctionHouse.CancelCommoditiesPurchase()
    local itemID = purchase.itemID
    SetMessage(string.format(L.PRICE_WENT_UP, ItemName(itemID),
        VendorProfit.FormatMoney(purchase.budget), VendorProfit.FormatMoney(totalPrice)), true)
    purchase = nil
    Rescan(itemID)
end

local function OnPriceUnavailable()
    if purchase == nil or (status ~= "quoting" and status ~= "confirm") then
        return
    end
    local itemID = purchase.itemID
    SetMessage(string.format(L.PRICE_UNAVAILABLE, ItemName(itemID)), true)
    purchase = nil
    Rescan(itemID)
end

local function OnPurchaseSucceeded()
    if (purchase == nil or status ~= "buying") and unanswered then
        -- A purchase that timed out went through after all.
        local late = unanswered
        unanswered = nil
        Order.RecordPurchase(late.itemID, late.quantity, late.quote)
        SetMessage(string.format(L.BOUGHT, late.quantity, ItemName(late.itemID), VendorProfit.FormatMoney(late.quote)))
        Shopper.Recompute()
        Changed()
        return
    end
    if purchase == nil or status ~= "buying" then
        return
    end
    unanswered = nil
    local bought = purchase
    Order.RecordPurchase(bought.itemID, bought.quantity, bought.quote)
    local listing = listings[bought.itemID]
    if listing then
        ConsumeListings(listing, bought.quantity)
    end
    SetMessage(string.format(L.BOUGHT, bought.quantity, ItemName(bought.itemID), VendorProfit.FormatMoney(bought.quote)))
    EndPurchase("ready")
end

local function OnPurchaseFailed()
    if purchase == nil or status ~= "buying" then
        unanswered = nil
        return
    end
    local itemID = purchase.itemID
    -- With the game's reason when it gave one (an error message just
    -- before), so it's clear whether the game or the addon said no.
    if purchase.error then
        SetMessage(string.format(L.PURCHASE_FAILED_SAID, ItemName(itemID), purchase.error), true)
    else
        SetMessage(string.format(L.PURCHASE_FAILED, ItemName(itemID)), true)
    end
    purchase = nil
    Rescan(itemID)
end

-- Search results ---------------------------------------------------------------

local function OnCommodityResults(itemID)
    local current = scanning
    if current == nil or current.itemID ~= itemID then
        return
    end
    local itemKey = C_AuctionHouse.MakeItemKey(itemID)
    local full = C_AuctionHouse.HasFullCommoditySearchResults(itemID)
    -- Sometimes the game answers with nothing loaded although there are
    -- listings; ask again.
    if not C_AuctionHouse.HasSearchResults(itemKey)
        or (not full and C_AuctionHouse.GetNumCommoditySearchResults(itemID) == 0) then
        if current.tries < Shopper.SEARCH_RETRIES then
            SendSearch()
        else
            FinishScanItem(itemID, { commodity = true, rows = {} })
        end
        return
    end

    local rows = ReadCommodityResults(itemID)
    local listing = { commodity = true, rows = rows }
    local line = Shopper.Summary().plan.buy[itemID]
    local needed = line and line.quantity or 1
    if not full and ListedQuantity(listing) < needed and current.moreRequests < Shopper.MORE_RESULTS_REQUESTS then
        current.moreRequests = current.moreRequests + 1
        C_AuctionHouse.RequestMoreCommoditySearchResults(itemID)
        return
    end
    FinishScanItem(itemID, listing)
end

-- Reads the auctions of an item that doesn't stack: those with a buyout
-- that aren't yours, cheapest first.
local function ReadItemResults(itemKey)
    local rows = {}
    for index = 1, C_AuctionHouse.GetNumItemSearchResults(itemKey) do
        local info = C_AuctionHouse.GetItemSearchResultInfo(itemKey, index)
        if info and info.auctionID and info.buyoutAmount and info.buyoutAmount > 0
            and not info.containsOwnerItem and not info.containsAccountItem then
            rows[#rows + 1] = { auctionID = info.auctionID, buyout = info.buyoutAmount,
                quantity = math.max(info.quantity or 1, 1), unitPrice = info.buyoutAmount }
        end
    end
    table.sort(rows, function(a, b) return a.unitPrice < b.unitPrice end)
    return rows
end

local function OnItemResults(itemKey)
    local current = scanning
    if current == nil or type(itemKey) ~= "table" or itemKey.itemID ~= current.itemID then
        return
    end
    local full = C_AuctionHouse.HasFullItemSearchResults(itemKey)
    -- As with stackable items, an answer can come with nothing loaded
    -- although there are auctions; ask again.
    if not C_AuctionHouse.HasSearchResults(itemKey)
        or (not full and C_AuctionHouse.GetNumItemSearchResults(itemKey) == 0) then
        if current.tries < Shopper.SEARCH_RETRIES then
            SendSearch()
        else
            FinishScanItem(current.itemID, { commodity = false, rows = {} })
        end
        return
    end
    local listing = { commodity = false, rows = ReadItemResults(itemKey) }
    local line = Shopper.Summary().plan.buy[current.itemID]
    local needed = line and line.quantity or 1
    if not full and ListedQuantity(listing) < needed and current.moreRequests < Shopper.MORE_RESULTS_REQUESTS then
        current.moreRequests = current.moreRequests + 1
        C_AuctionHouse.RequestMoreItemSearchResults(itemKey)
        return
    end
    FinishScanItem(current.itemID, listing)
end

-- A single auction bought. The game can say so several ways: the "auction
-- won" notice (plain or formatted), the purchase-completed event, your bids
-- list updating, "Bid accepted." in chat, or the auction going
-- (AUCTION_CANCELED, see OnAuctionCanceled). Forever's client delivered the
-- item without the notice reaching the addon, so every one of them counts
-- (TradeSkillMaster takes the bids list, the chat line or the auction going
-- as the answer to a buyout too). Only the first is recorded: the purchase
-- ends with it.
local renamed  -- the row just bought from: { itemID, auctionID, at }
local function OnAuctionWon()
    if (purchase == nil or status ~= "buying") and unanswered and unanswered.auctionID then
        -- One that timed out went through after all.
        local late = unanswered
        unanswered = nil
        Order.RecordPurchase(late.itemID, late.quantity, late.quote)
        SetMessage(string.format(L.BOUGHT, late.quantity, ItemName(late.itemID), VendorProfit.FormatMoney(late.quote)))
        Shopper.Recompute()
        Changed()
        return
    end
    if purchase == nil or status ~= "buying" or not purchase.auctionID then
        return
    end
    unanswered = nil
    local bought = purchase
    Order.RecordPurchase(bought.itemID, bought.quantity, bought.quote)
    local listing = listings[bought.itemID]
    if listing then
        TakeAuction(listing, bought.auctionID)
    end
    renamed = { itemID = bought.itemID, auctionID = bought.auctionID, at = GetTime() }
    SetMessage(string.format(L.BOUGHT, bought.quantity, ItemName(bought.itemID), VendorProfit.FormatMoney(bought.quote)))
    EndPurchase("ready")
end

local WON = Enum.AuctionHouseNotification and Enum.AuctionHouseNotification.AuctionWon
local function OnNotification(notification)
    if WON ~= nil and notification == WON then
        OnAuctionWon()
    end
end

-- The purchase-completed event names the auction: only ours counts.
local function OnPurchaseCompleted(auctionID)
    local current = purchase or unanswered
    if current and current.auctionID and (auctionID == nil or auctionID == current.auctionID) then
        OnAuctionWon()
    end
end

-- Buying from a row of identical auctions, the game takes the one bought
-- off the auction house (AUCTION_CANCELED with its ID) and may say nothing
-- else: that's the answer. In the same moment the rest of the row gets a
-- new ID (ITEM_SEARCH_RESULTS_UPDATED with it), which the next buy needs:
-- the old one is gone. (TradeSkillMaster handles both the same way.) Your
-- own auctions selling or being cancelled fire it too, with their IDs, so
-- only the one being bought counts.
local function OnAuctionCanceled(auctionID)
    local current = (status == "buying" and purchase) or unanswered
    if current and current.auctionID and auctionID == current.auctionID then
        OnAuctionWon()
    end
end

local function OnItemResultsUpdated(itemKey, auctionID)
    local row = renamed
    if auctionID and row and GetTime() - row.at < 1 and type(itemKey) == "table" and itemKey.itemID == row.itemID then
        renamed = nil
        local listing = listings[row.itemID]
        local found = listing and FindAuction(listing, row.auctionID)
        if found then
            found.auctionID = auctionID
        end
    end
    OnItemResults(itemKey)
end

-- "Bid accepted." in chat, or "You won an auction for <item>". A secret
-- line (see VendorProfit.CanRead) is skipped unread: secret only where the
-- auction house can't be open (a PvP match, an encounter, a dungeon), and a
-- win also comes as an auction house event, which is never secret.
local WON_PATTERN = ERR_AUCTION_WON_S
    and ("^" .. ERR_AUCTION_WON_S:gsub("([%(%)%.%+%-%*%?%[%]%^%$])", "%%%1"):gsub("%%s", ".+") .. "$")
local function OnSystemMessage(text)
    if not VendorProfit.CanRead(text) or text == nil then
        return
    end
    if (ERR_AUCTION_BID_PLACED and text == ERR_AUCTION_BID_PLACED) or (WON_PATTERN and text:match(WON_PATTERN)) then
        OnAuctionWon()
    end
end

-- Buying a single auction failed. The game says so as an error message:
-- "item not found" means someone else bought it first, so that auction is
-- dropped and Buy goes on to the next cheapest; anything else scans the item
-- again. Not at once: see BID_SETTLE. (Error messages aren't secret on
-- Forever, but are checked like chat in case that changes.)
local function BidFailed(current, text)
    local itemID = current.itemID
    if text == ERR_ITEM_NOT_FOUND then
        local listing = listings[itemID]
        local row = listing and FindAuction(listing, current.auctionID)
        if row and row.quantity > 1 then
            -- A row with more up: its ID may have gone with the one sold, so
            -- search again for fresh ones rather than dropping the rest.
            SetMessage(string.format(L.PURCHASE_FAILED, ItemName(itemID)), true)
            purchase = nil
            Rescan(itemID)
            return
        end
        if listing then
            RemoveAuction(listing, current.auctionID)
        end
        SetMessage(string.format(L.AUCTION_GONE, ItemName(itemID)), true)
        EndPurchase("ready")
        return
    end
    SetMessage(string.format(L.PURCHASE_FAILED, ItemName(itemID)), true)
    purchase = nil
    Rescan(itemID)
end

local BID_ERRORS = { "ERR_ITEM_NOT_FOUND", "ERR_AUCTION_DATABASE_ERROR", "ERR_AUCTION_HIGHER_BID",
    "ERR_AUCTION_BID_OWN", "ERR_NOT_ENOUGH_MONEY", "ERR_ITEM_MAX_COUNT" }

local function OnErrorMessage(_, text)
    local current = purchase
    if current == nil or status ~= "buying" or current.error or not VendorProfit.CanRead(text) or text == nil then
        return
    end
    -- A commodity purchase has its own failed event (OnPurchaseFailed); the
    -- game's reason, if it gives one, is kept to say there.
    if not current.auctionID then
        current.error = text
        return
    end
    for _, name in ipairs(BID_ERRORS) do
        if _G[name] ~= nil and text == _G[name] then
            -- The first answer-like error is kept; a win before the settle
            -- time still counts (OnAuctionWon ends the purchase).
            current.error = text
            C_Timer.After(math.max(0, current.askedAt + Shopper.BID_SETTLE - GetTime()), function()
                if purchase == current and status == "buying" then
                    BidFailed(current, current.error)
                end
            end)
            return
        end
    end
end

-- Auction house open and close ------------------------------------------------------

local function Opened()
    if status ~= "closed" then
        return
    end
    status = "idle"
    SetMessage(nil)
    Shopper.Recompute()
    Changed()
end

local function Closed()
    if status == "closed" then
        return
    end
    if status == "buying" then
        -- Already confirmed: it may still go through.
        unanswered = purchase
    elseif purchase then
        C_AuctionHouse.CancelCommoditiesPurchase()
    end
    status = "closed"
    buyAfterScan = false
    AuctionHouse.ForgetLastSearch()
    -- The scan's results are kept (see KEEP_SCAN); a new scan replaces them.
    lookup = nil
    purchase, scanning = nil, nil
    scanQueue = {}
    override = false
    SetMessage(nil)
    Shopper.Recompute()
    Changed()
end

local AUCTIONEER = Enum.PlayerInteractionType and Enum.PlayerInteractionType.Auctioneer

local events = CreateFrame("Frame")
for _, event in ipairs({
    "PLAYER_INTERACTION_MANAGER_FRAME_SHOW", "PLAYER_INTERACTION_MANAGER_FRAME_HIDE",
    "AUCTION_HOUSE_SHOW", "AUCTION_HOUSE_CLOSED",
    "COMMODITY_SEARCH_RESULTS_UPDATED", "COMMODITY_SEARCH_RESULTS_ADDED",
    "ITEM_SEARCH_RESULTS_UPDATED", "ITEM_SEARCH_RESULTS_ADDED",
    "AUCTION_HOUSE_SHOW_NOTIFICATION", "AUCTION_HOUSE_SHOW_FORMATTED_NOTIFICATION", "UI_ERROR_MESSAGE",
    "AUCTION_HOUSE_PURCHASE_COMPLETED", "BIDS_UPDATED", "CHAT_MSG_SYSTEM", "AUCTION_CANCELED",
    "COMMODITY_PRICE_UPDATED", "COMMODITY_PRICE_UNAVAILABLE",
    "COMMODITY_PURCHASE_SUCCEEDED", "COMMODITY_PURCHASE_FAILED",
    "AUCTION_HOUSE_THROTTLED_MESSAGE_DROPPED",
    -- Only for the buy trace:
    "AUCTION_HOUSE_THROTTLED_MESSAGE_QUEUED", "AUCTION_HOUSE_THROTTLED_MESSAGE_SENT",
    "AUCTION_HOUSE_THROTTLED_MESSAGE_RESPONSE_RECEIVED", "AUCTION_HOUSE_THROTTLED_SYSTEM_READY",
    "AUCTION_HOUSE_NEW_RESULTS_RECEIVED",
}) do
    -- One at a time, so an event this client doesn't have can't stop the rest.
    pcall(events.RegisterEvent, events, event)
end

local handlers = {
    PLAYER_INTERACTION_MANAGER_FRAME_SHOW = function(kind) if kind == AUCTIONEER then Opened() end end,
    PLAYER_INTERACTION_MANAGER_FRAME_HIDE = function(kind) if kind == AUCTIONEER then Closed() end end,
    AUCTION_HOUSE_SHOW = Opened,
    AUCTION_HOUSE_CLOSED = Closed,
    COMMODITY_SEARCH_RESULTS_UPDATED = OnCommodityResults,
    COMMODITY_SEARCH_RESULTS_ADDED = function(itemID)
        OnCommodityResults(itemID or (scanning and scanning.itemID))
    end,
    ITEM_SEARCH_RESULTS_UPDATED = OnItemResultsUpdated,
    ITEM_SEARCH_RESULTS_ADDED = function(itemKey)
        OnItemResults(itemKey or (scanning and C_AuctionHouse.MakeItemKey(scanning.itemID)))
    end,
    AUCTION_HOUSE_SHOW_NOTIFICATION = OnNotification,
    AUCTION_HOUSE_SHOW_FORMATTED_NOTIFICATION = OnNotification,
    AUCTION_HOUSE_PURCHASE_COMPLETED = OnPurchaseCompleted,
    BIDS_UPDATED = function() OnAuctionWon() end,
    CHAT_MSG_SYSTEM = OnSystemMessage,
    AUCTION_CANCELED = OnAuctionCanceled,
    UI_ERROR_MESSAGE = OnErrorMessage,
    COMMODITY_PRICE_UPDATED = OnPriceUpdated,
    COMMODITY_PRICE_UNAVAILABLE = OnPriceUnavailable,
    COMMODITY_PURCHASE_SUCCEEDED = OnPurchaseSucceeded,
    COMMODITY_PURCHASE_FAILED = OnPurchaseFailed,
    AUCTION_HOUSE_THROTTLED_MESSAGE_DROPPED = OnMessageDropped,
}

events:SetScript("OnEvent", function(_, event, ...)
    if Tracing() then
        Trace(event, ...)
    end
    local handler = handlers[event]
    if handler then
        local args = { ... }
        local n = select("#", ...)
        xpcall(function() handler(unpack(args, 1, n)) end, geterrorhandler())
    end
end)

-- Plans change when the order or what you have changes.
Order.OnChange(function()
    if status == "ready" or status == "idle" or status == "closed" then
        Shopper.Recompute()
    end
    Changed()
end)
