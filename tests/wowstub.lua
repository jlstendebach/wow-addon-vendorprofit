-- Minimal WoW client + Auctionator stub: just enough to load VendorProfit and
-- drive Auctionator's crafting info frame the way the real addon does.
local stub = {}
_G.__stub = stub

stub.metadata = {}
stub.items = {}          -- "item:<id>" -> { sellPrice = n, cached = bool, name = s }
stub.loadCallbacks = {}  -- "item:<id>" -> { fn, ... }
stub.timers = {}
stub.errors = {}
stub.recipe = nil        -- what the schematic form is showing (see SetRecipe)
stub.recipes = {}        -- recipeID -> recipe, for the open profession window
stub.profession = nil    -- the open profession window (see OpenProfession)
local eventFrames = {}

-- Frames and font strings ---------------------------------------------------
local FrameMethods = {}
FrameMethods.__index = FrameMethods
local FontMethods = {}
FontMethods.__index = FontMethods

function CreateFrame(_, name, parent, template)
    local f = setmetatable({ __shown = true, __parent = parent, __events = {}, __scripts = {}, __template = template },
        FrameMethods)
    if name then _G[name] = f end
    eventFrames[#eventFrames + 1] = f
    -- The auction house's money input: gold, silver and copper boxes.
    if template == "LargeMoneyInputFrameTemplate" then
        for _, key in ipairs({ "GoldBox", "SilverBox", "CopperBox" }) do
            f[key] = CreateFrame("EditBox", nil, f)
        end
        function f:GetAmount()
            local function n(box) return tonumber(box:GetText() or "") or 0 end
            return n(self.GoldBox) * 10000 + n(self.SilverBox) * 100 + n(self.CopperBox)
        end
        function f:SetAmount(copper)
            self.GoldBox:SetText(copper >= 10000 and tostring(math.floor(copper / 10000)) or "")
            self.SilverBox:SetText(copper >= 100 and tostring(math.floor(copper / 100) % 100) or "")
            self.CopperBox:SetText(tostring(copper % 100))
        end
        function f:Clear()
            for _, key in ipairs({ "GoldBox", "SilverBox", "CopperBox" }) do self[key]:SetText("") end
        end
    end
    if template == "UIPanelScrollFrameTemplate" then
        -- The bar is a slider: the mouse wheel moves it, within its range,
        -- and it scrolls the frame. Its range is only what was last set
        -- (the game's template sets it when the scroll range changes).
        local bar = CreateFrame("Slider", nil, f)
        bar.__min, bar.__max, bar.__value = 0, 0, 0
        function bar:SetMinMaxValues(lo, hi) self.__min, self.__max = lo, hi end
        function bar:GetValue() return self.__value end
        function bar:SetValue(v)
            self.__value = math.max(self.__min, math.min(v, self.__max))
            f:SetVerticalScroll(self.__value)
        end
        function f:MouseWheel(delta) bar:SetValue(bar:GetValue() - delta * 20) end
        f.ScrollBar = bar
    end
    -- The window template's close button, which closes through HideUIPanel.
    if template == "ButtonFrameTemplate" then
        f.CloseButton = CreateFrame("Button", nil, f)
        f.CloseButton:SetScript("OnClick", function(self) HideUIPanel(self:GetParent()) end)
    end
    return f
end
-- Windows Escape closes: the game hides each one listed (CloseSpecialWindows).
UISpecialFrames = {}
function stub.PressEscape()
    for _, name in ipairs(UISpecialFrames) do
        local f = _G[name]
        if f and f:IsShown() then f:Hide() end
    end
end
-- The frame under the mouse: tests set stub.mouseFocus.
function GetMouseFoci() return { stub.mouseFocus } end
-- Like the modern client: HideUIPanel does nothing in combat.
function HideUIPanel(f)
    if not stub.inCombat then f:Hide() end
end
function FrameMethods:GetParent() return self.__parent end
function FrameMethods:Show() self.__shown = true end
function FrameMethods:Hide()
    local was = self.__shown
    self.__shown = false
    if was and self.__scripts.OnHide then self.__scripts.OnHide(self) end
end
function FrameMethods:SetShown(s) self.__shown = not not s end
function FrameMethods:IsShown() return self.__shown end
function FrameMethods:IsVisible()
    if not self.__shown then return false end
    if self.__parent and self.__parent.IsVisible then return self.__parent:IsVisible() end
    return true
end
function FrameMethods:RegisterEvent(e) self.__events[e] = true end
function FrameMethods:RegisterUnitEvent(e) self.__events[e] = true end
function FrameMethods:UnregisterEvent(e) self.__events[e] = nil end
function FrameMethods:UnregisterAllEvents() self.__events = {} end
function FrameMethods:SetScript(k, fn) self.__scripts[k] = fn end
function FrameMethods:GetScript(k) return self.__scripts[k] end
function FrameMethods:SetAllPoints(r) self.__allPoints = r end
function FrameMethods:EnableMouse(e) self.__mouse = e end
function FrameMethods:SetSize(w, h) self.__w, self.__h = w, h end
function FrameMethods:SetWidth(w) self.__w = w end
function FrameMethods:SetHeight(h) self.__h = h end
function FrameMethods:GetHeight() return self.__h or 0 end
-- __point is the first point set since ClearAllPoints.
function FrameMethods:SetPoint(point, ...)
    if self.__point == nil then self.__point = { point, ... } end
    -- Every point by name, for regions anchored on two sides.
    self.__points = self.__points or {}
    self.__points[point] = { point, ... }
end
function FrameMethods:ClearAllPoints() self.__point = nil; self.__points = nil end
function FrameMethods:SetText(t) self.__text = t end
function FrameMethods:HookScript(event, fn)
    local before = self.__scripts[event]
    self.__scripts[event] = function(...)
        if before then before(...) end
        fn(...)
    end
end
function FrameMethods:ClearFocus() self.__focused = false end
-- Dropdown menus (the game's menu system): the generator is kept, and
-- stub.Menu(dropdown) builds it into a list of { text, checked(), toggle() }.
FILTER = "Filter"
function FrameMethods:SetupMenu(generator) self.__menu = generator end
function FrameMethods:SetIsDefaultCallback(fn) self.__isDefault = fn end
function FrameMethods:SetDefaultCallback(fn) self.__default = fn end
-- MenuUtil.CreateContextMenu keeps its generator in stub.menu.
MenuUtil = {
    CreateContextMenu = function(owner, generator)
        local menu = CreateFrame("Frame")
        menu.owner, menu.generator = owner, generator
        menu.__point = { "CURSOR" }
        stub.menu = menu
        return menu
    end,
}
function stub.Menu(dropdown)
    local items = {}
    local root = {
        CreateCheckbox = function(_, text, isSelected, setSelected)
            items[#items + 1] = { text = text, checked = isSelected, toggle = setSelected }
        end,
        CreateTitle = function(_, text) items[#items + 1] = { text = text, title = true } end,
        CreateRadio = function(_, text, isSelected, setSelected, data)
            items[#items + 1] = { text = text, radio = true,
                checked = function() return isSelected(data) end, toggle = function() setSelected(data) end }
        end,
        CreateDivider = function() end,
    }
    local generator = dropdown and dropdown.__menu or stub.menu.generator
    generator(dropdown, root)
    return items
end
-- Typing into an edit box: its text changes and OnTextChanged fires.
function FrameMethods:Type(text)
    self.__text = text
    if self.__scripts.OnTextChanged then self.__scripts.OnTextChanged(self, true) end
end
function FrameMethods:GetText() return self.__text end
function FrameMethods:SetEnabled(e) self.__enabled = not not e end
function FrameMethods:IsEnabled() return self.__enabled ~= false end
function FrameMethods:SetTitle(t) self.__title = t end
function FrameMethods:SetMultiLine(m) self.__multiLine = m end
function FrameMethods:SetFontObject() end
function FrameMethods:GetFont() return "Fonts\\ARIALN.TTF", 14, "" end
function FrameMethods:SetParent(parent) self.__parent = parent end
function FrameMethods:SetAutoFocus(f) end
function FrameMethods:SetNumeric(n) self.__numeric = n end
function FrameMethods:SetJustifyH(j) self.__justifyH = j end
function FrameMethods:SetTextInsets(l, r, t, b) self.__insets = { l, r, t, b } end
function FrameMethods:SetMaxLetters(n) self.__maxLetters = n end
function FrameMethods:SetFocus() self.__focused = true end
function FrameMethods:HighlightText() self.__highlighted = true end
function FrameMethods:SetMovable(m) self.__movable = m end
function FrameMethods:SetClampedToScreen() end
function FrameMethods:RegisterForDrag(...) self.__drag = { ... } end
function FrameMethods:SetUserPlaced(u) self.__userPlaced = u end
-- Dragging: StartMoving, then the stub moves the frame to stub.dragTo = { left, top }.
function FrameMethods:StartMoving() self.__moving = true end
-- Like the game, a moved frame is left anchored by its center.
function FrameMethods:StopMovingOrSizing()
    self.__moving = false
    if stub.dragTo then self.__left, self.__top = stub.dragTo[1], stub.dragTo[2] end
    self.__point = { "CENTER", UIParent, "BOTTOMLEFT", self.__left or 0, self.__top or 0 }
end
function FrameMethods:GetLeft() return self.__left or 10 end
function FrameMethods:GetTop() return self.__top end
function FrameMethods:GetBottom() return self.__bottom or 20 end
function FrameMethods:GetWidth() return self.__w or 100 end
function FrameMethods:GetEffectiveScale() return 1 end
function FrameMethods:GetCenter() return self.__centerX, self.__centerY end
function FrameMethods:SetFrameStrata(s) self.__strata = s end
function FrameMethods:GetFrameStrata()
    if self.__strata then return self.__strata end
    return self.__parent and self.__parent.GetFrameStrata and self.__parent:GetFrameStrata() or "MEDIUM"
end
-- Brought to the front of its strata: above every other frame's level.
stub.topLevel = 100
function FrameMethods:Raise() stub.topLevel = stub.topLevel + 10; self.__level = stub.topLevel; self.__raised = (self.__raised or 0) + 1 end
function FrameMethods:SetToplevel(t) self.__toplevel = t end
-- Over everything, unless a test says otherwise (__mouseOver = false).
function FrameMethods:IsMouseOver() return self.__mouseOver ~= false end
function FrameMethods:SetAlpha(a) self.__alpha = a end
function FrameMethods:GetAlpha() return self.__alpha or 1 end
function FrameMethods:SetScrollChild(child) self.__scrollChild = child end
function FrameMethods:GetScrollChild() return self.__scrollChild end
function FrameMethods:SetVerticalScroll(v) self.__scroll = v end
function FrameMethods:GetVerticalScroll() return self.__scroll or 0 end
function FrameMethods:RegisterForClicks(...) self.__clicks = { ... } end
function FrameMethods:SetHighlightTexture() end
function FrameMethods:SetMotionScriptsWhileDisabled() end
function FrameMethods:SetNormalTexture(t) self.__normal = t end
function FrameMethods:SetPushedTexture(t) self.__pushed = t end
-- Like the game's, SetCheckedTexture takes only the texture (no blend
-- mode, unlike SetHighlightTexture); GetCheckedTexture returns it.
function FrameMethods:SetCheckedTexture(asset)
    self.__checkedTexture = self.__checkedTexture or self:CreateTexture()
    self.__checkedTexture:SetTexture(asset)
end
function FrameMethods:GetCheckedTexture() return self.__checkedTexture end
function FrameMethods:SetChecked(c) self.__checked = not not c end
function FrameMethods:GetChecked() return self.__checked end
function FrameMethods:GetTextWidth() return #(self.__text or "") * 6 end
function DynamicResizeButton_Resize(button) button:SetWidth(button:GetTextWidth() + 40) end
function FrameMethods:LockHighlight() self.__lit = true end
function FrameMethods:UnlockHighlight() self.__lit = false end
function FrameMethods:SetAttribute(k, v) self.__attrs = self.__attrs or {}; self.__attrs[k] = v end
function FrameMethods:GetAttribute(k) return self.__attrs and self.__attrs[k] end
function stub.Drag(f, left, top)
    stub.dragTo = { left, top }
    f.__scripts.OnDragStart(f)
    f.__scripts.OnDragStop(f)
    stub.dragTo = nil
end
function FrameMethods:Click(...)
    if not self:IsEnabled() then return end
    if self.__scripts.PreClick then self.__scripts.PreClick(self, ...) end
    if self.__scripts.OnClick then self.__scripts.OnClick(self, ...) end
    if self.__scripts.PostClick then self.__scripts.PostClick(self, ...) end
end
function FrameMethods:SetFrameLevel(l) self.__level = l end
function FrameMethods:GetFrameLevel() return self.__level or 1 end
function FrameMethods:CreateTexture()
    local t = setmetatable({ __shown = true, __parent = self, __text = "" }, FontMethods)
    t.SetColorTexture = function(tex, ...) tex.__color = { ... } end
    t.SetHeight = function(tex, h) tex.__h = h end
    t.SetSize = function(tex, w, h) tex.__w, tex.__h = w, h end
    t.GetHeight = function(tex) return tex.__h or 0 end
    t.SetTexture = function(tex, path) tex.__texture = path end
    t.SetBlendMode = function(tex, mode) tex.__blend = mode end
    t.SetSnapToPixelGrid = function(tex, snap) tex.__snap = snap end
    t.SetTexelSnappingBias = function(tex, bias) tex.__texelBias = bias end
    t.SetVertexColor = function(tex, ...) tex.__vertexColor = { ... } end
    t.SetTexCoord = function(tex, ...) tex.__texCoord = { ... } end
    t.SetAtlas = function(tex, atlas) tex.__atlas = atlas end
    t.SetAlpha = function(tex, a) tex.__alpha = a end
    return t
end
-- Lines (CreateLine): a texture with two end points.
function FrameMethods:CreateLine()
    local l = self:CreateTexture()
    l.SetThickness = function(line, t) line.__thickness = t end
    l.SetSnapToPixelGrid = function(line, snap) line.__snap = snap end
    l.SetTexelSnappingBias = function(line, bias) line.__snapBias = bias end
    l.SetStartPoint = function(line, ...) line.__start = { ... } end
    l.SetEndPoint = function(line, ...) line.__end = { ... } end
    return l
end
function FrameMethods:CreateFontString()
    return setmetatable({ __shown = true, __parent = self, __text = "" }, FontMethods)
end

function FontMethods:SetText(t) self.__text = t or "" end
function FontMethods:GetText() return self.__text end
function FontMethods:SetJustifyH() end
function FontMethods:SetFontObject() end
-- The small fonts the addon uses are 10 point.
function FontMethods:GetFont() return "Fonts\\FRIZQT__.TTF", 10, "" end
function FontMethods:SetTextColor(r, g, b) self.__color = { r, g, b } end
function FontMethods:SetWordWrap() end
function FontMethods:SetAllPoints(target) self.__point = { "ALL", target } end
function FontMethods:SetDesaturated(d) self.__desaturated = d end
function FontMethods:SetWidth(w) self.__w = w end
function FontMethods:GetWidth() return self.__w or 0 end
function FontMethods:GetLeft() return self.__left or 20 end
function FontMethods:GetRight() return self:GetLeft() + self:GetWidth() end
-- Roughly 5 per character, color codes left out; an inline texture is as
-- wide as it's drawn (|Tpath:height:width|t; 0 means the font's height, 12).
local function TextureWidth(spec)
    local height, width = spec:match("^[^:]*:?(%d*):?(%d*)")
    height, width = tonumber(height) or 0, tonumber(width) or 0
    if width == 0 then width = height end
    return width == 0 and 12 or width
end
function stub.TextWidth(text)
    local textures = 0
    local plain = (text or ""):gsub("|c%x%x%x%x%x%x%x%x", ""):gsub("|r", ""):gsub("|T(.-)|t", function(spec)
        textures = textures + TextureWidth(spec)
        return ""
    end)
    return #plain * 5 + textures
end
function FontMethods:GetStringWidth() return stub.TextWidth(self.__text) end
function FontMethods:GetUnboundedStringWidth() return stub.TextWidth(self.__text) end
function FontMethods:GetStringHeight() return 12 end
function FontMethods:ClearAllPoints() self.__point = nil; self.__points = nil end
function FontMethods:SetShown(s) self.__shown = not not s end
-- __point is the last point set; __points every point by name.
function FontMethods:SetPoint(point, ...)
    self.__point = { point, ... }
    self.__points = self.__points or {}
    self.__points[point] = { point, ... }
end
function FontMethods:Show() self.__shown = true end
function FontMethods:Hide() self.__shown = false end
function FontMethods:IsShown() return self.__shown end
function FontMethods:IsVisible() return self.__shown and self.__parent:IsVisible() end

function stub.Fire(event, ...)
    for _, f in ipairs(eventFrames) do
        if f.__events[event] and f.__scripts.OnEvent then f.__scripts.OnEvent(f, event, ...) end
    end
end

-- Timers run in time order as time advances. RunTimers advances one second.
stub.now = 0
function stub.Advance(seconds)
    local target = stub.now + seconds
    while true do
        local best, bestIndex
        for i, t in ipairs(stub.timers) do
            if t.at <= target and (best == nil or t.at < best.at) then best, bestIndex = t, i end
        end
        if best == nil then break end
        table.remove(stub.timers, bestIndex)
        stub.now = best.at
        best.fn()
    end
    stub.now = target
end
function stub.RunTimers() stub.Advance(1) end

-- Tooltip -------------------------------------------------------------------
GameTooltip = { lines = {}, shown = false }
function GameTooltip:SetOwner(owner, anchor) self.owner = owner; self.anchor = anchor; self.point = nil; self.lines = {} end
function GameTooltip:ClearAllPoints() self.point = nil end
stub.cursorX = 0
function GetCursorPosition() return stub.cursorX, stub.cursorY or 0 end
function GameTooltip:SetPoint(...) self.point = { ... } end
function GameTooltip:SetText(t) self.lines = { { left = t } } end
function GameTooltip:AddLine(t) self.lines[#self.lines + 1] = { left = t } end
function GameTooltip:AddDoubleLine(l, r) self.lines[#self.lines + 1] = { left = l, right = r } end
function GameTooltip:Show() self.shown = true end
function GameTooltip:Hide() self.shown = false; self.owner = nil end
function GameTooltip:IsOwned(f) return self.shown and self.owner == f end

-- Globals -------------------------------------------------------------------
function hooksecurefunc(tbl, name, hook)
    if type(tbl) == "string" then tbl, name, hook = _G, tbl, name end
    local orig = tbl[name]
    tbl[name] = function(...)
        local r = { orig(...) }
        hook(...)
        return unpack(r)
    end
end

function geterrorhandler()
    return function(msg) stub.errors[#stub.errors + 1] = tostring(msg) end
end

-- Secret values: Forever hands some event text over as one (a system chat
-- line in a PvP match, an encounter or a dungeon), which addon code can't
-- read, compare, index or print. stub.Secret() is a stand-in that errors on
-- everything plain Lua lets it catch (:match, tostring, string.format, ..,
-- #, <); comparing it with == can't be made to error here, as it does in
-- game, so the tests check the addon asked first. canaccessvalue and
-- issecretvalue are the game's tests for one.
local secretMeta = {}
local function Refuse() error("attempt to use a secret string value", 2) end
for _, key in ipairs({ "__index", "__newindex", "__tostring", "__concat", "__len", "__lt", "__le", "__call" }) do
    secretMeta[key] = Refuse
end
function stub.Secret() return setmetatable({}, secretMeta) end
function canaccessvalue(value) return getmetatable(value) ~= secretMeta end
function issecretvalue(value) return getmetatable(value) == secretMeta end

C_AddOns = { GetAddOnMetadata = function(addon, key) return stub.metadata[addon] and stub.metadata[addon][key] end }
-- Atlases the client has (C_Texture.GetAtlasInfo).
stub.atlases = { ["auctionhouse-icon-favorite"] = { width = 13, height = 12 } }
C_Texture = { GetAtlasInfo = function(atlas) return stub.atlases[atlas] end }
-- Sizes in whole screen pixels: here just recorded (__pixelHeight) and set
-- as given, the stub having no screen.
PixelUtil = {
    SetHeight = function(region, height, minPixels)
        region.__pixelHeight = { height, minPixels }
        region:SetHeight(height)
    end,
}
C_Timer = { After = function(seconds, fn) stub.timers[#stub.timers + 1] = { at = stub.now + seconds, fn = fn } end }
SlashCmdList = {}
stub.money = 1000000
function GetMoney() return stub.money end
stub.playerName, stub.realm = "Tester", "Stubrealm"
-- On Forever both of these give the character's surname after the name
-- (stub.surname), not the realm.
function UnitName(unit) if unit == "player" then return stub.playerName, stub.surname end end
-- Level 1 unless a test says (turn-ins need 52 or 60), Alliance unless it says.
function UnitLevel(unit) if unit == "player" then return stub.level or 1 end end
function UnitFactionGroup(unit) if unit == "player" then return stub.faction or "Alliance" end end
function GetRealmName() return stub.realm end
function UnitFullName(unit) if unit == "player" then return stub.playerName, stub.surname end end
function GetTime() return stub.now end
function time() return 1700000000 end
date = os.date
stub.inCombat = false
function InCombatLockdown() return stub.inCombat end
function IsShiftKeyDown() return stub.shift end
function IsControlKeyDown() return stub.ctrl end
-- Chat output, kept for tests.
stub.printed = {}
local rawPrint = print
function print(...)
    local parts = {}
    for i = 1, select("#", ...) do parts[i] = tostring((select(i, ...))) end
    stub.printed[#stub.printed + 1] = table.concat(parts, " ")
    rawPrint(...)
end
function GetCVarBool() return false end
-- Cast times (ms) by spell ID, for the recipes a test gives one.
stub.castTimes = {}
C_Spell = { GetSpellName = function(id)
    return ({ [2575] = "Mining", [2656] = "Smelting", [7620] = "Fishing", [7731] = "Fishing", [1278067] = "Bait and Tackle" })[id]
end, GetSpellInfo = function(id)
    return { name = "spell " .. id, spellID = id, castTime = stub.castTimes[id] or 0 }
end }
stub.casting = nil
function UnitCastingInfo(unit) if unit == "player" then return stub.casting end end
function ButtonFrameTemplate_HidePortrait() end
function ButtonFrameTemplate_HideButtonBar() end
ERR_ITEM_NOT_FOUND, ERR_NOT_ENOUGH_MONEY = "Item not found.", "You don't have enough money."
ERR_AUCTION_DATABASE_ERROR = "Internal auction error"
ERR_AUCTION_BID_PLACED, ERR_AUCTION_WON_S = "Bid accepted.", "You won an auction for %s"
Enum = { AuctionHouseNotification = { AuctionWon = 4 }, CraftingReagentType = { Basic = 0, Optional = 1 }, TradeskillRelativeDifficulty = { Optimal = 0, Medium = 1, Easy = 2, Trivial = 3 }, PlayerInteractionType = { Auctioneer = 21, Merchant = 5 } }

local function Color(code, r, g, b)
    return { r = r, g = g, b = b, WrapTextInColorCode = function(_, t) return "|cff" .. code .. t .. "|r" end }
end
WHITE_FONT_COLOR, RED_FONT_COLOR = Color("ffffff", 1, 1, 1), Color("ff2020", 1, 0.125, 0.125)
GRAY_FONT_COLOR, GREEN_FONT_COLOR = Color("808080", 0.5, 0.5, 0.5), Color("20ff20", 0.125, 1, 0.125)
NORMAL_FONT_COLOR = Color("ffd100", 1, 0.82, 0)
function CreateColor(r, g, b)
    return Color(string.format("%02x%02x%02x", math.floor(r * 255 + 0.5), math.floor(g * 255 + 0.5), math.floor(b * 255 + 0.5)), r, g, b)
end
HIGHLIGHT_FONT_COLOR = Color("ffffff", 1, 1, 1)

function GetMoneyString(copper)
    assert(copper == math.floor(copper), "GetMoneyString needs whole copper, got " .. tostring(copper))
    local g, s, c = math.floor(copper / 10000), math.floor(copper / 100) % 100, copper % 100
    local parts = {}
    if g > 0 then parts[#parts + 1] = g .. "g" end
    if s > 0 then parts[#parts + 1] = s .. "s" end
    if c > 0 or #parts == 0 then parts[#parts + 1] = c .. "c" end
    return table.concat(parts, " ")
end

-- Inventory: bags, bank and the mailbox (which GetItemCount doesn't see).
stub.bags, stub.bank, stub.mail = {}, {}, {}

local function ToLink(x) return type(x) == "number" and ("item:" .. x) or x end
local function ToID(x) return type(x) == "number" and x or tonumber(tostring(x):match("item:(%d+)")) end
stub.ToID = ToID

C_Item = {
    GetItemInfo = function(x)
        local link = ToLink(x)
        local item = stub.items[link]
        if item == nil or not item.cached then return nil end
        return item.name or link, link, 2, 20, 0, "Armor", "Mail", 1, "INVTYPE_CHEST", 0, item.sellPrice or 0, 4, 3, item.bind or 0
    end,
    GetItemCount = function(id, includeBank, _, includeReagentBank)
        local n = stub.bags[id] or 0
        if includeBank then n = n + (stub.bank[id] or 0) end
        return n
    end,
    GetItemInfoInstant = function(x)
        local id = ToID(x)
        return id, "Armor", "Mail", "INVTYPE_CHEST", "icon" .. id
    end,
}

local function ItemObject(link)
    return {
        ContinueOnItemLoad = function(_, fn)
            local item = stub.items[link]
            if item and item.cached then fn() return end
            stub.loadCallbacks[link] = stub.loadCallbacks[link] or {}
            table.insert(stub.loadCallbacks[link], fn)
        end,
    }
end
Item = {
    CreateFromItemLink = function(_, link) return ItemObject(link) end,
    CreateFromItemID = function(_, id) return ItemObject(ToLink(id)) end,
}

function stub.LoadItem(link)
    stub.items[link].cached = true
    local fns = stub.loadCallbacks[link] or {}
    stub.loadCallbacks[link] = nil
    for _, fn in ipairs(fns) do fn() end
end

-- Professions window ---------------------------------------------------------
-- recipe = { recipeID, itemLink (nil = no item output), isEnchant, quantityMin,
--            learned (default true),
--            reagents = { { itemID, quantity, optional, options = { more itemIDs } }, ... } }
local function Schematic(r)
    local slots = {}
    for _, reagent in ipairs(r.reagents) do
        local options = { { itemID = reagent.itemID } }
        for _, id in ipairs(reagent.options or {}) do options[#options + 1] = { itemID = id } end
        slots[#slots + 1] = {
            reagentType = reagent.optional and Enum.CraftingReagentType.Optional or Enum.CraftingReagentType.Basic,
            quantityRequired = reagent.quantity,
            reagents = options,
        }
    end
    return {
        recipeID = r.recipeID,
        outputItemID = r.itemLink and ToID(r.itemLink),
        quantityMin = r.quantityMin, quantityMax = r.quantityMin,
        reagentSlotSchematics = slots,
    }
end

local function FindRecipe(recipeID)
    if stub.recipe and stub.recipe.recipeID == recipeID then return stub.recipe end
    return stub.recipes[recipeID]
end

stub.tradeSkill = { ready = true, linked = false, guild = false, npc = false, changing = false }
-- Crafting stations: stub.requirements[recipeID] = { { name, met }, ... }.
stub.requirements = {}
C_TradeSkillUI = {
    GetRecipeRequirements = function(recipeID) return stub.requirements[recipeID] or {} end,
    GetRecipeSchematic = function(recipeID)
        local r = FindRecipe(recipeID)
        return r and Schematic(r)
    end,
    GetRecipeOutputItemData = function(recipeID)
        local r = FindRecipe(recipeID)
        return { hyperlink = r and r.itemLink }
    end,
    GetRecipeInfo = function(recipeID)
        local r = FindRecipe(recipeID)
        if r == nil then return nil end
        -- Forever reports 0 here even with the materials in your bags.
        local available = 0
        return { recipeID = recipeID, learned = r.learned ~= false, isEnchantingRecipe = r.isEnchant or false, numAvailable = available,
                 relativeDifficulty = r.difficulty }
    end,
    CraftRecipe = function(recipeID, count)
        stub.crafted = stub.crafted or {}
        stub.crafted[#stub.crafted + 1] = { recipeID, count }
    end,
    GetAllRecipeIDs = function()
        local ids = {}
        for id in pairs(stub.recipes) do ids[#ids + 1] = id end
        table.sort(ids)
        return ids
    end,
    GetFilteredRecipeIDs = function()
        return stub.filteredRecipeIDs or C_TradeSkillUI.GetAllRecipeIDs()
    end,
    GetBaseProfessionInfo = function() return stub.profession end,
    IsTradeSkillReady = function() return stub.tradeSkill.ready end,
    IsDataSourceChanging = function() return stub.tradeSkill.changing end,
    IsTradeSkillLinked = function() return stub.tradeSkill.linked end,
    IsTradeSkillGuild = function() return stub.tradeSkill.guild end,
    IsNPCCrafting = function() return stub.tradeSkill.npc end,
}

C_TradeSkillUI.CloseTradeSkill = function() stub.CloseProfession() end

-- The character's professions, by the game's slots (1 and 2 the main ones,
-- 4 Fishing, 5 Cooking): { name, skillLine }.
stub.playerProfessions = {}
function GetProfessions()
    local p = stub.playerProfessions
    return p[1] and 1, p[2] and 2, p[3] and 3, p[4] and 4, p[5] and 5
end
function GetProfessionInfo(index)
    local p = stub.playerProfessions[index]
    return p.name, "icon", 1, 300, 0, 0, p.skillLine
end

-- Opens a profession window with these recipes and lets the addon save them.
function stub.OpenProfession(id, name, recipes)
    stub.profession = { professionID = id, professionName = name }
    stub.recipes = {}
    for _, r in ipairs(recipes) do stub.recipes[r.recipeID] = r end
    if ProfessionsFrame then ProfessionsFrame:Show() end
    stub.Fire("TRADE_SKILL_SHOW")
    stub.Fire("TRADE_SKILL_LIST_UPDATE")
    stub.RunTimers()
end

local transaction = {
    CreateCraftingReagentInfoTbl = function() return {} end,
    GetAllocationItemGUID = function() return nil end,
}

ProfessionsFrame = CreateFrame("Frame", "ProfessionsFrame")
-- Closing the window: the game still reports the last profession afterwards.
function stub.CloseProfession()
    ProfessionsFrame:Hide()
    stub.Fire("TRADE_SKILL_CLOSE")
end
ProfessionsFrame.CloseButton = CreateFrame("Button", nil, ProfessionsFrame)
ProfessionsFrame.CraftingPage = { SchematicForm = CreateFrame("Frame", nil, ProfessionsFrame) }
function ProfessionsFrame.CraftingPage:SelectRecipe(info) stub.selectedRecipe = info.recipeID end
ProfessionsFrame.recipesTabID, stub.professionsTab = 1, 1
function ProfessionsFrame:GetTab() return stub.professionsTab end
function ProfessionsFrame:SetTab(id) stub.professionsTab = id end
local form = ProfessionsFrame.CraftingPage.SchematicForm
function form:GetRecipeInfo()
    local r = stub.recipe
    if r == nil then return nil end
    return { recipeID = r.recipeID, name = r.name, isEnchantingRecipe = r.isEnchant or false }
end
function form:GetCurrentRecipeLevel() return nil end
function form:GetTransaction() return transaction end

-- Auctionator ------------------------------------------------------------------
stub.auctionPrices = {}  -- itemID -> copper
stub.vendorPrices = {}   -- itemID -> copper (what a vendor sells it for)
stub.craftCostOverride = nil

Auctionator = { API = { v1 = {} }, CraftingInfo = {}, Constants = { AfterAHCut = 0.95 } }
function verify(callerID)
    if type(callerID) ~= "string" or callerID == "" then error("Invalid callerID. Use the name of your add-on.") end
end
function Auctionator.API.v1.GetAuctionPriceByItemID(callerID, itemID) verify(callerID) return stub.auctionPrices[itemID] end
function Auctionator.API.v1.GetAuctionPriceByItemLink(callerID, link) verify(callerID) return stub.auctionPrices[ToID(link)] end
function Auctionator.API.v1.MultiSearchAdvanced(callerID, terms) verify(callerID) stub.searched = terms end
function Auctionator.API.v1.GetVendorPriceByItemID(callerID, itemID) verify(callerID) return stub.vendorPrices[itemID] end

function Auctionator.CraftingInfo.CalculateCraftCost(recipeSchematic)
    if stub.craftCostOverride then return stub.craftCostOverride end
    local total = 0
    for _, slot in ipairs(recipeSchematic.reagentSlotSchematics) do
        if slot.reagentType == Enum.CraftingReagentType.Basic then
            local id = slot.reagents[1].itemID
            local price = stub.vendorPrices[id] or stub.auctionPrices[id] or 0
            total = total + price * slot.quantityRequired
        end
    end
    return total
end

-- Like Auctionator's: creates the frame under the schematic form once, on
-- TRADE_SKILL_SHOW. Its UpdateTotal rewrites its own text.
function Auctionator.CraftingInfo.InitializeProfessionsFrame()
    if _G.AuctionatorCraftingInfoProfessionsFrame then return end
    local f = CreateFrame("Frame", "AuctionatorCraftingInfoProfessionsFrame", form)
    f.Total = f:CreateFontString()
    function f:UpdateTotal()
        self.Total:SetText("To Craft: x\nProfit: y")
    end
    stub.auctionatorFrame = f
end

local auctionatorEvents = CreateFrame("Frame")
auctionatorEvents:RegisterEvent("TRADE_SKILL_SHOW")
auctionatorEvents:SetScript("OnEvent", function()
    local init = Auctionator.CraftingInfo.InitializeProfessionsFrame
    if init then init() end
end)

-- Selecting a recipe: Blizzard's Init runs, Auctionator refreshes if visible.
function stub.SetRecipe(r)
    stub.recipe = r
    local f = _G.AuctionatorCraftingInfoProfessionsFrame
    if f then
        f:SetShown(r ~= nil)
        if f:IsVisible() then f:UpdateTotal() end
    end
end

-- Queues crafts of the recipe shown (stub.recipe) straight onto the order,
-- along its cheapest route or exact, as Best Crafts' + does for a recipe.
-- (The tests queued with the professions window's Queue button until it was
-- removed; this queues the same way.)
function stub.Queue(crafts, exact)
    local r = stub.recipe
    local itemID = tonumber(r.itemLink:match("item:(%d+)"))
    local schematic = C_TradeSkillUI.GetRecipeSchematic(r.recipeID, false)
    VendorProfit.Order.AddRecipe({
        itemID = itemID, recipeID = r.recipeID,
        profession = stub.profession and stub.profession.professionName,
        count = math.max(r.quantityMin or 1, 1),
        reagents = VendorProfit.Recipes.ReagentsFromSchematic(schematic),
        sellPrice = select(11, C_Item.GetItemInfo(itemID)),
        exact = exact,
    }, crafts)
end

-- Auction house --------------------------------------------------------------
-- ah.listings[itemID] = { { unitPrice, quantity, own }, ... } for stackable items;
-- ah.nonCommodity[itemID] = true for items that don't stack, sold as single
-- auctions: ah.auctions[itemID] = { { auctionID, buyout (nil: bid only),
-- quantity, own }, ... }.
stub.ah = {
    listings = {}, nonCommodity = {}, auctions = {}, bids = {}, ready = true, pageSize = 100, loaded = {},
    goneNext = false,     -- next PlaceBid: someone else bought it first
    bidError = nil,       -- next PlaceBid fails with this error message
    noBidReply = false,
    searches = {}, starts = {}, confirms = {}, cancels = 0,
    dropSearches = 0,     -- ignore this many searches (no reply)
    emptyReplies = 0,     -- answer this many searches with "no results loaded"
    failNext = false,     -- next confirm fails
    toMail = false,       -- purchases go to the mailbox instead of the bags
    noPurchaseReply = false,
    quotePriceChange = 0, -- added to every quote's total
}
local ah = stub.ah
UIParent = UIParent or CreateFrame("Frame", "UIParent")
-- The minimap: 140 across, centered at (1000, 700) on the screen.
Minimap = CreateFrame("Frame", "Minimap", UIParent)
Minimap:SetSize(140, 140)
Minimap.__centerX, Minimap.__centerY = 1000, 700
AuctionHouseFrame = CreateFrame("Frame", "AuctionHouseFrame")
AuctionHouseFrame:Hide()

local function Later(fn) C_Timer.After(0.1, fn) end
local function Rows(id) return ah.listings[id] or {} end
local function Auctions(id) return ah.auctions[id] or {} end
local function WalkListings(id, quantity)
    local total, got = 0, 0
    for _, row in ipairs(Rows(id)) do
        local buyable = row.quantity - (row.own or 0)
        local take = math.min(buyable, quantity - got)
        if take > 0 then total = total + take * row.unitPrice; got = got + take end
        if got >= quantity then break end
    end
    return total, got
end

C_AuctionHouse = {
    MakeItemKey = function(id) return { itemID = id } end,
    IsThrottledMessageSystemReady = function() return ah.ready end,
    SendSearchQuery = function(itemKey)
        local id = itemKey.itemID
        ah.searches[#ah.searches + 1] = id
        ah.lastSearch = id
        if ah.dropSearches > 0 then ah.dropSearches = ah.dropSearches - 1 return end
        ah.loaded[id] = math.min(ah.pageSize, ah.nonCommodity[id] and #Auctions(id) or #Rows(id))
        local empty = false
        if ah.emptyReplies > 0 then ah.emptyReplies = ah.emptyReplies - 1; empty = true end
        Later(function()
            ah.forceEmpty = empty
            if ah.nonCommodity[id] then
                stub.Fire("ITEM_SEARCH_RESULTS_UPDATED", { itemID = id })
            else
                stub.Fire("COMMODITY_SEARCH_RESULTS_UPDATED", id)
            end
            ah.forceEmpty = false
        end)
    end,
    HasSearchResults = function() return true end,
    HasFullCommoditySearchResults = function(id) return not ah.forceEmpty and (ah.loaded[id] or 0) >= #Rows(id) end,
    GetNumCommoditySearchResults = function(id) if ah.forceEmpty then return 0 end return ah.loaded[id] or 0 end,
    GetCommoditySearchResultInfo = function(id, i)
        local row = Rows(id)[i]
        return row and { unitPrice = row.unitPrice, quantity = row.quantity, numOwnerItems = row.own or 0, containsOwnerItem = (row.own or 0) > 0 }
    end,
    RequestMoreCommoditySearchResults = function(id)
        ah.moreRequests = (ah.moreRequests or 0) + 1
        ah.loaded[id] = math.min((ah.loaded[id] or 0) + ah.pageSize, #Rows(id))
        Later(function() stub.Fire("COMMODITY_SEARCH_RESULTS_ADDED", id) end)
    end,
    HasFullItemSearchResults = function(key) return not ah.forceEmpty and (ah.loaded[key.itemID] or 0) >= #Auctions(key.itemID) end,
    GetNumItemSearchResults = function(key) if ah.forceEmpty then return 0 end return ah.loaded[key.itemID] or 0 end,
    GetItemSearchResultInfo = function(key, i)
        local a = Auctions(key.itemID)[i]
        return a and { itemKey = key, auctionID = a.auctionID, buyoutAmount = a.buyout, bidAmount = a.bid,
            quantity = a.quantity or 1, containsOwnerItem = a.own or false, containsAccountItem = false }
    end,
    RequestMoreItemSearchResults = function(key)
        ah.moreRequests = (ah.moreRequests or 0) + 1
        ah.loaded[key.itemID] = math.min((ah.loaded[key.itemID] or 0) + ah.pageSize, #Auctions(key.itemID))
        Later(function() stub.Fire("ITEM_SEARCH_RESULTS_ADDED", key) end)
    end,
    -- Buying a single auction at its buyout: "won", or an error message.
    -- Like the game, only an auction of the item searched last can be
    -- bought; any other is "not found".
    PlaceBid = function(auctionID, amount)
        ah.bids[#ah.bids + 1] = { auctionID, amount }
        if ah.noBidReply then return end
        Later(function()
            local foundIn, foundAt
            for id, list in pairs(ah.auctions) do
                for i, a in ipairs(list) do
                    if a.auctionID == auctionID then foundIn, foundAt = id, i end
                end
            end
            if foundIn ~= nil and foundIn ~= ah.lastSearch then
                stub.Fire("UI_ERROR_MESSAGE", 0, ERR_ITEM_NOT_FOUND)
                return
            end
            if ah.goneNext or foundIn == nil then
                ah.goneNext = false
                if foundIn then table.remove(ah.auctions[foundIn], foundAt) end
                stub.Fire("UI_ERROR_MESSAGE", 0, ERR_ITEM_NOT_FOUND)
                return
            end
            if ah.bidError then
                local text = ah.bidError
                ah.bidError = nil
                stub.Fire("UI_ERROR_MESSAGE", 0, text)
                return
            end
            -- A row is quantity auctions of one item each: a bid buys one,
            -- and the rest stay up under the same ID.
            local a = ah.auctions[foundIn][foundAt]
            a.quantity = (a.quantity or 1) - 1
            if a.quantity <= 0 then table.remove(ah.auctions[foundIn], foundAt) end
            -- ah.wonBy "canceled": the game takes the one bought off and
            -- says only that (AUCTION_CANCELED); the rest of the row get a
            -- new ID, sent with the results update.
            if ah.wonBy == "canceled" then
                stub.Fire("AUCTION_CANCELED", auctionID)
                if a.quantity > 0 then
                    a.auctionID = auctionID + 1000
                    stub.Fire("ITEM_SEARCH_RESULTS_UPDATED", { itemID = foundIn }, a.auctionID)
                end
            end
            stub.money = stub.money - amount
            local where = ah.toMail and stub.mail or stub.bags
            where[foundIn] = (where[foundIn] or 0) + 1
            -- How the game says it's bought (ah.wonBy): the "auction won"
            -- notice (default), the purchase-completed event, the bids list,
            -- a chat line, or (later, ah.wonLate seconds on) any of those.
            local function Say()
                local by = ah.wonBy or "notice"
                if by == "notice" then
                    stub.Fire("AUCTION_HOUSE_SHOW_NOTIFICATION", Enum.AuctionHouseNotification.AuctionWon)
                elseif by == "formatted" then
                    stub.Fire("AUCTION_HOUSE_SHOW_FORMATTED_NOTIFICATION", Enum.AuctionHouseNotification.AuctionWon, "Item")
                elseif by == "completed" then
                    stub.Fire("AUCTION_HOUSE_PURCHASE_COMPLETED", auctionID)
                elseif by == "bids" then
                    stub.Fire("BIDS_UPDATED")
                elseif by == "chat" then
                    stub.Fire("CHAT_MSG_SYSTEM", ERR_AUCTION_WON_S:format("Tin Bar"))
                elseif by == "accepted" then
                    stub.Fire("CHAT_MSG_SYSTEM", ERR_AUCTION_BID_PLACED)
                end
                -- "canceled": said above, and nothing else.
            end
            if ah.wonLate then C_Timer.After(ah.wonLate, Say) else Say() end
            if not ah.toMail then stub.Fire("BAG_UPDATE_DELAYED") end
        end)
    end,
    StartCommoditiesPurchase = function(id, quantity)
        ah.starts[#ah.starts + 1] = { id, quantity }
        if (ah.dropQuotes or 0) > 0 then ah.dropQuotes = ah.dropQuotes - 1 return end
        if ah.noQuoteReply then return end
        Later(function()
            local total, got = WalkListings(id, quantity)
            if got < quantity then
                stub.Fire("COMMODITY_PRICE_UNAVAILABLE")
            else
                total = total + ah.quotePriceChange
                stub.Fire("COMMODITY_PRICE_UPDATED", math.ceil(total / quantity), total)
            end
        end)
    end,
    CancelCommoditiesPurchase = function() ah.cancels = ah.cancels + 1 end,
    ConfirmCommoditiesPurchase = function(id, quantity)
        ah.confirms[#ah.confirms + 1] = { id, quantity }
        if ah.noPurchaseReply then return end
        Later(function()
            -- ah.failNext: fails; a string is the game's reason, said first
            -- as an error message.
            if ah.failNext then
                if type(ah.failNext) == "string" then stub.Fire("UI_ERROR_MESSAGE", 0, ah.failNext) end
                ah.failNext = false
                stub.Fire("COMMODITY_PURCHASE_FAILED")
                return
            end
            local total = WalkListings(id, quantity)
            -- remove bought listings
            local left = quantity
            for _, row in ipairs(Rows(id)) do
                local take = math.min(row.quantity - (row.own or 0), left)
                row.quantity = row.quantity - take; left = left - take
            end
            stub.money = stub.money - total
            local where = ah.toMail and stub.mail or stub.bags
            where[id] = (where[id] or 0) + quantity
            stub.Fire("COMMODITY_PURCHASE_SUCCEEDED")
            if not ah.toMail then stub.Fire("BAG_UPDATE_DELAYED") end
        end)
    end,
}

function stub.OpenAH()
    AuctionHouseFrame:Show()
    stub.Fire("PLAYER_INTERACTION_MANAGER_FRAME_SHOW", 21)
    stub.Fire("AUCTION_HOUSE_SHOW")
end
function stub.CloseAH()
    AuctionHouseFrame:Hide()
    stub.Fire("PLAYER_INTERACTION_MANAGER_FRAME_HIDE", 21)
    stub.Fire("AUCTION_HOUSE_CLOSED")
end


-- Bank -----------------------------------------------------------------------
-- Containers hold slots: stub.containers[bag][slot] = { itemID, count, locked }.
-- Bags 0-4 (16 slots each), the reagent bag 5, bank tabs 6-11 (20 slots each).
-- Moving between them keeps stub.bags / stub.bank (what GetItemCount sees) in step.
NUM_BAG_SLOTS = 4
Constants = { InventoryConstants = { NumReagentBagSlots = 1, NumCharacterBankSlots = 6 } }
BANK_CONTAINER, REAGENTBANK_CONTAINER = -1, -3
stub.containers = {}
local function SlotsIn(bag)
    if bag >= 0 and bag <= 4 then return 16 end
    if bag >= 6 and bag <= 11 then return 20 end
    return 0
end
local function IsBankBag(bag) return bag >= 6 and bag <= 11 end
local function Slot(bag, slot) return stub.containers[bag] and stub.containers[bag][slot] end
local function SetSlot(bag, slot, v) stub.containers[bag] = stub.containers[bag] or {}; stub.containers[bag][slot] = v end

-- Puts count of an item into a bank tab slot (and counts it as in the bank).
function stub.PutInBank(bag, slot, itemID, count)
    SetSlot(bag, slot, { itemID = itemID, count = count })
    stub.bank[itemID] = (stub.bank[itemID] or 0) + count
end
-- Puts count of an item into a bag slot (and counts it as in the bags).
-- bound: soulbound (can't be auctioned).
function stub.PutInBags(bag, slot, itemID, count, bound)
    SetSlot(bag, slot, { itemID = itemID, count = count, bound = bound })
    stub.bags[itemID] = (stub.bags[itemID] or 0) + count
end
-- Posting: stub.ah.posts = { { kind, bag, slot, itemID, duration, quantity,
-- price } }. Unless ah.noPostReply, the items leave the bags a moment later
-- (BAG_UPDATE_DELAYED, then AUCTION_HOUSE_AUCTION_CREATED); ah.postError
-- fails the next post with that message instead. With ah.postStep, they
-- leave one at a time, that many seconds apart, as a multisell does.
ItemLocation = {}
function ItemLocation:CreateFromBagAndSlot(bag, slot) return { bag = bag, slot = slot } end
function C_Item.GetItemID(location)
    local s = location and Slot(location.bag, location.slot)
    return s and s.itemID
end
-- The durations' names, as Forever's auction house shows them.
AUCTION_DURATION_ONE, AUCTION_DURATION_TWO, AUCTION_DURATION_THREE = "2 Hours", "8 Hours", "24 Hours"
stub.ah.posts = {}
local function Post(kind, location, duration, quantity, price)
    local s = Slot(location.bag, location.slot)
    stub.ah.posts[#stub.ah.posts + 1] = { kind = kind, bag = location.bag, slot = location.slot,
        itemID = s and s.itemID, duration = duration, quantity = quantity, price = price }
    if stub.ah.noPostReply then return end
    C_Timer.After(0.1, function()
        -- A soulbound item can't be auctioned: Forever says only this.
        if s and s.bound then
            stub.Fire("UI_ERROR_MESSAGE", 0, ERR_AUCTION_DATABASE_ERROR)
            return
        end
        if stub.ah.postError then
            local text = stub.ah.postError
            stub.ah.postError = nil
            stub.Fire("UI_ERROR_MESSAGE", 0, text)
            return
        end
        local id = s.itemID
        -- From the slot posted first, then any other copy that isn't bound,
        -- as the game does.
        local function Leave(n)
            local left = n
            local function Take(bag, slots, slot, v)
                if v.itemID == id and left > 0 and bag <= 5 and not v.bound then
                    local take = math.min(v.count, left)
                    v.count, left = v.count - take, left - take
                    if v.count <= 0 then slots[slot] = nil end
                end
            end
            local posted = stub.containers[location.bag]
            if posted and posted[location.slot] then
                Take(location.bag, posted, location.slot, posted[location.slot])
            end
            for bag, slots in pairs(stub.containers) do
                for slot, v in pairs(slots) do
                    Take(bag, slots, slot, v)
                end
            end
            stub.bags[id] = (stub.bags[id] or 0) - n
            stub.Fire("BAG_UPDATE_DELAYED")
            stub.Fire("AUCTION_HOUSE_AUCTION_CREATED", 1)
        end
        local step = stub.ah.postStep
        if step == nil then
            Leave(quantity)
            return
        end
        Leave(1)
        for i = 2, quantity do
            C_Timer.After((i - 1) * step, function() Leave(1) end)
        end
    end)
end
function C_AuctionHouse.PostCommodity(location, duration, quantity, unitPrice)
    Post("commodity", location, duration, quantity, unitPrice)
end
function C_AuctionHouse.PostItem(location, duration, quantity, bid, buyout)
    Post("item", location, duration, quantity, buyout)
end

-- Fills a bag slot with something else (to make bags full).
function stub.FillBags()
    for bag = 0, 4 do for slot = 1, 16 do
        if not Slot(bag, slot) then SetSlot(bag, slot, { itemID = 1, count = 1 }) end
    end end
end

local cursor
stub.splits = {}
C_Container = {
    GetContainerNumSlots = function(bag) return SlotsIn(bag) end,
    GetContainerItemInfo = function(bag, slot)
        local s = Slot(bag, slot)
        if s == nil or s.count <= 0 then return nil end
        return { itemID = s.itemID, stackCount = s.count, isLocked = s.locked or false, isBound = s.bound or false }
    end,
    GetContainerItemLink = function(bag, slot)
        local s = Slot(bag, slot)
        if s == nil or s.count <= 0 then return nil end
        return "item:" .. s.itemID
    end,
    SplitContainerItem = function(bag, slot, count)
        local s = Slot(bag, slot)
        stub.splits[#stub.splits + 1] = { bag, slot, count }
        if s and count <= s.count then cursor = { bag = bag, slot = slot, itemID = s.itemID, count = count } end
    end,
    -- At a merchant, using a bag item sells it, a moment later (the server
    -- answers). stub.sellLost: no answer.
    UseContainerItem = function(bag, slot, onSelf)
        local s = Slot(bag, slot)
        if onSelf or s == nil or not MerchantFrame:IsShown() or stub.sellLost then return end
        C_Timer.After(0, function()
            local item = stub.items["item:" .. s.itemID]
            if item == nil or (item.sellPrice or 0) <= 0 then return end
            SetSlot(bag, slot, nil)
            stub.SellItem(s.itemID, s.count)
        end)
    end,
    PickupContainerItem = function(bag, slot)
        if cursor and Slot(bag, slot) == nil then
            local from = Slot(cursor.bag, cursor.slot)
            from.count = from.count - cursor.count
            if from.count <= 0 then SetSlot(cursor.bag, cursor.slot, nil) end
            SetSlot(bag, slot, { itemID = cursor.itemID, count = cursor.count, locked = stub.lockMoves })
            if IsBankBag(cursor.bag) and not IsBankBag(bag) then
                stub.bank[cursor.itemID] = stub.bank[cursor.itemID] - cursor.count
                stub.bags[cursor.itemID] = (stub.bags[cursor.itemID] or 0) + cursor.count
            end
            cursor = nil
        end
    end,
}
function ClearCursor() cursor = nil end
function GetCursorInfo() return cursor and "item" or nil end

BankFrame = CreateFrame("Frame", "BankFrame")
BankFrame:Hide()
function stub.OpenBank() BankFrame:Show(); stub.Fire("BANKFRAME_OPENED") end
function stub.CloseBank() BankFrame:Hide(); stub.Fire("BANKFRAME_CLOSED") end

-- Mailbox: one mail per item in stub.mail, the item as its only attachment.
ATTACHMENTS_MAX_RECEIVE = 16
-- Then stub.invoiceMails: auction mails, { itemID, n, money, invoice =
-- { type, itemName, bid, consignment, count }, subject }, emptied by taking.
-- As in the game, taking is a request: the mail empties (and an empty one
-- goes, the next moving up) a moment later, then MAIL_INBOX_UPDATE fires.
-- With stub.mailLingers, as the game sometimes does, the update comes while
-- the emptied mail is still listed, and it goes a moment later with no
-- update of its own.
stub.invoiceMails = {}
local function Mails()
    local list = {}
    for id, n in pairs(stub.mail) do if n > 0 then list[#list + 1] = { id, n } end end
    table.sort(list, function(a, b) return a[1] < b[1] end)
    for _, mail in ipairs(stub.invoiceMails) do
        local attached = false
        for _, a in pairs(mail.attachments or {}) do attached = attached or a.n > 0 end
        if (mail.n or 0) > 0 or attached or (mail.money or 0) > 0 or mail.lingering then
            list[#list + 1] = { mail.itemID, mail.n or 0, mail = mail }
        end
    end
    return list
end
function GetInboxNumItems() local n = #Mails() return n, n end
-- A mail with attachments = { { itemID, n }, ... } has several slots, each
-- taken by itself (TakeInboxItem(index, slot)) or all at once (AutoLoot).
function GetInboxItem(index, attachment)
    local m = Mails()[index]
    if m and m.mail and m.mail.attachments then
        local a = m.mail.attachments[attachment]
        if a and a.n > 0 then return "item", a.itemID, "icon", a.n end
        return
    end
    if m and attachment == 1 and m[2] > 0 then return "item", m[1], "icon", m[2] end
end
function GetInboxHeaderInfo(index)
    local m = Mails()[index]
    if m == nil then return end
    local mail = m.mail or {}
    return nil, nil, "Auction House", mail.subject or "mail", mail.money or 0, 0, 30
end
function GetInboxInvoiceInfo(index)
    local m = Mails()[index]
    local invoice = m and m.mail and m.mail.invoice
    if invoice == nil then return nil end
    return invoice.type, invoice.itemName, "Someone", invoice.bid, invoice.bid, 0, invoice.consignment or 0, 0, 0, 0, invoice.count
end
local function BagsTotal()
    local n = 0
    for _, count in pairs(stub.bags) do n = n + count end
    return n
end
local function Answer(m, fn)
    C_Timer.After(0.1, function()
        local money = stub.money
        local bags = BagsTotal()
        fn()
        -- The gold and items arriving, as the game says it.
        if stub.money ~= money and not stub.mailMoneyQuiet then stub.Fire("PLAYER_MONEY") end
        if BagsTotal() ~= bags then stub.Fire("BAG_UPDATE_DELAYED") end
        if stub.mailLingers and m.mail then
            m.mail.lingering = true
            C_Timer.After(0.05, function() m.mail.lingering = nil end)
        end
        stub.Fire("MAIL_INBOX_UPDATE")
    end)
end
local function TakeItem(m, slot)
    if m.mail and m.mail.attachments then
        for index, a in pairs(m.mail.attachments) do
            if (slot == nil or slot == index) and a.n > 0 then
                stub.bags[a.itemID] = (stub.bags[a.itemID] or 0) + a.n
                a.n = 0
            end
        end
        return
    end
    if m.mail then
        if (m.mail.n or 0) == 0 then return end
        stub.bags[m[1]] = (stub.bags[m[1]] or 0) + m[2]
        m.mail.n = 0
    elseif (stub.mail[m[1]] or 0) > 0 then
        stub.bags[m[1]] = (stub.bags[m[1]] or 0) + m[2]
        stub.mail[m[1]] = 0
    end
end
local function TakeMoney(m)
    if m.mail and (m.mail.money or 0) > 0 then
        stub.money = stub.money + m.mail.money
        m.mail.money = 0
    end
end
-- stub.mailRefuse: the game refuses takes (bags full): nothing arrives.
function TakeInboxItem(index, slot)
    local m = Mails()[index]
    if m and not stub.mailRefuse then Answer(m, function() TakeItem(m, slot or 1) end) end
end
function TakeInboxMoney(index)
    local m = Mails()[index]
    if m then Answer(m, function() TakeMoney(m) end) end
end
function AutoLootMailItem(index)
    local m = Mails()[index]
    if m then Answer(m, function() TakeMoney(m); TakeItem(m) end) end
end

-- Batch lookups (browse results): one result per listed item, lowest price and
-- how many are listed, from ah.listings and ah.auctions.
stub.ah.itemKeySearches = {}
-- Your own auctions: ah.owned = { { itemID, quantity, sold }, ... }.
stub.ah.owned = {}
stub.ah.ownedQueries = 0
C_AuctionHouse.QueryOwnedAuctions = function()
    stub.ah.ownedQueries = stub.ah.ownedQueries + 1
    C_Timer.After(0.1, function() stub.Fire("OWNED_AUCTIONS_UPDATED") end)
end
C_AuctionHouse.GetNumOwnedAuctions = function() return #stub.ah.owned end
C_AuctionHouse.GetOwnedAuctionInfo = function(index)
    local a = stub.ah.owned[index]
    if a == nil then return nil end
    return { itemKey = { itemID = a.itemID }, quantity = a.quantity, status = a.sold and 1 or 0 }
end
stub.ah.dropBrowse = false
C_AuctionHouse.SearchForItemKeys = function(keys)
    -- The server disconnects you for more than 100 item keys at once.
    if #keys > 100 then error("disconnected: more than 100 item keys in one lookup") end
    local ids = {}
    for _, key in ipairs(keys) do ids[#ids + 1] = key.itemID end
    stub.ah.itemKeySearches[#stub.ah.itemKeySearches + 1] = ids
    if stub.ah.dropBrowse then return end
    C_Timer.After(0.1, function()
        local results = {}
        for _, id in ipairs(ids) do
            local min, total
            for _, row in ipairs(stub.ah.listings[id] or {}) do
                local n = row.quantity - (row.own or 0)
                if n > 0 then
                    min = math.min(min or row.unitPrice, row.unitPrice)
                    total = (total or 0) + n
                end
            end
            -- Single auctions: the lowest buyout.
            for _, a in ipairs(stub.ah.auctions[id] or {}) do
                if a.buyout and not a.own then
                    min = math.min(min or a.buyout, a.buyout)
                    total = (total or 0) + (a.quantity or 1)
                end
            end
            if min then results[#results + 1] = { itemKey = { itemID = id }, minPrice = min, totalQuantity = total } end
        end
        stub.ah.browseResults = results
        -- Auctionator saving browse results to its prices (when a test asks).
        if stub.ah.auctionatorSaves then
            for _, r in ipairs(results) do stub.auctionPrices[r.itemKey.itemID] = r.minPrice end
        end
        stub.Fire("AUCTION_HOUSE_BROWSE_RESULTS_UPDATED")
    end)
end
C_AuctionHouse.GetBrowseResults = function() return stub.ah.browseResults or {} end
C_AuctionHouse.HasFullBrowseResults = function() return true end
C_AuctionHouse.RequestMoreBrowseResults = function() end
C_TradeSkillUI.OpenRecipe = function(recipeID) stub.openedRecipe = recipeID end
-- Every caller's callback, run by stub.PricesChanged (Auctionator runs them
-- when its scans change its prices).
stub.dbUpdates = {}
function Auctionator.API.v1.RegisterForDBUpdate(callerID, fn) verify(callerID) table.insert(stub.dbUpdates, fn) end
function stub.PricesChanged() for _, fn in ipairs(stub.dbUpdates) do fn() end end

-- Merchant ---------------------------------------------------------------------
-- stub.merchant = { { itemID, price, stackCount, numAvailable, extended } }.
-- Buying puts the items in your bags and takes the gold.
stub.merchant = {}
stub.merchantBuys = {}
MerchantFrame = CreateFrame("Frame", "MerchantFrame")
MerchantFrame:Hide()
function GetMerchantNumItems() return #stub.merchant end
function GetMerchantItemID(index) return stub.merchant[index] and stub.merchant[index].itemID end
function GetMerchantItemLink(index) local m = stub.merchant[index]; return m and ("item:" .. m.itemID) end
function GetMerchantItemMaxStack(index) return stub.merchant[index].maxStack or 20 end
function GetMerchantItemCostInfo(index) return stub.merchant[index].extended and 1 or 0 end
C_MerchantFrame = {
    GetItemInfo = function(index)
        local m = stub.merchant[index]
        if m == nil then return nil end
        return { price = m.price, stackCount = m.stackCount or 1, numAvailable = m.numAvailable or -1,
                 hasExtendedCost = m.extended or false }
    end,
}
function BuyMerchantItem(index, quantity)
    local m = stub.merchant[index]
    local stackCount = m.stackCount or 1
    -- No quantity: one batch. A quantity: that many items.
    local count = quantity or stackCount
    stub.merchantBuys[#stub.merchantBuys + 1] = { itemID = m.itemID, quantity = quantity }
    stub.money = stub.money - m.price * count / stackCount
    -- stub.merchantDelay: the items arrive that much later (never, if
    -- stub.merchantLost), as in the game.
    local function Deliver()
        stub.bags[m.itemID] = (stub.bags[m.itemID] or 0) + count
    end
    if stub.merchantLost then
        return
    elseif stub.merchantDelay then
        C_Timer.After(stub.merchantDelay, function() Deliver(); stub.Fire("BAG_UPDATE_DELAYED") end)
    else
        Deliver()
        C_Timer.After(0, function() stub.Fire("BAG_UPDATE_DELAYED") end)
    end
end
-- The buyback list: selling puts things on it (12 at most), buying back
-- takes them off.
stub.buyback = {}
function GetNumBuybackItems() return #stub.buyback end
function GetBuybackItemInfo(index)
    local b = stub.buyback[index]
    if b then return "item", "icon", b.price, b.n end
end
function GetBuybackItemLink(index) local b = stub.buyback[index]; return b and ("item:" .. b.itemID) end
function BuybackItem(index)
    local b = table.remove(stub.buyback, index)
    stub.money = stub.money - b.price
    stub.bags[b.itemID] = (stub.bags[b.itemID] or 0) + b.n
    -- The game says so a moment later.
    C_Timer.After(0, function() stub.Fire("MERCHANT_UPDATE") end)
end
function stub.SellItem(itemID, n)
    local price = (stub.items["item:" .. itemID].sellPrice or 0) * n
    stub.bags[itemID] = (stub.bags[itemID] or 0) - n
    stub.money = stub.money + price
    stub.buyback[#stub.buyback + 1] = { itemID = itemID, n = n, price = price }
    if #stub.buyback > 12 then table.remove(stub.buyback, 1) end
    -- stub.sellBagFirst: the bags update before the buyback list does.
    if stub.sellBagFirst then
        stub.Fire("BAG_UPDATE_DELAYED")
        stub.Fire("MERCHANT_UPDATE")
    else
        stub.Fire("MERCHANT_UPDATE")
        stub.Fire("BAG_UPDATE_DELAYED")
    end
end
-- npcID: the vendor (UnitGUID("npc")), 1 if not given.
function stub.OpenMerchant(items, npcID)
    stub.merchant = items
    stub.npcGUID = "Creature-0-1-0-1-" .. (npcID or 1) .. "-0000000001"
    MerchantFrame:Show()
    stub.Fire("MERCHANT_SHOW")
end
function UnitGUID(unit) if unit == "npc" then return stub.npcGUID end end
function stub.CloseMerchant()
    MerchantFrame:Hide()
    stub.Fire("MERCHANT_CLOSED")
end
