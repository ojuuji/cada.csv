---
title: Glossary
nav_parent: About
nav_order: 24
---

List of terms, their meaning, and related rules followed _in context of this site_.

## BOM

Bill of materials, or BOM. This is a list of pieces used in the set.

{% assign img = site.data.sets | where: "set_num", "C51009" | map: "versions" | first | where: "version", "4" | first | map: "bom" | first | map: "pages" | first | map: "img" | first %}
Every {%ca%} set has a BOM at the end of one of its paper manuals: [example]({{ img }}).

For larger sets BOM can span multiple pages.

## {%cc%}

This is the name of this site. Everywhere on the site it refers to the site name, not to the CSV table.

## Manual SKU

The manual SKU is an unique number at the back cover of every paper manual. It is the key point in the [sets versioning]({% link about/sets-versioning/index.md %}) used by {%cc%}.

## Parts and Pieces

Part is an abstract idea of a piece. For example, "Plate 1x2" is a part.

Piece is an actual implementation of a part, existing in a real world. For example, "Yellow Plate 1x2" is a piece, assuming it was used at least once in a real set.

## Set Number

Unique identifier of the set in form `C<NNNNN>` i.e. letter "C" followed by 5 digits, for example, [C71008]({% link sets/C71008/index.html %}).

Set numbers on the physical boxes have letter "W" at the end e.g. "C71008W". The same scheme is often used on the Internet. Overall, there is no consistency regarding the set number scheme both globally and even on the official {%ca%} sites.

On {%cc%} the set numbers are always used without "W" letter at the end.
