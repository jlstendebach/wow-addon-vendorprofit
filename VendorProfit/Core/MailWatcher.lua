-- The mail watcher (Core, docs/architecture.md): what the auction house
-- mails you, as events, once it actually arrives, for whoever keeps track
-- (the Ledger records sales and purchases; Production queues auctions that
-- came back to post again). It records nothing itself.
--
--   AuctionSold(name, n, copper)    a sale's gold arrived: the sale less the
--                                   cut (named: the invoice has no item ID)
--   AuctionBought(item, n, copper)  a purchase's items landed in your bags
--   AuctionReturned(item, n)        an expired or cancelled auction's items
--                                   landed in your bags

local _, ns = ...
local VendorProfit = ns.VendorProfit
local Events = VendorProfit.Events

local MailWatcher = {}
VendorProfit.MailWatcher = MailWatcher

-- Recorded from what actually arrives, not from the request to take a mail.
-- A request can be made twice for one mail and the game pays out once
-- (seen with TradeSkillMaster's mail and the game's Open All together:
-- recording the requests put one Lionheart Helm sale down twice). So
-- taking a mail only notes what it should bring, and
--   * a sale is recorded when its gold arrives (PLAYER_MONEY: the mail's
--     money, the sale less the cut and the deposit back), matched by amount;
--   * a purchase, or an auction back, when its items land in your bags.
-- A request that brings nothing (the second for the same mail, or one the
-- game refused: bags full) is dropped after PENDING_TIMEOUT. Identical
-- mails (a purchase of several stacks comes as one mail per stack, the same
-- invoice on each) each bring their own, so each is recorded.
--
-- Items that land go to the takes waiting for them oldest first, as many as
-- each still lacks, so every item that arrives is counted once, whatever
-- the takes expected. A take that waits for nothing of its own (a request
-- made twice, or one noted for a slot already emptied) would otherwise
-- take the next mail's first items as its own, leaving that mail's take
-- short. Each take is reported when it has all it asked for, or, short,
-- when it's dropped, with what it got. (Matched only whole, a short take
-- waited for items that never came: 2 of 38 Truesilver Transformers back
-- by mail, taken with the game's own Open All, weren't queued to post.)
MailWatcher.PENDING_TIMEOUT = 10

local inbox = {}        -- what each mail held at the last inbox update

-- Temporary, to find why items back from expired auctions still sometimes
-- aren't queued to post (2 Field Repair Bots, 2026-11-30): what the mail
-- watcher sees and does while the mailbox is open and for a while after,
-- and what the Post Queue does with it (MailWatcher.Trace), in
-- VendorProfitCharDB.mailTrace (the last TRACE_MAX lines), read from the
-- saved file after a /reload. Not shown in game.
MailWatcher.TRACE_MAX = 400
MailWatcher.TRACE_WINDOW = 60
local mailOpen, mailClosedAt = false, -math.huge

