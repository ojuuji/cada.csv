#! /bin/bash

#%
#% usage: $ME [-v|--verbose] [-r|--reset] <command>
#%
#% where <command> is one of:
#%   db                     :: [re]create index db
#%   pieces <out.csv>       :: generate pieces csv out of index db
#%   piece-images <outdir>  :: collect piece images
#%

source "$(dirname "$BASH_SOURCE")/common.sh" || exit 1

InnerIndex()
{
	[[ -d "$1" ]]  || Die "directory '$1' does not exist (pwd: $(pwd))"
	[[ "$1" =~ ^sets/C[0-9]+/X?[0-9]+$ ]] || Die "unexpected directory format: '$1'"

	local dir="$1"
	local out_dir="tmp/index/$dir"
	mkdir -p "$out_dir"

	local ver_num="${dir##*/}"
	local set_num="${dir:5:$((${#dir}-${#ver_num}-6))}"

	local name failure= status=skipped
	for name in bom pieces-exported pieces-extracted; do
		if [[ -d "$dir/$name" ]]; then
			RunMagick identify -format "$set_num,$ver_num,%f,%w,%h\n" "$dir/$name/*.{jp?,png}" > "$out_dir/$name.csv" && status=OK || failure=error
		fi
	done

	if [[ -f "$dir/inventory.csv" ]]; then
		sed -s "s/^/$set_num,$ver_num,/" "$dir/inventory.csv" > "$out_dir/inventory.csv" && status=OK || failure=error
	fi

	Info "$(printf "%-14s" "$dir") ...${failure:-$status}"
}

BuildImgIndex()
{
	Info "building img index ..."

	if [[ -d tmp/index ]]; then
		if [[ "$RESET" -eq 0 ]]; then
			Info "skipped building img index (already exists)"
			return
		fi
		rm $VERBOSE -rf tmp/index
	fi

	mkdir $VERBOSE tmp/index

	local procs="$(nproc || echo 1)"
	find sets -mindepth 2 -maxdepth 2 -type d -not -path '*+*' | xargs -n1 -P"$procs" "$SCRIPT_PATH" inner-index || Die "failed to build img index"
}

BuildDb()
{
	Info "building index db ..."

	if [[ -f sets/index.db && "$RESET" -eq 0 ]]; then
		Info "skipped building index db (already exists)"
		return
	fi

	local img_table="set_num TEXT, version TEXT, img TEXT, width INTEGER, height INTEGER"

	sqlite3 sets/index.db <<SQL || Die "failed to build index db"
.mode csv

DROP TABLE IF EXISTS inventories;
CREATE TABLE inventories (set_num TEXT, version TEXT, quantity INTEGER, piece_num TEXT);
$(printf ".import %s inventories\n" $(find tmp/index -name inventory.csv))

DROP TABLE IF EXISTS bom;
CREATE TABLE bom ($img_table);
$(printf ".import %s bom\n" $(find tmp/index -name bom.csv))

DROP TABLE IF EXISTS pieces_exported;
CREATE TABLE pieces_exported ($img_table);
$(printf ".import %s pieces_exported\n" $(find tmp/index -name pieces-exported.csv))

DROP TABLE IF EXISTS pieces_extracted;
CREATE TABLE pieces_extracted ($img_table);
$(printf ".import %s pieces_extracted\n" $(find tmp/index -name pieces-extracted.csv))

SQL
}

CreateDb()
{
	ExpectArgs 0 0 "$COMMAND" "$@"

	cd "$(dirname "$SCRIPT_PATH")/../"

	BuildImgIndex
	BuildDb

	Info "done"
}

PieceImages()
{
	Info "collecting piece images ..."

	ExpectArgs 1 1 "$COMMAND" "$@"

	local db="$(dirname "$SCRIPT_PATH")/../sets/index.db"
	[[ -f "$db" ]] || Die "index db does not exist; run '$ME db' first"

	if [[ -d "$1" ]]; then
		if [[ "$RESET" -eq 0 ]]; then
			Info "skipped collecting piece images (output directory already exists)"
			return
		fi
		rm $VERBOSE -rf "$1"
	fi

	local dir
	dir="$(readlink -f "$1")"
	mkdir $VERBOSE -p "$dir"

	cd "$(dirname "$SCRIPT_PATH")/../"

	cat <<SQL | sqlite3 "$db" | tr -d '\r' | xargs cp $VERBOSE -t "$dir"
select 'sets/' || set_num || '/' || version || '/' || type || '/' || img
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
}

if [[ $# -eq 2 && "$1" == "inner-index" ]]; then
	InnerIndex "$2"
	exit $?
fi

COMMAND=
RESET=0

while [[ $# -gt 0 ]]; do
	case "$1" in
		db|piece-images)
			COMMAND="$1"
			shift
			break
			;;
		pieces)
			Die "TODO"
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

case "$COMMAND" in
	db)
		CreateDb "$@"
		;;
	piece-images)
		PieceImages "$@"
		;;
esac
