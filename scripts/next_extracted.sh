#! /bin/bash

#%
#% usage: $ME [--reindex] [--count <N> (=5)] list
#%

source "$(dirname "$BASH_SOURCE")/common.sh" || exit 1

COUNT=5
LIST=1
REINDEX=0

while [[ $# -gt 0 ]]; do
	case "$1" in
		list)
			LIST=1
			shift
			;;
		--count)
			ExpectArgs 1 0 "$@"
			COUNT="$2"
			shift 2
			;;
		--reindex)
			REINDEX=1
			shift
			;;
		*)
			ProcessCommonArgs "$@" && { shift; break; } || shift
			;;
	esac
done

[[ "$LIST" -ne 0 ]] || Die -h "missing argument"

cd "$(dirname "$SCRIPT_PATH")/../sets"

key=pieces_extracted_avg_size

for ini in C*/*/info.ini; do
	grep -qEx 'pieces_extracted=(0|n/a)' "$ini" && continue

	dir="$(dirname "$ini")/pieces-extracted-merged"
	[[ -d "$dir" ]] || continue

	if [[ "$REINDEX" -eq 1 ]] || ! grep -q "^$key=" "$ini"; then
		printf ":: calculating avg. size for %-40s ..." "$dir" >&2

		total_w=0
		total_h=0
		count=0

		while read w h; do
			((++count))
			((total_w+=w))
			((total_h+=h))
		done < <(identify -format "%w %h\n" "$dir"/*.png | tr -d '\r')

		((total_w/=count))
		((total_h/=count))
		printf " %3dx%-3d\n" "$total_w" "$total_h" >&2

		sed -i -n "/^$key=/!p; \$a $key=${total_w}x${total_h}" "$ini"
		SafeSort "$ini"
	fi

	if ! grep -qFx pieces_extracted=1 "$ini"; then
		size="$(grep -Pox "$key=\K\d+x\d+" "$ini")"
		printf " %3sx%-3s %s\n" "${size%x*}" "${size#*x}" "$(dirname "$dir")"
	fi
done | sort -nr | head -"$COUNT"
