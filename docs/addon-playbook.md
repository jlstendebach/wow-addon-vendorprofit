# Building an addon the Vendor Profit way

How Vendor Profit for Auctionator is built and run, and what we learned
doing it, written so another addon can be built the same way. To start or
change another addon, tell its session: *"Read
`wow-addon-vendorprofit/docs/addon-playbook.md` and build it like that."*

This is the method. The details live in Vendor Profit's own files, named
below so you can read or copy them:

| What | Where in Vendor Profit |
|---|---|
| Rules and workflow for a Claude session | `CLAUDE.md` |
| Personal environment and handoff (not in git) | `CLAUDE.local.md` |
| Every feature, file and saved field | `README.md` |
| Why things are the way they are, ideas dropped | `docs/decisions.md` |
| Modules, layers, public APIs, events | `docs/architecture.md` |
| Look and feel every screen follows | `docs/ui-design.md` |
| Deploying to the game | `deploy.bat`, `update.bat`, `scripts/stamp-version.ps1` |
| Releases from commit messages | `scripts/next-version.sh`, `scripts/check-commits.sh`, `.github/workflows/` |
| Tests against a stubbed client | `tests/test.py`, `tests/wowstub.lua` |

## What we aim for

In this order when they pull against each other:

1. **Correctness.** It does what it says, every time, or it says it can't.
   Data is recorded from what actually happened in the game, never from
   what was asked for. A number the player sees is one they can trust.
2. **Maintainability.** Anyone (a person or a new session) can find where
   something lives and change it without breaking something far away:
   modules with written boundaries, tests that check the boundaries, and
   docs that say why.
3. **Efficiency.** No work the player can feel: nothing on every frame
   that can wait for an event, nothing rebuilt that didn't change, nothing
   asked of the server one at a time that can be asked at once.
4. **Scalability.** It holds up with 10,000 sales, 50 queued crafts or
   200 mails, and a new feature is a new module, not a change to five old
   ones.

And through all of it: **honesty about what's untested.** The tests run a
stub, not the game. Say what depends on game behavior nobody has seen yet,
and what to look for in game. Never claim something works in game unless
it was seen there.

## Repository layout

```
wow-addon-<name>/
    <AddonName>/      <- the addon, and only the addon: the release zips this folder
        <AddonName>.toc
        Core/  UI/  <Feature>/ ...   one folder per module
        Media/        textures and the like
    tests/            test.py + wowstub.lua: the addon in a stubbed client
    scripts/          next-version.sh, check-commits.sh, stamp-version.ps1
    .github/workflows/ test.yml (pull requests), release.yml (merges to main)
    docs/             architecture.md, decisions.md, ui-design.md, ...
    deploy.bat        copies the addon into WoW, version stamped
    update.bat        brings the branch up to date with main, then deploys
    CLAUDE.md         rules for every session (in git)
    CLAUDE.local.md   one developer's environment and handoff (gitignored)
    README.md
```

- **One folder ships.** Everything the addon needs is inside its folder;
  everything outside is for development. The folder name matches the
  `.toc`.
- **The `.toc` never holds the real version**: `## Version:
  @project-version@`. Releases and deploys stamp it into their copy. A
  pull request that changes that line fails.
- **The `.toc` lists files the game's way** (`Core\Core.lua`), in load
  order. A file can only use, as it loads, files above it; anything later
  is looked up when it's used, not captured at load.
- **Added or removed files need a WoW restart**, not `/reload`: the game
  reads the file list at startup. `deploy.bat` says which.
- **`.gitignore`**: `deploy.local.bat`, `CLAUDE.local.md`, `__pycache__/`.
  Personal tools stay out of git with `.git/info/exclude`, not
  `.gitignore`.

## The documents

Each has one job, and every change keeps the ones it touches current.

- **README.md**: every feature as the player sees it, how it works, every
  file (grouped by module folder), and every saved field. The test checks
  that the README lists every file under its folder.
- **docs/decisions.md**: why each feature works the way it does, with the
  date and who chose, including ideas tried and dropped and bugs with their
  real cause. Read before changing a feature, so a rejected idea isn't
  tried again by accident. Keep an "Open items" list at the end.
- **docs/architecture.md**: layers, the rules, each module's folder, saved
  data and events, the public API list (which the test reads), the events
  catalogue, and choices made along the way. A big refactor is planned
  here in numbered steps, each its own commit, with an in-game checklist
  that grows as the steps land.
