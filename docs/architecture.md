# Architecture

How the addon's code is divided into modules, what each one owns, and how
modules may talk to each other. Read it before adding a file, moving code
between files, or making one part of the addon use another.

The UI and UX rules live in `ui-design.md`; why individual features are the
way they are lives in `decisions.md`. This file is only about structure.

## Why

By 2026-11-29 the addon had grown to 31 files and 14,688 lines where any file
could call any other. An audit found 18 of the 31 files in one loop of calls
(each could reach every other), 79 links between files using 261 functions,
and 20 calls that went the wrong way: up from shared code into a feature, or
into another feature's internals. Several bugs came from exactly that: the
ledger's mail code queuing auctions to post, Best Crafts borrowing the Profit
History page's tooltip, the window shell holding the whole Shopping List page.

The fix is modules with sealed insides and small public interfaces, so every
change of one kind goes through one place: want to query or change the queue?
Production's API. Want to know what sold? The Ledger's API.

## Layers

```
 Features      Best Crafts   Production   Ledger   Gold
                    |            |          |        |
 Shared             +- Crafting -+          |        |
                         |                  |        |
 Foundation    Core (with the events bus)        UI kit
```

- **Features** are what a player sees and does: a tab of the addon's
  window. Nothing is added to the professions window (it was until
  2026-11-29: see "Choices made along the way").
- **Crafting** is shared knowledge about recipes and how to make things,
  used by several features.
- **Foundation**: Core (text, money, prices, inventory, your auctions, the
  events bus, auction house services, game watchers) and the UI kit (window
  shell, scroll boxes, columns, buttons).

## The rules

1. **Calls go down.** A module may call the public API of any module in a
   lower layer. Nothing calls up.
2. **Across only through an API, never in a circle.** One feature may call
   another feature's public API. Feature-to-feature calls must not form a
   loop. Allowed today:
   - Best Crafts → Production (what's queued; queue and unqueue)
   - Best Crafts → Ledger (sales for the 7d column, heat, tooltip)
   - Production → Ledger (what an item cost, for the posting floor)

   A new one needs a line here, and must not close a loop. Which names count
   as a module's API is listed under "Public APIs" below.
3. **News goes up as events.** When a lower layer, or a feature with no API
   relationship, needs to tell others something (an auction came back, a
   craft finished, recipes changed), it sends an event on the bus. The sender
   doesn't know or care who listens.
4. **Each module owns its saved data.** Only the owning module reads or
   writes its keys of `VendorProfitCharDB` and `VendorProfitDB` (see the
   table below). Others ask through its API.
5. **Insides are sealed.** A module keeps its internals as file-local
   `local`s and exports one table: its public API. Module tables hang off
   the addon's own table, which is private: each file gets it from the
   addon's namespace (`local VendorProfit = ns.VendorProfit`), and there's no
   global `VendorProfit`. The addon's only globals are what the game needs
   by name: the saved variables, the slash command and named frames (a test
   checks).
6. **Pages belong to their feature.** The window shell only hosts tabs; each
   feature registers its own page and draws it from its own module and the
   APIs it may use.
7. **Tests belong to the module they test.** A module's tests may use any
   of its functions, not only the public ones. Helpers that exist only for
   tests (a row or frame to click, the raw lists behind a history) go under
   `Module._test`, which the addon itself never uses. Tests touch saved data
   directly only to seed an older save, or to check what's saved.
8. **The rules are tested.** A test scans every file for uses of other
   modules and checks each: the layers, the allowed links between features,
   and the target module's public API (listed below; the test reads that
   list, and checks each name on it exists), and uses of the addon's own
   table (`VendorProfit.X`), which only Core fills. It also checks that
   every event is in the catalogue, and is both sent and heard somewhere.

## Modules

