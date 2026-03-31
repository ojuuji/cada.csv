---
title: Parts
parent: Explore
permalink: /parts/
nav_order: 3
---

|PartNum|Title|NumPcs|
|:--|:--|:-:|
{%- for part in site.data.parts %}
|[{{ part[0] }}](/parts/{{ part[0] }})||{{ part[1].pieces | size }}|
{%- endfor %}
{: .lh-tight .table-wide-2 }
