---
title: Parts
parent: Explore
permalink: /parts/
nav_order: 3
---

|PartNum|Title|NumPcs|
|:--|:--|:-:|
{%- for part in site.data.parts %}
|[{{ part.part_num }}](/parts/{{ part.part_num }})||{{ part.pieces | size }}|
{%- endfor %}
{: .lh-tight .table-wide-2 }
