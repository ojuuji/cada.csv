---
title: Download
nav_order: 2
---

The following files are available for download:

{%- assign prefix = site.github.repository_url | append: "/releases/download/latest" %}
{%- assign files = "sets.csv, inventories.csv, pieces.csv, piece_images" | split: ", " %}

|---|---|---|
{%- for file in files %}
|{{ file }}|[gzip]({{ prefix }}/{{ file }}.gz)|[zip]({{ prefix }}/{{ file }}.zip)|
{%- endfor %}
{: .download }

`sets.csv`{: .fs-4 } columns:

- `set_num`: [the set number]({% link about/glossary/index.md %}#set-number)
- `title`: [the set title]({% link about/glossary/index.md %}#set-title)
- `num_pieces`: number of pieces on the box

`inventories.csv`{: .fs-4 } columns:

- `set_num`: [the set number]({% link about/glossary/index.md %}#set-number)
- `version`: [the set version]({% link about/sets_versioning/index.md %})
- `piece_num`: [piece number]({% link about/piece_numbers/index.md %})
- `quantity`: number of pieces with given `piece_num`

`pieces.csv`{: .fs-4 } columns:

- `piece_num`: [piece number]({% link about/piece_numbers/index.md %})
- `img_url`: piece image URL

`piece_images`{: .fs-4 } archive contains the same image files as provided online via `img_url` in `pieces.csv`.
