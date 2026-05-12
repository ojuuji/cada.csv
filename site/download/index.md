---
title: Download
nav_parent:
nav_order: 2
---

The following files are available for download:

{%- assign prefix = site.github.repository_url | append: "/releases/download/latest" %}
{%- assign files = "sets.csv, inventories.csv, pieces.csv, aliases.csv, piece_images" | split: ", " %}

|---|---|---|
{%- for file in files %}
|{{ file }}|[gzip]({{ prefix }}/{{ file }}.gz)|[zip]({{ prefix }}/{{ file }}.zip)|
{%- endfor %}
{: .table .table-sm .table-downloads }

`sets.csv`{: .fs-5 } columns:

- `set_num`: [the set number]({% link about/glossary/index.md %}#set-number)
- `title`: [the set title]({% link about/glossary/index.md %}#set-title)
- `num_pieces`: number of pieces on the box

`inventories.csv`{: .fs-5 } columns:

- `set_num`: [the set number]({% link about/glossary/index.md %}#set-number)
- `version`: [the set version]({% link about/sets_versioning/index.md %})
- `piece_num`: [the piece number]({% link about/piece_numbers/index.md %})
- `quantity`: number of pieces with the corresponding `piece_num`

`pieces.csv`{: .fs-5 } columns:

- `piece_num`: [the piece number]({% link about/piece_numbers/index.md %})
{%- assign img_xy = site.pv_width | append: "x" | append: site.pv_height %}
- `img_url`: the URL of {{ img_xy }} normalized piece image. To get URL for the best available raw images, remove "/{{ img_xy }}" from these URLs. These raw images are also provided via `piece_images` archive.

`aliases.csv`{: .fs-5 } columns:

- `piece_num`: canonical piece number
- `alias`: alias seen for this piece number in at least one set

Inventories and piece tables already use canonical piece numbers. If you need original inventories with the aliases, use repository source code attached to the release - `aliases.csv` is always in sync with the inventories there.

`piece_images`{: .fs-5 } archive contains the best available piece images.