- **docs/ui-design.md**: the look rules every screen is judged by (scroll
  boxes, tables, rows, fonts), each with its reason. Breaking one is a
  decision: the change gives way or the rule is updated.
- **CLAUDE.md**: what a session must follow (rules, how to work, every
  change, releases, commands). Copy Vendor Profit's and change the names
  and the addon-specific rules.
- **CLAUDE.local.md**: the developer's environment (paths, connected
  folders, what the tools can't do), personal preferences, and where
  things stand. It's the handoff between sessions; keep "Where things
  stand" short and current.

## Architecture

Set out in `docs/architecture.md`; the pieces worth copying:

- **Layers.** Features (one per tab or screen) on top, shared domain
  logic in the middle (Vendor Profit's Crafting: recipes and routes), and
  the foundation at the bottom: **Core** (text, formatting, prices,
  inventory, the events bus, game watchers, shared services such as the
  auction house's search limit) and the **UI kit** (window shell, scroll
  boxes, columns, buttons).
- **Calls go down.** A module may call the public API of a lower layer.
  One feature calls another only along a link written in the doc, never in
  a circle.
- **News goes up as events.** A small bus (`Events.Listen`, `Send`,
  `Unlisten`) with a catalogue of known names: a misspelt name is an error,
  not silence. Game watchers in Core turn game events into the addon's
  events (`AuctionSold`, `Crafted`, `InventoryReady`); features listen.
  The sender never knows who listens.
- **Every module owns its saved data.** Each saved field has one owner; no
  other module reads or writes it. The doc lists who owns what.
- **Public APIs are written down and checked.** The doc lists, per module,
  the names other modules may use. The test scans every file for calls into
  another module (directly or through a local alias) and fails a call that
  goes up, goes across without a link, or uses a name not on the list. It
  also fails a listed name the module doesn't define.
- **No global addon table.** Files share the addon's table through the
  `.toc`'s private namespace (`local _, ns = ...`). The only globals are
  what the game needs by name: saved variables, the slash command, named
  frames. The test checks.
- **The addon's own table is Core's.** Shared helpers (`L`, `FormatMoney`)
  sit on it; only Core puts names there, and other modules use only those
  Core lists.
- **Pages belong to their feature.** The window shell only hosts tabs:
  each feature registers its page (`Panel.AddPage`) and its slash
  subcommand (`Panel.AddCommand`).
- **Test-only helpers** go under `Module._test`; the addon never uses
  them, and the test checks that, and that each one is used by a test.
- **One folder per module**, so the file tree reads like the architecture.
  The test takes a file's module from its folder.

Refactor toward this in steps, not all at once: an audit first (every call
between files, which ones break the plan, drawn so the tangle is visible),
then one step per commit with no change in behavior and all tests passing,
then one in-game test pass at the end with `git bisect` over the step
commits if something broke.

## Code

- **Each file starts with what it's for.** Comments say why: reasons, game
  quirks, what was tried before. Not what the code obviously does.
- **All in-game text in one table** (`L` in Core): every string there is
  used, nothing unused left behind. The test checks.
- **One way to format a thing.** Money always through one function (Vendor
  Profit: silver and copper always two digits after a larger coin, *5s
  07c*). Tables laid out by one helper so columns never touch.
- **Depend on one addon and only read from it.** Use its public API, plus
  as few documented internals as possible. Never change it. Wrap calls
  into it, and hooks it runs, in `xpcall` with the game's error handler,
  so an error in our addon is reported without breaking theirs.
- **No secure frames inside the addon's window.** A secure button makes its
  parent protected, and the game then blocks showing, hiding or moving the
  window in combat. Use a separate overlay, placed out of combat, hidden
  when combat starts.
- **Other addons are references, not sources.** When unsure how an API
  behaves, read how an established addon (Auctionator, TradeSkillMaster)
  does it and say what you found. Don't copy code (TradeSkillMaster's is
  all rights reserved).
- **Look consistent.** New controls match the addon's own style, not
  another window's. Borrow the game's behavior (its menus, list
  highlights, colors), not a mismatched look.
- **Line endings.** Some files are CRLF. Edit in place and keep what the
  file has.

## Correctness: lessons from WoW: Forever

Forever is a modern client (retail APIs: `C_TradeSkillUI`,
`ProfessionsFrame`, `C_AuctionHouse`) with Classic-era content. What we
learned the hard way, each written up in Vendor Profit's
`docs/decisions.md`:

