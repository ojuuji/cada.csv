create table config(cdn_url TEXT, pv_width INTEGER, pv_height INTEGER);
create table sets (set_num TEXT, title TEXT, num_pieces INTEGER);
create table set_notes (set_num TEXT, note TEXT);
create table set_versions (set_num TEXT, version TEXT, num_pieces INTEGER, bom_ref TEXT, bom_file TEXT, has_w INTEGER);
create table set_version_notes (set_num TEXT, version TEXT, note TEXT);
create table set_version_refs (set_num TEXT, version TEXT, file TEXT, quality TEXT, spec EXT, from_ TEXT, sku TEXT);
create table inventories (set_num TEXT, version TEXT, piece_num TEXT, quantity INTEGER);
create table set_images (set_num TEXT, version TEXT, priority INT, img TEXT, width INTEGER, height INTEGER, ts INTEGER, pv_img TEXT, pv_width INTEGER, pv_height INTEGER, pv_ts INTEGER);
create table bom (set_num TEXT, version TEXT, img TEXT, width INTEGER, height INTEGER, ts INTEGER, pv_img TEXT, pv_width INTEGER, pv_height INTEGER, pv_ts INTEGER);
create table piece_images (set_num TEXT, version TEXT, piece_num TEXT, img TEXT, type TEXT, width INTEGER, height INTEGER, ts INTEGER);
-- It stores also cases where piece_num = alias. In the following views this
-- allows to use join instead of left join and refer aliases.piece_num directly
-- instead of using coalesce(aliases.piece_num, <table>.piece_num), which
-- drastically improves performance.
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
        select i.*
            -- for exported consider only 25%+ larger w and h on avg, (1/1.25)^2=0.64
            -- and halve the score of images relatively bad for their resolution
            -- and make screenshots → scans → photos a last resort
             , width * height
             * iif(type = 'exported', 0.64, 1)
             * iif(r.quality like '%:bad', 0.5, 1)
             * iif(r.quality like 'screenshot%', 0.1, 1)
             * iif(r.quality like 'scan%', 0.01, 1)
             * iif(r.quality like 'photo%', 0.002, 1) score
          from canonical_piece_images i
          left join set_versions sv
            on i.set_num = sv.set_num
           and i.version = sv.version
          left join set_version_refs r
            on sv.set_num = r.set_num
           and sv.version = r.version
           and sv.bom_file = r.file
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

create view cdn_pv_prefix as
    select cdn_url || '/pieces/'  || pv_width || 'x' || pv_height || '/' piece_pv
      from config
;

create view aliases_csv as
    select *
      from aliases
     where piece_num != alias
     order by piece_num, alias
;

create view inventories_csv as
    select *
      from canonical_inventories
     order by set_num, version, piece_num
;

create view sets_csv as
    select *
      from sets
     order by set_num
;

create view pieces_csv as
    select piece_num
        -- due to i.piece_num it will be empty if no image exist - join is only for this
         , (select * from cdn_pv_prefix) || i.piece_num || '.png' img_url
      from pieces
      left join canonical_piece_images i
     using (piece_num, ts)
     order by piece_num
;

