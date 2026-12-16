# Decisions

Why the addon works the way it does: the choices made while building it, what
was tried and dropped, and what's still open. `README.md` says what each
feature does; this says why. Read it before changing a feature, so a rejected
idea isn't tried again by accident.

Plans not built yet have their own notes: `docs/route-modes.md` (a "Save
time" route mode).

## Look and feel

- **Classic, not "an addon".** Controls match the addon's own style: red
  panel buttons, small icon buttons, gold headings, the game's own menus
  (MenuUtil) for dropdowns. Borrowed game widgets that looked out of place
  (the game's filter dropdown, Scan off on its own) were replaced with the
  addon's own style.
- **Thin lines are one screen pixel** (2026-11-23): the dividers, the
  favorites line, the Cheapest Route separator and the gold graph's grid
  are sized with PixelUtil to one whole pixel at the current scale, set
  again when the UI scale or screen size changes. Set 1 high, a line could
  round to no pixels at a scale where 1 is less than a pixel (windowed, a
  smaller resolution) and vanish, some dividers drawing and others not.
  That alone didn't stop the Shopping List's divider lines vanishing after
  a resolution change: each line had one end on the page and the other on
  the title's side (its middle, from its font), so its two ends could sit
  a fraction of a pixel apart, or on a title not measured again yet. Both
  ends of both lines are now on the page at one height, either side of the
  title's measured width.
  Still vanishing after that, so pixel snapping is turned off for these
  lines too (SetSnapToPixelGrid false, texel bias 0, as for the gold
  graph's line): in a resized window the game's idea of one pixel can be
  off, and a line it can't snap to a whole pixel is now blended rather
  than dropped.
- **One window, pages as side tabs** (Shopping List, Best Crafts, Profit
  History, Purchase History, Gold). A minimum height keeps every side tab on
  the window.
- **Front and back like any window**: MEDIUM strata (the game's windows' and
  most addons') and toplevel, raised when it opens. Clicking it brings it to
  the front; clicking another window (bags, the auction house) brings that
  one in front of it. It used to be HIGH strata, above everything however
  you clicked. (The secure Open button over Craft: see Crafting.)
- **Opens and closes only when you do**: `/vprofit` (and its tab commands),
  the title-bar button, its close button, Escape (it's in UISpecialFrames,
  so Escape closes it along with the game's other windows, as they close;
  in combat too). It used to open by itself at the
  auction house, bank and a vendor with an order, and on Queue (switching to
  the Shopping List); now Queue just says so in chat.
- **Closes in combat**: the window template's close button closes through
  HideUIPanel, which the game blocks in combat (it silently did nothing), so
  it's rewired to hide the window directly. The window isn't protected (see
  the secure Open button under Crafting), so that works in combat.
- **Not docked**: it's a window of its own (it used to dock beside the
  auction house, bank, vendor or professions window). It opens centered
  near the top of the screen until you move it, then where you left it,
  held by its top left corner either way (by its center, its edges jumped
  as tabs of different sizes switched), including right after a drag (the
  game leaves a moved window anchored by its center until it's re-anchored,
  so pages changing height grew it at both edges). It's only ever anchored to
  UIParent: anchored to a protected window it would be protected too, and
  hiding it in combat would be blocked.
- **Minimap button**: our own small button (the usual round look, from the
  game's own textures, with the addon's coin icon), not LibDBIcon or another
  library: the addon needs nothing but Auctionator. Click opens or closes the
  window on the last tab; drag moves it around the edge (square minimaps
  too); saved for the account; `/vprofit minimap` hides or shows it.
- **Spacing**: the gap between a page's title, its totals line and its table
  is the same everywhere (about 6px between text lines).
- **Table columns** (Columns.lua) never touch, values or headings. Hand-set
  widths kept failing: money columns sized before coin icons and "00s" were
  counted cut "11g 48s 95c" short, and headings got a sort arrow that ran
  into the next one (patched with wider gaps per column). Now one rule:
  a column is as wide as its heading with a sort arrow (whether or not it's
  sorted) and the widest value in the whole list, measured in the game's
  own fonts; 12px between columns; the name takes the rest, at least 160,
  the window widening if needed. Sized first for fixed worst cases (money
  to -999g 99s 99c, totals to -9,999g): never touched, but left wide empty
  columns for everyday values, so now it's laid out again on each refresh
  for what's listed. Not from the rows on screen (the history lists only
  build those, so columns would jump as you scroll, and measuring 10,000
  sales each refresh is slow): each column's lowest and highest numbers
  are found with arithmetic, and one sample per end is measured, with the
  same coins and digits but all nines (12g 05s 07c sizes as 99g 99s 99c),
  so widths change only when a value gains a digit or a coin. The window's
  right edge can move as the list changes (it's held by its top left); if
  that grates, the fix is growing only until the window closes.
- **Dates** are mm/dd, to save space.
- **Money**: two-digit silver and copper after a larger coin (5s 07c), and
  a zero silver kept between gold and copper (1g 00s 38c): "1g 38c" was
  read as 1g 38s, making a correct 57% ROI look wrong.
- **Row tooltips** (tried at the cursor, at the column's left, at the
  row's end): Shopping List rows put the tooltip above the row at the end of
  the item's name, like a Classic item. History rows put it above the row at
  the top right of the column under the mouse, moving with it across
  columns. Buttons keep the usual ANCHOR_RIGHT.

- **One kind of scroll box** (2026-11-25): every list that scrolls (To do's
  box, Best Crafts, Profit and Purchase History, the vendor price lines) uses
  ScrollBox.lua, after the To do box Josh settled on: shaded, padded, as
  tall as its rows up to its most, the scroll bar only when there's more
  than fits. The rule is in `docs/ui-design.md`. A list that's a page's
  main content (Best Crafts, Profit and Purchase History) fills its page
  instead, Josh's call: its box always its most rows tall, kept when empty,
  with Profit and Purchase History's "nothing yet" notes inside it. The
  bar's range (the slider the mouse wheel moves) is set with the box, and
  set back whenever the game's template changes it: the game can pass an
  older, longer list's range (after a filter cut Best Crafts short, its bar
  came back and the wheel scrolled on into nothing), so the box goes by
  what it was placed with, not what the game says.

- **Every table like Best Crafts'** (2026-11-25), Josh's: every heading
  sorts (click again to reverse, saved per character; names start A to Z,
  dates newest first, numbers most first), rows are Best Crafts' 22 tall
  and lit under the mouse with the quest log's highlight, in the same fonts,
  laid out by Columns.lua. Profit History's Sales and Purchase History
  gained sorting (Best Sellers had it) and went from 18 rows of 18 to 15 of
  22, about as tall as before. The heading, sort and highlight helpers live
  in Columns.lua so the tables can't drift apart.

- **The selected side tab's glow** (2026-12-05): it showed as a black
  square over the icon. `SetCheckedTexture` takes only the texture (its
  "ADD" argument was ignored), so the glow was drawn plain; the blend mode
  is now set on the texture itself.

## Best Crafts

- **Professions button** (left of Scan): made to be clicked again and
  again, opening each of your professions in turn and closing the window
  with the last click, so every profession's recipes and skill-up colors
  are saved. Opening goes through the same secure cover as the Shopping
  List's Open button (an addon can only open a profession by casting its
  spell from a secure button); closing is C_TradeSkillUI.CloseTradeSkill,
  which needs no secure button (TradeSkillMaster closes it the same way on
  Forever). After each click it waits until that profession is open *and
  saved* before the next click counts, so fast clicking can't skip one
  (3s, then the same one can be tried again). The open profession is
  skipped (its spell would close it). Professions come from GetProfessions,
  without the skill lines that have no window (Herbalism, Skinning,
  Archaeology). Fishing is included: Forever gives it a crafting window
  (Camping), opened by casting Bait and Tackle (1278067), its first
  spellbook entry; "Fishing" (7731) casts a line. Seen in game with a /run
  of Fishing's spellbook entries, and confirmed in game (2026-11-16): the
  button opens Fishing's window. A 1s rest after closing, so the click after Close
  doesn't open the first profession again.
- **Minimum profit and ROI** are boxes on their own row under the search,
  not Filter menu entries: they take exact amounts, and typing in the
  game's menus is fiddly (they close when they lose focus). Presets plus a
  "Custom..." popup in the menu were offered and turned down for that
  reason. First tried on a row under the search with the game's own money
  input (the auction house's gold/silver/copper boxes, coins inside): it
  didn't look good; then plain boxes with units after them, cramped. Now a
  row under the list, above the notes: number boxes made like the search
  box (same template, height, font, text from the left, the same 14px gap
  as the search box beside the Vendor tab), each unit inside at the right
  (a small coin icon or %) with the text inset short of it, showing 0,
  which is no minimum (a box left empty goes back to 0). Boxes only as
  wide as their digits need (gold and ROI up to 4 digits), nearly
  touching; the row is the window's bottom line with the notes just above
  it (swapped from notes-last), both held at the bottom, so
  they stay there when the window is taller than the list needs. Applied as you type; ROI compared as shown (whole
  percent); unpriced recipes hidden while either is set; the red X clears
  them with the filters. Confirmed working in game (2026-11-16).
  **Min profit/hr** (2026-11-18) between them: gold and silver boxes only
  (copper is noise at an hour's scale, and the row was getting long);
  recipes with no Profit/hr can't meet it. The window's minimum width now
  follows the row (labels measured, plus room for the size grip), so the
  boxes never run past the window when the columns are narrow. The
  4-digit boxes narrowed from 52 to 47 (a gap showed before the unit);
  2-digit ones tried at 33 scrolled "99" out of sight in game, so they
  stay 36. Min profit's copper box was dropped too (Josh): copper is
  noise next to the rest; copper saved before is left out.
- **Every profession, window closed**: Best Crafts lists the saved recipes of
  every profession you've opened (each is saved when its window opens), ranked
  together: gold is gold whichever profession made it, and the cross-profession
  view is the useful one. A one-profession picker was considered and dropped
  for that. The Filter menu has a Professions section (all ticked at first,
  unticked ones count as filters, the red X ticks them all again); the title
  names the profession when only one is shown. Opening it from a profession's
  title-bar button leaves the ticks alone: the window doesn't change things by
  itself. Live prices are per item; a scan "covers" the professions it looked
  up, for the "Live prices from" line.
- **Rankings are cached** (2026-11-18). They weren't at first (about 11 ms
  for 450 recipes in the test harness), but crafting with Best Crafts open
  stuttered: each craft fires a burst of events (cast start and stop, bags,
  money, the profession's list updating, the recipes being saved again),
  each redrew the tab, and each redraw ranked every recipe again, with
  price lookups through Auctionator for every item in every tree. A craft
  changes nothing the ranking uses. Profiled on Josh's saved recipes (299,
  6 professions): a redraw went from about 6.7 ms to 1.5 ms in the harness;
  in game the price lookups cost more, so the saving is bigger. Kept per
  professions and tab, and started over when: the saved recipes change for
  routes (Recipes.Version; the profession's list is saved again after every
  craft, but only a recipe, what it makes or what it uses changing counts,
  not skill-up colors), prices change (Auctionator's DB update callback,
  live lookups, a vendor opening or closing, recorded vendor prices), or
  after a minute, in case a price changed with nothing to say so. Never
  kept while item info is still loading.
- **Fewer, cheaper redraws** (2026-11-20): crafting still stuttered after
  the cache: profiled on Josh's 299 recipes, each craft still redrew Best
  Crafts about 9 times (~10 ms each in the harness, more in game), because
  the Shopping List's events (casts, bags, money, the profession's list)
  and its plan changes redrew whichever tab was up, and every redraw set
  the text of all ~244 rows. Now: those only redraw the Shopping List;
  Best Crafts redraws for what it shows (the order for Q, sales for 7d,
  not a craft's cost bookkeeping; recorded vendor prices; the professions
  window and auction house opening or closing; the recipes saved after a
  craft, once). Only the rows in view are filled in, the rest as they
  scroll into view. History.Heat() is asked for once per redraw. Then the
  last one went: the recipes saved after a craft (the profession's list
  updating) are saved "light": recipes already saved keep what they make
  and use (it doesn't change) and only their skill-up colors are read
  again, and nothing is redrawn unless a color or recipe changed. Opening
  the window still saves in full, and redraws (the Professions button
  waits on that save). A craft that neither raises your skill nor counts
  down your order now redraws nothing on Best Crafts: under 1.5 ms of
  work in the harness, down from about 90.
- **Skill-up colors** are only reported for the open profession, so each
  recipe's color is saved when its window is open, and shown for the others
  as of their last opening (possibly out of date). Josh wanted that said: a
  note in the Filter menu under the colors, and a line in a recipe's tooltip
  when its color is a saved one. The menu note is two short lines ("Closed
  professions: / colors as last seen."): the game's menu doesn't wrap and is
  as wide as its widest line, and a one-line note made it far too wide.

- **Profit/hr** (2026-11-18), right of Profit: profit per craft x 3600 /
  the seconds one craft takes along its cheapest route: its own cast plus
  every craft below it on the route, as a share where a step makes more
  than is needed (first version counted only the recipe's own cast, which
  overstated recipes whose route smelts or crafts reagents; Josh caught
  it). A craft on the route with no cast time gives a dash rather than
  being left out (VendorProfit.CastSeconds, shared with the Craft step's
  time). Just the casts, like the Craft step's time: no allowance
  for the gap between crafts or walking to a station, and no account of
  how many would sell (7d is beside it for that). Worked out with the
  ranking (cast times don't change), a dash with no cast time; sorts with
  those last. Money shown with two coins, like the other money columns.
- **Two coins in the list** (2026-11-18): the Investment and Profit columns
  were running out of width, so amounts in gold drop their copper. Cut
  off, not rounded: Josh would rather underestimate. Best Crafts only (the
  history tabs keep their copper, at Josh's choice); sorting, filters and
  minimums use exact amounts; tooltips and the Shopping List (money about
  to be spent) keep the copper. Silver keeps its two digits after gold.
- **Per craft, not per item** (2026-11-18): Josh weighed showing the money
  columns per item (easier to read at a glance; "3000 shells sold" next to
  per-craft money felt off). Kept per craft: Investment is what you really
  spend (you can't make 23c worth of Thorium Shells, only 45s 58c), Profit
  is what a cast earns, and +, Q and the Shopping List all work in crafts;
  ROI is the same either way. The worry that per item would round to 0c
  mostly didn't hold for his recipes (shells: 23c and 15c each), only for
  cheap ammo. 7d and AH stay in items (market numbers: buyers buy items),
  and "crafts' worth" for 7d was dropped: rounding up made 1 mean a
  different number of items per recipe, and decimals (0.3 crafts) read
  badly. Per-item figures and "Makes N per craft" are in the row's
  tooltip instead, under half a copper shown as "<1c". The hot rule's
  minimum counts separate auction sales, not items, so one buyer of a
  stack can't make an item hot. Revisit per item if this still feels
  wrong in use.
- **Turn-ins** (2026-11-21): Thorium Shells can be handed to an NPC for
  Thorium Headed Arrows, 200 for 200 (repeatable quests 7342, Ironforge,
  level 52, and 7341, Orgrimmar, listed as 60). Josh wanted to see when
  arrows pay as well as or better than shells, to sell both. Priced as a
  recipe under a "Turn-ins" heading of its own (anyone of the level can
  do it, so it isn't tied to knowing the shells recipe or to
  Engineering), with a negative recipe ID (the arrows' item ID) so it
  can't clash with a spell. Pricing only, on purpose: queuing it would
  need the Shopping List to plan a quest hand-in and Profit History to
  carry the shells' cost to the arrows, special cases for one item, so
  that waited (see "Turn-ins queued" below). Profit/hr counts
  only crafts below it, a dash with none. The tooltip compares crafting
  the shells for the same 200. A table in TurnIns.lua, so another
  turn-in is one entry.
- **Turn-ins queued** (2026-11-22): Josh queued Thorium Shells meaning
  arrows, so the shells went into the Post Queue and the arrows had no
  cost. Now the arrows row has + and -: the order holds the turn-in like a
  recipe (its negative recipe ID), Plan puts it in plan.handIns instead of
  crafts (so the Craft button and Crafter never see it), To do shows a
  Hand in step after Craft with no button (addons can't hand in quests),
  and QUEST_TURNED_IN with the quest's ID counts the order down (queuing
  the arrows to post) and passes the shells' cost to the arrows through
  History.Crafted, as a craft's. Not queued, a hand-in still passes the
  cost on and swaps shells waiting in the Post Queue for arrows. Shells
  crafted on the way aren't queued to post (only the order's own outputs
  are).
- **Row highlight** (2026-11-19): the row under the mouse is lit with the
  game's list highlight (the quest log's UI-QuestTitleHighlight, added),
  drawn on the list under the text and buttons. Found by the same
  every-frame check as Ctrl (the number columns don't take the mouse, so
  there's no OnEnter for most of a row), only over the rows in view.
- **Cheapest / Exact buttons** (2026-11-18): the list's pricing mode, a
  second pair of red toggle buttons beside Auction / Vendor (how you make
  it, beside how you sell it: they change the same columns), the search
  box narrower for them. Considered and passed over: a Filter menu entry
  (a mode, not a filter: it would muddle the count and the reset X, and
  be hidden), the bottom row (far from the numbers), one button that
  flips (a lit pair reads better and matches Auction / Vendor). Ctrl now
  means "the other way": it shows, queues (Ctrl-click +) and unqueues
  (Ctrl-click -) whichever mode isn't picked. Rankings are kept per mode.
- **Ctrl: the exact recipe** (2026-11-18): holding Ctrl with the mouse on a
  row reprices that row as the exact recipe (Route.ForRecipe with exact:
  direct reagents bought, never crafted; BestCrafts.Exact), and Ctrl-click
  + queues it exact. Only the row's numbers change, never its place or
  whether the filters pass it: Josh asked that it not reorder, and a row
  jumping or vanishing under the mouse would be worse. The row is found
  by position (an unclickable frame over each row, checked each frame
  while Ctrl is held), since no event says the mouse moved between rows
  over the number columns, which don't take the mouse. The column widths
  take the exact numbers into account, so they're never cut short. The
  name gets the Queued list's "(exact)" mark so you can tell which view
  you're seeing, and the name's tooltip mentions Ctrl. Ctrl-click - takes
  off the exact entry only; a plain - takes off the newest entry of either
  kind, as before.
- **Resizable height** (2026-11-18): a size grip (the chat frame's) in the
  bottom right corner sets how many rows the list shows, whole rows only
  (no row cut off), height only (the width follows the columns). Dragging
  works the rows out from how far the mouse moved, not the game's frame
  sizing (StartSizing), which would fight the height Panel.Refresh sets.
  Fewest rows: enough for the side tabs (Panel.MinHeight); most: down to
  the bottom of the screen. The list is now always that tall, even with
  fewer recipes (it used to shrink to fit, up to 14): a window you sized
  shouldn't jump as you search or filter, and the grip shouldn't move out
  from under the mouse. It always leaves room for the favorites' divider
  gap, so starring something doesn't change the height either.
- **Favorites** (2026-11-18): a star before the name. First in a column of
  its own (a column gap before the names, out past the heading): it looked
  misaligned. Then by the - and + buttons: Josh preferred it on the left.
  Now it's the first thing in the name column, where the "Recipe" heading
  starts, 4px before the name and centered on its line; every name is
  indented by the star's room whether its star shows or not, so the rows
  line up. At 14px it looked off-center next to the item icon, so it's
  the icon's size: the font's height (an inline |T:0|t icon's), in the
  atlas's own shape. A gold line (the Shopping List divider's color)
  between the favorites and the rest, only while there are both. Drawn on
  the boundary between two rows it sat closer to one than the other, so
  the rows after it move down 7px: with the 2px a row's buttons leave
  free, that's 4px, the line, 4px. Favorites are listed
  first, each group (favorites, then the rest) sorted by the chosen column,
  unpriced favorites after priced ones but above everything else. A bare
  star, not a red icon button: a third button on every row next to - and +
  was too much. Empty stars show only while the mouse is on the row, faded
  (as TradeSkillMaster's crafting list does), so the list isn't 14 rows of
  outlines; a favorite's star always shows. The texture is the auction
  house's favorite star atlas (`auctionhouse-icon-favorite`), desaturated
  when off; the star raid marker if the client lacks that atlas. Saved per
  character by recipe ID (`bestFavorites`), like the filters. Filters and
  search still apply: favorites go first, they aren't exempt.
- **Columns**: Recipe (the favorite star first), Investment, Profit,
  Profit/hr, ROI, 7d, AH, Q, then **-** and **+**.
  No rank numbers (they took space and meant little once you sort and
  filter). Clicking a recipe's name shows it in the professions window (only
  while it's open); the magnifying-glass button was removed for that.
  Hovering the name shows the item's Best Sellers figures over all time
  (not Profit History's range, which would be a hidden setting here), with
  profit and both ROIs, placed like an item's tooltip.
- **Q (queued)** went through several tries before a column stuck: "x2" after
  the name (hard to see, and next to + it read as "add 2"), "(2 queued)"
  (too long), a bag icon, a gold row highlight, a centered "Queued"/"#"
  column (looked offset). Final: a narrow right-aligned "Q" column at the row's
  end, a gray dash for none, sortable. **AH** (your auctions of the item)
  works the same way. Both sort every recipe, priced or not, ties keeping the
  profit order.
- **Hot crafts** (2026-11-17): Best Crafts showed profit at today's prices
  but nothing about what actually sells. Josh asked for a "this item is
  HOT" indicator from a rolling average. Chosen, after trying rules against
  his real history (664 sales over ~10 days on Josten): **heat** = each
  auction sale's profit, weight halving every 7 days, added up per item;
  **hot** = top fifth (rounded up) of items with positive heat that also
  had 2+ separate auction sales in the last 7 days (first 2+ items: one
  buyer of a stack of 200 passed it alone, so changed to sales). Why each part:
  - Exponential decay, not a fixed window: nothing falls off a cliff on
    day 8, and recent sales count most. 7-day half-life: shorter made one
    lucky day hot; longer was slow to notice a new seller.
  - Profit, not units: units made Solid Sharpening Stones (hundreds sold
    at ~2c profit) the hottest thing; profit is what the tab ranks by.
  - Auction sales only: a vendor buys anything, so vendor sales say
    nothing about demand.
  - Relative (top fifth of your own sellers), not a gold threshold: works
    for small and big sellers alike, with nothing to set.
  - At least 2 sales this week: without it a single big sale (a 20g
    Dragonling) made an item hot.
  The marker is the count in a new **7d** column (units sold at auction in
  the last 7 days), in orange for hot ones, not next to the name: names are
  cut short to fit, so a marker after them could be cut off, and two icons
  before the name looked cluttered. A flame icon (Fireball's, before the
  count) was tried first and dropped: Josh found it distracting. Orange
  (the game's legendary color) rather than a row highlight: it marks the
  number without competing with the skill-up colors on the names. The tooltip gives the week's count and profit a day lately
  (heat x ln 2 / 7, the rate that would give that heat if steady). A "Hot
  only" filter. Worked out from the history, cached until it changes (and
  hourly, as sales age). Sales past 8 half-lives (under 1/256 weight) aren't
  read; ones rolled up into daily totals count their day's auction share.
- **Item info not loaded yet** (the first time a profession's list shows):
  each item is asked for once, and the list redraws once per batch, 0.2s
  after items start arriving (`VendorProfit.RedrawWhenLoaded`, used by every
  list). It used to redraw per arrival and ask again on every redraw, so
  redraws doubled with each missing item (10 items: 1,024 full re-ranks) and
  a big profession froze the game.
- **AH counts** come from your owned auctions, which the game only lists at
  the auction house: read when it opens and after you post or cancel, saved,
  and shown as of your last visit. Asked for once things go quiet (after
  the last of a run of posts or cancels) and never while the Post step is
  posting (2026-11-25 review): a multisell asked after every auction, using
  up the auction house's requests the posting needs.
- **Auction tab is the default**: it's what the tab is used for most.
- **Search** filters as you type (no Search button). **Filter** is a red
  button opening the game's checkbox menu under the button (not at the
  mouse); clicking it again closes it. The reset X is grayed out, not hidden,
  when no filters are on. Skill-up colors follow the professions window;
  trivial recipes stay white, not gray.
- **Shift-click + or -** queues or unqueues five (`SHIFT_STEP` in Core.lua).
- **Scan** looks up live prices with one batch request
  (`C_AuctionHouse.SearchForItemKeys`) instead of a search per item.
  **At most 100 items per request: more disconnects you from the server.**
  It was 200 once and kicked the player to the login screen.

- **and / or between the minimums** (2026-11-25), Josh's idea: the word
  between each pair of minimums is a toggle, and clicking either switches
  both (one setting), so the row reads as the rule it applies ("Min profit
  1g or Min profit/hr 5g or Min ROI 20%"). Small red buttons like the
  page's others: gold text that turned white under the mouse was tried
  first and didn't look clickable.
  A box at 0 is no minimum either way (with or, it would otherwise let
  everything through). Saved apart from the minimums; the red X sets it
  back to and.

## Shopping List

- **Post step** (2026-11-22), Josh's manual posting automated: after Craft,
  what the order crafted (queued recipes' outputs, noted as each craft
  completes; not reagents crafted on the way; not recipes queued from the
  Vendor tab, which order entries now remember) is posted at the lowest
  listed price, all of it, shortest duration, one click an item (the game
  only posts in a click; it posts several items that don't stack in one
  call, as Auctionator's multisell does, so one click for those too: I
  first said otherwise and Josh corrected it). Price lookups retry after
  3s (his "sometimes it hangs"). Pricing, his rules: match the lowest;
  bait = 3 or fewer at a price over 20% below the next, skipped up to
  twice; nothing listed = f(x) = x + min(x, x^0.7) in gold, cut to whole
  gold (fits his 1->2, 3->5, 10->15, 30->40 exactly; Josh wanted a
  formula, not price bands, and the first version rounded the step to
  1/2/5 steps, which jumped at band edges, so it's smooth now); never
  seen = skipped. Below cost after the cut (Profit History's recorded
  cost) needs a second click. The step stays after the order is done.
  Duration index 1 assumed to be Forever's 2 hours (to check in game).
  For a gut check, the cheapest few prices found (and how many at each,
  the bait marked) show under the price. Josh asked about bringing up the
  Sell tab instead: Auctionator replaces it (and this addon only reads
  Auctionator), and driving the game's own Sell tab from addon code risks
  blocked-action taint on its Post button, plus an extra search per item;
  the listing line shows the same from the search already done.
- **Post Queue** (2026-11-22), Josh's design: "Queued" became **Crafting
  Queue**, and a **Post Queue** section under it lists what's to post with
  counts, - and + (five with Shift, 1 up to what's in your bags) and x
  (off the queue: keep it), replacing the Post step's Skip, which could only
  skip the item being priced, and only at the auction house. Posting posts
  the queued count, not everything in your bags. FIFO: new items go last.
  The listing line moved into To do's box (one row per price) instead of a
  second scroll box. Saved as postQueue (the first version's toPost set is
  turned into it, each at what's in the bags).
- **The Post Queue follows your bags** (2026-11-26): a queued count only
  went down when posted, so items that went some other way (used as
  reagents, handed in, vendored, posted before the queue existed, counted
  twice by the Open All bug) kept their counts: Josten's queue held 16,642
  Thorium Headed Arrows and 1,000 Thorium Shells. Crafting or buying any of
  them as a reagent then put them up to post. Now the queue is never more
  than what's in your bags: trimmed SETTLE after the last bag update,
  leaving alone an item just queued (still landing) and the one being
  posted, and not in the first moments after login. Banked items come off
  too; the Post step only posts from your bags.
- **...but not across a loading screen** (2026-11-29): Josh's queue was
  empty after a battleground. Unconfirmed in game, but the likely cause: a
  trim waiting on the bag updates of leaving the world ran while the bags
  read empty (the game reports 0 gold then too), and an item at 0 comes off
  the queue for good. Now nothing believes bag counts from leaving the
  world until 10 seconds after entering it again (Inventory.IsReady), and
  what was skipped runs then (InventoryReady). The same gate covers Profit
  History (stock would all go missing and come back out of order) and the
  order's purchases in the mail (bags filling up again looked like them
  arriving).
- **Posting for as long as you last did** (2026-11-26), Josh's: he posts
  one item for 8 hours by hand and wants it reposted the same way. The
  mail an auction comes back in doesn't say how long it was up, so every
  post is watched instead (hooks on C_AuctionHouse.PostItem and
  PostCommodity, which the Sell tab, Auctionator and the Post step all go
  through, as TradeSkillMaster does) and its duration remembered per item.
  Only longer-than-default ones are kept (postDurations); posting at the
  default forgets it, so going back to 2 hours sticks. The Post step's
  price line names a longer duration, for its bigger deposit. Rejected: a
  duration setting per Post Queue row (more clicks, and it wouldn't learn
  from how he already posts).
- **Reposting what comes back** (2026-11-22): an auction mailed back,
  expired *or* cancelled (Josh cancels undercut auctions to repost them),
  is queued again for the count that came back, when its item is taken
  (TakeInboxItem or AutoLootMailItem, which the mailbox's Open All uses).
  Any auction, not only ones the addon posted: he reposts everything that
  comes back, and it needs no record of who posted what; x keeps an item.
  Matched by the game's own subject text (AUCTION_EXPIRED_MAIL_SUBJECT,
  AUCTION_REMOVED_MAIL_SUBJECT), English if missing. Reading a mail as
  it's taken now prefers the inbox as of its last update when the mail
  there has changed (the emptied one gone and the next moved up: the next
  isn't being taken). **Undone 2026-11-24:** that was the test stub's doing
  (it emptied a mail the moment it was taken); in the game taking is a
  request, so the mail at that position is still the one being taken, and
  the inbox's last update can be from before an emptied mail went. Reading
  that stale one recorded it again in place of the mail really taken: Open
  All recorded one Whitesoul Helm sale three times. The stub now answers a
  take a moment later, as the game does.
- **Pick a listed price to post at** (2026-12-05), Josh's: click a price
  in the Post step's "Listed now" list and Post posts at it instead of the
  one chosen for you; the price in use is marked » there. Clicking only
  picks: posting stays the Post click. (First built as posting straight
  from the row's click; Josh wanted to choose, then post.) Below what it
  cost, a picked price needs arming again, as Post's rule says.

- **Bound copies are never posted or counted** (2026-12-15): Lionheart
  Helm failed to post two days running with only "Internal auction error",
  though Auctionator posted it at once. The trace showed why: Josh's own
  enchanted, soulbound helm was in his bags too, and Post took the first
  copy it found, that one. Now the Post Queue counts only copies that can
  be posted (bound ones left out, so one can't stay queued forever), and
  Post picks a copy that isn't bound and passes the game's own test
  (C_AuctionHouse.IsSellItemValid, as its Sell tab uses).
- **A post's timeout counts quiet time** (2026-11-23): a multisell of
  things that don't stack posts one auction at a time, and can take longer
  than the 15 seconds a post had to finish from the click. Cut short, the
  part posted so far came off the queue, the item came up again for the
  rest, the rest left the bags while it was priced, and it said to post 0
  (a click moved on). Now it gives up only after 15 seconds with nothing
  leaving the bags. Likewise an error message mid-post (it may not be about
  the post) no longer strands it: if the rest leaves anyway, it's posted.
- **Shopping List layout** (2026-11-23), Josh's: Profit first, then the
  Crafting Queue, Post Queue, To do and Already in your bags. Every section
  shows even when empty, with a gray line saying what it's for and when it
  fills (a folded one shows nothing, as before), so the page keeps its shape
  instead of sections coming and going. Spent on this order so far always
  shows, under Items to buy, from 0. The Post step's prices go first in To
  do's box, titled *Listed now: <item>*: posting often starts before the
  other steps are done, and the plain "Post" title didn't say which item the
  prices were for without looking up out of the box.
  To do's box: Josh tried a fixed 12 rows, then a minimum of 6, then 3.
  What looked odd in a short box was the scroll bar (its arrows nearly
  meeting, no room for the thumb), so it now only shows when there's
  something to scroll, which is only at 12 rows, and the box is just as
  tall as its rows again (gone with nothing in it), up to 12.
- **Grouped item auctions are priced per item** (2026-11-22): the game
  shows identical auctions of an item that doesn't stack as one row, quantity
  auctions of one item each, with buyoutAmount the price of one. Dividing it
  by quantity (as if the row were one auction of a stack) priced a row of 4
  Lifelike Mechanical Toads at 4.65g as 1.16g each, in both posting and
  buying. TradeSkillMaster reads a row the same way (one item each, quantity
  auctions); Auctionator uses buyoutAmount as the price as is. Buying takes
  one item a click and leaves the rest of the row; if the row's ID turns out
  stale ("not found" with more up), it searches again rather than dropping
  the rest.

- **Craft step time** (2026-11-18): "Craft (63 min)" (no "~": the game's
  font draws it high on the line, and "about" was longer): the crafts left in
  the plan times each recipe's cast time (C_Spell.GetSpellInfo(recipeID)
  .castTime; a recipe's ID is its spell's, which is how TradeSkillMaster
  times its queue on Forever too), to the nearest minute, at least 1. Just
  the casts: no allowance for walking between stations or the gap between
  crafts, which vary too much to guess. Recipes with no cast time aren't
  counted; with none known, the title is plain "Craft".
- **Two Queue buttons**: under the Cheapest Route (along that route), and
  under Auctionator's Vendor Profit line for the exact recipe: its reagents
  only bought (or taken from what you have), never crafted, as Auctionator
  prices it. An exact entry is its own entry (marked "(exact)"), so the same
  recipe can be queued both ways. The exact button folds to nothing when
  hidden (nothing a vendor buys), so the Cheapest Route doesn't move down.
- **Queued rows**: - + and a red X; clicking the name shows the recipe; the
  name is red when neither vendor nor auction makes money; the tooltip shows
  the item's cost and both profits. A profit box was tried and removed.
- **Buy anyway** only appears when neither selling to a vendor nor at
  auction makes money.
- **To do's items scroll**: a big order made the window run off the
  screen. The steps (with counts and buttons) and the next craft stay at
  the top; their items scroll in a box under them, at most 12 rows, on a
  darker background with 6px of padding. The
  buttons stay out of the box so they never scroll: the secure Open
  Profession cover has to sit exactly on its button, which a scrolled-
  away button would break. A single "next step" button instead was
  weighed and turned down: steps happen in different places (auction
  house, bank, a forge), so it would hide the one you need where you are.
  When a step finishes, the next moves up into its place, so clicks stay
  in one spot; a step that just moved into the place of one that's gone
  ignores clicks for 0.5s (and the cover waits as long), so a click meant
  for the finished step doesn't buy, take or craft by accident. Steps that
  only shifted (a line added above) aren't held. Folding To do now folds
  only the box, so Buy and Craft never disappear.
- **Every section folds away**: Queued, Profit, To do and Already in your
  bags are all dividers (title between lines, a plus or minus sign) that
  fold on a click, remembered per character, a folded one saying how many
  rows it holds. (Queued and Profit used to be plain headings; only the
  bags folded, saved as bagsCollapsed, carried over.) Scan, which sat on
  the Profit heading, moved to the page's title line ("Shopping List"),
  where Best Crafts has its Scan: it's for the whole order, and stays
  reachable with every section folded. With To do folded there's no Craft
  button, so the open-profession cover goes too (it's only ever over a
  Craft button that's shown).
- **Buy before a scan scans first**: a grayed-out Buy pointing at Scan was
  friction. Buy with items queued since the last scan scans just those.

- **One status line** (2026-12-07), Josh's: buying, the bank and posting
  each kept their last message, all shown at the bottom, so "Posted 2
  Arcanite Rod" stayed under every purchase after it. Now only the newest
  shows; a part clearing its message (a new Buy, Post or Scan) counts as
  newest too, so an older message doesn't come back.

### Buying: what the game allows

- **A price quote (StartCommoditiesPurchase) only works from a click.** Asked
  for in code (after a scan, as a retry), the game ignores it or blocks it
  ("Interface action failed because of an AddOn"). So quotes are never asked
  for by themselves: Buy before a scan scans, then says "Prices are in. Click
  Buy for ...". Confirm (ConfirmCommoditiesPurchase) is a click too.
- **The game is briefly busy after a purchase** and silently drops requests
  sent then. Buy and Confirm are held (grayed, "Waiting a moment...") until
  `IsThrottledMessageSystemReady()`, so a click always counts.
- **A dropped quote** (the throttle's dropped-message event within 1s of
  asking) is reported at once; one that never comes, after 10s. Either way
  the player clicks Buy again.
- Tried and reverted: waiting for the throttle and re-asking for a quote
  automatically, and re-searching the item after 4s. Both moved the request
  out of the click, which made things worse.
- **Secret chat lines** (2026-12-03: 349 errors in one evening, "attempt to
  compare local 'text' (a secret string value...)" at OnSystemMessage's
  `text == nil`). Forever's API docs mark `CHAT_MSG_SYSTEM` as
  `SecretInChatMessagingLockdown`: its text is a secret value during a PvP
  match, a boss encounter or a Mythic+ run, and anywhere in a dungeon or
  raid, and an addon can't touch a secret at all, not even compare it with
  nil. So every handler that reads event text asks `VendorProfit.CanRead`
  first (the game's `canaccessvalue`, which its own chat code checks before
  running an addon's chat filter) and leaves a secret alone: the chat and
  error handlers in Shopper and Poster, and both temporary traces (which
  write "<secret>"). Win detection loses nothing: chat is only secret where
  the auction house can't be open, and the auction house events
  (notifications, purchase completed, bids, canceled) are never marked
  secret. Of the other events the addon listens to, only the spellcast ones
  can be secret, and only for units other than the player, which it doesn't
  register. `UI_ERROR_MESSAGE` isn't marked secret but is checked the same
  way, in case that changes.

- **Items that don't stack** (gear: Green Leather Armor as a reagent) used
  to be listed as "buy yourself". Now they're bought too: the scan reads
  each single auction (with a buyout, not yours; bid-only ones skipped, the
  panel never bids), cheapest each first, and one click buys one auction
  outright with `PlaceBid` at its buyout, as Auctionator does. No Buy and
  Confirm: there's no quote, the buyout is fixed and on the button. Bought
  on the "auction won" notification; failed on an error message. "Item not
  found" (someone else bought it first) drops that auction and Buy goes on
  to the next cheapest without a new scan; any other error scans the item
  again; no reply in 15s says so, and a late win is still recorded.
- **Only from the latest search**: the first try said "not found" for every
  auction and bought nothing. The auction house only sells an auction from
  the latest item search, anyone's, and the scan had searched other items
  since (TradeSkillMaster searches the item again before every buy for
  this reason). Every search is watched (a hook on SendSearchQuery); when
  the latest isn't the item's, Buy searches it again first and says so,
  and the next click buys. Buying several of one item in a row needs no
  new search. Confirmed in game (2026-11-16): gear is bought, and the
  "won" notification records it.
  Unconfirmed in game: whether a search finds suffixed versions of an item
  ("of the Monkey").

- **A scan outlives the auction house, for an hour**: Mithril Casing with
  nothing listed was planned as crafted at the auction house (right), but
  closing it wiped the scan, so the plan went back to Auctionator's last
  price and put it on the Buy list again, and at the auction house it
  "disappeared without buying". Now the scan's listings and batch prices
  are kept after closing for KEEP_SCAN (1 hour), until the next scan
  replaces them; after that, Auctionator's prices again. And when a scan
  drops something from the Buy list for having nothing listed, the panel
  says so.

### Scanning: sharing the auction house

The auction house is shared with its own Browse tab and other addons
(Auctionator, TradeSkillMaster), which send requests too, especially as it
opens.

- **Browse results are one shared slot.** When another addon's results
  replace the batch lookup's, it's sent again a second later (twice at most)
  instead of waiting out 15s.
- **Dropped searches** (the throttle's dropped-message event) are sent again
  at once instead of waiting out 10s.
- **The server answers at most 100 item searches a minute from all addons
  together**, and drops the rest silently. Every addon's searches are counted
  (hooksecurefunc on SendSearchQuery) and ours wait for room.
- **Items whose info never loads** don't stall a scan (timeouts).
- **Blocked actions** are reported in chat with the function's name, since
  the game's own message doesn't say. Kept on for now while the buying
  fixes prove themselves; may later be limited to blocks blamed on Vendor
  Profit. (A block blamed on Auctionator while cancelling auctions was
  Auctionator's own CancelAuction, not ours.)

- **Planning when it's seen** (2026-11-25 review): bags changing with the
  Shopping List not up only forget the plan, worked out again when next
  needed, rather than planning the whole order on every bag update.
  Player-only cast events (RegisterUnitEvent) and one settle check after a
  run of bag updates, instead of one per update, for the same reason.

- **Any sign a single auction was bought counts** (2026-11-25): on
  Forever, buying gear (Ultrasafe Transporter) put the item in the mail
  but the "auction won" notice never reached the addon, so every purchase
  waited 15 seconds and said "No reply". Now the notice (plain or
  formatted), AUCTION_HOUSE_PURCHASE_COMPLETED for that auction, BIDS_UPDATED
  or the chat line ("Bid accepted.", "You won an auction for ...") each
  count, the first one recorded. TradeSkillMaster takes the bids list or the
  chat line as the answer to a buyout. Which one Forever sends is
  unconfirmed.
- **...and so does the auction going** (2026-11-28): the Transporter still
  said "No reply". TradeSkillMaster also takes AUCTION_CANCELED as a
  buyout's answer, and notes that buying from a row of identical auctions
  takes the bought one off (AUCTION_CANCELED with its ID) and gives the rest
  of the row a new ID in the same moment (ITEM_SEARCH_RESULTS_UPDATED with
  it). Both are followed now: AUCTION_CANCELED for the auction being bought
  counts (your own auctions fire it too, with other IDs), and the row takes
  the new ID so the next buy isn't "not found".
- **Still: the first click buys nothing** (2026-11-28): no gold taken, no
  error, and the next click (after the "No reply" and a new search) buys.
  Unexplained. Three changes: the auction's ID is read again from the
  game's results at the click, in case they changed after the scan; a
  buyout the game drops is said at once instead of after 15 seconds; and a
  temporary trace (VendorProfitCharDB.buyTrace: each PlaceBid and every
  auction house event in the 20 seconds after it, plus every search) to
  read what Forever actually does. Take the trace out once it's known.
- **Answered by the trace** (2026-12-04): all 11 buyouts traced were
  answered with AUCTION_HOUSE_PURCHASE_COMPLETED and the formatted "won"
  notice for that auction ID (and BIDS_UPDATED just before), 0.4 to 1.8
  seconds after the bid. The "first click does nothing" is the search
  again (the latest-search rule above), as designed. The trace stays until
  the fix below is seen working in game.
- **A buyout is never called failed early** (2026-12-04): Josh clicked Buy
  twice on Guardian Gloves; the second said "The auction house was busy and
  didn't buy" but bought them, and the plan then wanted another pair. The
  trace: a dropped-message event 0.3s after the bid (taken as the bid
  being dropped, so the purchase ended and Buy came back), then the win
  1.3s later, which no longer had a purchase to record. The throttle's
  dropped event doesn't say which request it was. Now a dropped event
  never ends a buyout, and an error message only counts as the answer if
  no win comes within BID_SETTLE (3s) of the bid; until then Buy stays
  held. Wrongly saying "failed" is what lets a second click over-buy, so
  every doubt waits for the real answer (or the 15s timeout, which says to
  check the mailbox and still records a late win).

## Crafting

- **Picking which craft goes first** (2026-11-30), Josh's: click a craft in
  To do's box and Craft is about that step alone until it's done. Clicking
  it again used to undo the pick; since 2026-12-05 it keeps it (Josh's: a
  stray second click must never change what's crafted). Picking another
  moves it. Only a step no other step in the plan feeds (it needs none of what
  they make) can be picked, so the order never sends you to craft something
  whose reagents aren't made yet. Not saved: the plan changes as you craft
  and buy, so an old pick would mostly be stale after a logout.

- **Nothing in the professions window** (2026-11-29), Josh's choice: he no
  longer used what the addon added there (the Vendor Profit line and the
  Cheapest Route section under Auctionator's lines, their Queue buttons,
  Search, and the Vendor Profit button in the title bar), so it all went and
  everything lives in the addon's window. Best Crafts covers it: its Vendor
  and Auction tabs price every recipe, cheapest or exact, + queues one, and
  Scan looks up a profession's whole tree. Recipes are still saved when a
  profession opens; the route tooltip's tree went with the section. Entries
  below that mention the crafting screen, the route tooltip or Search are
  history.

- **Only professions you still have**: a dropped profession (Mining
  unlearned) kept its saved recipes and routes went on smelting bars you
  could no longer make, so the "cheapest" route wasn't one you could
  follow. Now routes, Best Crafts and the route tooltip use only saved
  professions the game lists for you (GetProfessions, by skill line or
  name), re-checked on login and when skills change (SKILL_LINES_CHANGED).
  The saved recipes are kept, not deleted: they count again if it's learned
  again. Just after logging in the game lists no professions yet, so while
  it lists none every saved one counts (a character with no professions at
  all is the one case this can't tell apart). Confirmed in game
  (2026-11-16): Josten's dropped Mining no longer shows or counts.

- **Opening another profession** needs a secure button. It's a separate
  invisible overlay laid over the Craft button at screen coordinates, never
  anchored to the panel (that would make the panel protected in combat). It's
  there only while the mouse is on the Craft button, in DIALOG strata above
  every window. It used to sit in the panel's strata, just above the Craft
  button by frame level, so a window in front of the panel would cover it:
  but once the panel was raised to the front (on opening, or a click), it
  ended up under the Craft button, and clicks hit the plain button and
  opened nothing. Above everything but only under the mouse, it's on top
  however the window was raised, and it can't open a profession through
  another window over the panel, since the mouse never reaches the Craft
  button there. It hides in combat and after a click (until the profession
  opens or 3s pass).
- **It used to get left behind** when the window moved without redrawing
  (a docked window moving, back when it docked; height change while
  centered; alt-tab display
  changes): clicks hit the plain button and nothing opened. It now follows
  the button (checked every 0.1s), is put back under the mouse on hover, and
  is re-placed on display or UI-scale changes.
- **Which step comes next**: only steps you have the materials for; among
  them one at its crafting station (Anvil, Forge, Cooking Fire) or needing
  none, then ones the game can't vouch for, then the rest. Away from the open
  profession's station with nothing else ready: "Needs Anvil nearby".
  Stations are saved with each recipe. Whether the game reports a station
  for a profession that isn't open is unconfirmed: `/vprofit stations` shows
  what it says.
- **Walking up to a station sends no event**, so while a Craft step is shown
  the panel checks once a second and redraws if the next craft changed.

## Profit and Purchase History

- **Costs follow the items** (first in, first out), so each sale has its own
  cost, not today's prices. Bought items cost exactly what was paid. Your own
  items (farmed, owned before, from an alt) cost their market value when a
  craft uses them: the opportunity cost of not selling them, not free.
- **Auction purchases are read from their mail.** A purchase of more than a
  stack comes as one mail per stack, each with the invoice for the whole
  purchase: price each = invoice total / invoice count, times that mail's
  stack. Taking a mail again before the inbox updates is the same mail
  (double click); after it updates, an identical mail is a new one. (The old
  rule, "identical mails within 10s are a double click", skipped four of
  every five stacks and put the whole price on one: Solid Sharpening Stones
  showed a loss. Josten's saved Solid Stone records were corrected by hand
  on 2026-11-11, backup beside the save file; other multi-stack purchases
  from before the fix still carry inflated costs.)
- **Sales**: vendor sales from the buyback list (buying back undoes a sale);
  auction sales from the "Auction successful" mail when its money is taken
  (sale less the cut).
- **Mail is recorded from what arrives, not from the take request.**
  TradeSkillMaster holds a take back until the sender's name loads, and its
  Open All asks again meanwhile; the inbox updating between the two reset
  the "same mail" guard, so one Lionheart Helm sale was recorded twice
  (Josten's record fixed by hand on 2026-11-27, backup beside the save).
  Now a take only notes what it should bring: a sale is recorded when that
  much gold arrives (PLAYER_MONEY), a purchase or returned auction when that
  many items land (BAG_UPDATE_DELAYED); notes nothing confirms go after 10s.
- **Every attachment counts** (2026-11-28): auctions of one item that come
  back together come in one mail, a stack or an item to each attachment
  slot (38 Truesilver Transformers as 20 and 18; 7 Sniper Scopes as 7
  slots), and Open All takes them slot by slot (TakeInboxItem(index,
  slot)). Only slot 1 was read, so once it was taken the rest read as
  nothing, or as slot 1's stack again, which never arrived in full: 18
  Transformers, 2 Scopes and 17 Workbenches weren't queued to post. Now
  the slot being taken is read (every slot for AutoLootMailItem).
- **Items that land are shared out, not matched whole** (2026-11-30): 38
  Transformers came back by mail (the game's own Open All; Josh no longer
  uses TradeSkillMaster) and 36 were queued. A take was matched only once
  all of its stack was in, so any take noted for items that wouldn't come
  (a request made twice, or one for a slot already taken) took the next
  mail's first items as its own, and that mail's take never saw its whole
  stack and was dropped. Which take it was is unconfirmed (the game's Open
  All code isn't here to read); the tests reproduce it with a doubled take. Now
  arriving items go to the waiting takes oldest first, as many as each
  lacks, and a take is reported when it's complete or, short, when it's
  dropped after 10s with what it got. Every item that arrives is counted
  once; at worst, a doubled purchase take puts one stack down at the other
  mail's price.
- **Vendor sells are hooked as well as read from the buyback list.** The
  list holds 12, and once it's full of one stack, selling another like it
  pushes off its twin: the list reads the same, and 13+ identical stacks in
  one visit lost every sale after the 12th. C_Container.UseContainerItem at
  an open merchant (right-click; vendor addons use it too) notes the sell,
  confirmed when the stack leaves the bags (TradeSkillMaster's ledger does
  only this). The list still catches drag-and-drop sells; a new list entry
  matching a note is the same sale, recorded once whichever comes first.
- **Unseen items go missing, not away.** Crafted items used to be kept
  forever once out of the bags (they might be up for auction), so ones
  mailed away or destroyed lingered as stock: wrong cost floors and wrong
  costs on later sales. Now everything is counted against bags, bank and
  your auctions (active, and sold awaiting gold: the owned list keeps those
  as status Sold). Short, the oldest move to `missing` instead of being
  dropped, because some are only out of sight (a sale's gold or an expired
  auction in the mail, a post the owned list hasn't caught up with). An
  auction sale takes missing ones first; more turning up than recorded
  brings back the last to go missing, so a miscount undoes itself. Kept 31
  days (mail's 30). Bought items flipped on the auction house were dropped
  the moment they were posted before this; now they count too.
- **How much is kept**: the last 10,000 sales in full and 5,000 purchases.
  Sales that drop off are added up per item per day, for good, so day ranges
  and Best Sellers reach back indefinitely; every sale is also added up per
  item (all-time totals). Rough costs: 10,000 sales is about 1.2 MB of saved
  data; 50,000+ would slow reloads.
- **Long lists scroll fast**: only the rows on screen are built (about 19)
  and refilled as you scroll; what the list shows is worked out once per
  change (a version counter), item names are cached. Pagination was rejected:
  the data is local, and pages fight search and ranges.
- **Profit History views**: Sales and Best Sellers (one row per item: units
  sold, average profit each, total, Avg ROI, ROI; sortable), a search box
  and a Range menu (all time, last 7/30/90 days, last 50/100/250 sales).
  "Sold to" moved from a column into the tooltip.
- **Two ROIs**: ROI is all the profit over all the cost (the return on the
  money). Avg ROI is each unit's own return on its cost, averaged per unit
  like Avg profit, so a few cheap, very profitable sales show there more
  than in ROI. Avg ROI needs per-sale detail, so the totals keep roiSum and
  roiUnits; saves from before were filled in from the sales list (sales
  already added up by day aren't in it).

- **Purchase History search** (2026-12-10), Josh's: filters by item name
  as you type, like Profit History's, in a row under the title laid out as
  Best Crafts' controls (first tried on the title line: it looked squeezed
  and out of step with the other tabs). The columns stay laid out for every
  purchase, so nothing moves as you type.

## Gold

- **No realm at login** (2026-11-20): one login on Forever reported an
  empty realm name, so Josten's gold went into a second log, "Josten-".
  A character counts at its first value before its first point, so the
  second Josten added his whole balance (234g) to the graph all the way
  back, and it peaked at 687g that never existed. Now an empty realm is
  asked for again every second (like the 0 gold at login); after 30 tries
  the realm that name was last seen on is used if there's only one, and
  otherwise nothing is recorded. A log already saved under an empty realm
  is folded into the character's own at its next login.
- **...but a new player still gets recorded** (2026-11-29): a friend of
  Josh's had no gold recorded at all after days of use. Unconfirmed, but
  the one path that records nothing for good was that one: no realm after
  the retries and no log for that name yet, so nothing, every login. Now
  the realm is also read from UnitFullName and GetNormalizedRealmName, the
  name is retried like the realm, and a name never seen before is recorded
  with no realm ("Name-"): no second character exists to inflate the graph,
  and it's folded into "Name-Realm" once a realm comes. Only a name seen on
  several realms still records nothing.
- **...but not from UnitFullName** (2026-11-29, v1.42.2's mistake): on
  Forever, UnitName's and UnitFullName's second value is the surname
  ("Blackwolf"), not the realm (TSM's SessionInfo reads it as the surname
  too). With GetRealmName empty for the first second, the realm was read
  from UnitFullName at once, and Josten was logged a second time as
  "Josten-Blackwolf": the graph started at his first value there (494g) and
  ended at both Jostens added up (1045g, for 456g). The realm now comes only
  from GetRealmName, and a log saved under the surname is folded into the
  character's own, like one saved under no realm; nor does it count as a
  realm the name was seen on. GetNormalizedRealmName went too: unchecked on
  Forever.

- **Why it's here**: a graph of your gold over time, like TradeSkillMaster's
  Player Gold, so TSM doesn't have to stay installed just for that. The
  behavior is borrowed (ranges, drag to zoom, hover, green when up and red
  when down); the code and the look are our own.
- **Only the player's gold**, on every character of the account, added up.
  No guild bank, no warbank: not wanted.
- **Saved for the whole account** (`VendorProfitDB`, the addon's only
  account-wide save), so the graph can add characters together. A character
  is recorded from its first login with the addon; before its first point
  it counts at that first value (an untouched alt had that gold all along),
  rather than 0, which would show as a sudden step up when it first logs in.
- **Exact copper, at most one point a minute**: a point is saved when gold
  changes (the last value in a minute wins). TSM rounds to whole gold on
  Forever, which showed a 16s alt as 0. Points older than 90 days are thinned
  to the lowest, highest and last in each hour (only the last was kept
  before 2026-11-28, so older peaks inside an hour are gone).
- **Stored as a string** per character ("minute:copper;..."), read once when
  needed, written back on logout: much smaller and faster to load than a Lua
  table of thousands of points.
- **Gold the game reports as 0**: right after logging in or a loading
  screen, the game can report 0 for a few seconds, so a 0 then is retried
  every second for 30 seconds before it's believed (TSM does the same).
  While logging out or reloading it reports 0 too (seen on Forever: the
  first version saved a 0 at every /reload), so nothing is recorded between
  leaving the world and entering it again, and logout only saves. A real
  change to 0 is recorded at once.
- **Names on Forever**: `UnitName` is the bare name ("Josten") and the realm
  is "CAMWOW US1 Realm 2 PvP". TSM and Syndicator save other forms
  ("Josten Blackwolf", "PvP"); don't copy their keys.
- **Tab icon**: the Gold Bar's, read with `C_Item.GetItemInfoInstant`, so the
  client is sure to have it: `INV_Misc_Coin_01` drew nothing on Forever.
- **Characters menu**: the Best Crafts Filter pattern: a red panel button
  ("Characters", or "Characters (2 of 7)" while some are hidden), the game's
  menu of checkboxes under it, and the red X beside it to show everyone
  again. Each row is the name (with the realm if you have more than one) and
  that character's gold. Ticks are saved for the account, so a hidden
  character stays hidden on every character; new characters start ticked.
  Nothing ticked: "No characters selected", not a flat line at zero.
- **Range**: a menu like Profit History's (rather than TSM's row of
  buttons, to match the window): last 24 hours, 7 and 30 days, 3 and 6
  months, last year, all time. Saved per character, like Profit History's.
  A range never starts before the first point. Zoom is for the moment:
  changing the range or reopening the tab resets it.
- **The line** is a 2.5-pixel stroke drawn with our own texture that fades
  out across its width (`Media/GraphLine.png`), not snapped to the pixel
  grid: a plain color fill looked jagged next to TSM's, and with snapping on
  a slanted line stair-steps. Green when the stretch shown ends at least as high
  as it starts, red when lower, gold while hovered (as TSM).
- **Hover**, as TSM: a gold guide line, a round dot on the line and the gold
  then above the guide's top, exact to the copper. No tooltip (the first
  version had one, with each character: too busy). The time shows beside the
  page's title.
- **Peaks and dips** (2026-11-28): the line is drawn as
  TradeSkillMaster draws its gold graph (its Graph component): the gold
  at evenly spaced moments, joined up. TSM's spacing (the span over a
  third of the plot's width, at most 300, rounded up to whole minutes, its
  loop keeping points two steps apart) came to about 72 across our plot;
  Josh asked for 100, so it's 100 evenly spaced, the last at now. Calm, but
  whatever comes and goes between two points never shows, so a faint band
  in the line's color (18% alpha) spans, between each two points, the
  lowest to the highest the gold reached there. Tried first: the line
  through each stretch's lowest and highest (every peak, but too jagged to
  read: collecting a day's sales and spending them minutes later made
  spikes everywhere), then each stretch's time-weighted average (calm, but
  Josh wanted TSM's line). Every character's points are merged in time
  order in one pass. The hover goes to the nearest point.
- **Cost**: 100 points and 99 band pieces, drawn again only when the logs, ticks,
  range, zoom or minute changed: the window refreshes its open page on
  every bag and gold change. Measured in the test harness with 7
  characters and years of heavy play (58,000 points on the played one):
  about 200 ms at login to read and thin it (during the loading screen),
  70 ms to save at logout, 600 KB saved; a redraw is 1 ms for a day, 2 ms
  for 30 days, 25 ms for all time (every point is walked). Typical logs are
  a fraction of that.
- **Totals line**: the selected characters' gold now, and the change over
  the last 7 days, like Profit History's line.
- **TSM import, once, by hand**: Josh's TSM gold log (Josten from Nov 5,
  2026, and Slysten) was copied into the account save file. No import
  command: the addon never reads TSM. Only write a save file with WoW fully
  closed: the first attempt was written while it ran, and the file was gone
  by the next save.

## Vendors

- Buys what the order needs from the vendor you're talking to; pending
  purchases block double clicks.
- **Vendor prices are our own list** (`VendorPrices.lua`), first filled from
  public data, used when Auctionator hasn't seen a vendor sell the item.
  Updated by hand with `/vprofit prices`. Not tied to another addon.
- **Vendor prices are recorded per character**: a vendor with a reputation
  discount sold Heavy Stock and Strong Flux for 18s, under both the usual
  20s and the auction house's ~19s 45c, but the plan still said "auction"
  (it only knew the usual 20s, from Auctionator and the list). Opening a
  merchant now records its gold prices for items without a stock limit
  (per one, batches divided out), keeping the cheapest seen, per character
  since reputation is. Recorded prices come first in GetBuyPrices
  (everywhere), then Auctionator's, then the list. Tried first: using the
  open vendor's prices only while its window was open; dropped, since the
  price should be known before you get there and after you leave.
- **...each vendor's latest, not the cheapest ever** (2026-12-07): Josh
  had Forever's legacy Bartering talent (10% off at vendors) with his city
  reputation discount, then respecced it away, and the cheapest-ever price
  stayed. Now each vendor's latest price is kept (by NPC ID) and the
  cheapest vendor's is used, since reputation discounts differ by vendor.
  A vendor charging other than it did before means the character's
  discount changed, so the other vendors' prices are forgotten and
  relearned when seen. The old one-price-per-item records are dropped once
  (no vendor, maybe an old discount); Auctionator's latest seen price
  stands in until the next vendor.

## Releases and workflow

- **Versions come from commit messages** on merge to `main` (feat: minor,
  anything else: patch, `!`: major). Never set by hand.
- **Squash a branch's commits** before a pull request when some describe
  versions that were replaced later (the release notes are the commit
  messages): `git reset --soft origin/main`, one commit, force-with-lease.
- **deploy.bat** (shared, with an optional gitignored `deploy.local.bat` for
  another install folder) and **update.bat** (merge main, fetch tags,
  deploy), both with styled output that says at a glance whether to
  `/reload` or restart WoW.

## Open items

- **2026-11-25 review, not fixed:** vendor sales are read from the buyback
  list's changes, which can't see a sale when the item pushed off the full
  list (12) is the same item, count and price as the one sold: selling 13+
  identical stacks in one visit loses the extras. A fix would watch the
  sell itself (the bag slot used at the merchant, confirmed by the bags
  changing), as TradeSkillMaster does; needs checking in game.

- **Runecloth: "Buying failed" every time** (2026-12-05): a commodity
  purchase the game answered with COMMODITY_PURCHASE_FAILED, again after
  each rescan. Cause unknown: the trace only followed buyouts. It now
  follows quotes and commodity purchases too, and the message adds the
  game's own reason when it gives one. Next: read the trace.
- **Save time route mode**: planned, not built (`docs/route-modes.md`).
- **Blocked-action report**: narrow it once buying has been reliable for a
  while.
- **Unconfirmed in game**: the gold graph's drawing (lines, hover, drag to
  zoom), gold read right after login, and that the game says the world is
  being left before logout reports 0 gold; whether stations are reported for
  professions that aren't open; the owned-auctions counts against the Auctions
  tab; tooltip placement and the filter menu position feel; that a hidden
  font string measures text (Columns.lua) as a shown one does.
