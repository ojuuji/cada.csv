---
title: Sets
nav_parent: Explore
nav_order: 11
---

|SetNum|Title|NumPcs|
|:--|:--|:-:|
{%- for item in site.data.sets %}
{%- assign set = item[1] %}
|[{{ set.set_num }}]({% link sets/{{ set.set_num }}/index.html %})|{{ set.title }}|{{ set.total_box | default: 'n/a' }}|
{%- endfor %}
{: .table .table-striped .table-bordered .table-wide-2 }
