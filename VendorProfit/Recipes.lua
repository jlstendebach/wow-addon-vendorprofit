-- Recipes this character knows, saved per character so routes can cross
-- professions.
--
-- The game only gives recipe details for the profession window that's open,
-- so each profession is saved when its window opens (and again whenever its
-- list changes). A profession not opened yet on this character isn't known,
-- and its items can only be bought on a route.
--
-- Saved data: VendorProfitCharDB.professions[key] = {
--     name = "Mining",
--     recipes = { [recipeID] = {
--         item = outputItemID,
--         count = minimum number made,
--         reagents = { { items = { itemID, ... }, quantity = n }, ... },
--         stations = { "Anvil", ... } or nil: what it must be crafted at,
--         skillUp = "optimal", "medium", "easy" or "trivial": its skill-up
--             color when the window was last open (the game only says for
--             the open profession; see Recipes.SkillUp)
--     } },
-- }
-- A reagent slot lists every item that can fill it.
--
-- Only professions the character still has count: one dropped since (Mining
-- unlearned, say) keeps its saved recipes, but routes don't craft with them
-- and Best Crafts doesn't list them, since they can't be crafted any more.
-- They come back if it's learned again (and are saved afresh on opening).

local ADDON_NAME, ns = ...
local VendorProfit = ns.VendorProfit

local Recipes = {}
VendorProfit.Recipes = Recipes

-- Delay before saving after the list changes, so a burst of updates is one
-- save.
Recipes.SCAN_DELAY = 0.5

local db                -- VendorProfitCharDB, once loaded
local byItem = {}       -- itemID -> { recipe, ... }: saved fields plus recipeID, profession
local byRecipe = {}     -- recipeID -> the same entry
local lastScan          -- { key, name, time } of the last profession saved
local NONE = {}

-- The character's professions now, by skill line and by name, or nil when
-- the game hasn't said yet (just after logging in it lists none).
local function CurrentProfessions()
    if GetProfessions == nil or GetProfessionInfo == nil then
        return nil
    end
    -- Holes for professions not learned, so not ipairs.
    local slots = { GetProfessions() }
    local current, any = {}, false
    for slot = 1, 5 do
        local index = slots[slot]
        if index then
            local name, _, _, _, _, _, skillLine = GetProfessionInfo(index)
            if name == nil then
                return nil
            end
            current[name] = true
            if skillLine then
                current[skillLine] = true
            end
            any = true
        end
    end
    return any and current or nil
end

local current           -- CurrentProfessions() as of the last index rebuild
local currentKey        -- the same as a string, to notice changes

