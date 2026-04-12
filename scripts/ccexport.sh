#! /bin/bash

#%
#% usage: $ME [-v|--verbose] <command>...
#%
#% where <command> is one of:
#%   sets             :: export sets.csv
#%   inventories      :: export inventories.csv
#%   aliases          :: export aliases.csv
#%   pieces           :: export pieces.csv
#%   jekyll-sets      :: export Jekyll _data/sets.json
#%   jekyll-pieces    :: export Jekyll _data/pieces.json
#%   jekyll-parts     :: export Jekyll _data/parts.json
#%   all              :: export all the above
#%   piece-images     :: collect piece images
#%

source "$(dirname "$BASH_SOURCE")/common.sh" || exit 1

Aliases()
{
	Info "generating aliases.csv ..."
	sqlite3 -header -csv build/index.db <<EOF > build/aliases.csv
select *
  from aliases
 where piece_num != alias
 order by piece_num, alias
EOF
}

All()
{
	Sets
	Inventories
	Aliases
	Pieces
	JekyllSets
	JekyllPieces
	JekyllParts
}

Inventories()
{
	Info "generating inventories.csv ..."
	sqlite3 -header -csv build/index.db "select * from canonical_inventories order by set_num, version, piece_num" > build/inventories.csv
}

JekyllParts()
{
	Info "generating Jekyll _data/parts.json ..."
	sqlite3 build/index.db "select * from parts_json" > site/_data/parts.json
}

JekyllPieces()
{
	Info "generating Jekyll _data/pieces.json ..."
	sqlite3 build/index.db "select * from pieces_json" > site/_data/pieces.json
}

JekyllSets()
{
	Info "generating Jekyll _data/sets.json ..."
	sqlite3 build/index.db "select * from sets_json" > site/_data/sets.json
}

Pieces()
{
	Info "generating pieces.csv ..."

	cat <<SQL | sqlite3 -header -csv build/index.db > build/pieces.csv
select piece_num
    -- this way it will be empty if no image exist - join is only for this
     , '$CDN_URL/pieces/$IMG_SIZE/' || i.piece_num || '.png' img_url
  from pieces
  left join canonical_piece_images i
 using (piece_num, ts)
 order by piece_num
SQL
}

PieceImages()
{
	Info "collecting original piece images ..."

	rm -rf build/pieces-prev
	[[ -e build/pieces ]] && mv $VERBOSE build/pieces build/pieces-prev
	mkdir $VERBOSE build/pieces

	local procs="$(nproc || echo 1)"
	cat <<SQL | sqlite3 -tabs build/index.db | tr -d '\r' | xargs -n2 -P"$procs" cp $VERBOSE --preserve=timestamp -T
select 'sets/' || set_num || '/' || version || '/pieces-' || type || '/' || img
     , 'build/pieces/' || piece_num || '.png'
  from pieces
 where img is not null
SQL

	Info "resizing ..."

	mkdir $VERBOSE "build/pieces/$IMG_SIZE"
	RunMagick --version > /dev/null  # sets $MAGICK var

	find build/pieces -maxdepth 1 -name '*.png' -print0 | \
		xargs -0 -n500 -P"$procs" $MAGICK mogrify -resize "$IMG_SIZE" -gravity center -background none -extent "$IMG_SIZE" -path "build/pieces/$IMG_SIZE"

	Info "stripping ..."
	"$(dirname "$SCRIPT_PATH")/strip_images.sh" "build/pieces/$IMG_SIZE"

	Info "updating timestamps ..."
	# FYI via 'touch -r <src> <dst>' it takes too long in git bash
	find "build/pieces/$IMG_SIZE" -name "*.png" | python -c "
import os
import sys
for line in sys.stdin:
    dst = line.strip()
    src = dst.replace('/$IMG_SIZE', '')
    stat = os.stat(src)
    os.utime(dst, ns=(stat.st_atime_ns, stat.st_mtime_ns))
"
}

Sets()
{
	Info "generating sets.csv ..."
	sqlite3 -header -csv build/index.db "select * from sets order by set_num" > build/sets.csv
}

CDN_URL="https://cdn.cadacsv.com"
IMG_SIZE="85x85"

COMMANDS=()

while [[ $# -gt 0 ]]; do
	case "$1" in
		aliases|all|inventories|jekyll-parts|jekyll-pieces|jekyll-sets|pieces|piece-images|sets)
			COMMANDS+=("$1")
			shift
			;;
		*)
			ProcessCommonArgs "$@" && shift || shift
			;;
	esac
done

[[ "${#COMMANDS[@]}" -gt 0 ]] || Die -h "no commands provided"

cd "$(dirname "$SCRIPT_PATH")/../"

[[ -f build/index.db ]] || Die "index db does not exist; run 'ccmake.py db' first"

for COMMAND in "${COMMANDS[@]}"; do
	$(IFS=-; set $COMMAND; IFS=; echo "${*^}")  # :-)
done

Info "done"
