-- Vendor prices (Core, docs/architecture.md): what this character has seen
-- vendors charge, and the usual prices for items it hasn't.
--
-- Recorded prices (VendorProfitCharDB.vendorPrices, owned here): for one of
-- each item a vendor sells for gold without limit, what each vendor last
-- charged this character, [itemID] = { [vendor] = copper }; an item's price
-- is the cheapest of them. Vendors charge less than the usual price for
-- reputation (each its own faction's) and for Forever's legacy Bartering
-- talent, which are the character's own. The merchant code records what an
-- open merchant sells (Merchant.lua); prices come first everywhere
-- (VendorProfit.GetBuyPrices). A change sends VendorPricesChanged.
--
-- A vendor charging other than it did before means the character's
-- discount changed (Bartering unlearned, a new reputation level), so every
-- other vendor's prices are from the old discount: they're forgotten, and
-- relearned when those vendors are next seen. (Josh, 2026-12-07: Bartering
-- gone after a respec, and the cheapest-ever price, from when he had it,
-- stayed forever.)
--
-- Usual vendor prices: what vendors charge for one of each item they sell
-- without limit, in copper. This addon's own list: it's used only when
-- Auctionator hasn't recorded a vendor price for the item yet (Auctionator
-- learns one when you open the window of a vendor that sells it), so a new
-- install doesn't plan thread, flux or vials from the auction house.
-- Auctionator's recorded price always wins.
--
-- Updating it: at a vendor, /vprofit prices lists that vendor's prices in
-- this format, marking ones that are new or differ from here. Paste those
-- lines in (one item per line, sorted by item ID). An item's ID is the
-- number in its Wowhead address (wowhead.com/item=2320 is Coarse Thread).
--
-- First filled in from public vendor price data; maintained here since.

local _, ns = ...
local VendorProfit = ns.VendorProfit

local VendorPrices = {}
VendorProfit.VendorPrices = VendorPrices

