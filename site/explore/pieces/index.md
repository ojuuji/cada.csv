---
title: Pieces
parent: Explore
permalink: /pieces/
nav_order: 2
---

|Image|PieceNum|NumSets|
|:-:|:--|:-:|
{%- for piece in site.data.pieces limit:100 %}
|<img loading="lazy" src="{% piece img {{piece[0]}} %}">|{% piece {{piece[0]}} %}|{{ piece[1].sets | size }}|
{%- endfor %}
{: .lh-tight .table-wide-2 }
