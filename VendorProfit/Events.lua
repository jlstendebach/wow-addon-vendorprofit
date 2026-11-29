-- The events bus (Core): how news travels up or across between modules
-- without one calling into another (docs/architecture.md, "Events").
--
-- A module that has news sends an event; any module that cares listens.
-- The sender doesn't know who listens. Names are past tense (something that
-- happened) and every one is listed in KNOWN, as in the architecture
-- document's table, so a misspelt name is caught rather than silently
-- heard by no one. Delivery is immediate: Send calls every listener before
-- it returns, in the order they started listening. A listener's error is
-- reported (geterrorhandler) and doesn't stop the others. Arguments are
-- plain values (item IDs, counts, copper), never a module's own tables.

local _, ns = ...
local VendorProfit = ns.VendorProfit

local Events = {}
VendorProfit.Events = Events

Events.KNOWN = {
    AuctionSold = true,
    AuctionBought = true,
    AuctionReturned = true,
    VendorSold = true,
    VendorBought = true,
    BoughtBack = true,
    Crafted = true,
    RecipesChanged = true,
    AuctionsChanged = true,
    VendorPricesChanged = true,
}

local listeners = {}   -- name -> { fn, ... } in the order they listened

local function Check(name)
    if not Events.KNOWN[name] then
        error("unknown event " .. tostring(name) .. " (add it to Events.KNOWN and docs/architecture.md)", 3)
    end
end

-- Calls fn(...) with the event's arguments each time name is sent.
function Events.Listen(name, fn)
    Check(name)
    listeners[name] = listeners[name] or {}
    table.insert(listeners[name], fn)
end

-- Stops calling fn for name.
function Events.Unlisten(name, fn)
    Check(name)
    for index, listener in ipairs(listeners[name] or {}) do
        if listener == fn then
            table.remove(listeners[name], index)
            return
        end
    end
end

-- Tells every listener of name, now. A copy of the list, so a listener that
-- starts or stops listening while it runs changes the next send, not this.
function Events.Send(name, ...)
    Check(name)
    local list = listeners[name]
    if list == nil then
        return
    end
    local copy = { unpack(list) }
    local count = select("#", ...)
    local args = { ... }
    for _, fn in ipairs(copy) do
        xpcall(function() fn(unpack(args, 1, count)) end, geterrorhandler())
    end
end