| Module | Folder and files | Owns saved data | Listens to |
|---|---|---|---|
| **Production** | `Production/`: Order, Plan, Shopper, Poster, Crafter, Banker, Merchant, ProductionPage (the Shopping List page) | `order`, `postQueue`, `postDurations`, `collapsed` (its folded sections), `buyTrace` (temporary) | `AuctionReturned`, `Crafted`, `InventoryReady` |
| **Best Crafts** | `BestCrafts/`: BestCrafts, BestPanel, ProfessionCycle | `bestFilters`, `bestMinimums`, `bestMinimumsAny`, `bestSort`, `bestFavorites`, `bestExact`, `bestRows` | `RecipesChanged`, `VendorPricesChanged` |
| **Ledger** | `Ledger/`: History, HistoryPanel, PurchasePanel | `history`, `historyRange`, `historySalesSort`, `bestSellersSort`, `purchasesSort` | `AuctionSold`, `AuctionBought`, `VendorSold`, `VendorBought`, `BoughtBack`, `Crafted`, `InventoryReady` |
| **Gold** | `Gold/`: Gold, GoldPanel | `gold`, `goldHidden` (account); `goldRange` | none (watches `PLAYER_MONEY` itself) |
| **Crafting** | `Crafting/`: Recipes, Route, TurnIns | `professions` | none; sends `RecipesChanged`, `Crafted` |
| **Core** | `Core/`: Core, Events, AuctionHouse, MailWatcher, VendorWatcher, VendorPrices, Inventory, Auctions | `vendorPrices`, `auctions`, `mailTrace` (temporary) | none; sends the game events below |
| **UI kit** | `UI/`: Panel, ScrollBox, Columns, MinimapButton, OpenButton | `panel`; `minimap` (account) | none |

## Public APIs

