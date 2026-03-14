---
title: Sets
parent: Explore
permalink: /sets/
nav_order: 1
---

|SetNum|Title|NumPcs|
|:--|:--|:-:|
{%- for set in site.data.sets %}
|{% set {{set.set_num}} %}|{{ set.title }}|{{ set.total_box | default: 'n/a' }}|
{%- endfor %}
{: .lh-tight .table-wide-2 }
