create table sets (set_num TEXT, title TEXT, num_pieces INTEGER);
create table set_notes (set_num TEXT, note TEXT);
create table set_versions (set_num TEXT, version TEXT, num_pieces INTEGER, bom TEXT, has_w INTEGER);
create table set_version_notes (set_num TEXT, version TEXT, note TEXT);
create table set_version_refs (set_num TEXT, version TEXT, file TEXT, quality TEXT, spec EXT, from_ TEXT, sku TEXT);
create table inventories (set_num TEXT, version TEXT, piece_num TEXT, quantity INTEGER);
create table bom (set_num TEXT, version TEXT, img TEXT, width INTEGER, height INTEGER, ts INTEGER);
create table pieces_exported (set_num TEXT, version TEXT, img TEXT, width INTEGER, height INTEGER, ts INTEGER);
create table pieces_extracted (set_num TEXT, version TEXT, img TEXT, width INTEGER, height INTEGER, ts INTEGER);
-- It stores also cases where piece_num = alias. In the following views this
-- allows to use join instead of left join and refer aliases.piece_num directly
-- instead of using coalesce(aliases.piece_num, <table>.piece_num), which
-- drastically improve performance.
create table aliases (piece_num TEXT, alias TEXT);
create table piece_props (piece_num TEXT, name TEXT, part_num TEXT);
create table part_props (part_num TEXT, name TEXT);

create view canonical_inventories as
    select set_num
         , version
         , a.piece_num
         , quantity
      from inventories i
      join aliases a
        on i.piece_num = a.alias
;

create view piece_images as
    select rtrim(img, '.png') piece_num
         , 'extracted' type
         , *
      from pieces_extracted
     union all
    select rtrim(img, '.png') piece_num
         , 'exported' type
         , *
      from pieces_exported
;

create view canonical_piece_images as
    select a.piece_num
         , type
         , set_num
         , version
         , img
         , width
         , height
         , ts
      from piece_images i
      join aliases a
        on i.piece_num = a.alias
;

create view pieces as
with
    scored as (
        select *
            -- for exported consider only 25%+ larger w and h on avg, (1/1.25)^2=0.64
             , width * height * case when type = 'exported' then 0.64 else 1 end score
          from canonical_piece_images
    ),
    max_scores as (
        select piece_num
             , max(score) max_score
          from scored
         group by piece_num
    ),
    min_tss as (
        select *
             , min(ts) ts
          from scored
          join max_scores
            on scored.piece_num = max_scores.piece_num
           and scored.score = max_scores.max_score
         group by scored.piece_num
    )
    select *
      from (select distinct piece_num from canonical_inventories)
      left join piece_props
     using (piece_num)
      left join min_tss
     using (piece_num)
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
    set_version_refs_agg as (
        select
            set_num,
            version,
            json_group_array(
                json_object(
                    'file'   , file,
                    'quality', quality,
                    'spec'   , spec,
                    'from'   , from_,
                    'sku'    , sku
                )
                order by
                    spec, file
            ) set_version_refs
        from
            set_version_refs
        group by
            set_num, version
    ),
    total_bom_agg as (
        select
            set_num,
            version,
            sum(quantity) total_bom
        from
            inventories
        group by
            set_num, version
    ),
    unique_bom_agg as (
        select
            set_num,
            version,
            count(*) unique_bom
        from
            inventories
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
                order by
                    img
            ) bom_pages
        from
            bom
        group by
            set_num, version
    ),
    set_version_notes_agg as (
        select
            set_num,
            version,
            json_group_array(
                note order by note
            ) set_version_notes
        from
            set_version_notes
        group by
            set_num, version
    ),
    inventories_agg as (
        select
            set_num,
            version,
            json_group_array(
                json_object(
                    'piece_num', a.piece_num,
                    'alias'    , a.alias,
                    'quantity' , quantity
                )
                order by
                    a.piece_num
            ) inventory
        from
            inventories i
        join aliases a
            on i.piece_num = a.alias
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
                order by
                    img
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
                order by
                    img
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
                    'refs'            , json(set_version_refs),
                    'total_bom'       , total_bom,
                    'unique_bom'      , unique_bom,
                    'bom'             , bom,
                    'bom_pages'       , json(bom_pages),
                    'has_w'           , has_w,
                    'notes'           , json(set_version_notes),
                    'inventory'       , json(inventory),
                    'pieces_exported' , json(pieces_exported),
                    'pieces_extracted', json(pieces_extracted)
                )
                order by
                    version
            ) set_versions
        from
            set_versions
        left join
            set_version_refs_agg
        using
            (set_num, version)
        left join
            total_bom_agg
        using
            (set_num, version)
        left join
            unique_bom_agg
        using
            (set_num, version)
        left join
            bom_pages_agg
        using
            (set_num, version)
        left join
            set_version_notes_agg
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
            json_group_array(
                note order by note
            ) set_notes
        from
            set_notes
        group by
            set_num
    )
select
    json_group_array(
        json_object(
            'set_num'   , set_num,
            'title'     , title,
            'total_box' , num_pieces,
            'notes'     , json(set_notes),
            'versions'  , json(set_versions)
        )
        order by
            set_num
    )
from
    sets
    -- (select * from sets limit 100)
left join
    set_notes_agg
using
    (set_num)
left join
    set_versions_agg
using
    (set_num)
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
                order by
                    set_num, version
            ) sets
        from
            canonical_inventories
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
                order by
                    set_num, version, type
            ) images
        from
            canonical_piece_images
        group by
            piece_num
    )
select
    json_group_array(
        json_object(
            'piece_num', piece_num,
            'name'     , part_props.name || coalesce(', ' || pieces.name, ''),
            'part_num' , part_num,
            'ts'       , ts,
            'sets'     , json(sets),
            'images'   , json(images)
        )
        order by
            piece_num
    )
from
    pieces
    -- (select * from pieces limit 100)
left join
    part_props
using
    (part_num)
left join
    sets_agg
using
    (piece_num)
left join
    images_agg
using
    (piece_num)
;

create view parts_json as
with
    pieces_agg as (
        select
            part_num,
            json_group_array(
                piece_num
                order by
                    piece_num
            ) pieces
        from
            piece_props
        group by
            part_num
    )
select
    json_group_array(
        json_object(
            'part_num', part_num,
            'name'    , name,
            'pieces'  , json(pieces)
        )
        order by
            part_num
    )
from
    part_props
full join
    pieces_agg
using
    (part_num)
;

-- Indexes are not necessary at this point.
