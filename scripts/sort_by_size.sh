#! /bin/bash

#%
#% usage: $ME [--reset] <dir>...
#%

source "$(dirname "$BASH_SOURCE")/common.sh" || exit 1

Sort()
{
	if [[ -d tmp-sorted ]]; then
		if [[ "$RESET" -eq 0 ]]; then
			echo skipped
			return
		fi
		rm -rf tmp-sorted
	fi

	mkdir tmp-sorted

	local src
	for src in pieces-extracted-merged/*.png; do
		local size="$(stat -c %s "$src")"
		local dst="tmp-sorted/$size.png"

		local idx=0
		while test -f "$dst"; do
			((idx=idx+1))
			dst="tmp-sorted/$size-$idx.png"
		done

		cp "$src" "$dst"
	done

	echo OK
}

RESET=0

while [[ $# -gt 0 ]]; do
	case "$1" in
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

[[ $# -gt 0 ]] || Die -h "no directories provided"

for DIR in "$@"; do
	pushd "$DIR" > /dev/null
	printf ":: %-10s " "$DIR"

	Sort

	popd > /dev/null
done
