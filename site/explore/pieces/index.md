---
title: Pieces
parent: Explore
permalink: /pieces/
nav_order: 2
---

|Image|PieceNum|NumSets|
|---|---|---|
{%- for piece in site.data.pieces %}
||{% piece {{piece.piece_num}} %}|{{ piece.sets | size }}|
{%- endfor %}
{: .lh-tight }
