#! /bin/bash

#%
#% usage: $ME <dir>...
#%

source "$(dirname "$BASH_SOURCE")/common.sh" || exit 1

if [[ "$#" -eq 2 && "$1" == "inner-sort" ]]; then
	Info "sorting $2 ..."
	SafeSort "$2"
	exit $?
fi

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

NUM_PROCS="${NUM_PROCS:-$(nproc || echo 1)}"

if [[ "$NUM_PROCS" -gt 1 ]]; then
	Info "running in parallel using $NUM_PROCS procs ..."
	find "$@" -name info.ini -print0 | xargs -0 -n1 -P"$NUM_PROCS" "$SCRIPT_PATH" inner-sort

else
	while read -r ini; do
		Info "sorting $ini ..."
		SafeSort "$ini"
	done < <(find "$@" -name info.ini)
fi

Info "done"
