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

Info()
{
	echo ":: $*" >&2
}

Sort()
{
	Info "processing $1"
	pushd "$1" > /dev/null

	sort -fo info.ini.sorted info.ini
	local orig="$(grep -o . info.ini | sort | md5sum | cut -f1 -d' ')"
	local sorted="$(grep -o . info.ini.sorted | sort | md5sum | cut -f1 -d' ')"
	[[ -n "$orig" && "$orig" == "$sorted" ]] || Die "sorted ini is possibly corrupted"
	mv info.ini.sorted info.ini

	popd > /dev/null
}

ME="$(basename "$BASH_SOURCE")"
SCRIPT_PATH="$(readlink -f "$BASH_SOURCE")"

if [[ "$#" -eq 2 && "$1" == "inner-sort" ]]; then
	Sort "$2"
	exit $?

elif [[ "$#" -eq 0 ]]; then
	Synopsis
	Die "no directories provided"
fi

NUM_PROCS="${NUM_PROCS:-$(nproc || echo 1)}"

if [[ "$NUM_PROCS" -gt 1 ]]; then
	Info "running in parallel using $NUM_PROCS procs ..."
	printf "%s\n" "$@" | xargs -n1 -P"$NUM_PROCS" "$SCRIPT_PATH" inner-sort

else
	for DIR in "$@"; do
		Sort "$DIR"
	done
fi

Info "done"