- **Read the game's own code first.** Forever's interface code is
  published at github.com/Gethe/wow-ui-source, branch `forever` (a build
  per commit, `1.60.1 (71139)`). Forever's own versions of shared files sit
  in `Camelot\` folders (a `.toc`'s `[Game]\` means `Camelot\` there); the
  rest come from `Mainline\` and `Shared\`. A sparse, blob-less clone of
  just the folders needed takes seconds. Before hooking or extending the
  game's UI, read how it really works (which functions, which lists, which
  events, which menu tags) rather than guessing from retail, and list what
  the addon relies on, with the build, in its `docs/architecture.md`, so a
  patch that changes it can be checked. Equipment Manager Plus was built
  this way (its architecture doc, "The game's code we rely on").
- **Record what arrived, not what was asked for.** A request can be sent
  twice and paid out once (mail taken twice). Note what a request should
  bring; record it when the gold (`PLAYER_MONEY`) or items
  (`BAG_UPDATE_DELAYED`) actually come. Share arrivals out among waiting
  requests so each item counts once, and drop what's unconfirmed after a
  timeout.
- **The game lies briefly around loading screens.** Gold reads 0 at login,
  while logging out and during `/reload`; bags can read empty across a
  loading screen (a battleground emptied a queue). Don't believe a 0 or an
  empty count from leaving the world until a grace period after entering
  it again, retry a 0 at login, and run what was skipped once counts can be
  believed.
- **The second name value is a surname, not a realm.** On Forever,
  `UnitName` and `UnitFullName` return the character's surname second. The
  realm comes from `GetRealmName` only, and it can be empty for the first
  moments after login: ask again.
- **Item info arrives late.** Names and prices may not be cached the first
  time a list shows. Ask once per item, and redraw once per batch when they
  arrive, not once per item.
- **Some actions only work from a click.** Auction house price quotes and
  purchases must be part of a hardware click; done from code they're
  ignored or blocked. Never move them onto a timer or retry.
- **The auction house is shared and throttled.** Wait for
  `IsThrottledMessageSystemReady`, resend what the throttle drops, buy only
  from the latest item search (anyone's), and look prices up in batches
  (the browse batch query, 100 items a request), not one search per item.
- **Crafting several at once** works only if the button was pressed (mouse
  down) in an earlier frame than the click; otherwise it crafts one.
- **Opening a profession** needs a secure button (the profession's spell),
  only out of combat.
- **Recipe details** come only for the profession window that's open, and
  its `numAvailable` isn't reliable: save recipes when each window opens,
  and count materials yourself.
- **Saved variables are written on logout and `/reload` only**, and an edit
  made while the character is logged in is overwritten. Edit a save only
  with WoW closed, after a backup beside it.

## Efficiency and scale

- **Events, not polling.** Work happens when the game says something
  changed. Bursts (bag updates while crafting or looting) are coalesced
  into one check a moment after the last one.
- **Don't rebuild what didn't change.** Modules expose a version counter
  or `OnChange`; views redraw when it moves, not on every event.
- **Build only what's visible.** A list of 10,000 sales builds the rows
  that fit and refills them as it scrolls.
- **Compact saved data.** A long series is one string, not a table of
  thousands of entries (the gold log); old detail is rolled up (sales past
  the cap summed per item per day; old points thinned to each hour's low,
  high and last), so totals stay right while the file stays small.
- **Batch server requests**, and share one in-flight request between the
  features that need it (Core's auction house lookup).

## Testing

- **The addon runs in a stubbed client**: Python with `lupa` (real Lua
  5.1) loads the `.toc`'s files in order into `tests/wowstub.lua`, a
  minimal fake of the game and the dependency, then drives events, clicks
  and the clock. Extend the stub whenever the addon uses something new.
  `pip install lupa`, `python tests/test.py`; every check prints PASS or
  FAIL and the count.
- **Every change adds tests** for what it changed. For a bug, write the
  test that reproduces it first, see it fail, then fix.
- **Check the test catches it**: take the fix out (or the line it guards)
  and run again; a test that still passes isn't testing the fix.
- **The rules are tests too**: module boundaries and public APIs, the
  events catalogue, every `L` string used, the `.toc` loading every file
  and only those, the README listing every file, no global addon table,
  `_test` helpers unused by the addon.
- **What the stub can't show is said, not assumed**: scroll clipping,
  mouse behavior, real server timing. Each change ends with what to check
  in game.
- **When a bug can't be reproduced, trace it.** Add a temporary trace to
  the saved data (the last few hundred lines, only around the activity in
  question, not shown in game), ask for a `/reload` after it happens, read
  the save, find the real cause, then take the trace out.

## Workflow

- **`main` is protected**: pull requests only, and the **Tests and
  commits** check must pass (`test.yml`: runs the tests, checks every
  commit is a Conventional Commit, checks the `.toc` placeholder, and notes
  what merging would release).
- **Releases come from commit messages.** Merging into `main` releases the
  addon if anything in its folder changed since the last release
  (`release.yml`). `next-version.sh` reads the commits since the last tag:
  `feat!:` or `BREAKING CHANGE` major, `feat:` minor, anything else that
  touched the addon patch, changes outside the addon folder none. The
  release zips the addon folder, checks every file the `.toc` loads is in
  it, and uses the commit messages as release notes.
- **So the commit type matters**: `feat` is something new a player can see
  or do; `fix` makes something work that didn't; `perf`, `refactor` same
  behavior; `docs`, `test`, `ci`, `chore` no player-facing change. One
  commit per change, written for players to read. Short, lowercase, no
  period.
- **Branches**: a personal branch (`<name>-dev`) merged with a merge
  commit, or one branch per change squash-merged; then the pull request's
  title is the commit message, so its type must match the biggest change.
- **Pull request title**: `<Type> - <Scope> - <Short description>`
  (`Feat - Best Crafts - Show investment`). **Summary**: a line on what
  it's for, a few bullets, and what merging releases.
- **Deploying**: `deploy.bat` mirrors the addon folder into WoW's AddOns
  (robocopy `/MIR`, so removed files go too), stamps the version from git
  (`1.26.0` on a release, `1.26.0-3` three commits past it), shows the
  commit deployed (and *+ uncommitted changes*), and says whether to
  `/reload` or restart WoW. A gitignored `deploy.local.bat` sets another
  AddOns folder. `update.bat` fetches `main` and the tags, merges `main`
  into the branch and deploys: run it after a merge.
- **Keep git simple**: add, commit, push. No amends, rebases or force
  pushes unless truly needed. Commands are given one per line (PowerShell
  5.1 has no `&&`), ending with `.\deploy.bat` only when the addon itself
  changed.

## Working with a Claude session

What made this go well, worth putting in each addon's `CLAUDE.md`:

- **Pick a side.** Recommend one option and say why; push back on a
  request with a problem. The developer may still choose otherwise.
- **Just do clear, cheap work.** Ask first only when a change is big or
  costly to redo or the request is ambiguous: a short plan, one question.
- **Explain causes.** For a bug, say what actually went wrong before the
  fix, and whether it's confirmed or only likely.
- **Short replies**: what changed (a few bullets), what to check in game,
  the release it makes and the test count, then the commands. No recap.
- **The session never commits, pushes or merges.** It suggests the
  commands; the developer runs them.
- **Big work is planned, then stepped.** Plan in a doc, agree, then one
  step per commit, each tested, with a checklist for the in-game pass.
- **Keep the handoff current.** Decisions go in `docs/decisions.md` as
  they're made, and `CLAUDE.local.md` says where things stand, so the next
  session starts where this one stopped.

## Starting a new addon

1. Make the repository with the layout above. Copy from Vendor Profit and
   rename `VendorProfit` and the dependency's name throughout:
   `deploy.bat`, `update.bat`, `scripts/*`, `.github/workflows/*`,
   `.gitignore`.
2. Copy `CLAUDE.md` and rewrite its rules for the new addon (its
   dependency, its folder, its text table, its formatting); keep "How we
   work", "Every change", releases, branches and commands.
3. Start `README.md`, `docs/decisions.md`, `docs/architecture.md` (even
   two modules have layers and a public API list) and, once there's a
   screen, `docs/ui-design.md`.
4. Start `tests/wowstub.lua` with only what the addon calls, and
   `tests/test.py` with the loader, the rules tests (`.toc` files,
   README file list, `L` strings, globals, module boundaries) and the
   first feature's tests. Copy the pieces from Vendor Profit's.
5. On GitHub: protect `main` (pull requests only, the **Tests and
   commits** check required), and let the release workflow create tags
   and releases.
6. Write `CLAUDE.local.md` (gitignored) with the paths, connected folders
   and preferences for the machine you work on.
