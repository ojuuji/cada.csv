#! /bin/bash

#%
#% usage: $ME [--dry] sync|ls|lsl|lsd|lsf [<dir>]
#%

source "$(dirname "$BASH_SOURCE")/common.sh" || exit 1

COMMAND=
DRY=

while [[ $# -gt 0 ]]; do
	case "$1" in
		sync|ls|lsl|lsd|lsf)
			ExpectArgsAtMost 1 "$@"
			COMMAND="$1"
			DIR="${2-}"
			shift
			break
			;;
		--dry)
			DRY="--dry-run"
			shift
			;;
		*)
			ProcessCommonArgs "$@" && { shift; break; } || shift
			;;
	esac
done

[[ -n "$COMMAND" ]] || Die -h "no command provided"

cd "$(dirname "$SCRIPT_PATH")/../"

case "$COMMAND" in
	sync)
		[[ -z "$DIR" || "$DIR" == sets/* ]] || Die "if supplied, directory must start with 'sets/', but given '$DIR'"
		[[ -z "$DIR" || -d "$DIR" ]] || Die "local directory '$DIR' does not exist"
		rclone sync -v {,r2:/cada-cdn/}${DIR:-sets} --include "*/" --include "pieces-exported/*" --include "pieces-extracted/*" --include "bom/*" $DRY
		;;
	ls*)
		rclone $COMMAND "r2:/cada-cdn/$DIR"
		;;
esac
