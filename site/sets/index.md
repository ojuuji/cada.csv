---
title: Sets
nav_parent: Explore
nav_order: 11
---

|SetNum|Title|NumPcs|
|:--|:--|:-:|
{%- for set in site.data.sets %}
|{% set {{set.set_num}} %}|{{ set.title }}|{{ set.total_box | default: 'n/a' }}|
{%- endfor %}
{: .table .table-striped .table-bordered .table-wide-2 }
