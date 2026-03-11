#! /bin/bash

#%
#% usage: $ME [-v|--verbose] [-r|--reset] <command>...
#%
#% where <command> is one of:
#%   sets             :: export sets.csv
#%   inventories      :: export inventories.csv
#%   pieces           :: export pieces.csv
#%   piece-images     :: collect piece images
#%   jekyll-sets      :: export Jekyll _data/sets.json
#%   jekyll-pieces    :: export Jekyll _data/pieces.json
#%

source "$(dirname "$BASH_SOURCE")/common.sh" || exit 1

Prelude()
{
	local what="$1"
	local where="$2"

	Info "$what ..."

	[[ -f build/index.db ]] || Die "index db does not exist; run 'ccmake.py db' first"

	if [[ -e "$where" ]]; then
		if [[ "$RESET" -eq 0 ]]; then
			Info "skipped $what (already exists)"
			exit 0
		fi

		rm -rf "$where"
		Info -v "removed ${where@Q}"
	fi
}

Inventories()
{
	Prelude "generating inventories.csv" build/inventories.csv

	sqlite3 -header -csv build/index.db "select * from inventories order by set_num, version, piece_num" > build/inventories.csv
}

JekyllPieces()
{
	Prelude "generating Jekyll _data/pieces.json" site/_data/pieces.json

	sqlite3 build/index.db "select * from pieces_json" > site/_data/pieces.json
}

JekyllSets()
{
	Prelude "generating Jekyll _data/sets.json" site/_data/sets.json

	sqlite3 build/index.db "select * from sets_json" > site/_data/sets.json
}

Pieces()
{
	Prelude "generating pieces.csv" build/pieces.csv

	cat <<SQL | sqlite3 -header -csv build/index.db > build/pieces.csv
select piece_num
     , '$CDN_URL/pieces/$IMG_SIZE/' || img img_url
  from pieces
  left join piece_images
 using (piece_num, ts)
 order by piece_num
SQL
}

PieceImages()
{
	Prelude "collecting original piece images" build/pieces

	mkdir $VERBOSE build/pieces

	local procs="$(nproc || echo 1)"
	cat <<SQL | sqlite3 build/index.db | tr -d '\r' | xargs -P"$procs" cp $VERBOSE --preserve=timestamp -t build/pieces
select 'sets/' || set_num || '/' || version || '/pieces-' || type || '/' || img
  from pieces
  join piece_images
 using (piece_num, ts)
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
	Prelude "generating sets.csv" build/sets.csv

	sqlite3 -header -csv build/index.db "select * from sets order by set_num" > build/sets.csv
}

CDN_URL="https://cdn.cadacsv.com"
IMG_SIZE="85x85"

if [[ "$1" == "inner-index" ]]; then
	[[ "$2" == "-v" ]] && { VERBOSE=-v; shift; }
	InnerIndex "$2"
	exit $?
fi

COMMANDS=()
RESET=0

while [[ $# -gt 0 ]]; do
	case "$1" in
		inventories|jekyll-pieces|jekyll-sets|pieces|piece-images|sets)
			COMMANDS+=("$1")
			shift
			;;
		-r|--reset)
			RESET=1
			shift
			;;
		*)
			ProcessCommonArgs "$@" && shift || shift
			;;
	esac
done

[[ "${#COMMANDS[@]}" -gt 0 ]] || Die -h "no commands provided"

cd "$(dirname "$SCRIPT_PATH")/../"

for COMMAND in "${COMMANDS[@]}"; do
	$(IFS=-; set $COMMAND; IFS=; echo "${*^}")  # :-)
done

Info "done"
