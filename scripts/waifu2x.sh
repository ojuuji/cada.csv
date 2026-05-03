#! /bin/bash

#%
#% usage: $ME <target>...
#% where <target> is either image file or directory with the image files
#%

source "$(dirname "$BASH_SOURCE")/common.sh" || exit 1

set -eu

while [[ $# -gt 0 ]]; do
	case "$1" in
		-*)
			ProcessCommonArgs "$@" && { shift; break; } || shift
			;;
		*)
			break
			;;
	esac
done

[[ $# -gt 0 ]] || Die -h "no <target> provided"

PYTHON="${PYTHON:-python3}"

for x in "$@"; do
	if [[ -f "$x" ]]; then
		for level in 1 2 3; do
			Info "noise$level ..."
			$PYTHON -m waifu2x.cli -i "$x" -o "${x}_noise$level.png" --method noise --style art_scan --noise-level $level
		done

	elif [[ -d "$x" ]]; then
		dir="${x%/}"
		find "$dir" -type f > "$dir.txt"

		for level in 1 2 3; do
			Info "noise$level ..."
			$PYTHON -m waifu2x.cli -i "$dir.txt" -o "${dir}_noise$level" --method noise --style art_scan --noise-level $level

			for src in "${dir}_noise$level"/*.png; do
				dst="$x/$(basename "$src" .png)_noise$level.png"
				cp "$src" "$dst"
			done

			rm -rf "${dir}_noise$level"
		done

		rm "$dir.txt"

	else
		Die "'$x' does not exist"
	fi
done

Info "done"
