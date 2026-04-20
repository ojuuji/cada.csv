#! /bin/bash

#%
#% usage: $ME <dir>...
#%

source "$(dirname "$BASH_SOURCE")/common.sh" || exit 1

Strip()
{
	local files=()
	readarray -t files < <(find . "${FIND_ARGS[@]}")

	local i
	for ((i=0; i < ${#files[@]}; i+=STEP)); do
		printf "%d.%d%%\r" "$((i*100/${#files[@]}))" "$((i*1000/${#files[@]}%10))"
		exiftool -overwrite_original -all= "${files[@]:$i:$STEP}"
	done

	echo "100%"
}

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

[[ $# -gt 0 ]] || Die -h "no directories provided"

which exiftool > /dev/null

STEP=500
NUM_PROCS="${NUM_PROCS:-$(nproc || echo 1)}"
FIND_ARGS=(-name '*.png' -o -name '*.jpg' -o -name '*.jpeg' -o -name '*.jp2' -o -name '*.jpx' -o -name '*.webp')

if [[ "$NUM_PROCS" -gt 1 ]]; then
	find "$@" \( "${FIND_ARGS[@]}" \) -print0 | xargs -0 -n$STEP -P"$NUM_PROCS" exiftool -overwrite_original -all=
	exit
fi

for DIR in "$@"; do
	Info "processing $DIR"
	pushd "$DIR" > /dev/null

	Strip

	popd > /dev/null
done

Info "done"
