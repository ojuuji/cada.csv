#! /bin/bash

set -eu

Synopsis()
{
	echo -e "usage: $ME [--dry] sync|ls|lsl|lsd|lsf [<dir>]\n" >&2
}

Die()
{
	echo "$ME: $*" >&2
	exit 1
}

ME="$(basename "$BASH_SOURCE")"

DRY=
[[ "$#" -eq 0 || "$1" != "--dry" ]] || { shift; DRY="--dry-run"; }

[[ "$#" -ge 1 && "$#" -le 2 && "$1" =~ ^(sync|ls[ldf]?)$ ]] || { Synopsis; Die "invalid/missing arguments"; }

cd "$(dirname "$(readlink -f "$BASH_SOURCE")")/../"

DIR="${2-}"

case "$1" in
	sync)
		[[ -z "$DIR" || "$DIR" == sets/* ]] || Die "directory '$DIR' must start with 'sets/'"
		[[ -z "$DIR" || -d "$DIR" ]] || Die "local directory '$DIR' does not exist"
		rclone sync -v {,r2:/cada-cdn/}${DIR:-sets} --include "*/" --include "pieces-exported/*" --include "pieces-extracted/*" --include "bom/*" $DRY
		;;
	ls*)
		rclone $1 "r2:/cada-cdn/$DIR"
		;;
esac
