-- The Vendor Profit window (UI kit, docs/architecture.md): a window of its
-- own with a tab per page down its right side. Each page is its feature's
-- (the Shopping List is ProductionPage.lua, Best Crafts BestPanel.lua, and
-- so on) and registers itself with Panel.AddPage; this file knows nothing
-- about what's on them. /vprofit and /vendorprofit toggle it; a page can
-- name a command that opens it, and other files add commands of their own
-- with Panel.AddCommand.
--
-- It's not docked to the auction house or any other window, and only opens
-- or closes when you open or close it. It opens centered near the top of
-- the screen until you drag it; from then on it opens where you left it,
-- saved per character, until /vprofit reset centers it again.

local _, ns = ...
local VendorProfit = ns.VendorProfit
local OpenButton = VendorProfit.OpenButton
local L = VendorProfit.L

local Panel = {}
VendorProfit.Panel = Panel

-- The width of a page that doesn't set its own.
local WIDTH = 380
Panel.WIDTH = WIDTH

local frame              -- the window

-- Frame ------------------------------------------------------------------------

-- Pages, in tab order: { name, icon, label, width (optional), command
-- (optional: /vprofit <command> toggles it), create(page), refresh(page) ->
-- height, inactive(page) (optional: called on each redraw while another tab
-- is up) }. Each adds itself with Panel.AddPage before the window is first
-- shown; the first is the one it opens on.
local pageDefs = {}
local pages = {}
local activeTab   -- nil until a tab is picked: the first page