What each module offers the others: the only names another module may use.
The test reads this list: a call into another module that isn't on it
fails, and so does a name here that its module doesn't define. Add a name
when another module needs it, after checking it belongs in the API (a
question about the module's data, or an action on it) rather than reaching
into how the module works. `Table.*` means every field of a table of data.

- **Core**: `AuctionHouse.AddHold`, `AuctionHouse.CanLookUp`, `AuctionHouse.ForgetLastSearch`, `AuctionHouse.IsLookingUp`, `AuctionHouse.LastSearched`, `AuctionHouse.LookUp`, `AuctionHouse.LookUpProgress`, `AuctionHouse.LookingUpFor`, `AuctionHouse.OnChange`, `AuctionHouse.SEARCH_LIMIT`, `AuctionHouse.SearchWait`, `Auctions.Count`, `Auctions.OnChange`, `Auctions.Owned`, `Events.Listen`, `Events.Send`, `Events.Unlisten`, `Inventory.Count`, `Inventory.ForCrafting`, `Inventory.IsReady`, `Inventory.Total`, `MailWatcher.Trace` (temporary), `VendorPrices.Record`, `VendorPrices.Recorded`, `VendorProfit.CanRead`, `VendorProfit.CastSeconds`, `VendorProfit.COINS`, `VendorProfit.FormatCoins`, `VendorProfit.FormatMoney`, `VendorProfit.FormatROI`, `VendorProfit.GetAfterAHCut`, `VendorProfit.GetBuyPrices`, `VendorProfit.HairLine`, `VendorProfit.KNOWN_VENDOR_PRICES`, `VendorProfit.L`, `VendorProfit.QueueStep`, `VendorProfit.RedrawWhenLoaded`, `VendorProfit.SetNameTooltipOwner`, `VendorProfit.SetRowTooltipOwner`
- **UI kit**: `Columns.Count`, `Columns.Date`, `Columns.Heading`, `Columns.Highlight`, `Columns.Layout`, `Columns.Measure`, `Columns.Money`, `Columns.NextSort`, `Columns.Percent`, `Columns.ROW_HEIGHT`, `Columns.ShowSort`, `Columns.Span`, `Columns.Track`, `OpenButton.Cover`, `OpenButton.HasMouse`, `OpenButton.Hide`, `OpenButton.IsOpening`, `OpenButton.Opened`, `OpenButton.Uncover`, `Panel.ActiveTab`, `Panel.AddCommand`, `Panel.AddPage`, `Panel.IsShown`, `Panel.MinHeight`, `Panel.Refresh`, `Panel.WIDTH`, `ScrollBox.Create`, `ScrollBox.EXTRA_HEIGHT`, `ScrollBox.EXTRA_WIDTH`, `ScrollBox.Hide`, `ScrollBox.PADDING`, `ScrollBox.Place`
- **Crafting**: `Recipes.ForItem`, `Recipes.ForProfession`, `Recipes.Get`, `Recipes.LastScan`, `Recipes.OpenProfession`, `Recipes.PlayerProfessions`, `Recipes.Professions`, `Recipes.Show`, `Recipes.SkillUp`, `Recipes.Station`, `Recipes.Version`, `Recipes.WindowOpen`, `Route.ForRecipe`, `Route.TreeItems`, `Route.UnitCost`, `TurnIns.Get`, `TurnIns.KEY`, `TurnIns.Recipes`
- **Production**: `Order.AddRecipe`, `Order.Entries`, `Order.OnChange`, `Order.Remove`, `Order.SetCrafts`
- **Ledger**: `History.AddSalesLines`, `History.AllTime`, `History.Heat`, `History.OnChange`, `History.Sale`, `History.SaleCount`, `History.SoldCount`, `History.UnitCost`
- **Best Crafts**: none
- **Gold**: none

`VendorProfit.X` is a name on the addon's own table rather than a module
table: Core's shared helpers (text, money, prices). Only Core puts names
there, and the test checks other modules' uses of them against this list
like any other call.

## Events

Names are past tense: something that happened. Delivery is immediate: `Send`
calls every listener before it returns, in the order they started listening.
A listener's error is reported and doesn't stop the others. Arguments are
plain values (item IDs, counts, copper), never a module's internal tables.

| Event | Sent by | Arguments | Means |
|---|---|---|---|
| `AuctionSold` | Core (mail watcher) | item name, n, copper | a sale's gold arrived from the mail (the invoice names the item; it has no ID) |
| `AuctionBought` | Core (mail watcher) | item, n, copper | a purchase's items arrived from the mail |
| `AuctionReturned` | Core (mail watcher) | item, n | an expired or cancelled auction's items arrived |
| `VendorSold` | Core (vendor watcher) | item, n, copper | sold to a vendor |
| `VendorBought` | Core (vendor watcher) | item, n, copper | bought from a vendor |
| `BoughtBack` | Core (vendor watcher) | item, n | bought back from a vendor |
| `Crafted` | Crafting (Recipes: a cast of a recipe; TurnIns: a hand-in) | recipe ID (a turn-in's is negative) | a craft or turn-in finished |
| `RecipesChanged` | Crafting (Recipes) | none | a profession's recipes were saved again, or the character's professions changed |
| `VendorPricesChanged` | Core (VendorPrices) | none | a vendor price was recorded |
| `InventoryReady` | Core (Inventory) | none | bag counts can be believed again, after a loading screen |

Add an event here when you add one; a listener for an event that isn't in this
table is a mistake.

## Core's shared services

Some code is shared by features but lived inside one of them. It moves to Core:

- **Auction house services**: the batch price lookup (from BestCrafts, also
  used by the Shopping List scan), the
  search limit (from Shopper, also used by Poster), and holds ("posting: hold
  your queries", which Auctions used to learn by asking Poster).
- **Game watchers**: the mail, vendor and merchant capture (from History),
  which turn what the game does into the events above. They record nothing
  themselves.

## Order of work

Each step is its own `refactor` commit with no change in behaviour, all tests
passing after it, and what it moved checked in game before the next. Adding
or moving files means restarting WoW, not `/reload`. Mark each step done here
as it lands, and take its calls off the test's allow-list.

1. **Done (2026-11-29).** The events bus (`Events.lua`), and the
   rule-checking test with today's 20 calls that break the rules on its
   allow-list (`ALLOWED_BREAKS` in `tests/test.py`).
2. **Done (2026-11-29).** Split `Panel.lua`: it keeps the window shell
   (frame, tabs, position, `/vprofit`); the Shopping List page moved into
   Production as `ProductionPage.lua` and registers itself like the other
   tabs. A page names its own command (`/vprofit best`), and other files add
   theirs with `Panel.AddCommand` (`minimap`, `prices`, `stations`), so the
   shell calls no feature. Cleared 8.
3. **Done (2026-11-29).** Auction house services into Core
   (`AuctionHouse.lua`): the batch price lookup (from BestCrafts; Best
   Crafts' Scan, the Shopping List's scan and Search use it, and it reports
   how it ended as an outcome each caller words for itself), the search limit
   and the latest search (from Shopper; Poster uses it too), and holds:
   Poster says when it's posting with `AddHold(fn)`, and Auctions waits
   while `IsHeld()`. Cleared 3.
4. **Done (2026-11-29).** Game watchers into Core: the mail capture is
   `MailWatcher.lua` (`AuctionSold`, `AuctionBought`, `AuctionReturned`), the
   vendor capture `VendorWatcher.lua` (`VendorSold`, `VendorBought`,
   `BoughtBack`), with the merchant's open state its own; the Ledger records
   from them and the Post Queue takes `AuctionReturned`. The watcher can't
   know which items the Ledger tracks, so it now waits for every sale's gold,
   not only tracked items': gold for an untracked sale arriving with a
   tracked one's no longer hides both. Cleared 2.
5. **Done (2026-11-29).** Crafts and recipes as events. Recipes.lua watches
   the player's casts and sends `Crafted` for a recipe (one it has saved, or
   one the open profession window knows); a hand-in sends it from TurnIns.
   The Ledger passes costs on, and Production counts the order down, queues
   what was made to post, or (a hand-in that wasn't queued) swaps what was
   waiting to be posted. Recipes sends `RecipesChanged`; Best Crafts
   redraws. Cleared 4.
6. **Done (2026-11-29).** Vendor prices owned by Core's VendorPrices:
   `VendorPrices.Record(prices, vendor)` keeps each vendor's latest
   (forgetting the others' when the character's discount changed) and
   sends `VendorPricesChanged` when one changed; `VendorPrices.Recorded(item)`
   reads the cheapest (GetBuyPrices). Merchant only reads an open merchant's prices
   and hands them over. Best Crafts listens for `VendorPricesChanged`, and
   for the merchant opening, changing or closing itself (Auctionator learns
   vendor prices then), instead of listening to Merchant. Ended the only
   saved data two modules shared. Cleared 2.
7. **Done (2026-11-29).** The Ledger's API for Best Crafts: an item's
   all-time sales (`History.AllTime`, summed up by `History.Summarize`), "N
   sold in M sales" (`History.SoldCount`) and its tooltip lines
   (`History.AddSalesLines`) moved from the Profit History page into
   `History.lua`, the Ledger's API, where both the page and Best Crafts use
   them. Cleared the last one: the allow-list is empty, and stays so.
8. **Done (2026-11-29).** Every module's public API settled: listed under
   "Public APIs" above (the names in use, kept: they read well, and renaming
   them would only churn), which the test reads and checks every call
   between modules against; feature-to-feature links are allowed by module
   again (rule 2), since the list keeps calls out of internals. The unused
   `AuctionsChanged` event dropped (Best Crafts uses `Auctions.OnChange`).
9. **Done (2026-11-29).** No global `VendorProfit`. Every file already took
   the addon's table from `ns`, so the module tables were already private
   but for that one global; it's gone, and the names stay (`VendorProfit.Order`
   and so on, now private: renaming every module to `ns.Order` would only
   churn). The tests' loader hands them the table instead, and checks the
   addon defines no other globals than saved variables, the slash command
   and named frames.
10. **Done (2026-11-29).** Test-only helpers moved under `Module._test`
    (the rows, frames and sorts the panel tests click, and the raw lists
    behind the history and the Post Queue), so the public lists hold only
    what the addon calls. Tests read and build saved data through the
    module's own functions or those helpers, except when seeding an older
    save or checking what's saved (rule 7, reworded: a module's tests are
    part of it, so forbidding them its own functions bought nothing). The
    test checks the addon never uses a `_test` helper, and that every one
    is used by a test; that found one left over, now gone.
11. **Done (2026-11-29).** One folder per module inside `VendorProfit/`
    (`Core/`, `UI/`, `Crafting/`, `CraftingScreen/`, `Production/`,
    `BestCrafts/`, `Ledger/`, `Gold/`; `Media/` stays at the top), and the
    README's file list grouped the same way. Files only moved: the `.toc`
    keeps the load order it had. The test now takes a file's module from
    its folder, and checks the `.toc` loads every file in the folders.
12. **Done (2026-11-29).** From the second audit: the crafting screen's
    machinery (attaching to Auctionator's frame, working out the recipe
    shown, the lines and their refresh) moved out of `Core.lua` into
    `CraftingScreen/CraftingInfo.lua`. Recipes no longer redraws the
    crafting screen itself (an upward call through the addon's own table,
    which the test couldn't see): the crafting screen refreshes on
    `RecipesChanged`. The test now checks the addon's own table too: only
    Core puts names on it, and other modules use only those on Core's list.

## Test in game when the refactor is done

Josh tests once, after the last step, not between steps. Each step adds
what it moved here; when something's wrong, `git bisect` over the step
commits finds the one that broke it.

- **Step 2, the Shopping List page:** every section, folding them, and each
  To do button (Buy, Craft, take from the bank, Post); hovering Craft to open
  a profession, then switching tabs while it's covered; every `/vprofit`
  command (plain, `reset`, `best`, `history`, `purchases`, `gold`,
  `minimap`, `prices`, `stations`).
- **Step 3, the auction house:** Best Crafts' Scan (progress, its message,
  live prices after), the
  Shopping List's Scan (its first batch lookup, then each item; the "waiting
  for the search limit" note on a big order), posting a multisell and your
  auction counts updating after it, and closing the auction house mid-scan.
- **Step 4, mail and vendors:** collecting sales (one at a time and with Open
  All), auction purchases, expired auctions going back on the Post Queue
  (including several in one mail), selling to a vendor (right-click, drag,
  and 13 or more of one stack), buying back, and buying from a vendor; then
  Profit History, Purchase History and the Post Queue all show them once.
- **Step 5, crafts:** crafting from the queue (the order counts down, what's
  made goes on the Post Queue, Profit History has its cost), a craft not in
  the queue (cost only), a turn-in queued and not queued (the shells swapped
  for arrows on the Post Queue), and Best Crafts updating after opening a
  profession or learning a recipe.
- **Step 6, vendor prices:** opening a vendor that sells something cheaper
  than recorded (Best Crafts and the Shopping List use the new price), and
  Best Crafts redrawing at a vendor.
- **Step 7, sales tooltips:** Best Crafts' tooltip (the hot line, "sold in
  the last 7 days", the all-time sales lines or "no sales yet"), and Profit
  History's Best Sellers tooltip.
- **Step 9, no global:** the addon loads with no Lua errors (any file that
  still used the global would fail at once), and `/vprofit` and the minimap
  button work.
- **Step 11, folders:** restart WoW (not `/reload`: the game reads the file
  list at startup). The addon loads with no Lua errors and every tab opens;
  the Gold graph still has its line and dots (its textures stayed in
  `Media/`).
- **After step 12, the professions window additions removed:** restart
  WoW (files went). Nothing of the addon's shows in the professions window
  or under Auctionator's lines; opening a profession still saves its
  recipes (Best Crafts lists them, and the Shopping List plans with them).
- **Step 10, test-only helpers:** nothing new in game; the addon loads with
  no Lua errors, and the Gold tab's graph and ranges work (its unused Range
  helper went).

