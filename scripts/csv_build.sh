#! /bin/bash

set -u

Synopsis()
{
	cat <<-EOF >&2

		usage: $ME <command>

		where <command> is one of:
		  db [--reset] <out.db>    :: [re]create local db
		  parts <in.db> <out.csv>  :: generate parts.csv

	EOF
}

Die()
{
	echo "$ME: $*" >&2
	exit 1
}

Info()
{
	echo ":: $*" >&2
}

RunMagick()
{
	if [[ -z "$MAGICK" ]]; then
		if which magick &> /dev/null; then
			MAGICK=magick
		elif which convert &> /dev/null; then
			MAGICK=convert
		else
			Die "magick/convert executable not found"
		fi
	fi

	$MAGICK "$@"
}

InnerIndex()
{
	[[ $# -eq 1 ]]    || Die "expected one arg but got $# args"
	[[ -d "$1" ]]     || Die "directory '$1' does not exist (pwd: $(pwd))"
	[[ "$1" == */? ]] || Die "unexpected directory format: '$1'"

	local dir="$1"
	mkdir -p tmp/index/$dir || DIe "failed to create directory 'tmp/index/$dir'"

	local set_num="${dir::-2}"
	set_num="${set_num##*/}"
	local ver_num="${dir: -1}"

	local name failure= status=skipped
	for name in bom pieces-exported pieces-extracted; do
		if [[ -d "$dir/$name" ]]; then
			RunMagick identify -format "$set_num,$ver_num,%f,%w,%h\n" "$dir/$name/*.{jp?,png}" > "tmp/index/$dir/$name.csv"
			[[ $? -ne 0 ]] && failure=error || status=OK
		fi
	done

	if [[ -f "$dir/inventory.csv" ]]; then
		sed -s "s/^/$set_num,$ver_num,/" "$dir/inventory.csv" > "tmp/index/$dir/inventory.csv"
		[[ $? -ne 0 ]] && failure=error || status=OK
	fi

	Info "$dir ...${failure:-$status}"
}

BuildImgIndex()
{
	local reset="$1"
	local script_path="$2"

	if [[ -d tmp/index && "$reset" -eq 0 ]]; then
		Info "skipped img index rebuild"
	else
		Info "rebuilding img index ..."

		[[ "$reset" -eq 0 ]] || rm -rf tmp/index || Die "failed to remove tmp/index directory"
		mkdir -p tmp/index || Die "failed to create tmp/index directory"

		ls -d sets/C*/? | xargs -n1 -P"$(nproc || echo 1)" "$script_path" inner-index || Die "failed to rebuild img index"
	fi
}

GenerateDb()
{
	if [[ -d tmp/index.db && "$reset" -eq 0 ]]; then
		Info "skipped generating db (already exists)"
		return
	fi

	Info "generating db ..."

	local img_table="set_num TEXT, version TEXT, img TEXT, width INTEGER, height INTEGER"

	sqlite3 tmp/index.db <<SQL || Die "failed to generate db"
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

BuildDb()
{
	local reset=0
	while [[ $# -gt 0 ]]; do
		case "$1" in
			--reset)
				reset=1
				shift
				;;
			--)
				shift
				break
				;;
			-*)
				Die "invalid argument '$1' for '$COMMAND' command"
				;;
			*)
				break
				;;
		esac
	done

	[[ $# -gt 0 ]] || Die "missing <out.db> argument"
	local out="$1"
	shift
	[[ $# -eq 0 ]] || Die "$# extra argument(s) for '$COMMAND' command: $@"

	if [[ -f "$out" && "$reset" -eq 0 ]]; then
		Info "db '$out' already exists"
		return
	fi

	local script_path="$(readlink -f "$BASH_SOURCE")"
	local work_dir="$(dirname "$script_path")/../"
	pushd "$work_dir" > /dev/null || Die "failed to cd to work dir"

	BuildImgIndex "$reset" "$script_path"
	GenerateDb "$reset"

	popd > /dev/null || Die "failed to popd"

	Info "copying to '$out' ..."
	cp "$work_dir/tmp/index.db" "$out"

	Info "done"
}

ME="$(basename "$BASH_SOURCE")"
MAGICK=

if [[ "$#" -eq 0 ]]; then
	Synopsis
	Die "no command provided"
fi

COMMAND="$1"
shift

case "$COMMAND" in
	db)
		BuildDb "$@"
		;;
	inner-index)
		InnerIndex "$@"
		;;
	*)
		Synopsis
		Die "invalid command: '$COMMAND'"
		;;
esac
