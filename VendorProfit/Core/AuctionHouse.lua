-- Auction house services (Core, docs/architecture.md): what more than one
-- feature needs from the auction house, kept in one place.
--
--   * The search limit. The server answers at most SEARCH_LIMIT item
--     searches in SEARCH_WINDOW seconds, from every addon together (the
--     auction house's own, Auctionator's and TradeSkillMaster's count too);
--     past that it drops them without a reply. Every search is counted, so
--     the Shopping List's scan and the Post step wait for room rather than
--     wait out a timeout. The latest search's item is kept too: the auction
--     house only sells an auction from the latest search (anyone's).
--   * Holds. Something that mustn't be interrupted (the Post step posting)
--     says so; Auctions waits before asking for your auctions while any
--     hold is on.
--   * The batch lookup: live lowest prices for many items at once, with
--     C_AuctionHouse.SearchForItemKeys (the batch query the auction house
--     uses for favorites), BATCH items a request. Best Crafts' Scan, the
--     professions window's Search and the Shopping List's scan all use it;
--     one runs at a time. The results are browse results, which Auctionator
--     also saves to its own prices while the auction house is open.

local _, ns = ...
local VendorProfit = ns.VendorProfit

local AuctionHouse = {}
VendorProfit.AuctionHouse = AuctionHouse

-- Search limit ------------------------------------------------------------------

AuctionHouse.SEARCH_LIMIT = 100
AuctionHouse.SEARCH_WINDOW = 60

local searchTimes = {}  -- when every item search was sent (by anyone)
local lastSearched      -- itemID of the latest search (anyone's), nil if unknown

local function CountSearch()
    searchTimes[#searchTimes + 1] = GetTime()
end
if C_AuctionHouse.SendSearchQuery then
    hooksecurefunc(C_AuctionHouse, "SendSearchQuery", function(itemKey)
        CountSearch()
        lastSearched = type(itemKey) == "table" and itemKey.itemID or nil
    end)
end
if C_AuctionHouse.SendSellSearchQuery then
    hooksecurefunc(C_AuctionHouse, "SendSellSearchQuery", function()
        CountSearch()
        lastSearched = nil
    end)
end

-- Seconds until there's room under the search limit (0 if there is now).
function AuctionHouse.SearchWait()
    local now = GetTime()
    while searchTimes[1] and now - searchTimes[1] >= AuctionHouse.SEARCH_WINDOW do
        table.remove(searchTimes, 1)
    end
    if #searchTimes < AuctionHouse.SEARCH_LIMIT then
        return 0
    end
    return searchTimes[#searchTimes - AuctionHouse.SEARCH_LIMIT + 1] + AuctionHouse.SEARCH_WINDOW - now
end

-- The item of the latest search (anyone's), or nil if unknown.
function AuctionHouse.LastSearched()
    return lastSearched
end

-- Unknown again (the auction house closed).
function AuctionHouse.ForgetLastSearch()
    lastSearched = nil
end

-- Holds -------------------------------------------------------------------------

-- Each a function that says whether its hold is on right now: the holder
-- keeps its own state, so a hold can't be left on by mistake.
local holds = {}

function AuctionHouse.AddHold(isOn)
    holds[#holds + 1] = isOn
end

function AuctionHouse.IsHeld()
    for _, isOn in ipairs(holds) do
        if isOn() then
            return true
        end
    end
    return false
end

-- Batch lookup ------------------------------------------------------------------

AuctionHouse.BATCH = 100          -- items per lookup: the server's limit, more disconnects you
AuctionHouse.LOOKUP_TIMEOUT = 15  -- seconds
AuctionHouse.THROTTLE_POLL = 0.2
-- Browse results are shared with the auction house's own Browse tab and
-- other addons (TradeSkillMaster, Auctionator), which browse too, often as
-- the auction house opens. When their results replace ours, ours are sent
-- again this long after, rather than waiting out the timeout, at most
-- RESENDS times per batch. The same when the game drops a request.
AuctionHouse.RESEND_DELAY = 1
AuctionHouse.RESENDS = 2
-- Item info that never loads doesn't hold a lookup up longer than this.
AuctionHouse.LOAD_TIMEOUT = 5

local BIND_ON_PICKUP = 1
local SORTS = { { sortOrder = 0, reverseSort = false } } -- by price

local scan   -- { onDone, tag, batches, batch, live, waiting, ... } while looking up

local listeners = {}
-- fn() whenever a lookup starts, moves on or ends.
function AuctionHouse.OnChange(fn)
    listeners[#listeners + 1] = fn
end
local function Changed()
    for _, fn in ipairs(listeners) do
        fn()
    end
end

local function IsOpen()
    return AuctionHouseFrame ~= nil and AuctionHouseFrame:IsShown()
end

function AuctionHouse.CanLookUp()
    return scan == nil and IsOpen() and C_AuctionHouse.SearchForItemKeys ~= nil
end

function AuctionHouse.IsLookingUp()
    return scan ~= nil
end

-- The tag the running lookup was started with, or nil.
function AuctionHouse.LookingUpFor()
    return scan and scan.tag
end

-- Lookup progress: batch, batches (nil while item info loads).
function AuctionHouse.LookUpProgress()
    if scan and scan.batches then
        return scan.batch, #scan.batches
    end
end

-- Ends the lookup: its caller hears how it went.
local function Finish(outcome)
    local current = scan
    scan = nil
    if current and current.onDone then
        current.onDone(outcome, current.live)
    end
    Changed()
end

local SendBatch

local function BatchDone()
    local current = scan
    for _, itemID in ipairs(current.batches[current.batch]) do
        current.live.checked[itemID] = true
    end
    current.batch = current.batch + 1
    current.resends = 0
    if current.batch > #current.batches then
        Finish("done")
        return
    end
    SendBatch()
end

-- Adds browse results to the lookup. Results for items outside this batch
-- mean they're someone else's (the auction house's own browsing): ignored.
local function AddResults(results)
    local current = scan
    local inBatch = current.inBatch
    for _, result in ipairs(results or {}) do
        local itemID = result.itemKey and result.itemKey.itemID
        if itemID == nil or not inBatch[itemID] then
            return false
        end
    end
    for _, result in ipairs(results or {}) do
        local itemID = result.itemKey.itemID
        if (result.totalQuantity or 0) > 0 and result.minPrice then
            local prices = current.live.prices
            prices[itemID] = math.min(prices[itemID] or result.minPrice, result.minPrice)
        end
    end
    return true
end

function SendBatch()
    local current = scan
    if current == nil then
        return
    end
    if not IsOpen() then
        Finish("closed")
        return
    end
    if not C_AuctionHouse.IsThrottledMessageSystemReady() then
        C_Timer.After(AuctionHouse.THROTTLE_POLL, function()
            if scan == current then SendBatch() end
        end)
        return
    end
    local items = current.batches[current.batch]
    local keys, inBatch = {}, {}
    for _, itemID in ipairs(items) do
        keys[#keys + 1] = C_AuctionHouse.MakeItemKey(itemID)
        inBatch[itemID] = true
    end
    current.inBatch = inBatch
    current.waiting = true
    current.sends = (current.sends or 0) + 1
    local sent = current.sends
    C_AuctionHouse.SearchForItemKeys(keys, SORTS)
    C_Timer.After(AuctionHouse.LOOKUP_TIMEOUT, function()
        if scan == current and current.sends == sent and current.waiting then
            Finish("failed")
        end
    end)
    Changed()
end

-- Our results were replaced, or the request dropped: send the batch again
-- soon, unless an answer comes first.
local function Resend()
    local current = scan
    if current == nil or not current.waiting or (current.resends or 0) >= AuctionHouse.RESENDS then
        return
    end
    current.resends = (current.resends or 0) + 1
    local sent = current.sends
    C_Timer.After(AuctionHouse.RESEND_DELAY, function()
        if scan == current and current.sends == sent and current.waiting then
            SendBatch()
        end
    end)
end

local function OnResults(event, added)
    local current = scan
    if current == nil or not current.waiting then
        return
    end
    local results = event == "AUCTION_HOUSE_BROWSE_RESULTS_UPDATED" and C_AuctionHouse.GetBrowseResults() or added
    if not AddResults(results) then
        -- Someone else's browse: it may have replaced ours.
        Resend()
        return
    end
    if C_AuctionHouse.HasFullBrowseResults and not C_AuctionHouse.HasFullBrowseResults() then
        C_AuctionHouse.RequestMoreBrowseResults()
        return
    end
    current.waiting = false
    BatchDone()
end

-- Looks up live lowest prices for itemIDs, in batches, if a lookup can start
-- now (returns whether it did). onDone(outcome, live) when it ends: outcome
-- "done", "closed" (the auction house closed), "failed" (no answer) or
-- "nothing" (none of the items can be listed); live.prices[itemID] is the
-- lowest unit price listed and live.checked[itemID] is true for every item
-- looked up (checked but no price: nothing listed). live may be nil or
-- partial if the lookup didn't finish. tag says whose lookup it is
-- (LookingUpFor).
function AuctionHouse.LookUp(itemIDs, onDone, tag)
    if not AuctionHouse.CanLookUp() then
        return false
    end
    scan = { onDone = onDone, tag = tag, loading = true }
    Changed()
    local current = scan
    local pending = #itemIDs
    local function Start()
        if scan ~= current or not current.loading then
            return
        end
        -- Only items that can be listed.
        local listable = {}
        for _, itemID in ipairs(itemIDs) do
            local bindType = select(14, C_Item.GetItemInfo(itemID))
            if bindType ~= BIND_ON_PICKUP then
                listable[#listable + 1] = itemID
            end
        end
        if #listable == 0 then
            Finish("nothing")
            return
        end
        current.batches = {}
        for index = 1, #listable, AuctionHouse.BATCH do
            local batch = {}
            for i = index, math.min(index + AuctionHouse.BATCH - 1, #listable) do
                batch[#batch + 1] = listable[i]
            end
            current.batches[#current.batches + 1] = batch
        end
        current.batch = 1
        current.loading = false
        current.live = { prices = {}, checked = {} }
        SendBatch()
    end
    if pending == 0 then
        Start()
        return true
    end
    for _, itemID in ipairs(itemIDs) do
        Item:CreateFromItemID(itemID):ContinueOnItemLoad(function()
            pending = pending - 1
            if pending == 0 then
                Start()
            end
        end)
    end
    -- Some item's info never came: go on without waiting for it.
    C_Timer.After(AuctionHouse.LOAD_TIMEOUT, Start)
    return true
end

local events = CreateFrame("Frame")
for _, event in ipairs({ "AUCTION_HOUSE_BROWSE_RESULTS_UPDATED", "AUCTION_HOUSE_BROWSE_RESULTS_ADDED",
    "AUCTION_HOUSE_CLOSED", "AUCTION_HOUSE_THROTTLED_MESSAGE_DROPPED" }) do
    pcall(events.RegisterEvent, events, event)
end
events:SetScript("OnEvent", function(_, event, ...)
    if event == "AUCTION_HOUSE_CLOSED" then
        if scan then
            Finish("closed")
        end
        return
    end
    if event == "AUCTION_HOUSE_THROTTLED_MESSAGE_DROPPED" then
        Resend()
        return
    end
    local args = { ... }
    xpcall(function() OnResults(event, args[1]) end, geterrorhandler())
end)
