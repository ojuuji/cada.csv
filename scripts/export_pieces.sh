#! /bin/bash

#%
#% usage: $ME [--model <name> (=bria-rmbg)] rembg|rembg-seq <dir>...
#%    or: $ME [--reset] thresh|trim|rename|all <dir>...
#%        where 'all' means 'thresh' -> 'trim' -> 'rename'
#%

source "$(dirname "$BASH_SOURCE")/common.sh" || exit 1

ActionRembg()
{
	if grep -Fqx 'pieces_exported=n/a' info.ini; then
		Info "skipped (pieces_exported=n/a)"
		return
	fi

	if [[ ! -d pieces-exported-original ]]; then
		Info "skipped (directory pieces-exported-original not found)"
		return
	fi

	local outdir="pieces-exported-rembg-${MODEL%%-*}"

	if [[ "$ACTION" == "rembg" ]]; then
		Info "calling rembg (whole directory), outdir=$outdir, model=$MODEL"
		rembg p -m $MODEL pieces-exported-original "$outdir"
	else
		Info "calling rembg (sequentially), outdir=$outdir, model=$MODEL"

		local file
		while read file; do
			echo -n ":: $file ..."
			if [[ -f "$outdir/$file" ]]; then
				echo skipped
			else
				rembg i -m $MODEL "pieces-exported-original/$file" "$outdir/$file"
				echo OK
			fi
		done < <(ls pieces-exported-original/)
	fi
}

