# UI design

How Vendor Profit looks and behaves for the player. The rules every addon
follows are in `wow-addon-development/ui-principles.md` (scroll boxes,
tables, item rows, money, buttons), and this addon's window is their
reference. This file keeps them as they apply here, and anything that's
only this addon's. When a change would break one, say so and decide on
purpose: either the change gives way, or the principle is updated (there,
if it's for every addon).

## Scroll boxes

Every scroll box looks and behaves like the one under the Shopping List's To
do steps. Only its most rows are decided case by case.

- **Look:** a box a little darker than the window (black at 35%), reaching
  the page's edges. The items sit 6 pixels in from its edges. The scroll bar
  sits the same 6 pixels in from its right edge, its arrows inside the box.
- **Height:** as tall as its rows, up to its most rows; past that it
  scrolls. With nothing in it, there's no box.
- **Scroll bar:** only when there's more than fits. In a box that can't
  scroll, the bar's arrows had no room for the thumb, and a bar that can't
  scroll says nothing.
- **Getting shorter:** never left scrolled past its new end.

## Tables

Every table looks and behaves like Best Crafts'.

- **Sorting:** every column's heading sorts by it; clicking again reverses
  it. Names start A to Z, dates newest first, numbers most first. The
  sorted heading is white with an arrow for its direction. The sort is
  saved per character.
- **Spacing:** each column is as wide as its widest value or heading (with
  room for the arrow), and columns are a gap apart, so nothing touches.
  Names are left-aligned and take what's left of the row; numbers are
  right-aligned.
- **Text:** values in the game's small white font, headings in its small
  gold font.
- **Rows:** 22 pixels tall, lit under the mouse with the quest log's
  highlight. Hovering shows a row's details in a tooltip.

## Item rows

A row naming an item (the Crafting Queue, the Post Queue, To do's box, what's
in your bags) shows its icon and name, then how many and any marks
(*(exact)*, *(turn-in)*, *(250 in bags)*).

- **The name gives way, never the rest.** A name too long for the row is cut
  short with "..."; the count and marks after it always show in full, right
  after the name. They're what tell two rows of the same item apart.
- **The name gets the room there is.** With nothing on the right but its
  buttons, it reaches them; with text on the right (a price, a profession),
  it stops short of it.