-- Version 1 kept one price per item, the cheapest ever, with no vendor:
-- maybe from a discount since lost, and not checkable, so it's dropped
-- (relearned at the next vendor; Auctionator's latest seen price until
-- then).
local VERSION = 2
-- Prices are per one (a batch's price divided out): equal within this.
local SAME = 0.001

local function Recorded()
    VendorProfitCharDB = VendorProfitCharDB or {}
    local db = VendorProfitCharDB
    if db.vendorPricesVersion ~= VERSION or type(db.vendorPrices) ~= "table" then
        db.vendorPrices, db.vendorPricesVersion = {}, VERSION
    end
    return db.vendorPrices
end

-- The cheapest any vendor last charged this character for one, or nil.
function VendorPrices.Recorded(itemID)
    -- Not before the saved variables are loaded (nothing made early).
    if VendorProfitCharDB == nil then
        return nil
    end
    local byVendor = Recorded()[itemID]
    local cheapest
    for _, each in pairs(byVendor or {}) do
        if cheapest == nil or each < cheapest then
            cheapest = each
        end
    end
    return cheapest
end

-- Records prices seen at a vendor ({ [itemID] = copper for one }; vendor,
-- the vendor's NPC ID). Returns whether any item's price changed, and if
-- so sends VendorPricesChanged.
function VendorPrices.Record(prices, vendor)
    vendor = vendor or "?"
    local recorded = Recorded()
    local discountChanged = false
    for itemID, each in pairs(prices) do
        local before = recorded[itemID] and recorded[itemID][vendor]
        if before and math.abs(before - each) > SAME then
            discountChanged = true
            break
        end
    end
    -- Prices before, to tell whether any changed.
    local before = {}
    for itemID in pairs(discountChanged and recorded or prices) do
        before[itemID] = VendorPrices.Recorded(itemID) or false
    end
    for itemID in pairs(prices) do
        before[itemID] = before[itemID] or VendorPrices.Recorded(itemID) or false
    end
    if discountChanged then
        for itemID, byVendor in pairs(recorded) do
            for other in pairs(byVendor) do
                if other ~= vendor then
                    byVendor[other] = nil
                end
            end
            if next(byVendor) == nil then
                recorded[itemID] = nil
            end
        end
    end
    for itemID, each in pairs(prices) do
        recorded[itemID] = recorded[itemID] or {}
        recorded[itemID][vendor] = each
    end
    local changed = false
    for itemID, was in pairs(before) do
        local now = VendorPrices.Recorded(itemID) or false
        if now ~= was then
            changed = true
            break
        end
    end
    if changed then
        VendorProfit.Events.Send("VendorPricesChanged")
    end
    return changed
end

VendorProfit.KNOWN_VENDOR_PRICES = {
    [159] = 25,
    [1179] = 125,
    [2320] = 10,
    [2321] = 100,
    [2324] = 25,
    [2325] = 1000,
    [2593] = 150,
    [2594] = 1500,
    [2595] = 2000,
    [2596] = 120,
    [2604] = 50,
    [2605] = 100,
    [2678] = 10,
    [2880] = 100,
    [2901] = 81,
    [3371] = 150,
    [3466] = 2000,
    [3857] = 500,
    [4289] = 50,
    [4291] = 500,
    [4340] = 350,
    [4341] = 500,
    [4342] = 2500,
    [4399] = 200,
    [4400] = 2000,
    [4470] = 38,
    [4537] = 125,
    [5956] = 18,
    [6217] = 124,
    [6260] = 50,
    [6261] = 1000,
    [6530] = 100,
    [7005] = 82,
    [8343] = 2000,
    [10290] = 2500,
    [10647] = 2000,
    [11291] = 4500,
    [14341] = 5000,
    [17194] = 10,
    [17196] = 50,
    [17202] = 10,
    [18567] = 30000,
    [23572] = 500000,
    [27860] = 6400,
    [30183] = 700000,
    [30817] = 25,
    [34249] = 1000000,
    [34412] = 1000,
    [35948] = 16000,
    [35949] = 8500,
    [38426] = 30000,
    [39354] = 15,
    [39684] = 9000,
    [40533] = 50000,
    [43102] = 750000,
    [44499] = 30000000,
    [44500] = 15000000,
    [44501] = 10000000,
    [44835] = 10,
    [44853] = 25,
    [44854] = 25,
    [44855] = 25,
    [46784] = 25,
    [46793] = 25,
    [46796] = 25,
    [46797] = 25,
    [49908] = 1500000,
    [52188] = 15000,
    [58265] = 20000,
    [58278] = 16000,
    [62323] = 60000,
    [65892] = 50000000,
    [65893] = 30000000,
    [67319] = 328990,
    [67335] = 445561,
    [74659] = 30000,
    [74660] = 15000,
    [74832] = 12000,
    [74845] = 35000,
    [74851] = 14000,
    [74852] = 16000,
    [74854] = 7000,
    [79740] = 23,
    [80433] = 2000000,
    [83092] = 200000000,
    [85583] = 12000,
    [85584] = 17000,
    [85585] = 27000,
    [102539] = 5000,
    [102540] = 5000,
    [124436] = 40000,
    [127037] = 5000,
    [127681] = 5000,
    [133588] = 25000,
    [133589] = 25000,
    [133590] = 25000,
    [133591] = 25000,
    [133592] = 25000,
    [133593] = 25000,
    [136629] = 173300,
    [136630] = 118500,
    [136631] = 450000,
    [136632] = 210800,
    [136633] = 25000,
    [136636] = 57500,
    [136637] = 11500,
    [136638] = 89500,
    [158186] = 250,
    [158205] = 1000,
    [159959] = 6000,
    [160059] = 250,
    [160298] = 3000,
    [160398] = 25000,
    [160399] = 25000,
    [160400] = 25000,
    [160502] = 11500,
    [160705] = 50,
    [160709] = 25000,
    [160710] = 25000,
    [160712] = 25000,
    [161131] = 300000000,
    [163203] = 50000000,
    [163569] = 100,
    [172056] = 50000,
    [172057] = 37500,
    [172058] = 45000,
    [172059] = 42500,
    [173060] = 5000,
    [173168] = 10000,
    [175886] = 5000,
    [177062] = 50000,
    [178786] = 35000,
    [178787] = 1250000,
    [180732] = 10000,
    [180733] = 50000,
    [183950] = 50000,
    [183951] = 50000,
    [183952] = 50000,
    [183953] = 50000,
    [183954] = 50000,
    [190452] = 150000,
    [192833] = 16000,
    [194683] = 25000,
    [194691] = 25000,
    [194784] = 10000,
    [197749] = 1000,
    [197750] = 2400,
    [197751] = 4000,
    [197752] = 10000,
    [197753] = 24000,
    [198487] = 8000,
    [198615] = 78947,
    [200860] = 40000,
    [201832] = 325000,
    [202027] = 950,
    [202028] = 1900,
    [202029] = 285,
    [202030] = 2850,
    [202031] = 9500,
    [202706] = 475,
    [202707] = 475,
    [204634] = 240000000,
    [204793] = 475,
    [210815] = 2500,
    [211802] = 2500,
    [211803] = 2500,
    [211804] = 2500,
    [211805] = 2500,
    [212754] = 480000000,
    [213197] = 150000,
    [222697] = 688,
    [222699] = 900,
    [222700] = 860,
    [222701] = 800,
    [224762] = 20000,
    [227208] = 40000,
    [227770] = 25000000,
    [227771] = 50000000,
    [227772] = 120000000,
    [227773] = 250000000,
    [227774] = 10000000000,
    [228414] = 32000,
    [228956] = 80000,
}