ActionThresh()
{
	shopt -s nullglob

	local dir srcdir=
	[[ -d pieces-exported-waifu2x ]] && srcdir=pieces-exported-waifu2x

	if [[ -z "$srcdir" ]]; then
		for dir in pieces-exported-rembg-*-edited; do
			test -z "$srcdir" || Die "multiple rembg-*-edited directories: $srcdir, $dir"
			srcdir="$dir"
		done
	fi

	if [[ -z "$srcdir" ]]; then
		for dir in pieces-exported-rembg-*; do
			test -z "$srcdir" || Die "multiple rembg-* directories: $srcdir, $dir"
			srcdir="$dir"
		done
	fi

	if [[ -z "$srcdir" ]]; then
		Info "skipped (directory pieces-exported-rembg-* not found)"
		return
	fi

	Info "source directory: $srcdir"

	if [[ -d pieces-exported-thresh ]]; then
		if [[ "$RESET" -eq 0 ]]; then
			Info "skipped (already exists)"
			return
		fi
		rm -rf pieces-exported-thresh
	fi

	rm -rf pieces-exported-thresh-hl

	# rembg leaves a lot of valid areas with almost but not fully opaque pixels
	# (opacity=254) opacity #FE and somehow makes a 1px wide halo with almost
	# transparent pixels (opacity=~1).

	Info "applying threshold..."
	cp -r --no-preserve=mode "$srcdir" pieces-exported-thresh
	RunMagick mogrify -channel A -fx "u <= 0.05 ? 0 : u >= 0.95 ? 1 : u" pieces-exported-thresh/*.png

	Info "highlighting edges..."
	cp -r pieces-exported-thresh pieces-exported-thresh-hl
	RunMagick mogrify -fx "a > 0 && a < 1 ? magenta : u" pieces-exported-thresh-hl/*.png
}

TrimPieceSharp()
{
	local name="$(basename "$1")"
	Info "trimming sharp $name"
	RunMagick "$1" \( +clone -alpha extract -threshold 30% -set option:crop "%@" +delete \) -crop "%[crop]" +repage "pieces-exported-trimmed-sharp/$name"
}

ActionTrim()
{
	if [[ ! -d pieces-exported-thresh ]]; then
		Info "skipped (directory pieces-exported-thresh not found)"
		return
	fi

	if [[ -d pieces-exported-trimmed ]]; then
		if [[ "$RESET" -eq 0 ]]; then
			Info "skipped (already exists)"
			return
		fi
		rm -rf pieces-exported-trimmed
	fi

	rm -rf pieces-exported-trimmed-sharp

	local make_sharp=0
	grep -Fqx 'pieces_extracted=n/a' info.ini || make_sharp=1

	Info "trimming..."
	cp -r pieces-exported-thresh pieces-exported-trimmed
	RunMagick mogrify -trim pieces-exported-trimmed/*.png

	if [[ "$make_sharp" -ne 0 ]]; then
		mkdir -p pieces-exported-trimmed-sharp

		local procs="${NUM_PROCS:-$(nproc || echo 1)}"
		if [[ "$procs" -gt 1 ]]; then
			Info "trimming sharp ($procs procs) ..."
			ls pieces-exported-thresh/*.png | xargs -n1 -P"$procs" "$SCRIPT_PATH" inner-trim
		else
			Info "trimming sharp..."

			local x
			for x in pieces-exported-thresh/*.png; do
				TrimPieceSharp "$x"
			done
		fi
	fi
}

ActionRename()
{
	if [[ ! -d pieces-exported-trimmed ]]; then
		Info "skipped (directory pieces-exported-trimmed not found)"
		return
	fi

	local make_sharp=0
	grep -Fqx 'pieces_extracted=n/a' info.ini || make_sharp=1

	[[ "$make_sharp" -eq 0 ]] || test -d pieces-exported-trimmed-sharp || Die "directory pieces-exported-trimmed-sharp not found"

	if [[ -d pieces-exported ]]; then
		if [[ "$RESET" -eq 0 ]]; then
			Info "skipped (already exists)"
			return
		fi
		rm -rf pieces-exported
	fi

	rm -rf pieces-exported-{trimmed-sharp-renamed,hl}

	local i=0 pn images=()
	readarray -t images < <(cd pieces-exported-trimmed && ls *.png)

	local in_csv="$(cat inventory.csv | wc -l)"
	[[ "$in_csv" -eq "${#images[@]}" ]] || Die "num of lines in csv ($in_csv) does not match num of files in pieces-exported-trimmed dir (${#images[@]})"

	mkdir -p pieces-exported
	# mkdir -p pieces-exported-hl
	[[ "$make_sharp" -eq 0 ]] || mkdir -p pieces-exported-trimmed-sharp-renamed

	while read pn; do
		local src="pieces-exported-trimmed/${images[i]}"
		local ext="${src##*.}"
		local dst="pieces-exported/$pn.$ext"

		printf ":: %-23s -> %s\n" "$src" "$dst"
		cp "$src" "$dst"
		[[ "$make_sharp" -eq 0 ]] || cp "pieces-exported-trimmed-sharp/${images[i]}" "pieces-exported-trimmed-sharp-renamed/$pn.$ext"

		((i=i+1))
	done < <(grep -Po '^\d+,\K.+' inventory.csv)

	[[ "$i" -eq "${#images[@]}" ]] || Die "num of processed files ($i) does not match total number of files (${#images[@]})"

	local in_dir="$(ls pieces-exported/*.$ext | wc -l)"
	[[ "$in_csv" -eq "$in_dir" ]] || Die "num of ready files in pieces-exported dir ($in_dir) does not match the expected one ($in_csv)"

	Info "highlighting edges"
	cp -r pieces-exported pieces-exported-hl
	RunMagick mogrify -fx "a > 0 && a < 1 ? magenta : u" pieces-exported-hl/*.png
}

if [[ $# -eq 2 && "$1" == "inner-trim" ]]; then
	TrimPieceSharp "$2"
	exit $?
fi

ACTION=
MODEL=bria-rmbg
RESET=0

while [[ $# -gt 0 ]]; do
	case "$1" in
		all|rembg|rembg-seq|rename|thresh|trim)
			ACTION="$1"
			shift
			;;
		--model)
			ExpectArgs 1 0 "$@"
			MODEL="$2"
			shift 2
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

[[ "$ACTION" != rembg* ]] || which rembg > /dev/null

for DIR in "$@"; do
	Info "applying '$ACTION' to '$DIR'"
	pushd "$DIR" > /dev/null

	case "$ACTION" in
		rembg*)
			ActionRembg
			;;
		thresh)
			ActionThresh
			;;
		trim)
			ActionTrim
			;;
		rename)
			ActionRename
			;;
		all)
			ActionThresh
			ActionTrim
			ActionRename
			;;
	esac

	popd > /dev/null
done

Info "done"
