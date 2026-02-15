#! /bin/bash

set -eu

Synopsis()
{
	echo -e "usage: $ME [--reset] <dir>...\n" >&2
}

Die()
{
	echo "$ME: $*" >&2
	exit 1
}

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

ME="$(basename "$BASH_SOURCE")"

RESET=0
[[ "$#" -eq 0 || "$1" != "--reset" ]] || { shift; RESET=1; }

[[ "$#" -ge 1 ]] || { Synopsis; Die "invalid/missing arguments"; }

for DIR in "$@"; do
	pushd "$DIR" > /dev/null
	printf ":: %-10s " "$DIR"

	Sort

	popd > /dev/null
done
