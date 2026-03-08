---
title: List of the Manual SKUs
nav_exclude: true
---

Here is a list of known manual SKUs.

```text
{%- assign sku_list = site.data.sets | map: "versions" | map: "refs" | map: "sku" %}
{%- for sku in sku_list %}
{%- if sku %}
{{ sku }}
{%- endif %}
{%- endfor %}
```
