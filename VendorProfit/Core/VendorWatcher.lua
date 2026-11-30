-- The vendor watcher (Core, docs/architecture.md): what you sell to, buy
-- from and buy back from a vendor, as events, for whoever keeps track (the
-- Ledger). It records nothing itself.
--
--   VendorSold(item, n, copper)    read from the buyback list, which has
--                                  the exact price, and from the sell itself
--   VendorBought(item, n, copper)  any vendor, for gold (not other currencies)
--   BoughtBack(item, n)            buying back something just sold

local _, ns = ...
local VendorProfit = ns.VendorProfit
local Events = VendorProfit.Events

local VendorWatcher = {}
VendorProfit.VendorWatcher = VendorWatcher

-- The buyback list ------------------------------------------------------------------

local ItemIDFromLink = function(link)
    return link and tonumber(link:match("item:(%d+)"))
end

local buyback = {}   -- what the buyback list held last time: { key = count }
local buybackList = {}  -- and in order

local function BuybackEntries()
    local entries = {}
    for index = 1, GetNumBuybackItems() do
        local _, _, price, quantity = GetBuybackItemInfo(index)
        local itemID = ItemIDFromLink(GetBuybackItemLink(index))
        if itemID then
            entries[#entries + 1] = { itemID = itemID, n = quantity or 1, price = price or 0,
                key = itemID .. ":" .. (quantity or 1) .. ":" .. (price or 0) }
        end
    end
    return entries
end

local function Counts(entries)
    local counts = {}
    for _, entry in ipairs(entries) do
        counts[entry.key] = (counts[entry.key] or 0) + 1
    end
    return counts
end

local open = false   -- whether a merchant window is open

local function SnapshotBuyback()
    buybackList = BuybackEntries()
    buyback = Counts(buybackList)
end

-- The sell itself ------------------------------------------------------------------

-- The buyback list holds 12. Once it's full, selling a stack just like the
-- oldest one pushes that one off and adds its twin, and the list reads the
-- same as before: the sale can't be seen there. So a sell (a right-click at
-- the merchant, which is C_Container.UseContainerItem; vendor addons sell
-- the same way) is noted too, and recorded once its stack leaves the bags.
-- A sell the list does show is matched to the note, so it's recorded once
-- whichever comes first. Drag-and-drop sells aren't noted, but the list
-- catches them as before. A note nothing confirms (the merchant wouldn't
-- take it) goes after a few seconds.
local SELL_TIMEOUT = 5
local pendingSells = {}  -- { itemID, n, price, time, recorded, listed }
local sellBase = {}      -- itemID -> { count = in bags before, matched = left since }

local function ExpireSells()
    local now = GetTime()
    for index = #pendingSells, 1, -1 do
        if now - pendingSells[index].time > SELL_TIMEOUT then
            table.remove(pendingSells, index)
        end
    end
    local waiting = {}
    for _, sell in ipairs(pendingSells) do
        waiting[sell.itemID] = true
    end
    for itemID in pairs(sellBase) do
        if not waiting[itemID] then
            sellBase[itemID] = nil
        end
    end
end

-- Stacks gone from the bags: the oldest sells of them are confirmed.
local function CheckSells()
    ExpireSells()
    for _, sell in ipairs(pendingSells) do
        local base = sellBase[sell.itemID]
        if not sell.gone and base then
            local gone = base.count - (C_Item.GetItemCount(sell.itemID) or 0) - base.matched
            if gone >= sell.n then
                base.matched = base.matched + sell.n
                sell.gone = true
                if not sell.recorded then
                    sell.recorded = true
                    Events.Send("VendorSold", sell.itemID, sell.n, sell.price)
                end
            end
        end
    end
end

if C_Container and C_Container.UseContainerItem then
    hooksecurefunc(C_Container, "UseContainerItem", function(bag, slot, onSelf)
        if onSelf or not open then
            return
        end
        -- Still in the slot: the sell is a request the server answers.
        local info = C_Container.GetContainerItemInfo(bag, slot)
        local itemID = info and info.itemID
        local sellPrice = itemID and select(11, C_Item.GetItemInfo(itemID))
        if not sellPrice or sellPrice <= 0 then
            return  -- the merchant won't buy it
        end
        ExpireSells()
        sellBase[itemID] = sellBase[itemID] or { count = C_Item.GetItemCount(itemID) or 0, matched = 0 }
        local n = info.stackCount or 1
        pendingSells[#pendingSells + 1] = { itemID = itemID, n = n, price = sellPrice * n, time = GetTime() }
    end)
end

-- New entries in the buyback list are things just sold: each the sell
-- noted for it if there is one, recorded once.
local function CheckBuyback()
    ExpireSells()
    local entries = BuybackEntries()
    local seen = {}
    for _, entry in ipairs(entries) do
        seen[entry.key] = (seen[entry.key] or 0) + 1
        if seen[entry.key] > (buyback[entry.key] or 0) then
            local noted
            for _, sell in ipairs(pendingSells) do
                if not sell.listed and sell.itemID == entry.itemID and sell.n == entry.n then
                    noted = sell
                    break
                end
            end
            if noted then
                noted.listed = true
            end
            if not (noted and noted.recorded) then
                if noted then
                    noted.recorded = true
                end
                Events.Send("VendorSold", entry.itemID, entry.n, entry.price)
            end
        end
    end
    buybackList = entries
    buyback = Counts(entries)
end

-- Buying back: the entry as the list last showed it (it may be gone by
-- the time this runs).
if BuybackItem then
    hooksecurefunc("BuybackItem", function(index)
        local entry = buybackList[index]
        if entry then
            Events.Send("BoughtBack", entry.itemID, entry.n)
        end
    end)
end

-- Vendor purchases, wherever you buy.
if BuyMerchantItem then
    hooksecurefunc("BuyMerchantItem", function(index, quantity)
        local itemID = GetMerchantItemID and GetMerchantItemID(index) or ItemIDFromLink(GetMerchantItemLink(index))
        local price, stackCount
        if C_MerchantFrame and C_MerchantFrame.GetItemInfo then
            local info = C_MerchantFrame.GetItemInfo(index)
            if info == nil or info.hasExtendedCost then
                return
            end
            price, stackCount = info.price, info.stackCount
        else
            local _, _, p, s, _, _, _, extended = GetMerchantItemInfo(index)
            if extended then
                return
            end
            price, stackCount = p, s
        end
        stackCount = math.max(stackCount or 1, 1)
        local n = quantity or stackCount
        if itemID and price and price > 0 then
            Events.Send("VendorBought", itemID, n, price * n / stackCount)
        end
    end)
end

local events = CreateFrame("Frame")
for _, event in ipairs({ "MERCHANT_SHOW", "MERCHANT_CLOSED", "MERCHANT_UPDATE", "BAG_UPDATE_DELAYED" }) do
    pcall(events.RegisterEvent, events, event)
end
events:SetScript("OnEvent", function(_, event)
    if event == "MERCHANT_SHOW" then
        open = true
        SnapshotBuyback()
    elseif event == "MERCHANT_CLOSED" then
        open = false
    elseif event == "MERCHANT_UPDATE" then
        CheckBuyback()
    elseif event == "BAG_UPDATE_DELAYED" then
        if open then
            CheckBuyback()
        end
        if #pendingSells > 0 then
            CheckSells()
        end
    end
end)
