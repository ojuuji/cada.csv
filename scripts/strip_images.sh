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
	readarray -t files < <(find . -name '*.png' -o -name '*.jpg' -o -name '*.webp')

	local i step=500
	for ((i=0; i < ${#files[@]}; i+=step)); do
		printf "%d.%d%%\r" "$((i*100/${#files[@]}))" "$((i*1000/${#files[@]}%10))"
		exiftool -overwrite_original -all= "${files[@]:$i:$step}"
	done

	echo "100%"
}

ME="$(basename "$BASH_SOURCE")"

[[ "$#" -ge 1 ]] || { Synopsis; Die "no directories provided"; }

which exiftool > /dev/null

NUM_PROCS="${NUM_PROCS:-$(nproc || echo 1)}"
if [[ "$NUM_PROCS" -gt 1 ]]; then
	find "$@" -name '*.png' -o -name '*.jpg' -o -name '*.webp' | xargs -n500 -P"$NUM_PROCS" exiftool -overwrite_original -all= 
	exit
fi

for DIR in "$@"; do
	echo ":: processing $DIR"
	pushd "$DIR" > /dev/null

	Strip

	popd > /dev/null
done

echo ":: done"