function MailWatcher.Trace(...)
    if not mailOpen and GetTime() - mailClosedAt > MailWatcher.TRACE_WINDOW then
        return
    end
    local parts = { string.format("%.2f", GetTime()) }
    for index = 1, select("#", ...) do
        local value = select(index, ...)
        parts[#parts + 1] = VendorProfit.CanRead(value) and tostring(value) or "<secret>"
    end
    VendorProfitCharDB = VendorProfitCharDB or {}
    local trace = VendorProfitCharDB.mailTrace
    if type(trace) ~= "table" then
        trace = {}
        VendorProfitCharDB.mailTrace = trace
    end
    trace[#trace + 1] = table.concat(parts, " ")
    while #trace > MailWatcher.TRACE_MAX do
        table.remove(trace, 1)
    end
end
local Trace = MailWatcher.Trace

-- A mail's attachments as text, for the trace: "18232x1,18232x1".
local function Items(attachments)
    local parts = {}
    for slot = 1, ATTACHMENTS_MAX_RECEIVE or 16 do
        local a = attachments and attachments[slot]
        if a then
            parts[#parts + 1] = slot .. ":" .. tostring(a.itemID) .. "x" .. tostring(a.n)
        end
    end
    return "[" .. table.concat(parts, ",") .. "]"
end

-- Whether a mail's subject is the game's for an auction that came back:
-- "Auction expired: %s" or "Auction cancelled: %s", matched from the
-- game's own text (so in any language), or the English if it hasn't any.
local RETURNED_SUBJECTS = {
    AUCTION_EXPIRED_MAIL_SUBJECT or "Auction expired: %s",
    AUCTION_REMOVED_MAIL_SUBJECT or "Auction cancelled: %s",
}
local function IsReturnedSubject(subject)
    if type(subject) ~= "string" then
        return false
    end
    for _, text in ipairs(RETURNED_SUBJECTS) do
        local before, after = text:match("^(.-)%%s(.*)$")
        if before and #subject > #before + #after and subject:sub(1, #before) == before
            and subject:sub(#subject - #after + 1) == after then
            return true
        end
    end
    return false
end

-- A mail's auction details: { invoiceType, itemName, bid, consignment,
-- count, attachments, key }, or nil if it isn't an auction mail. An auction
-- that came back (expired or cancelled) has no invoice: invoiceType
-- "returned". attachments[i] = { itemID, n } for each slot that still holds
-- something: auctions of one item that come back together come in one
-- mail, a stack or an item to each slot (38 Truesilver Transformers as 20
-- and 18), and each slot is taken by itself.
local function ReadMail(index)
    local invoiceType, itemName, _, bid, _, _, consignment, _, _, _, count = GetInboxInvoiceInfo(index)
    local _, _, sender, subject, money, _, daysLeft = GetInboxHeaderInfo(index)
    if invoiceType ~= "buyer" and invoiceType ~= "seller" then
        if not IsReturnedSubject(subject) then
            return nil
        end
        invoiceType = "returned"
    end
    local attachments = {}
    for slot = 1, ATTACHMENTS_MAX_RECEIVE or 16 do
        local _, itemID, _, n = GetInboxItem(index, slot)
        if itemID then
            attachments[slot] = { itemID = itemID, n = n or 1 }
        end
    end
    return {
        invoiceType = invoiceType, itemName = itemName, bid = bid, consignment = consignment,
        count = count, attachments = attachments, money = money,
        key = table.concat({ invoiceType, tostring(sender), tostring(subject), tostring(itemName),
            tostring(bid), tostring(count), tostring(daysLeft) }, "|"),
    }
end

local function SnapshotInbox()
    inbox = {}
    local shown = GetInboxNumItems()
    for index = 1, shown or 0 do
        inbox[index] = ReadMail(index) or false
    end
end

-- What takes are waiting for: sales for their gold ({ name, n, sold,
-- money, time }), purchases and auctions back for their items ({ kind,
-- itemID, n, total, time, got: how many have come }), oldest first. For items: each item's bag count
-- when the first of its takes was made, and how many have been matched
-- since, so what's arrived is what's more than that.
local pendingSales, pendingItems = {}, {}
local itemBase = {}
local lastMoney

local function Expire(list)
    local now = GetTime()
    for index = #list, 1, -1 do
        if now - list[index].time > MailWatcher.PENDING_TIMEOUT then
            table.remove(list, index)
        end
    end
end

-- What a take got, as its event: a purchase's cost is its share of the
-- invoice for the items that came.
local function Report(take)
    Trace("report", take.kind, take.itemID, "n=" .. take.n, "got=" .. take.got)
    if take.got <= 0 then
        return
    end
    if take.kind == "purchase" then
        Events.Send("AuctionBought", take.itemID, take.got, take.total * take.got / take.n)
    else
        Events.Send("AuctionReturned", take.itemID, take.got)
    end
end

local function InBags(itemID)
    return C_Item.GetItemCount(itemID) or 0
end

-- Gold came in: the sales it pays for, matched by amount. One sale's gold
-- (the oldest waiting at that amount), or else several in a row, oldest
-- first, whose gold adds up to it. Gold from anything else matches none.
local function MoneyArrived(gain)
    Expire(pendingSales)
    if gain <= 0 or #pendingSales == 0 then
        return
    end
    local matched
    for index, sale in ipairs(pendingSales) do
        if sale.money == gain then
            matched = { index }
            break
        end
    end
    if matched == nil then
        local sum = 0
        for index, sale in ipairs(pendingSales) do
            sum = sum + sale.money
            if sum == gain then
                matched = {}
                for i = 1, index do
                    matched[i] = i
                end
                break
            elseif sum > gain then
                break
            end
        end
    end
    for i = #(matched or {}), 1, -1 do
        local sale = table.remove(pendingSales, matched[i])
        Events.Send("AuctionSold", sale.name, sale.n, sale.sold)
    end
end

local function CheckMoney()
    local money = GetMoney()
    if lastMoney then
        MoneyArrived(money - lastMoney)
    end
    lastMoney = money
end

-- Items landed: the purchases and auctions back they're for, oldest first,
-- each as many as it still lacks; a take is reported once it has all it
-- asked for, or when it's dropped with only some.
local function CheckItems()
    local now = GetTime()
    for index = #pendingItems, 1, -1 do
        local take = pendingItems[index]
        if now - take.time > MailWatcher.PENDING_TIMEOUT then
            table.remove(pendingItems, index)
            Report(take)
        end
    end
    local waiting = {}
    for _, take in ipairs(pendingItems) do
        waiting[take.itemID] = true
    end
    for itemID, base in pairs(itemBase) do
        if not waiting[itemID] then
            itemBase[itemID] = nil
        end
    end
    local index = 1
    while index <= #pendingItems do
        local take = pendingItems[index]
        local base = itemBase[take.itemID]
        local arrived = InBags(take.itemID) - base.count - base.matched
        Trace("check", take.kind, take.itemID, "bags=" .. InBags(take.itemID), "base=" .. base.count,
            "matched=" .. base.matched, "n=" .. take.n, "got=" .. take.got)
        if arrived > 0 then
            local use = math.min(arrived, take.n - take.got)
            base.matched = base.matched + use
            take.got = take.got + use
        end
        if take.got >= take.n then
            table.remove(pendingItems, index)
            Report(take)
        else
            index = index + 1
        end
    end
end

-- What a take takes: the attachment slot asked for, or every slot (nil,
-- AutoLootMailItem), as { { itemID, n }, ... }.
local function Taken(mail, slot)
    if slot then
        return { mail.attachments[slot] }
    end
    local all = {}
    for index = 1, ATTACHMENTS_MAX_RECEIVE or 16 do
        all[#all + 1] = mail.attachments[index]
    end
    return all
end

-- Reads a mail's invoice as it's asked to be taken, and notes what it
-- should bring: a purchase when its item is taken, a sale when its money
-- is, an auction back when its items are. Read live: taking is a request,
-- so the mail at that position is still the one being taken (as it was at
-- the last inbox update only if what's asked for is already gone from it).
-- slot: the attachment slot taken (TakeInboxItem), nil for all of them.
local function TakeMail(index, takingItem, takingMoney, slot)
    local mail = ReadMail(index)
    local before = inbox[index]
    Trace("take", index, tostring(slot), "item=" .. tostring(takingItem), "money=" .. tostring(takingMoney),
        "live=" .. (mail and (mail.invoiceType .. Items(mail.attachments)) or "nil"),
        "snap=" .. (before and (before.invoiceType .. Items(before.attachments)) or tostring(before)))
    if before and (mail == nil or (mail.key == before.key and takingItem and #Taken(mail, slot) == 0)) then
        mail = before
    end
    if mail == nil then
        return
    end
    local now = GetTime()
    local function ExpectItems(kind, itemID, n, total)
        if itemBase[itemID] == nil then
            itemBase[itemID] = { count = InBags(itemID), matched = 0 }
        end
        pendingItems[#pendingItems + 1] = { kind = kind, itemID = itemID, n = n, total = total, time = now, got = 0 }
        Trace("expect", kind, itemID, "n=" .. n, "bags=" .. InBags(itemID), "base=" .. itemBase[itemID].count)
        -- Checked again once it's had time to land, in case no bag update
        -- comes for it, and once it's due to be dropped (reported then, if
        -- it got some).
        C_Timer.After(1, CheckItems)
        C_Timer.After(MailWatcher.PENDING_TIMEOUT + 0.5, CheckItems)
    end
    if mail.invoiceType == "buyer" and takingItem then
        for _, item in ipairs(Taken(mail, slot)) do
            if mail.bid then
                -- The invoice is for the whole purchase (bid for count
                -- items), but a purchase of more than a stack comes as one
                -- stack per mail: this one's share is its own stack (n) at
                -- the price each.
                local count = math.max(mail.count or item.n, 1)
                ExpectItems("purchase", item.itemID, item.n, mail.bid * item.n / count)
            end
        end
    elseif mail.invoiceType == "returned" and takingItem then
        for _, item in ipairs(Taken(mail, slot)) do
            ExpectItems("returned", item.itemID, item.n)
        end
    elseif mail.invoiceType == "seller" and takingMoney then
        if mail.itemName and mail.bid and (mail.money or 0) > 0 then
            -- With nothing else waiting, the gold now is where to count
            -- from (whatever changed it before).
            Expire(pendingSales)
            if lastMoney == nil or #pendingSales == 0 then
                lastMoney = GetMoney()
            end
            pendingSales[#pendingSales + 1] = { name = mail.itemName, n = mail.count or 1,
                sold = mail.bid - (mail.consignment or 0), money = mail.money, time = now }
        end
    end
end

if TakeInboxItem then
    hooksecurefunc("TakeInboxItem", function(index, slot) TakeMail(index, true, false, slot or 1) end)
end
if TakeInboxMoney then
    hooksecurefunc("TakeInboxMoney", function(index) TakeMail(index, false, true) end)
end
if AutoLootMailItem then
    hooksecurefunc("AutoLootMailItem", function(index) TakeMail(index, true, true) end)
end

local events = CreateFrame("Frame")
for _, event in ipairs({ "MAIL_SHOW", "MAIL_INBOX_UPDATE", "PLAYER_MONEY", "BAG_UPDATE_DELAYED",
        "MAIL_CLOSED", "MAIL_SUCCESS", "MAIL_FAILED", "UI_ERROR_MESSAGE" }) do
    pcall(events.RegisterEvent, events, event)
end
events:SetScript("OnEvent", function(_, event, ...)
    if event == "MAIL_CLOSED" then
        if mailOpen then
            mailOpen, mailClosedAt = false, GetTime()
            Trace("closed")
        end
        return
    elseif event == "MAIL_SUCCESS" or event == "MAIL_FAILED" or event == "UI_ERROR_MESSAGE" then
        Trace(event, ...)
        return
    end
    if event == "MAIL_SHOW" or event == "MAIL_INBOX_UPDATE" then
        if event == "MAIL_SHOW" then
            lastMoney = GetMoney()
            mailOpen = true
            Trace("open")
        end
        SnapshotInbox()
        if event == "MAIL_INBOX_UPDATE" then
            local parts = {}
            for index, mail in ipairs(inbox) do
                if mail then
                    parts[#parts + 1] = index .. "=" .. mail.invoiceType .. Items(mail.attachments)
                end
            end
            Trace("inbox", #inbox, table.concat(parts, " "))
        end
    elseif event == "PLAYER_MONEY" then
        CheckMoney()
    elseif event == "BAG_UPDATE_DELAYED" then
        if #pendingItems > 0 then
            CheckItems()
        end
    end
end)
