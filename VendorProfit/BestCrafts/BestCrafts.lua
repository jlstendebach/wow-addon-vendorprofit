-- Best Crafts: the saved recipes of one or more professions (every one you've
-- opened, unless the Filter menu leaves some out), ranked together by profit
-- per craft, each along its cheapest route, sold to a vendor or at auction.
--
-- Ranking uses Auctionator's prices straight away. At the auction house,
-- Scan looks up live lowest prices for everything that matters to those
-- professions: every recipe's tree (Route.TreeItems) merged into one list of
-- unique items, looked up with Core's batch lookup (AuctionHouse.lua): a few
-- requests instead of one per item. Items with nothing listed have no
-- auction price until the next scan.

local ADDON_NAME, ns = ...
local VendorProfit = ns.VendorProfit
local Recipes = VendorProfit.Recipes
local Route = VendorProfit.Route
local AuctionHouse = VendorProfit.AuctionHouse
local L = VendorProfit.L

local BestCrafts = {}
VendorProfit.BestCrafts = BestCrafts

-- Live prices are per item, whichever professions' scan found them; covers
-- says which professions' every item was looked up, for "Live prices from".
local live         -- { prices = { [itemID] = lowest }, checked = { [itemID] = true }, covers = { [key] = true }, time }
local message, messageIsError

