#! /bin/bash

#%
#% usage: $ME [-v|--verbose] [-r|--reset] <command>...
#%
#% where <command> is one of:
#%   index            :: build img index
#%   db               :: build index db
#%   sets             :: generate sets.csv
#%   inventories      :: generate inventories.csv
#%   pieces           :: generate pieces.csv
#%   piece-images     :: collect piece images
#%

source "$(dirname "$BASH_SOURCE")/common.sh" || exit 1

InnerIndex()
{
	[[ -d "$1" ]]  || Die "directory '$1' does not exist (pwd: $(pwd))"
	[[ "$1" =~ ^sets/C[0-9]+/X?[0-9]+$ ]] || Die "unexpected directory format: '$1'"

	local dir="$1"
	local out_dir="build/index/$dir"
	mkdir -p "$out_dir"

	local ver_num="${dir##*/}"
	local set_num="${dir:5:$((${#dir}-${#ver_num}-6))}"

	set -o pipefail

	local name failure= status=skipped
	for name in bom pieces-exported pieces-extracted; do
		if [[ -d "$dir/$name" ]]; then
			RunMagick identify -format "$set_num,$ver_num,%f,%w,%h\n" "$dir/$name/*.{jp?,png}" \
				| python scripts/inject_ts.py "$dir/$name" > "$out_dir/$name.csv" && status=OK || failure=error
		fi
	done

	if [[ -f "$dir/inventory.csv" ]]; then
		sed -r "s/(.+),(.+)/\2,\1/; s/^/$set_num,$ver_num,/" "$dir/inventory.csv" > "$out_dir/inventory.csv" && status=OK || failure=error
	fi

	Info -v "$(printf "%-14s" "$dir") ...${failure:-$status}"
}

Prelude()
{
	local what="$1"
	local where="$2"

	Info "$what ..."

	[[ "${3-}" != "-db" || -f build/index.db ]] || Die "index db does not exist; run '$ME db' first"

	if [[ -e "$where" ]]; then
		if [[ "$RESET" -eq 0 ]]; then
			Info "skipped $what (already exists)"
			exit 0
		fi

		rm -rf "$where"
		Info -v "removed ${where@Q}"
	fi
}

Index()
{
	Prelude "building img index" build/index

	mkdir $VERBOSE build/index

	local procs="$(nproc || echo 1)"
	find sets -mindepth 2 -maxdepth 2 -type d -not -path '*+*' | xargs -n1 -P"$procs" "$SCRIPT_PATH" inner-index $VERBOSE || Die "failed to build img index"
}

Db()
{
	Prelude "building index db" build/index.db

	local img_table="set_num TEXT, version TEXT, img TEXT, width INTEGER, height INTEGER, ts TEXT"

	sqlite3 build/index.db <<SQL || Die "failed to build index db"
.mode csv

DROP TABLE IF EXISTS sets;
CREATE TABLE sets (set_num TEXT, title TEXT, num_pieces INTEGER);

INSERT INTO sets (set_num, title, num_pieces)
VALUES
$(
	first=1
	for dir in sets/C*; do
		[[ "$dir" == *+* ]] && continue
		[[ "$first" -eq 1 ]] && first=0 || echo ,
		awk -v set_num="${dir:5}" -v q="'" < "$dir/info.ini" '
			BEGIN {
				title = "NULL"
				num_pieces = "NULL"
			}
			/^title=/ {
				gsub(q, q q)
				title = q substr($0, 7) q
			}
			/^total_box=[0-9]+/ {
				num_pieces = substr($0, 11)
			}
			END {
				print "(" q set_num q "," title "," num_pieces ")"
			}
		'
	done
);

create table inventories (set_num TEXT, version TEXT, piece_num TEXT, quantity INTEGER);
$(printf ".import %s inventories\n" $(find build/index -name inventory.csv))

create table bom ($img_table);
$(printf ".import %s bom\n" $(find build/index -name bom.csv))

create table pieces_exported ($img_table);
$(printf ".import %s pieces_exported\n" $(find build/index -name pieces-exported.csv))

create table pieces_extracted ($img_table);
$(printf ".import %s pieces_extracted\n" $(find build/index -name pieces-extracted.csv))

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

SQL

	local table output
	for table in bom pieces_exported pieces_extracted; do
		output="$(sqlite3 -table build/index.db <<SQL
select img
     , ts
     , group_concat(set_num || '/' || version) sets
  from $table
 group by img, ts
having count(*) > 1
SQL
)"
		test -z "$output" || Die "duplicate ts detected:"$'\n'"$output"
	done
}

Inventories()
{
	Prelude "generating inventories.csv" build/inventories.csv -db

	sqlite3 -header -csv build/index.db "select * from inventories" > build/inventories.csv
}

Pieces()
{
	Prelude "generating pieces.csv" build/pieces.csv -db

	cat <<SQL | sqlite3 -header -csv build/index.db > build/pieces.csv
select piece_num
     , '$CDN_URL/pieces/$IMG_SIZE/' || img img_url
  from pieces
  join piece_images
 using (piece_num, ts)
 order by piece_num
SQL
}

PieceImages()
{
	Prelude "collecting original piece images" build/pieces -db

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
	Prelude "generating sets.csv" build/sets.csv -db

	sqlite3 -header -csv build/index.db "select * from sets" > build/sets.csv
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
		db|index|inventories|pieces|piece-images|sets)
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
