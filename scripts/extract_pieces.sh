#! /bin/bash

set -eu

Synopsis()
{
	echo -e "usage: $ME [--reset] --extract|--merge|--trim <dir>...\n" >&2
}

Die()
{
	echo -e "$ME: $*" >&2
	exit 1
}

Info()
{
	echo ":: $*" >&2
}

Trim()
{
	local pct="$1"
	local src="$2"
	local dst="$3"
	# $MAGICK "$src" -crop "$($MAGICK "$src" -alpha extract -threshold "$pct" -format "%@" info:)" +repage "$dst"
	$MAGICK "$src" \( +clone -alpha extract -threshold "$pct" -set option:crop "%@" +delete \) -crop "%[crop]" +repage "$dst"
}

TrimPiece()
{
	local name="$(basename "$1")"
	Info "trimming $name"

	Trim  5% "$1" "pieces-extracted-trimmed/$name"
	Trim 30% "$1" "pieces-extracted-trimmed-sharp/$name"
}

ActionExtract()
{
	if grep -Eqx '(bom|pieces_extracted)=n/a' info.ini; then
		printf "%-10s ...n/a\n" ""
		return
	fi

	local pdf="$(grep -Po "^bom=\K[^[]+" info.ini)"
	local first="$(grep -Po "^bom=.+\[\K\d+" info.ini)"
	local last="$(grep -Po "^bom=.+?\K\d+(?=\])" info.ini)"

	if [[ "$first" -eq "$last" ]]; then
		printf "%-10s " "[$first]"
	else
		printf "%-10s " "[$first-$last]"
	fi
	printf "..."

	if [[ -d pieces-extracted-original ]]; then
		if [[ "$RESET" -eq 0 ]]; then
			echo skipped
			return
		fi
		rm -rf pieces-extracted-original
	fi

	mkdir -p pieces-extracted-original

	pdfimages -f $first -l $last "$pdf" "pieces-extracted-original/p"

	echo OK
}

ActionMerge()
{
	local orig_dir=pieces-extracted-original-edited
	test -d "$orig_dir" || orig_dir=pieces-extracted-original
	test -d "$orig_dir" || Die "directory $orig_dir not found"

	if [[ -d "pieces-extracted-merged" ]]; then
		if [[ "$RESET" -eq 0 ]]; then
			echo skipped
			return
		fi
		rm -rf pieces-extracted-merged
	fi

	mkdir -p pieces-extracted-merged

	echo merging...

	local resize_mask="$(grep -Pox 'resize_mask_when_merging=\K1' info.ini || echo 0)"
	[[ "$resize_mask" -eq 0 ]] || Info "FYI: with mask resize"

	local file mask
	while read file mask; do
		echo -n ":: $file + $mask ..."

		[[ -f "$orig_dir/$file" ]] || Die "$orig_dir/$file not found"
		[[ -f "$orig_dir/$mask" ]] || Die "$orig_dir/$mask not found"

		local extra=()
		if [[ "$resize_mask" -eq 1 ]]; then
			extra=(-resize "$(identify -format '%wx%h!' "$orig_dir/$file")")
		fi

		$MAGICK "$orig_dir/$file" "$orig_dir/$mask" "${extra[@]}" -alpha off -compose CopyOpacity -composite "pieces-extracted-merged/${file%.*}.png"
		echo OK
	done < <(ls "$orig_dir/" | xargs -n2)

	chmod a-w "pieces-extracted-merged"/*
}

ActionTrim()
{
	local dir=pieces-extracted-merged-edited
	test -d "$dir" || dir=pieces-extracted-merged
	test -d "$dir" || Die "directory $dir not found"

	if [[ -d pieces-extracted-trimmed || -d pieces-extracted-trimmed-sharp ]]; then
		if [[ "$RESET" -eq 0 ]]; then
			echo skipped
			return
		fi
		rm -rf pieces-extracted-trimmed{,-sharp}
	fi

	mkdir -p pieces-extracted-trimmed{,-sharp}

	local procs="${NUM_PROCS:-$(nproc || echo 1)}"
	if [[ "$procs" -gt 1 ]]; then
		echo "trimming ($procs procs) ..."
		ls $dir/*.png | xargs -n1 -P"$procs" "$SCRIPT_PATH" --trim-piece
	else
		echo trimming...

		local x
		for x in $dir/*.png; do
			TrimPiece "$x"
		done
	fi
}

ME="$(basename "$BASH_SOURCE")"
SCRIPT_PATH="$(readlink -f "$BASH_SOURCE")"

RESET=0
[[ "$#" -eq 0 || "$1" != "--reset" ]] || { shift; RESET=1; }

[[ "$#" -ge 2 && "$1" =~ ^--(extract|merge|trim(-piece)?)$ ]] || { Synopsis; Die "invalid/missing arguments"; }
ACTION="${1:2}"
shift

[[ "$ACTION" == extract ]] || { which magick &> /dev/null && MAGICK=magick || MAGICK=convert; which $MAGICK > /dev/null || Die "magick/convert executable not found"; }
[[ "$ACTION" != extract ]] || which pdfimages > /dev/null

if [[ "$ACTION" == "trim-piece" ]]; then
	TrimPiece "$1"
	exit $?
fi

for DIR in "$@"; do
	printf ":: %-10s " "$DIR"
	pushd "$DIR" > /dev/null

	case "$ACTION" in
		extract) ActionExtract;;
		merge)   ActionMerge;;
		trim)    ActionTrim;;
	esac

	popd > /dev/null
done

Info "done"
