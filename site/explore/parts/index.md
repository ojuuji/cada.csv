---
title: Parts
parent: Explore
permalink: /parts/
nav_order: 3
---

|PartNum|Name|NumPcs|
|:--|:--|:-:|
{%- for part in site.data.parts %}
|[{{ part.part_num }}](/parts/{{ part.part_num }})|{{ part.name }}|{{ part.pieces | size }}|
{%- endfor %}
{: .lh-tight .table-wide-2 }
