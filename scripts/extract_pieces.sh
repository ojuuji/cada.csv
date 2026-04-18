#! /bin/bash

#%
#% usage: $ME [--reset] extract|merge|waifu2x|trim|rename|all <dir>...
#%        where 'all' means 'waifu2x' -> 'trim' i.e. all actions not requiring manual review
#%

source "$(dirname "$BASH_SOURCE")/common.sh" || exit 1

Trim()
{
	local pct="$1"
	local src="$2"
	local dst="$3"
	RunMagick "$src" \( +clone -alpha extract -threshold "$pct" -set option:crop "%@" +delete \) -crop "%[crop]" +repage "$dst"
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

		RunMagick "$orig_dir/$file" "$orig_dir/$mask" "${extra[@]}" -alpha off -compose CopyOpacity -composite "pieces-extracted-merged/${file%.*}.png"
		echo OK
	done < <(ls "$orig_dir/" | xargs -n2)
}

ActionRename()
{
	local dir=pieces-extracted
	test -d "$dir" || Die "directory $dir not found"

	shopt -s nullglob
	local files=("$dir"/*-exported.png)

	if [[ "${#files[@]}" -eq 0 ]]; then
		echo "skipped (no *-exported.png files)"
		return
	fi

	echo renaming...

	rm -f "${files[@]}"

	local file
	for file in "$dir"/*_p-???.png; do
		mv "$file" "${file%_*}.png"
	done
}

ActionTrim()
{
	local dir=pieces-extracted-waifu2x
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
		ls $dir/*.png | xargs -n1 -P"$procs" "$SCRIPT_PATH" inner-trim
	else
		echo trimming...

		local x
		for x in $dir/*.png; do
			TrimPiece "$x"
		done
	fi
}

ActionWaifu2x()
{
	local dir=pieces-extracted-merged-edited
	test -d "$dir" || dir=pieces-extracted-merged
	test -d "$dir" || Die "directory $dir not found"

	if [[ -d pieces-extracted-waifu2x ]]; then
		if [[ "$RESET" -eq 0 ]]; then
			echo skipped
			return
		fi
		rm -rf pieces-extracted-waifu2x
	fi

	echo applying...

	mkdir -p pieces-extracted-waifu2x
	find "$dir" -type f > pieces-extracted-waifu2x.txt

	local python=python
	which python3 &> /dev/null && python=python3
	$python -m waifu2x.cli -i pieces-extracted-waifu2x.txt -o pieces-extracted-waifu2x --method noise --style art_scan --noise-level 1
	rm -f pieces-extracted-waifu2x.txt
}

if [[ $# -eq 2 && "$1" == "inner-trim" ]]; then
	TrimPiece "$2"
	exit $?
fi

ACTION=
RESET=0

while [[ $# -gt 0 ]]; do
	case "$1" in
		all|extract|merge|rename|trim|waifu2x)
			ACTION="$1"
			shift
			;;
		--reset)
			RESET=1
			shift
			;;
		-*)
			ProcessCommonArgs "$@" && { shift; break; } || shift
			;;
		*)
			break
			;;
	esac
done

[[ -n "$ACTION" ]] || Die -h "no action provided"
[[ $# -gt 0 ]] || Die -h "no directories provided"

[[ "$ACTION" != extract ]] || which pdfimages > /dev/null

for DIR in "$@"; do
	printf ":: %-10s " "$DIR"
	pushd "$DIR" > /dev/null

	case "$ACTION" in
		extract|merge|rename|trim|waifu2x)
			printf "%-7s " "$ACTION"
			;;&
		extract)
			ActionExtract
			;;
		merge)
			ActionMerge
			;;
		rename)
			ActionRename
			;;
		trim)
			ActionTrim
			;;
		waifu2x)
			ActionWaifu2x
			;;
		all)
			printf "%-7s " "waifu2x"
			ActionWaifu2x
			printf ":: %-10s %-7s " "$DIR" "trim"
			ActionTrim
			;;
	esac

	popd > /dev/null
done

Info "done"
