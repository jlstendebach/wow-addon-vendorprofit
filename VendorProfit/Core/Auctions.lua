-- Your own auctions: how many of each item you have up for auction.
--
-- The game only lists them at the auction house (C_AuctionHouse owned
-- auctions), so the counts are a snapshot, saved per character and taken
-- whenever the list comes in: when the auction house opens (we ask for it),
-- after you post or cancel (we ask again), and whenever the game's own
-- Auctions tab or another addon asks. Away from the auction house they're as
-- of your last visit: sales and expiries since then don't show until the next.

local ADDON_NAME, ns = ...
local VendorProfit = ns.VendorProfit

local Auctions = {}
VendorProfit.Auctions = Auctions
-- For the tests only (docs/architecture.md, rule 7): never used by the addon.
Auctions._test = {}

Auctions.QUERY_DELAY = 0.5 -- seconds: lets a post or cancel land first

local SORTS = { { sortOrder = 0, reverseSort = false } }
local ACTIVE = Enum and Enum.AuctionStatus and Enum.AuctionStatus.Active or 0
-- Sold, its gold not sent yet: the list keeps it until its mail goes out.
local SOLD = Enum and Enum.AuctionStatus and Enum.AuctionStatus.Sold or 1

local listeners = {}
function Auctions.OnChange(fn)
    listeners[#listeners + 1] = fn
end
local function Changed()
    for _, fn in ipairs(listeners) do
        fn()
    end
end

local function DB()
    VendorProfitCharDB = VendorProfitCharDB or {}
    local db = VendorProfitCharDB
    if type(db.auctions) ~= "table" or type(db.auctions.counts) ~= "table" then
        db.auctions = { counts = {} }
    end
    db.auctions.sold = db.auctions.sold or {}
    return db.auctions
end

-- How many of an item you have up for auction (0 if none, or never seen).
function Auctions.Count(itemID)
    return DB().counts[itemID] or 0
end

-- How many of an item are still yours at the auction house: up, or sold
-- with the gold not on its way yet (for History.lua, which looks for where
-- your items went).
function Auctions.Owned(itemID)
    local db = DB()
    return (db.counts[itemID] or 0) + (db.sold[itemID] or 0)
end

-- When the counts were last taken, or nil if never.
function Auctions._test.Time()
    return DB().time
end

local function Read()
    local counts, sold = {}, {}
    for index = 1, C_AuctionHouse.GetNumOwnedAuctions() do
        local info = C_AuctionHouse.GetOwnedAuctionInfo(index)
        local itemID = info and info.itemKey and info.itemKey.itemID
        if itemID and info.status == ACTIVE then
            counts[itemID] = (counts[itemID] or 0) + (info.quantity or 1)
        elseif itemID and info.status == SOLD then
            sold[itemID] = (sold[itemID] or 0) + (info.quantity or 1)
        end
    end
    local db = DB()
    db.counts = counts
    db.sold = sold
    db.time = time()
    Changed()
end

-- Asks once things go quiet: QUERY_DELAY after the last post or cancel, and
-- not while something holds the auction house (AuctionHouse.lua: the Post
-- step posting). A multisell creates its auctions one
-- at a time, and asking after each spent the auction house's request
-- allowance the posting and price searches need.
local queryPending, lastAsked = false, 0
local function Query()
    lastAsked = GetTime()
    if queryPending then
        return
    end
    queryPending = true
    local function Later()
        local wait = lastAsked + Auctions.QUERY_DELAY - GetTime()
        if wait > 0 or VendorProfit.AuctionHouse.IsHeld() then
            C_Timer.After(math.max(wait, Auctions.QUERY_DELAY), Later)
            return
        end
        queryPending = false
        if AuctionHouseFrame and AuctionHouseFrame:IsShown() and C_AuctionHouse.QueryOwnedAuctions then
            C_AuctionHouse.QueryOwnedAuctions(SORTS)
        end
    end
    C_Timer.After(Auctions.QUERY_DELAY, Later)
end

local events = CreateFrame("Frame")
for _, event in ipairs({ "AUCTION_HOUSE_SHOW", "OWNED_AUCTIONS_UPDATED", "AUCTION_HOUSE_AUCTION_CREATED",
    "AUCTION_CANCELED" }) do
    pcall(events.RegisterEvent, events, event)
end
events:SetScript("OnEvent", function(_, event)
    if event == "OWNED_AUCTIONS_UPDATED" then
        xpcall(Read, geterrorhandler())
    else
        Query()
    end
end)
