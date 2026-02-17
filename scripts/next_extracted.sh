#! /bin/bash

set -eu

ME="$(basename "$BASH_SOURCE")"

reindex=0
[[ "$#" -eq 0 || "$1" != "--reindex" ]] || { shift; reindex=1; }

[[ "$#" -ge 1 && "$#" -le 2 && "$1" == "list" ]] || { echo "usage: $ME [--reindex] list [<count(=5)>]" >&2; exit 1; }

cd "$(dirname "$(readlink -f "$BASH_SOURCE")")/../sets"

for ini in C*/*/info.ini; do
	grep -qEx 'pieces_extracted=(0|n/a)' "$ini" && continue

	dir="$(dirname "$ini")/pieces-extracted-merged"
	[[ -d "$dir" ]] || continue

	if [[ "$reindex" -eq 1 ]] || ! grep -q ^pieces_extracted_avg_size= "$ini"; then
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

		grep -v ^pieces_extracted_avg_size= "$ini" | sed "\$a pieces_extracted_avg_size=${total_w}x${total_h}" | sort -fo "$ini.sorted"
		mv "$ini.sorted" "$ini"
	fi

	if ! grep -qFx pieces_extracted=1 "$ini"; then
		size="$(grep -Pox 'pieces_extracted_avg_size=\K\d+x\d+' "$ini")"
		printf " %3sx%-3s %s\n" "${size%x*}" "${size#*x}" "$(dirname "$dir")"
	fi
done | sort -nr | head -"${2:-5}"