## Choices made along the way

Defaults chosen while planning, recorded so they can be changed on purpose:

- **Production** is the module behind the Shopping List tab: it runs the whole
  buy, craft and post pipeline. Whether the tab is renamed is a UI question,
  left open.
- **Crafting Screen** was its own feature module, so QueueButton queued
  crafts through Production's API instead of calling up from shared code.
  **Removed (2026-11-29)**, Josh's choice: he no longer used what the addon
  added to the professions window (the Vendor Profit line, the Cheapest
  Route section, Queue, Search, the title bar button), and everything now
  lives in the addon's window. Best Crafts covers it: its Vendor and
  Auction tabs price every recipe, cheapest or exact, and + queues one.
- **Profit and Purchase History are one module, the Ledger**: purchases give
  items their costs, crafts carry them, sales use them up. Two modules would
  have to share that across a boundary on every step.
- **Recipes and routes are shared (Crafting)**, not owned by Best Crafts:
  Production plans orders with them too.
- **No global `VendorProfit`** (step 9): the addon's table is private. A
  `/run VendorProfit...` macro or another addon can't reach it.
- **Tests may use their own module's functions** (step 10): rule 7 first
  said tests go through the public API only, but a module's tests are part
  of the module; only what nothing in the addon calls is fenced off, under
  `_test`.
- **Folders per module come last**, so the refactors aren't mixed up with
  file moves.
- **The load order stayed as it was** (step 11), not grouped by folder:
  the files were only moved, and a new order could change which handler
  hears a game event first, which the tests can't show. Grouping it by layer
  is a change of its own, if wanted.
