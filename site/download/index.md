---
title: Download
nav_parent:
nav_order: 2
---

The following files are available for download:

{%- assign prefix = site.github.repository_url | append: "/releases/download/latest" %}
{%- assign files = "sets.csv, inventories.csv, pieces.csv, aliases.csv" | split: ", " %}

|---|---|---|
{%- for file in files %}
|{{ file }}|[gzip]({{ prefix }}/{{ file }}.gz)|[zip]({{ prefix }}/{{ file }}.zip)|
{%- endfor %}
|piece_images|[tgz]({{ prefix }}/piece_images.tgz)|[zip]({{ prefix }}/piece_images.zip)|
{: .table .table-sm .table-downloads }

`sets.csv`{: .fs-5 } columns:

- `set_num`: [the set number]({% link about/cada/index.md %}#set-numbers)
- `title`: [the set title]({% link about/this-site/index.md %}#set-titles)
- `num_pieces`: number of pieces on the box

`inventories.csv`{: .fs-5 } columns:

- `set_num`: [the set number]({% link about/cada/index.md %}#set-numbers)
- `version`: [the set version]({% link about/this-site/index.md %}#sets-versioning)
- `piece_num`: [the piece number]({% link about/cada/index.md %}#piece-numbers)
- `quantity`: number of pieces with the corresponding `piece_num`

`pieces.csv`{: .fs-5 } columns:

- `piece_num`: [the piece number]({% link about/cada/index.md %}#piece-numbers)
{%- assign img_xy = site.pv_width | append: "x" | append: site.pv_height %}
- `img_url`: the URL of the {{ img_xy }} normalized piece image. To get the URLs of the best available raw images, remove "/{{ img_xy }}" from these URLs. These raw images are also provided via the `piece_images` archive.

`aliases.csv`{: .fs-5 } columns:

- `piece_num`: canonical piece number
- `alias`: alias seen for this piece number in at least one set

Inventories and piece tables already use canonical piece numbers. If you need original inventories with the aliases, use the repository source code attached to the release - `aliases.csv` is always in sync with the inventories there.

`piece_images`{: .fs-5 } archive contains the best available piece images.
