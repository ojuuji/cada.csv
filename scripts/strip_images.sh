#! /bin/bash

set -eu

Synopsis()
{
	echo -e "usage: $ME <dir>...\n" >&2
}

Die()
{
	echo -e "$ME: $*" >&2
	exit 1
}

Strip()
{
	local files=()
	readarray -t files < <(find . -name '*.png' -o -name '*.jpg' -o -name '*.jpeg' -o -name '*.webp')

	local i
	for ((i=0; i < ${#files[@]}; i+=STEP)); do
		printf "%d.%d%%\r" "$((i*100/${#files[@]}))" "$((i*1000/${#files[@]}%10))"
		exiftool -overwrite_original -all= "${files[@]:$i:$STEP}"
	done

	echo "100%"
}

ME="$(basename "$BASH_SOURCE")"

[[ "$#" -ge 1 ]] || { Synopsis; Die "no directories provided"; }

which exiftool > /dev/null

STEP=500
NUM_PROCS="${NUM_PROCS:-$(nproc || echo 1)}"

if [[ "$NUM_PROCS" -gt 1 ]]; then
	find "$@" \( -name '*.png' -o -name '*.jpg' -o -name '*.jpeg' -o -name '*.webp' \) -print0 | xargs -0 -n$STEP -P"$NUM_PROCS" exiftool -overwrite_original -all=
	exit
fi

for DIR in "$@"; do
	echo ":: processing $DIR"
	pushd "$DIR" > /dev/null

	Strip

	popd > /dev/null
done

echo ":: done"
