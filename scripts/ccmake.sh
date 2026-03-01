#! /bin/bash

#%
#% usage: $ME [-v|--verbose] [-r|--reset] <command>
#%
#% where <command> is one of:
#%   index         :: build img index
#%   db            :: build index db
#%   sets          :: generate sets.csv
#%   inventories   :: generate inventories.csv
#%   pieces        :: generate pieces.csv
#%   piece-images  :: collect piece images
#%   jekyll-data   :: generate Jekyll _data
#%

source "$(dirname "$BASH_SOURCE")/common.sh" || exit 1

InnerIndex()
{
	[[ -d "$1" ]]  || Die "directory '$1' does not exist (pwd: $(pwd))"
	[[ "$1" =~ ^sets/C[0-9]+/X?[0-9]+$ ]] || Die "unexpected directory format: '$1'"

	local dir="$1"
	local out_dir="build/index/$dir"
	mkdir "$out_dir"

	local ver_num="${dir##*/}"
	local set_num="${dir:5:$((${#dir}-${#ver_num}-6))}"

	local name failure= status=skipped
	for name in bom pieces-exported pieces-extracted; do
		if [[ -d "$dir/$name" ]]; then
			RunMagick identify -format "$set_num,$ver_num,%f,%w,%h\n" "$dir/$name/*.{jp?,png}" > "$out_dir/$name.csv" && status=OK || failure=error
		fi
	done

	if [[ -f "$dir/inventory.csv" ]]; then
		sed -r "s/(.+),(.+)/\2,\1/; s/^/$set_num,$ver_num,/" "$dir/inventory.csv" > "$out_dir/inventory.csv" && status=OK || failure=error
	fi

	Info "$(printf "%-14s" "$dir") ...${failure:-$status}"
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

		rm $VERBOSE -rf "$where"
	fi
}

Index()
{
	Prelude "building img index" build/index

	mkdir $VERBOSE build/index

	local procs="$(nproc || echo 1)"
	find sets -mindepth 2 -maxdepth 2 -type d -not -path '*+*' | xargs -n1 -P"$procs" "$SCRIPT_PATH" inner-index || Die "failed to build img index"
}

Db()
{
	Prelude "building index db" build/index.db

	local img_table="set_num TEXT, version TEXT, img TEXT, width INTEGER, height INTEGER"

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

DROP TABLE IF EXISTS inventories;
CREATE TABLE inventories (set_num TEXT, version TEXT, piece_num TEXT, quantity INTEGER);
$(printf ".import %s inventories\n" $(find build/index -name inventory.csv))

DROP TABLE IF EXISTS bom;
CREATE TABLE bom ($img_table);
$(printf ".import %s bom\n" $(find build/index -name bom.csv))

DROP TABLE IF EXISTS pieces_exported;
CREATE TABLE pieces_exported ($img_table);
$(printf ".import %s pieces_exported\n" $(find build/index -name pieces-exported.csv))

DROP TABLE IF EXISTS pieces_extracted;
CREATE TABLE pieces_extracted ($img_table);
$(printf ".import %s pieces_extracted\n" $(find build/index -name pieces-extracted.csv))

SQL
}

Inventories()
{
	Prelude "generating inventories.csv" build/inventories.csv -db

	sqlite3 -header -csv build/index.db "select * from inventories" > build/inventories.csv
}

Pieces()
{
	Prelude "generating pieces.csv" build/pieces.csv -db

	cat <<-SQL | sqlite3 -header -csv build/index.db > build/pieces.csv
		select rtrim(img, '.png') piece_num, 'https://cdn.cada-csv.com/pieces/' || img img_url
		$PIECES_SQL_TAIL
	SQL
}

PieceImages()
{
	Prelude "collecting piece images" build/piece-images -db

	mkdir $VERBOSE build/piece-images

	cat <<-SQL | sqlite3 build/index.db | tr -d '\r' | xargs cp $VERBOSE -t build/piece-images
		select 'sets/' || set_num || '/' || version || '/' || type || '/' || img
		$PIECES_SQL_TAIL
	SQL
}

Sets()
{
	Prelude "generating sets.csv" build/sets.csv -db

	sqlite3 -header -csv build/index.db "select * from sets" > build/sets.csv
}

JekyllData()
{
	Prelude "generating Jekyll _data" site/_data -db

	mkdir $VERBOSE site/_data

	echo TODO
}

if [[ $# -eq 2 && "$1" == "inner-index" ]]; then
	InnerIndex "$2"
	exit $?
fi

PIECES_SQL_TAIL=$(cat <<SQL
  from (
        select *
             , width * height weight
             , 'pieces-extracted' type
          from pieces_extracted
         union all
        select *
            -- consider 25%+ larger w and h on avg, (1/1.25)^2=0.64
             , width * height * 0.64 weight
             , 'pieces-exported' type
          from pieces_exported
       )
 group by img
having max(weight)
 order by img
SQL
)

COMMAND=
RESET=0

while [[ $# -gt 0 ]]; do
	case "$1" in
		db|index|inventories|jekyll-data|pieces|piece-images|sets)
			[[ -z "$COMMAND" ]] || Die -h "multiple commands are not allowed: '$COMMAND' '$1'"
			COMMAND="$1"
			shift
			break
			;;
		-r|--reset)
			RESET=1
			shift
			;;
		*)
			ProcessCommonArgs "$@" && { shift; break; } || shift
			;;
	esac
done

[[ -n "$COMMAND" ]] || Die -h "no command provided"
ExpectArgs 0 0 "$COMMAND" "$@"

cd "$(dirname "$SCRIPT_PATH")/../"

FUNC=$(IFS=-; set $COMMAND; IFS=; echo "${*^}")  # :-)
$FUNC

Info "done"
