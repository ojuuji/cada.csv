---
title: Parts
nav_parent: Explore
nav_order: 13
---

|PartNum|Name|NumPcs|
|:--|:--|:-:|
{%- for part in site.data.parts %}
|[{{ part.part_num }}](/parts/{{ part.part_num }})|{{ part.name }}|{{ part.pieces | size }}|
{%- endfor %}
{: .table .table-striped .table-bordered .table-wide-2 }
