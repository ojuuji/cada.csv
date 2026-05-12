---
title: Sets Versioning
nav_parent: About
nav_order: 22
---

Many {%ca%} sets have multiple versions. In the most cases, the difference lies in the bill of materials.

Around 2024 {%ca%} managed to complete an impressive refactoring by replacing multiple piece designs which are covered by the active TLG patents. So you can find manual versions where are used old designs and the new ones.

But this is not the only reason why the set may get an updated version. Sometimes it can be just a change in the build process, with the updated version not apparently seen as an improved one, but more like a slightly (or [not too slightly](C66010_v1_v2.gif)) different one. So the higher version number does not imply an improvement.

It looks like the only reliable way to formally distinguish the set versions is to refer to the [manual SKUs]({% link about/glossary/index.md %}#manual-sku). For the paper manuals they are located at the back of the manual. Their format is `403AR<set-num><4-digit-manual-index>`. For example, `403ARC660100001` is the manual index #1 for the set [C66010]({% link sets/C66010/index.html %}). The older sets (prior ~2021) use different format: `06.03.00<set-num>.<2-digit-manual-index>`, e.g. `06.03.00C81011.01` is the manual index #1 for the set [C81011]({% link sets/C81011/index.html %}).

The manual SKU does not always match the set version 1-to-1. Each paper manual has its own SKU. So if there are two manuals in a set, there will be twice as many manual indexes as the set versions. For example, C56028 v1 has two manuals `403ARC560280001`, `403ARC560280002`, and there is C56028 v2 with two manuals `403ARC560280003`, `403ARC560280004`.

The manuals do not necessarily have sequential indexes. For examples, there are two manuals in C61024, and they have SKUs `403ARC610240001` and `403ARC610240003`.

(Speculation) There is in fact no guarantee that all versions up to the existing ones really exist. Some of preceding versions could just be some technical revisions that never made it to the users.

But even considering all the above, versioning based on the manual SKUs seems better than non-systematically assigning sequential version numbers. Otherwise it will either end up in situations when the higher version represents an older sets, or the versions for existing sets will have to be modified when an older manual is added to the pool.
