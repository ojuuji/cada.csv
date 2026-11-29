#! /bin/bash

#%
#% usage: $ME [--dry] sync|ls|lsl|lsd|lsf sets[/<set_num>]|pieces
#%

source "$(dirname "$BASH_SOURCE")/common.sh" || exit 1

COMMAND=
DRY=

while [[ $# -gt 0 ]]; do
	case "$1" in
		sync|ls|lsl|lsd|lsf)
			ExpectArgs 1 1 "$@"
			[[ "$2" == pieces || "$2" == sets || "$2" == sets/* ]] || Die -h "second arg must be sets[/<set_num>]|pieces but got ${2@Q}"
			COMMAND="$1"
			DIR="$2"
			shift 2
			;;
		--dry)
			DRY="--dry-run"
			shift
			;;
		*)
			ProcessCommonArgs "$@" && shift || shift
			;;
	esac
done

[[ -n "$COMMAND" ]] || Die -h "no command provided"

case "$COMMAND:$DIR" in
	*:sets*)
		cd "$(dirname "$SCRIPT_PATH")/../"
		[[ -d "$DIR" ]] || Die "local directory ${DIR@Q} does not exist"
		;;&
	*:pieces)
		cd "$(dirname "$SCRIPT_PATH")/../build"
		[[ -d pieces ]] || Die "local pieces directory does not exist; run 'ccexport.py piece-images' first"
		;;&
	sync:sets*)
		rclone sync -v {,r2:/cada-cdn/}"$DIR" --include "*/" --include "bom/**" --include "images/**" --include "pieces/*" --delete-excluded $DRY
		;;
	sync:pieces)
		rclone sync -v {,r2:/cada-cdn/}"$DIR" $DRY
		;;
	ls*)
		rclone $COMMAND "r2:/cada-cdn/$DIR"
		;;
esac
