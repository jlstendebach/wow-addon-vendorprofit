-- How many of an item this character has, in bags and in the bank.
--
-- The bank count is the game's saved count from the last bank visit, so it's
-- known anywhere, but it can be out of date until the bank is opened again.

local _, ns = ...
local VendorProfit = ns.VendorProfit

local Inventory = {}
VendorProfit.Inventory = Inventory

-- Returns bags, bank (bank includes the reagent bank).
function Inventory.Count(itemID)
    local bags = C_Item.GetItemCount(itemID, false, false, false) or 0
    local total = C_Item.GetItemCount(itemID, true, false, true) or 0
    return bags, math.max(total - bags, 0)
end

-- Across a loading screen (into or out of a battleground or instance) the
-- game can report your bags empty, as it reports 0 gold then: counts read
-- in that time aren't believed. Leaving the world starts it; it ends GRACE
-- after entering the world again, then InventoryReady is sent so whoever
-- skipped a check can make it. (Not at login: the bags are there by then.)
Inventory.GRACE = 10
local loading = false
local entries = 0   -- which entering the world the timer belongs to

-- Whether bag counts can be believed now.
function Inventory.IsReady()
    return not loading
end

local events = CreateFrame("Frame")
events:RegisterEvent("PLAYER_LEAVING_WORLD")
events:RegisterEvent("PLAYER_ENTERING_WORLD")
events:SetScript("OnEvent", function(_, event)
    if event == "PLAYER_LEAVING_WORLD" then
        loading = true
        entries = entries + 1
    elseif loading then
        entries = entries + 1
        local mine = entries
        C_Timer.After(Inventory.GRACE, function()
            if entries == mine then
                loading = false
                VendorProfit.Events.Send("InventoryReady")
            end
        end)
    end
end)

function Inventory.Total(itemID)
    local bags, bank = Inventory.Count(itemID)
    return bags + bank
end

-- How many crafting can use: bags and the reagent bank, not the main bank.
function Inventory.ForCrafting(itemID)
    return C_Item.GetItemCount(itemID, false, false, true) or 0
end
