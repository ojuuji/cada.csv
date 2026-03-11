create table sets (set_num TEXT, title TEXT, num_pieces INTEGER);
create table set_notes (set_num TEXT, note TEXT);
create table set_versions (set_num TEXT, version TEXT, num_pieces INTEGER, bom TEXT, has_w INTEGER);
create table set_version_notes (set_num TEXT, version TEXT, note TEXT);
create table set_version_refs (set_num TEXT, version TEXT, file TEXT, spec EXT, from_ TEXT, sku TEXT);
create table inventories (set_num TEXT, version TEXT, piece_num TEXT, quantity INTEGER);
create table bom (set_num TEXT, version TEXT, img TEXT, width INTEGER, height INTEGER, ts TEXT);
create table pieces_exported (set_num TEXT, version TEXT, img TEXT, width INTEGER, height INTEGER, ts TEXT);
create table pieces_extracted (set_num TEXT, version TEXT, img TEXT, width INTEGER, height INTEGER, ts TEXT);

create view piece_images as
    select *
         , 'extracted' type
         , rtrim(img, '.png') piece_num
      from pieces_extracted
     union all
    select *
         , 'exported' type
         , rtrim(img, '.png') piece_num
      from pieces_exported
;

create view pieces as
    select piece_num
         , ts
      from inventories
      join piece_images
     using (piece_num)
     group by piece_num
        -- for exported consider only 25%+ larger w and h on avg, (1/1.25)^2=0.64
    having max(width * height * case when type = 'exported' then 0.64 else 1 end)
;

create view ts_dupes as
    select img
         , ts
         , group_concat(set_num || '/' || version || '/' || img, ', ') files
      from bom
     group by img, ts
    having count(*) > 1
     union all
    select img
         , ts
         , group_concat(set_num || '/' || version || '/pieces-' || type || '/' || img, ', ') files
      from piece_images
     group by img, ts
    having count(*) > 1
;

create view sets_json as
with
    set_version_notes_agg as (
        select
            set_num,
            version,
            json_group_array(note) set_version_notes
        from
            set_version_notes
        group by
            set_num, version
    ),
    set_version_refs_agg as (
        select
            set_num,
            version,
            json_group_array(
                json_object(
                    'file', file,
                    'spec', spec,
                    'from', from_,
                    'sku' , sku
                )
            ) set_version_refs
        from
            set_version_refs
        group by
            set_num, version
    ),
    bom_pages_agg as (
        select
            set_num,
            version,
            json_group_array(
                json_object(
                    'img'   , img,
                    'width' , width,
                    'height', height,
                    'ts'    , ts
                )
            ) bom_pages
        from
            bom
        group by
            set_num, version
    ),
    inventories_agg as (
        select
            set_num,
            version,
            json_group_array(
                json_object(
                    'piece_num', piece_num,
                    'quantity' , quantity
                )
            ) inventory
        from
            inventories
        group by
            set_num, version
    ),
    pieces_exported_agg as (
        select
            set_num,
            version,
            json_group_array(
                json_object(
                    'img'   , img,
                    'width' , width,
                    'height', height,
                    'ts'    , ts
                )
            ) pieces_exported
        from
            pieces_exported
        group by
            set_num, version
    ),
    pieces_extracted_agg as (
        select
            set_num,
            version,
            json_group_array(
                json_object(
                    'img'   , img,
                    'width' , width,
                    'height', height,
                    'ts'    , ts
                )
            ) pieces_extracted
        from
            pieces_extracted
        group by
            set_num, version
    ),
    set_versions_agg as (
        select
            set_num,
            json_group_array(
                json_object(
                    'version'         , version,
                    'num_pieces'      , num_pieces,
                    'bom'             , bom,
                    'bom_pages'       , json(bom_pages),
                    'has_w'           , has_w,
                    'notes'           , json(set_version_notes),
                    'refs'            , json(set_version_refs),
                    'inventory'       , json(inventory),
                    'pieces_exported' , json(pieces_exported),
                    'pieces_extracted', json(pieces_extracted)
                )
            ) set_versions
        from
            set_versions
        left join
            set_version_notes_agg
        using
            (set_num, version)
        left join
            set_version_refs_agg
        using
            (set_num, version)
        left join
            bom_pages_agg
        using
            (set_num, version)
        left join
            inventories_agg
        using
            (set_num, version)
        left join
            pieces_exported_agg
        using
            (set_num, version)
        left join
            pieces_extracted_agg
        using
            (set_num, version)
        group by
            set_num
    ),
    set_notes_agg as (
        select
            set_num,
            json_group_array(note) set_notes
        from
            set_notes
        group by
            set_num
    )
select
    json_group_array(
        json_object(
            'set_num'   , set_num,
            'set_title' , title,
            'num_pieces', num_pieces,
            'notes'     , json(set_notes),
            'versions'  , json(set_versions)
        )
    )
from
    sets
left join
    set_notes_agg
using
    (set_num)
left join
    set_versions_agg
using
    (set_num)
order by
    set_num
;

create view pieces_json as
with
    sets_agg as (
        select
            piece_num,
            json_group_array(
                json_object(
                    'set_num', set_num,
                    'version', version
                )
            ) sets
        from
            inventories
        group by
            piece_num
    ),
    images_agg as (
        select
            piece_num,
            json_group_array(
                json_object(
                    'set_num', set_num,
                    'version', version,
                    'img'    , img,
                    'type'   , type,
                    'width'  , width,
                    'height' , height,
                    'ts'     , ts
                )
            ) images
        from
            piece_images
        group by
            piece_num
    )
select
    json_group_object(
        piece_num,
        json_object(
            'ts'    , ts,
            'sets'  , json(sets),
            'images', json(images)
        )
    )
from
    pieces
left join
    sets_agg
using
    (piece_num)
left join
    images_agg
using
    (piece_num)
;

-- Indexes do not really help pieces_json, and the rest is fast anyway.