function Panel.AddPage(def)
    pageDefs[#pageDefs + 1] = def
end

function Panel.ActiveTab()
    return activeTab or (pageDefs[1] and pageDefs[1].name)
end

local TAB_TOP = 36
local TAB_SPACING = 48
local TAB_SIZE = 32

-- Tall enough for every side tab, so none hang below the window.
local function MinHeight()
    return TAB_TOP + (#pageDefs - 1) * TAB_SPACING + TAB_SIZE + 12
end

function Panel.MinHeight()
    return MinHeight()
end

local function CreateSideTab(index, def)
    local tab = CreateFrame("CheckButton", nil, frame)
    tab:SetSize(TAB_SIZE, TAB_SIZE)
    tab:SetPoint("TOPLEFT", frame, "TOPRIGHT", 0, -TAB_TOP - (index - 1) * TAB_SPACING)
    local border = tab:CreateTexture(nil, "BACKGROUND")
    border:SetTexture("Interface\\SpellBook\\SpellBook-SkillLineTab")
    border:SetSize(64, 64)
    border:SetPoint("TOPLEFT", tab, "TOPLEFT", -3, 11)
    tab:SetNormalTexture(def.icon)
    tab:SetHighlightTexture("Interface\\Buttons\\ButtonHilight-Square", "ADD")
    -- SetCheckedTexture takes no blend mode (unlike SetHighlightTexture: a
    -- second argument is ignored), so it's set on the texture, as the
    -- game's own tabs do in XML (alphaMode="ADD"). Drawn plain, the glow's
    -- dark square covered the selected tab's icon.
    tab:SetCheckedTexture("Interface\\Buttons\\CheckButtonHilight")
    tab:GetCheckedTexture():SetBlendMode("ADD")
    tab:SetScript("OnClick", function()
        activeTab = def.name
        Panel.Refresh()
    end)
    tab:SetScript("OnEnter", function(self)
        GameTooltip:SetOwner(self, "ANCHOR_RIGHT")
        GameTooltip:SetText(def.label)
        GameTooltip:Show()
    end)
    tab:SetScript("OnLeave", function() GameTooltip:Hide() end)
    tab.label = def.label
    return tab
end

local Place   -- puts the window where it belongs (below)

local function Create()
    frame = CreateFrame("Frame", "VendorProfitPanel", UIParent, "ButtonFrameTemplate")
    -- Escape closes it along with the game's other windows, as they do. The
    -- game hides it directly, which works in combat (it isn't protected).
    if UISpecialFrames then
        table.insert(UISpecialFrames, "VendorProfitPanel")
    end
    -- In the same strata as the game's windows (and most addons'), and
    -- brought to the front when clicked: clicking another window brings that
    -- one in front of it instead, as windows normally do. (A higher strata
    -- kept it above everything, bags included, however you clicked.)
    frame:SetFrameStrata("MEDIUM")
    frame:SetToplevel(true)
    ButtonFrameTemplate_HidePortrait(frame)
    ButtonFrameTemplate_HideButtonBar(frame)
    if frame.Inset then
        frame.Inset:Hide()
    end
    frame:SetTitle(L.PANEL_TITLE)
    -- The template's close button closes through HideUIPanel, which the
    -- game blocks in combat (it does nothing then). The window isn't
    -- protected, so hiding it directly works in combat too.
    if frame.CloseButton then
        frame.CloseButton:SetScript("OnClick", function() Panel.Hide() end)
    end
    frame:SetWidth(WIDTH)
    frame:SetHeight(200)
    frame:EnableMouse(true)
    frame:SetMovable(true)
    frame:SetClampedToScreen(true)
    frame:RegisterForDrag("LeftButton")
    frame:SetScript("OnDragStart", function(self)
        -- The open-profession cover doesn't follow a drag; put it back after.
        OpenButton.Hide()
        self:StartMoving()
    end)
    frame:SetScript("OnHide", OpenButton.Hide)
    frame:SetScript("OnDragStop", function(self)
        self:StopMovingOrSizing()
        -- Saved by the addon, not the game's own layout cache.
        self:SetUserPlaced(false)
        Panel.SavePosition()
        -- The game leaves a moved window anchored by a point of its choosing
        -- (often its center), so the window would grow and shrink at both
        -- edges as pages change height. Held by its top left corner again.
        Place()
        Panel.Refresh()
    end)
    frame:Hide()

    -- One page per tab, each filling the window; side tabs down the right
    -- edge, like the professions window's.
    frame.tabs = {}
    for index, def in ipairs(pageDefs) do
        local page = CreateFrame("Frame", nil, frame)
        page:SetAllPoints(frame)
        page:Hide()
        pages[def.name] = page
        def.create(page)
        frame.tabs[def.name] = CreateSideTab(index, def)
    end
end

-- Where you moved the panel to: { left, top } from the screen's bottom left.
local function SavedPosition()
    local db = VendorProfitCharDB
    return db and db.panel
end

function Panel.SavePosition()
    VendorProfitCharDB = VendorProfitCharDB or {}
    VendorProfitCharDB.panel = { left = frame:GetLeft(), top = frame:GetTop() }
end

-- How far below the top of the screen it opens until you move it.
local DEFAULT_TOP = -120

-- Where you left it, or centered across the screen near its top. Held by
-- its top left corner either way: tabs differ in width and height, and
-- anchored by its center the window's edges would jump on every tab
-- switch. Only ever anchored to UIParent: anchored to a protected window
-- (the professions window, say) it would be protected too, and the game
-- would block hiding it in combat.
function Place()
    frame:ClearAllPoints()
    local saved = SavedPosition()
    if saved and saved.left and saved.top then
        frame:SetPoint("TOPLEFT", UIParent, "BOTTOMLEFT", saved.left, saved.top)
    else
        frame:SetPoint("TOPLEFT", UIParent, "TOP", -frame:GetWidth() / 2, DEFAULT_TOP)
    end
end

local function Refresh()
    local active = Panel.ActiveTab()
    for _, def in ipairs(pageDefs) do
        local shown = def.name == active
        pages[def.name]:SetShown(shown)
        frame.tabs[def.name]:SetChecked(shown)
        if not shown and def.inactive then
            def.inactive(pages[def.name])
        end
    end
    for _, def in ipairs(pageDefs) do
        if def.name == active then
            -- Refreshed first: a tab can change its width as it lays out
            -- its columns (Columns.lua).
            local height = def.refresh(pages[def.name])
            frame:SetWidth(def.width or WIDTH)
            frame:SetHeight(math.max(height, MinHeight()))
        end
    end
    -- The open-profession cover was placed while laying out; the new height
    -- can move a centered window.
    OpenButton.Follow()
end

function Panel.Refresh()
    if frame == nil or not frame:IsShown() then
        return
    end
    xpcall(Refresh, geterrorhandler())
end

-- Shows the window, on a tab if one is given.
function Panel.Show(tab)
    if tab then
        activeTab = tab
    end
    if frame == nil then
        Create()
    end
    Place()
    frame:Show()
    -- Opened: in front of the other windows, as if clicked.
    frame:Raise()
    Panel.Refresh()
end

function Panel.Hide()
    if frame then
        frame:Hide()
    end
end

-- Forgets where you moved it, so it's centered near the top again.
function Panel.ResetPosition()
    if VendorProfitCharDB then
        VendorProfitCharDB.panel = nil
    end
    if frame then
        Place()
    end
end

function Panel.IsShown()
    return frame ~= nil and frame:IsShown()
end

-- Shows the window on a tab, or hides it if it's already showing that tab.
function Panel.Toggle(tab)
    if Panel.IsShown() and (tab == nil or tab == Panel.ActiveTab()) then
        Panel.Hide()
    else
        Panel.Show(tab)
    end
end

-- /vprofit <command>: reset, a page's command, or one another file added.
local commands = {}
function Panel.AddCommand(name, fn)
    commands[name] = fn
end

SLASH_VENDORPROFIT1 = "/vprofit"
SLASH_VENDORPROFIT2 = "/vendorprofit"
SlashCmdList.VENDORPROFIT = function(arg)
    local command = arg and arg:lower():match("^%s*(%S*)") or ""
    if command == "reset" then
        Panel.ResetPosition()
        Panel.Show()
        return
    end
    for _, def in ipairs(pageDefs) do
        if def.command and def.command == command then
            Panel.Toggle(def.name)
            return
        end
    end
    if commands[command] then
        commands[command]()
    else
        Panel.Toggle()
    end
end