-- Whether a saved profession is one the character has (all of them while
-- the game hasn't said).
local function Has(key, profession)
    return current == nil or current[key] == true or current[profession.name] == true
end

-- Goes up whenever what routes are worked out from changes (recipes, what
-- they make and use, professions learned or dropped), so rankings worked
-- out from it know to start over.
local version = 0
function Recipes.Version()
    return version
end

-- unchanged: the saved recipes were saved again exactly as they were for
-- routes (only skill-up colors or stations differ), so the version stays.
local function RebuildIndex(unchanged)
    if not unchanged then
        version = version + 1
    end
    current = CurrentProfessions()
    local keys = {}
    for key in pairs(current or NONE) do
        keys[#keys + 1] = tostring(key)
    end
    table.sort(keys)
    currentKey = table.concat(keys, ",")
    byItem = {}
    byRecipe = {}
    for key, profession in pairs(db.professions) do
        if Has(key, profession) then
            for recipeID, saved in pairs(profession.recipes) do
                local list = byItem[saved.item]
                if list == nil then
                    list = {}
                    byItem[saved.item] = list
                end
                local entry = {
                    recipeID = recipeID,
                    profession = profession.name,
                    item = saved.item,
                    count = saved.count,
                    reagents = saved.reagents,
                    stations = saved.stations,
                }
                list[#list + 1] = entry
                byRecipe[recipeID] = entry
            end
        end
    end
    -- A fixed order, so ties between recipes always pick the same one.
    for _, list in pairs(byItem) do
        table.sort(list, function(a, b) return a.recipeID < b.recipeID end)
    end
end

-- The required reagents of a recipe schematic, in the saved format.
function Recipes.ReagentsFromSchematic(recipeSchematic)
    local reagents = {}
    for _, slot in ipairs(recipeSchematic.reagentSlotSchematics) do
        if slot.reagentType == Enum.CraftingReagentType.Basic and #slot.reagents > 0 then
            local items = {}
            for _, reagent in ipairs(slot.reagents) do
                if reagent.itemID then
                    items[#items + 1] = reagent.itemID
                end
            end
            if #items > 0 then
                reagents[#reagents + 1] = { items = items, quantity = slot.quantityRequired }
            end
        end
    end
    return reagents
end

-- Whether two saved lists of a profession's recipes are the same for
-- routes: the same recipes, making the same items, from the same reagents.
local function SameReagents(a, b)
    if #a ~= #b then
        return false
    end
    for index, slot in ipairs(a) do
        local other = b[index]
        if slot.quantity ~= other.quantity or #slot.items ~= #other.items then
            return false
        end
        for i, itemID in ipairs(slot.items) do
            if other.items[i] ~= itemID then
                return false
            end
        end
    end
    return true
end
local function SameForRoutes(a, b)
    for recipeID, recipe in pairs(a) do
        local other = b[recipeID]
        if other == nil or other.item ~= recipe.item or other.count ~= recipe.count
            or not SameReagents(recipe.reagents or NONE, other.reagents or NONE) then
            return false
        end
    end
    for recipeID in pairs(b) do
        if a[recipeID] == nil then
            return false
        end
    end
    return true
end

-- Whether two lists the same for routes (SameForRoutes) have the same
-- skill-up colors too.
local function SameColors(a, b)
    for recipeID, recipe in pairs(b) do
        if a[recipeID].skillUp ~= recipe.skillUp then
            return false
        end
    end
    return true
end

-- Known recipes that make an item.
-- A saved recipe by its ID (the craft's spell ID), or nil.
-- What a recipe must be crafted at (Anvil, Forge, Cooking Fire), as the
-- game lists it while the recipe's profession is open; nil for nothing.
function Recipes.StationsFromRequirements(recipeID)
    local requirements = C_TradeSkillUI.GetRecipeRequirements and C_TradeSkillUI.GetRecipeRequirements(recipeID)
    local stations
    for _, requirement in ipairs(requirements or NONE) do
        if requirement.name then
            stations = stations or {}
            stations[#stations + 1] = requirement.name
        end
    end
    return stations
end

-- The station a recipe needs, and whether you're at it right now: true,
-- false, or nil when the game doesn't say. The game reports this for the
-- open profession's recipes; for others it may not (then it's nil, unless the
-- recipe needs no station at all, which is true).
function Recipes.Station(recipeID)
    local requirements = C_TradeSkillUI.GetRecipeRequirements and C_TradeSkillUI.GetRecipeRequirements(recipeID)
    if requirements and #requirements > 0 then
        local name
        for _, requirement in ipairs(requirements) do
            if requirement.met == false then
                return requirement.name, false
            end
            name = name or requirement.name
        end
        return name, true
    end
    local entry = byRecipe[recipeID]
    if entry and entry.stations and #entry.stations > 0 then
        return entry.stations[1], nil
    end
    return nil, true
end

function Recipes.Get(recipeID)
    return byRecipe[recipeID]
end

function Recipes.ForItem(itemID)
    return byItem[itemID] or NONE
end

-- The professions saved for this character that it still has, by name:
-- { key, name }.
function Recipes.Professions()
    local list = {}
    if db then
        for key, profession in pairs(db.professions) do
            if Has(key, profession) then
                list[#list + 1] = { key = key, name = profession.name }
            end
        end
    end
    table.sort(list, function(a, b) return a.name < b.name end)
    return list
end

-- A recipe's skill-up color key from its recipe info: "optimal", "medium",
-- "easy", "trivial" (no skill up), or nil if the game doesn't say.
function Recipes.SkillUpFromInfo(info)
    local difficulty = info and info.relativeDifficulty
    if difficulty == nil then
        return nil
    end
    local enum = Enum.TradeskillRelativeDifficulty or {}
    if difficulty == (enum.Optimal or 0) then
        return "optimal"
    elseif difficulty == (enum.Medium or 1) then
        return "medium"
    elseif difficulty == (enum.Easy or 2) then
        return "easy"
    end
    return "trivial"
end

-- A saved recipe's skill-up color, and whether it's saved rather than live:
-- live for the profession whose window is open, otherwise as of when its
-- window was last open (it may have changed since, as you skilled up).
-- openKey: Recipes.OpenProfession()'s key, when the caller has it already.
function Recipes.SkillUp(recipe, openKey)
    if openKey == nil then
        openKey = Recipes.OpenProfession()
    end
    if openKey ~= nil and openKey == recipe.professionKey then
        local live = Recipes.SkillUpFromInfo(C_TradeSkillUI.GetRecipeInfo(recipe.recipeID))
        if live then
            return live, false
        end
    end
    return recipe.skillUp, recipe.skillUp ~= nil
end

-- Names of the professions saved for this character, sorted.
function Recipes.ProfessionNames()
    local names = {}
    if db then
        for key, profession in pairs(db.professions) do
            if Has(key, profession) then
                names[#names + 1] = profession.name
            end
        end
    end
    table.sort(names)
    return names
end

-- Whether the open profession window shows this character's own recipes
-- and has finished loading them.
local function IsOwnProfessionReady()
    local ui = C_TradeSkillUI
    if ui.IsTradeSkillReady and not ui.IsTradeSkillReady() then return false end
    if ui.IsDataSourceChanging and ui.IsDataSourceChanging() then return false end
    if ui.IsTradeSkillLinked and ui.IsTradeSkillLinked() then return false end
    if ui.IsTradeSkillGuild and ui.IsTradeSkillGuild() then return false end
    if ui.IsNPCCrafting and ui.IsNPCCrafting() then return false end
    return true
end

-- The open profession window's key (how its recipes are saved) and name, or
-- nil if it isn't this character's own profession or isn't ready.
function Recipes.OpenProfession()
    if not IsOwnProfessionReady() then
        return nil
    end
    local info = C_TradeSkillUI.GetBaseProfessionInfo()
    local key = info and (info.professionID or info.professionName)
    if key == nil then
        return nil
    end
    return key, info.professionName or tostring(key)
end

-- The saved recipes of one profession: { recipeID, item, count, reagents,
-- profession (its name), professionKey, skillUp }, sorted by recipeID.
-- Showing a recipe in the professions window ----------------------------------

-- Whether the professions window is open (a recipe can only be shown then).
function Recipes.WindowOpen()
    return ProfessionsFrame ~= nil and ProfessionsFrame:IsShown()
end

-- Selects a recipe in the professions window the way clicking it in the
-- window's own list does: instant, with no trip to the server. Only works in
-- the profession the window is showing. Returns whether it could.
local function SelectInWindow(recipeID, profession)
    local _, openName = Recipes.OpenProfession()
    local page = ProfessionsFrame.CraftingPage
    local info = C_TradeSkillUI.GetRecipeInfo(recipeID)
    if openName ~= profession or info == nil or page == nil or page.SelectRecipe == nil then
        return false
    end
    -- On the recipes tab, not specializations or crafting orders.
    if ProfessionsFrame.recipesTabID and ProfessionsFrame.GetTab and ProfessionsFrame.SetTab
        and ProfessionsFrame:GetTab() ~= ProfessionsFrame.recipesTabID then
        ProfessionsFrame:SetTab(ProfessionsFrame.recipesTabID)
    end
    return pcall(page.SelectRecipe, page, info)
end

-- Shows a recipe (of profession, by name) in the professions window, if it's
-- open. In the profession the window is showing, it's selected there
-- directly. C_TradeSkillUI.OpenRecipe is only the fallback: it asks the
-- server to open the profession, which can be slow or do nothing.
function Recipes.Show(recipeID, profession)
    if not Recipes.WindowOpen() then
        return
    end
    if not SelectInWindow(recipeID, profession) and C_TradeSkillUI.OpenRecipe then
        C_TradeSkillUI.OpenRecipe(recipeID)
    end
end

function Recipes.ForProfession(key)
    local list = {}
    local saved = db and db.professions[key]
    if saved and Has(key, saved) then
        for recipeID, recipe in pairs(saved.recipes) do
            list[#list + 1] = {
                recipeID = recipeID, item = recipe.item, count = recipe.count,
                reagents = recipe.reagents, profession = saved.name,
                professionKey = key, skillUp = recipe.skillUp,
            }
        end
    end
    table.sort(list, function(a, b) return a.recipeID < b.recipeID end)
    return list
end

-- Saves the open profession's learned recipes. Returns true if it saved.
-- light: the profession's list updating with the window already open
-- (after every craft): recipes already saved keep what they make and use
-- (it doesn't change), and only their skill-up colors are read again; and
-- if nothing changed, nothing is redrawn. Opening the window saves in full.
function Recipes.Scan(light)
    if db == nil then
        return false
    end
    local key, name = Recipes.OpenProfession()
    if key == nil then
        return false
    end
    local info = { professionName = name }

    -- The full list when the game offers it. Otherwise the list as filtered
    -- in the window, which may be missing some recipes, so it's merged into
    -- what's saved instead of replacing it.
    local recipeIDs, complete
    if C_TradeSkillUI.GetAllRecipeIDs then
        recipeIDs, complete = C_TradeSkillUI.GetAllRecipeIDs(), true
    else
        recipeIDs, complete = C_TradeSkillUI.GetFilteredRecipeIDs(), false
    end

    local saved = db.professions[key]
    local recipes = (not complete and saved and saved.recipes) or {}
    for _, recipeID in ipairs(recipeIDs or NONE) do
        local recipeInfo = C_TradeSkillUI.GetRecipeInfo(recipeID)
        local old = light and complete and saved and saved.recipes[recipeID]
        if old and recipeInfo and recipeInfo.learned then
            recipes[recipeID] = {
                item = old.item, count = old.count, reagents = old.reagents, stations = old.stations,
                skillUp = Recipes.SkillUpFromInfo(recipeInfo),
            }
        elseif recipeInfo and recipeInfo.learned and not recipeInfo.isEnchantingRecipe then
            local schematic = C_TradeSkillUI.GetRecipeSchematic(recipeID, false)
            if schematic and schematic.outputItemID then
                recipes[recipeID] = {
                    item = schematic.outputItemID,
                    count = math.max(schematic.quantityMin or 1, 1),
                    reagents = Recipes.ReagentsFromSchematic(schematic),
                    stations = Recipes.StationsFromRequirements(recipeID),
                    skillUp = Recipes.SkillUpFromInfo(recipeInfo),
                }
            end
        end
    end

    -- The profession's list updates after every craft (skill-ups), so it's
    -- saved again each time; routes only care when a recipe, what it makes
    -- or what it uses changed, and Best Crafts also when a skill-up color
    -- did. (A filtered list is merged into the saved one in place: no
    -- telling.)
    local unchanged = complete and saved ~= nil and SameForRoutes(saved.recipes, recipes)
    local colorsSame = unchanged and SameColors(saved.recipes, recipes)
    db.professions[key] = {
        name = info.professionName or tostring(key),
        recipes = recipes,
    }
    lastScan = { key = key, name = db.professions[key].name, time = GetTime() }
    if light and colorsSame then
        return true
    end
    RebuildIndex(unchanged)
    VendorProfit.Refresh()
    -- Best Crafts lists every saved recipe.
    VendorProfit.Events.Send("RecipesChanged")
    return true
end

-- The last profession saved: its key, name, and when (GetTime), or nil.
function Recipes.LastScan()
    return lastScan
end

-- Skill lines with no profession window to open: Herbalism, Skinning,
-- Archaeology. (Forever's Fishing has one, for Camping.)
local NO_WINDOW = { [182] = true, [393] = true, [794] = true }

-- This character's professions that open a window (so their recipes can be
-- saved), in the game's order: the two main ones, then the secondary ones.
-- { key (skill line, as the window reports it), name }.
function Recipes.PlayerProfessions()
    local list = {}
    if GetProfessions == nil or GetProfessionInfo == nil then
        return list
    end
    -- Holes for professions not learned, so not ipairs.
    local slots = { GetProfessions() }
    for slot = 1, 5 do
        local index = slots[slot]
        if index then
            local name, _, _, _, _, _, skillLine = GetProfessionInfo(index)
            if name and not NO_WINDOW[skillLine] then
                list[#list + 1] = { key = skillLine or name, name = name }
            end
        end
    end
    return list
end

-- A profession learned or dropped (or the game listing them at last after
-- logging in): routes and Best Crafts use only the ones the character has.
local function ProfessionsChanged()
    local before = currentKey
    RebuildIndex()
    if currentKey == before then
        return
    end
    VendorProfit.Refresh()
    VendorProfit.Events.Send("RecipesChanged")
end

-- full: the window opening (or switching profession), not just its list
-- updating; a burst of events saves once, in full if any asked for it.
local scanQueued, scanFull = false, false
local function QueueScan(full)
    scanFull = scanFull or full
    if scanQueued then
        return
    end
    scanQueued = true
    C_Timer.After(Recipes.SCAN_DELAY, function()
        scanQueued = false
        local light = not scanFull
        scanFull = false
        xpcall(function() Recipes.Scan(light) end, geterrorhandler())
    end)
end

local events = CreateFrame("Frame")
events:RegisterEvent("ADDON_LOADED")
events:SetScript("OnEvent", function(self, event, arg)
    if event == "ADDON_LOADED" then
        if arg ~= ADDON_NAME then
            return
        end
        VendorProfitCharDB = VendorProfitCharDB or {}
        db = VendorProfitCharDB
        db.professions = db.professions or {}
        RebuildIndex()
        self:UnregisterEvent("ADDON_LOADED")
        for _, name in ipairs({ "TRADE_SKILL_SHOW", "TRADE_SKILL_LIST_UPDATE", "TRADE_SKILL_DATA_SOURCE_CHANGED",
            "PLAYER_LOGIN", "PLAYER_ENTERING_WORLD", "SKILL_LINES_CHANGED" }) do
            pcall(self.RegisterEvent, self, name)
        end
    elseif event == "PLAYER_LOGIN" or event == "PLAYER_ENTERING_WORLD" or event == "SKILL_LINES_CHANGED" then
        ProfessionsChanged()
    else
        QueueScan(event ~= "TRADE_SKILL_LIST_UPDATE")
    end
end)

-- Crafts: a cast of a recipe sends Crafted(recipeID), for whoever keeps
-- track (the Ledger passes the reagents' costs on; Production counts the
-- order down and queues what was made to post). A recipe is one saved here
-- or one the open profession window knows (crafting needs it open, so a
-- recipe just queued counts before its profession is saved). Only the
-- player's casts: registered for every unit, it ran for each cast in a
-- group, a raid or a crowded city.
local function IsRecipe(spellID)
    return Recipes.Get(spellID) ~= nil
        or (C_TradeSkillUI ~= nil and C_TradeSkillUI.GetRecipeInfo ~= nil and C_TradeSkillUI.GetRecipeInfo(spellID) ~= nil)
end

local casts = CreateFrame("Frame")
casts:RegisterUnitEvent("UNIT_SPELLCAST_SUCCEEDED", "player")
casts:SetScript("OnEvent", function(_, _, unit, _, spellID)
    if unit == "player" and spellID and IsRecipe(spellID) then
        VendorProfit.Events.Send("Crafted", spellID)
    end
end)
