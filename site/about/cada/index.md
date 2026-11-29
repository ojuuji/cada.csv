---
title: CaDA
parent: About
nav_parent: About
nav_order: 21
---

Information about {%ca%} sets, manuals and pieces in general.

* TOC
{:toc}

## Set Numbers

The set number is a unique identifier of the set in the form `C<NNNNN>`, i.e. letter "C" followed by 5 digits, for example, [C71008]({% link sets/C71008/index.html %}).

{%ca%} releases many sets in two variants: with Chinese on the box (example: <a href="{{ site.data.meta.cdn_url }}/site/about/cada/C66017.webp">C66017</a>), and with English (example: <a href="{{ site.data.meta.cdn_url }}/site/about/cada/C66017W.webp">C66017W</a>). The latter in this case uses the set number ending with "W" ("C66017W") while the former uses the plain set number ("C66017").

The "W" suffix therefore denotes the distribution variant (possibly an abbreviation for "West") and is not part of the base set number. That is why {%cc%} [lists sets without the trailing "W"]({% link about/this-site/index.md %}#set-numbers).

## Set Titles

There is no official list of the set titles. Often the set boxes or manuals have titles in English, but some sets were released only in China (or their English variants could not be found), so they have titles only in Chinese.

Also, even when a set has a title in English on the box, the official site may use a slightly different title. There is no consistency even between the official {%ca%} websites ([decadastore.com](https://decadastore.com/pages/official-website)/[doubleeagle-group.com](https://www.doubleeagle-group.com/cada-bricks)) regarding the set naming.

Because of all this, {%cc%} uses [its own English set titles]({% link about/this-site/index.md %}#set-titles).

## Manual SKUs

The manual SKU is a unique number on the back cover of every paper manual. It is the key point in the [sets versioning]({% link about/this-site/index.md %}#sets-versioning) used by {%cc%}.

The SKU format is `403AR<set-num><4-digit-manual-index>`. For example, `403ARC660100001` is the manual index #1 for the set [C66010]({% link sets/C66010/index.html %}). The older sets (prior to ~2021) use a different format: `06.03.00<set-num>.<2-digit-manual-index>`, e.g. `06.03.00C81011.01` is the manual index #1 for the set [C81011]({% link sets/C81011/index.html %}).

The manual SKU does not always match the set version 1-to-1. Each paper manual has its own SKU. So if there are two manuals in a set, there will be twice as many manual indexes as the set versions. For example, C56028 v1 has two manuals `403ARC560280001`, `403ARC560280002`, and C56028 v2 has two manuals `403ARC560280003`, `403ARC560280004`.

The manuals do not necessarily have sequential indexes. For example, there are two manuals in C61024, and they have SKUs `403ARC610240001` and `403ARC610240003`.

There is also no guarantee that manuals with all the preceding indexes really exist. For example, C61041 has four manuals: the first version has SKUs `403ARC610410001`...`403ARC610410004`, while the next known version has [`403ARC610410019`]({% link sets/C61041/19/index.html %}). It is unlikely that the 14 indexes in between correspond to three or four more released versions of a 3842-piece set that nobody has seen. More likely, many of them were just technical revisions that never made it to the users.

## Set Versions

Many {%ca%} sets have multiple versions. In most cases, the difference lies in the [bill of materials](#bom).

Around 2024 {%ca%} managed to complete an impressive refactoring by replacing multiple piece designs which are covered by the active TLG patents. So you can find manual versions that use the old designs and ones that use the new designs.

But this is not the only reason why a set may get an updated version. Sometimes it can be just a change in the build process, with the updated version not apparently seen as an improved one, but more like a slightly (or [not too slightly]({{ site.data.meta.cdn_url }}/site/about/cada/C66010_v1_v2.gif)) different one. So a higher version number does not imply an improvement.

See [Sets Versioning]({% link about/this-site/index.md %}#sets-versioning) for how {%cc%} numbers the set versions.

## BOM

Bill of materials, or BOM, is a list of pieces used in the set.

Every {%ca%} set has a BOM at the end of one of its paper manuals: [example]({{ site.data.sets["C51009"].versions["4"].bom.pages[0].img }}).

For larger sets the BOM can span multiple pages.

## Parts and Pieces

A part is an abstract idea of a piece. For example, "Plate 1x2" is a part.

A piece is an actual implementation of a part, existing in the real world. For example, "Yellow Plate 1x2" is a piece (assuming it was used at least once in a real set).

## Piece Numbers

If you came from the {%le%} world, then you might be used to an approach where the part number and part color are specified separately. So, when referring to a real world piece (in a BOM, or providing a piece image) you always need to specify a combination of part + color.

{%ca%} takes a different approach. It always uses piece numbers, never part numbers.

There are pros and cons to this approach.

Pros: if you see a piece number you can be sure it refers to something that really exists; i.e. this approach by design eliminates ambiguity - there is no way to get a nonexistent combination of part + color. Also, when listing piece properties (e.g. images), you need to specify just a single piece number for an image.

There are cons as well. Looking at the piece number you cannot tell which color it is.