create view sets_json as
with
    set_version_refs_agg as (
        select
            set_num,
            version,
            json_group_object(
                file, json_object(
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
    cdn_set_url_agg as (
        select
            set_num,
            (select cdn_url from config) || '/sets/' || set_num cdn_set_url
        from
            sets
        group by
            set_num
    ),
    set_images_ordered as (
        select
            set_num,
            json_object(
                'priority', priority,
                'img'     , cdn_set_url || '/' || version || '/images/' || img || '?' || ts,
                'width'   , width,
                'height'  , height,
                'preview' , json_object(
                    'img'   , cdn_set_url || '/' || version || '/images/' || pv_img || '?' || pv_ts,
                    'width' , pv_width,
                    'height', pv_height
                )
            ) set_image,
            row_number() over (
                partition by set_num
                order by
                    iif(version like 'X%', 0, 1),           -- prefer X<N> over <N>
                    -cast(ltrim(version, 'X') as integer),  -- then highest version number
                    priority                                -- then highest priority within version
            ) rn
        from
            set_images
        join
            cdn_set_url_agg
        using
            (set_num)
    ),
    set_image_agg as (
        select
            set_num,
            set_image
        from
            set_images_ordered
        where
            rn = 1
    ),
    cdn_set_version_url_agg as (
        select
            set_num,
            version,
            (select cdn_url from config) || '/sets/' || set_num || '/' || version cdn_set_version_url
        from
            set_versions
        group by
            set_num, version
    ),
    set_version_images_agg as (
        select
            set_num,
            version,
            json_group_array(
                json_object(
                    'priority', priority,
                    'img'     , cdn_set_version_url || '/images/' || img || '?' || ts,
                    'width'   , width,
                    'height'  , height,
                    'preview' , json_object(
                        'img'   , cdn_set_version_url || '/images/' || pv_img || '?' || pv_ts,
                        'width' , pv_width,
                        'height', pv_height
                    )
                )
                order by
                    priority
            ) set_version_images
        from
            set_images
        join
            cdn_set_version_url_agg
        using
            (set_num, version)
        group by
            set_num, version
    ),
    bom_pages_agg as (
        select
            set_num,
            version,
            json_group_array(
                json_object(
                    'img'    , cdn_set_version_url || '/bom/' || img || '?' || ts,
                    'width'  , width,
                    'height' , height,
                    'preview', json_object(
                        'img'   , cdn_set_version_url || '/bom/' || pv_img || '?' || pv_ts,
                        'width' , pv_width,
                        'height', pv_height
                    )
                )
                order by
                    img
            ) bom_pages
        from
            bom
        join
            cdn_set_version_url_agg
        using
            (set_num, version)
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
                    part_num, a.piece_num
            ) inventory
        from
            inventories i
        join aliases a
            on i.piece_num = a.alias
        left join piece_props p
            on a.piece_num = p.piece_num
        group by
            set_num, version
    ),
    piece_images_agg as (
        select
            set_num,
            version,
            json_group_object(
                a.piece_num, json_object(
                    'piece_num', a.piece_num,
                    'img'      , cdn_set_version_url || '/pieces/' || img || '?' || ts,
                    'type'     , type,
                    'width'    , width,
                    'height'   , height
                )
                order by
                    part_num
            ) piece_images
        from
            piece_images i
        join aliases a
            on i.piece_num = a.alias
        left join piece_props p
            on a.piece_num = p.piece_num
        join
            cdn_set_version_url_agg
        using
            (set_num, version)
        group by
            set_num, version
    ),
    set_versions_agg as (
        select
            set_num,
            json_group_object(
                version, json_object(
                    'version'     , version,
                    'refs'        , json(set_version_refs),
                    'images'      , json(set_version_images),
                    'bom'         , json_object(
                                        'total'  , total_bom,
                                        'unique' , unique_bom,
                                        'ref'    , bom_file,
                                        'ref_url', cdn_set_version_url || '/bom/' || bom_ref,
                                        'pages'  , json(bom_pages)
                                    ),
                    'has_w'       , has_w,
                    'notes'       , json(set_version_notes),
                    'inventory'   , json(inventory),
                    'piece_images', json(piece_images)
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
            set_version_images_agg
        using
            (set_num, version)
        left join
            bom_pages_agg
        using
            (set_num, version)
        left join
            cdn_set_version_url_agg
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
            piece_images_agg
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
    json_group_object(
        set_num, json_object(
            'set_num'   , set_num,
            'title'     , title,
            'total_box' , num_pieces,
            'image'     , json(set_image),
            'notes'     , json(set_notes),
            'versions'  , json(set_versions)
        )
        order by
            set_num
    )
from
    sets
left join
    set_image_agg
using
    (set_num)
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
                    'set_num' , set_num,
                    'version' , version,
                    'quantity', quantity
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
                    'version', version
                )
                order by
                    set_num, version
            ) images
        from
            canonical_piece_images
        group by
            piece_num
    )
select
    json_group_object(
        piece_num, json_object(
            'piece_num', piece_num,
            'name'     , part_props.name || coalesce(', ' || pieces.name, ''),
            'part_num' , part_num,
            'img'      , (select cdn_url from config) || '/pieces/' || piece_num || '.png?' || ts,
            'width'    , width,
            'height'   , height,
            'preview', json_object(
                'img'   , (select * from cdn_pv_prefix) || piece_num || '.png?' || ts,
                'width' , (select pv_width from config),
                'height', (select pv_height from config)
            ),
            'sets'     , json(sets),
            'images'   , json(images)
        )
        order by
            part_num, piece_num
    )
from
    pieces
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
    json_group_object(
        part_num, json_object(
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

create view meta_json as
with
    inventories_grouped as (
        select
            *
        from
            inventories
        group by
            set_num, version
    ),
    largest_set as (
        select
            set_num, version, sum(quantity) num_pieces
        from
            inventories
        group by
            set_num, version
        order by
            num_pieces desc
        limit
            1
    ),
    largest_set_json as (
        select
            json_object(
                'set_num'   , set_num,
                'version'   , version,
                'num_pieces', num_pieces
            ) j
        from
            largest_set
    ),
    smallest_set as (
        select
            set_num, version, sum(quantity) num_pieces
        from
            inventories
        group by
            set_num, version
        having
            num_pieces > 1
        order by
            num_pieces
        limit
            1
    ),
    smallest_set_json as (
        select
            json_object(
                'set_num'   , set_num,
                'version'   , version,
                'num_pieces', num_pieces
            ) j
        from
            smallest_set
    ),
    longest_piece_num as (
        select
            piece_num
        from
            pieces
        where
            piece_num not like '%.ERR'
        order by
            length(piece_num) desc
        limit
            1
    ),
    bom_pages_max as (
        select
            set_num, version, count(*) num_pages
        from
            bom
        group by
            set_num, version
        order by
            num_pages desc
        limit
            1
    ),
    bom_pages_max_json as (
        select
            json_object(
                'set_num'  , set_num,
                'version'  , version,
                'num_pages', num_pages
            ) j
        from
            bom_pages_max
    )
 select
    json_object(
        'cdn_url'          , (select cdn_url from config),
        'num_sets'         , (select count(*) from sets),
        'num_set_versions' , (select count(*) from set_versions),
        'num_inventories'  , (select count(*) from inventories_grouped),
        'num_parts'        , (select count(distinct part_num) from piece_props),
        'num_pieces'       , (select count(*) from pieces),
        'largest_set'      , (select json(j) from largest_set_json),
        'smallest_set'     , (select json(j) from smallest_set_json),
        'bom_pages_max'    , (select json(j) from bom_pages_max_json),
        'longest_piece_num', (select * from longest_piece_num)
    )
;

-- Indexes are not necessary at this point.