local listeners = {}
function BestCrafts.OnChange(fn)
    listeners[#listeners + 1] = fn
end
-- Rankings, kept until something they're worked out from changes: every
-- Best Crafts redraw used to rank every recipe again, and crafting fires a
-- burst of events (the cast ending, bags, the profession's list), each
-- redrawing it, though a craft changes nothing the ranking uses. Kept per
-- professions and tab; started over when the saved recipes change (the
-- key has Recipes.Version), prices change (Auctionator's scans, live
-- lookups, vendors), or after RANK_MAX_AGE in case a price changed with
-- nothing to say so. Never kept while item info is still loading.
BestCrafts.RANK_MAX_AGE = 60
local rankings = {}
local pricesVersion = 0

function BestCrafts.PricesChanged()
    pricesVersion = pricesVersion + 1
end

local function Changed()
    pricesVersion = pricesVersion + 1
    for _, fn in ipairs(listeners) do
        fn()
    end
end

-- Whether a batch lookup is running: Best Crafts' Scan, or someone else's
-- (they share one).
function BestCrafts.IsScanning()
    return AuctionHouse.IsLookingUp()
end

function BestCrafts.Message()
    return message, messageIsError
end

-- A profession key, or a list of them, as a list.
local function Keys(professions)
    if type(professions) == "table" then
        return professions
    end
    return { professions }
end

-- When live prices were last looked up covering every one of these
-- professions (a key or a list), or nil.
function BestCrafts.LiveTime(professions)
    if live == nil or live.time == nil then
        return nil
    end
    for _, key in ipairs(Keys(professions)) do
        if not live.covers[key] then
            return nil
        end
    end
    return live.time
end

-- Prices for ranking: Auctionator's, with live lowest prices where looked up.
local function Prices(itemID)
    local vendor, auction = VendorProfit.GetBuyPrices(itemID)
    if live and live.checked[itemID] then
        auction = live.prices[itemID]
    end
    return vendor, auction
end
BestCrafts.Prices = Prices

-- The saved professions, and Turn-ins (TurnIns.lua) when this character
-- can do one: { key, name }, the professions by name, Turn-ins last.
function BestCrafts.Professions()
    local list = Recipes.Professions()
    if #VendorProfit.TurnIns.Recipes() > 0 then
        list[#list + 1] = { key = VendorProfit.TurnIns.KEY, name = L.TURN_INS }
    end
    return list
end

-- The saved recipes of one or more professions (a key or a list), Turn-ins'
-- included.
local function RecipesOf(professions)
    local list = {}
    for _, key in ipairs(Keys(professions)) do
        local recipes = key == VendorProfit.TurnIns.KEY and VendorProfit.TurnIns.Recipes() or Recipes.ForProfession(key)
        for _, recipe in ipairs(recipes) do
            list[#list + 1] = recipe
        end
    end
    return list
end

-- Every unique item in the trees of the recipes of one or more professions.
function BestCrafts.Items(professions)
    local items, seen = {}, {}
    for _, recipe in ipairs(RecipesOf(professions)) do
        for _, itemID in ipairs(Route.TreeItems(recipe.item, recipe.reagents)) do
            if not seen[itemID] then
                seen[itemID] = true
                items[#items + 1] = itemID
            end
        end
    end
    return items
end

-- The first item somewhere in a route with no price anywhere, or nil.
local function FirstUnpriced(children)
    for _, child in ipairs(children or {}) do
        local node = child.node
        if node.source == nil then
            return node.itemID
        elseif node.missing then
            local found = FirstUnpriced(node.children)
            if found then
                return found
            end
        end
    end
end

-- How long one craft of a recipe takes along its route, in seconds: its own
-- cast and every craft below it on the route (smelting the bars a cuirass
-- needs), as a share of a craft where a step makes more than is needed (7
-- bars from smelts that make 2 is 3.5 smelts). nil if a craft on the route
-- has no cast time the game gives, rather than leaving it out and
-- overstating Profit/hr.
local function RouteSeconds(recipe, route)
    -- A turn-in takes no casting: only the crafts below it count, and with
    -- none (its items bought) there's no rate to give.
    local seconds = recipe.turnIn and 0 or VendorProfit.CastSeconds(recipe.recipeID)
    if seconds == nil then
        return nil
    end
    -- amount: how many of the child's item one craft at the top needs.
    local function Add(children, perTop)
        for _, child in ipairs(children or {}) do
            local node = child.node
            if node.source == "craft" then
                local amount = child.perUnit * perTop
                local cast = VendorProfit.CastSeconds(node.recipe.recipeID)
                if cast == nil then
                    return false
                end
                seconds = seconds + cast * amount / node.recipe.count
                if not Add(node.children, amount) then
                    return false
                end
            end
        end
        return true
    end
    if not Add(route.children, 1) or seconds == 0 then
        return nil
    end
    return seconds
end

-- One recipe priced for ranking: { recipe, cost, route, profit or
-- unpriced } (see Rank), and whether its item info is still loading. exact:
-- the recipe as it is, its reagents bought, never crafted (as Auctionator
-- prices it and the exact Queue button queues it), instead of the cheapest
-- route.
local function Price(recipe, by, onLoad, exact)
    local route = Route.ForRecipe(recipe.item, recipe.reagents, Prices, exact)
    local cost = math.floor(route.cost + 0.5)
    local entry = { recipe = recipe, cost = cost, route = route, exact = exact }
    local loading = false
    if route.missing then
        entry.unpriced = { itemID = FirstUnpriced(route.children) }
    elseif by == "vendor" then
        local sellPrice = select(11, C_Item.GetItemInfo(recipe.item))
        if sellPrice == nil then
            loading = true
            if onLoad then
                VendorProfit.RedrawWhenLoaded(recipe.item, onLoad)
            end
            entry.unpriced = { output = true }
        elseif sellPrice > 0 then
            entry.profit = sellPrice * recipe.count - cost
        else
            entry.unpriced = { output = true }
        end
    else
        local _, auction = Prices(recipe.item)
        if auction then
            entry.profit = math.floor(auction * recipe.count * VendorProfit.GetAfterAHCut()) - cost
        else
            entry.unpriced = { output = true }
        end
    end
    if entry.profit then
        entry.roi = cost > 0 and entry.profit / cost or nil
        -- Profit an hour: crafts cast back to back, the ones on the route
        -- below it included (Profit/hr on Best Crafts).
        local seconds = RouteSeconds(recipe, route)
        entry.seconds = seconds
        entry.perHour = seconds and entry.profit * 3600 / seconds or nil
    end
    return entry, loading
end

-- One recipe priced along its cheapest route, or as the exact recipe (see
-- Price): Best Crafts' Ctrl view of a row, the other way from the list.
function BestCrafts.PriceRecipe(recipe, by, onLoad, exact)
    return (Price(recipe, by, onLoad, exact))
end

-- Ranks every saved recipe of one or more professions (a key or a list)
-- together. by = "vendor" or "auction"; exact: each as the exact recipe
-- instead of along its cheapest route.
-- Returns a list of { recipe, profit, cost, route } best first, then the
-- recipes with no profit to rank, each with unpriced = why: { itemID = a
-- reagent with no price anywhere } (its profit can't be trusted), or
-- { output = true } (no vendor price, or no auction price, for what it
-- makes). Also returns whether some item info is still loading (onLoad, the
-- same function each time, is called when it arrives; see
-- VendorProfit.RedrawWhenLoaded).
function BestCrafts.Rank(professions, by, onLoad, exact)
    local key = table.concat(Keys(professions), ",") .. "/" .. by .. (exact and "/exact/" or "/") .. Recipes.Version()
    local kept = rankings[key]
    if kept and kept.pricesVersion == pricesVersion and GetTime() - kept.time < BestCrafts.RANK_MAX_AGE then
        return kept.ranked, false
    end
    local ranked, unranked, loading = {}, {}, false
    for _, recipe in ipairs(RecipesOf(professions)) do
        local entry, itemLoading = Price(recipe, by, onLoad, exact)
        loading = loading or itemLoading
        if entry.profit then
            ranked[#ranked + 1] = entry
        else
            unranked[#unranked + 1] = entry
        end
    end
    -- Losses too: they rank below the crafts that make money.
    table.sort(ranked, function(a, b)
        if a.profit ~= b.profit then
            return a.profit > b.profit
        end
        return a.recipe.recipeID < b.recipe.recipeID
    end)
    for _, entry in ipairs(unranked) do
        ranked[#ranked + 1] = entry
    end
    if loading then
        rankings[key] = nil
    else
        rankings[key] = { ranked = ranked, pricesVersion = pricesVersion, time = GetTime() }
    end
    return ranked, loading
end

-- Live lookup ------------------------------------------------------------------

function BestCrafts.CanScan()
    return AuctionHouse.CanLookUp()
end

-- What each way a Scan can end says on Best Crafts.
local SCAN_TEXT = {
    done = { L.BEST_SCANNED, false },
    closed = { L.BEST_AH_CLOSED, true },
    failed = { L.BEST_SCAN_FAILED, true },
    nothing = { L.BEST_NOTHING_TO_SCAN, true },
}

-- Scan button: live lowest prices for the recipes of one or more
-- professions (a key or a list).
function BestCrafts.Scan(professions)
    if not BestCrafts.CanScan() or professions == nil then
        return
    end
    local keys = Keys(professions)
    if #keys == 0 then
        return
    end
    message = nil
    AuctionHouse.LookUp(BestCrafts.Items(keys), function(outcome, found)
        if outcome == "done" then
            -- Kept with what earlier scans found, so scanning one profession
            -- doesn't drop another's live prices.
            local merged = live or { prices = {}, checked = {}, covers = {} }
            for itemID in pairs(found.checked) do
                merged.checked[itemID] = true
                merged.prices[itemID] = found.prices[itemID]
            end
            for _, key in ipairs(keys) do
                merged.covers[key] = true
            end
            merged.time = time()
            live = merged
        end
        local text = SCAN_TEXT[outcome]
        message, messageIsError = text[1], text[2]
    end, "best")
end

-- What's being scanned: "best" for the Scan button, "items" for anyone
-- else's lookup.
function BestCrafts.Scanning()
    if AuctionHouse.IsLookingUp() then
        return AuctionHouse.LookingUpFor() == "best" and "best" or "items"
    end
end

-- Scan progress: batch, batches (nil while item info loads).
function BestCrafts.Progress()
    return AuctionHouse.LookUpProgress()
end

-- Every step of a lookup redraws Best Crafts (its Scan button and progress)
-- and may bring new prices.
AuctionHouse.OnChange(Changed)

-- What tells the rankings prices changed: Auctionator's scans (its prices),
-- vendors (Auctionator learns vendor prices at a merchant; the ones this
-- addon records send VendorPricesChanged).
if Auctionator.API.v1.RegisterForDBUpdate then
    Auctionator.API.v1.RegisterForDBUpdate(ADDON_NAME, BestCrafts.PricesChanged)
end
VendorProfit.Events.Listen("VendorPricesChanged", BestCrafts.PricesChanged)
local priceEvents = CreateFrame("Frame")
for _, event in ipairs({ "MERCHANT_SHOW", "MERCHANT_CLOSED", "MERCHANT_UPDATE" }) do
    pcall(priceEvents.RegisterEvent, priceEvents, event)
end
priceEvents:SetScript("OnEvent", BestCrafts.PricesChanged)
