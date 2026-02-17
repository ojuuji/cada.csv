#! /bin/bash

set -eu

ME="$(basename "$BASH_SOURCE")"

[[ "$#" -eq 1 && "$1" == "go" ]] || { echo "usage: $ME go" >&2; exit 1; }

cd "$(dirname "$(readlink -f "$BASH_SOURCE")")/../sets"

echo ":: invalid SKU:"

grep -Po _SKU=.+ C*/*/info.ini | grep -vx '\(C[0-9]\+\).\+_SKU=\(403AR\100[01][0-9]\|06.03.00\1.0[1-9]\)' || true

echo ":: no SKU:"

while read ini; do
	grep -q _SKU= "$ini" || echo "$ini"
done < <(grep -lx version_verified=1 C*/*/info.ini)

echo ":: SKU in X-version:"

for ini in C*/X*/info.ini; do
	grep -q _SKU= "$ini" && echo "$ini"
done

echo ":: no version_verified:"

for ini in C*/*/info.ini; do
	grep -q '^version_verified=' "$ini" || echo "$ini"
done

echo ":: either version_verified or tried_to_vv:"

for ini in C*/*/info.ini; do
	grep -Eq '^version_verified=(1|2|n/a)$' "$ini" || grep -qx tried_to_vv=1 "$ini" || echo "$ini"
done

echo ":: version_verified mismatch with actual version:"

for ini in C*/*/info.ini; do
	dir="$(dirname "$ini")"
	ver="$(grep -Po 'version_verified=\K.*' "$ini")";

	if [[ "$ver" == "1" || "$ver" == "2" ]]; then
		grep -Pq '/\d+$' <<<"$dir" || echo "$dir : $ver"
	elif [[ "$ver" == "0" ]]; then
		grep -Pq '/X\d+$' <<<"$dir" || echo "$dir : $ver"
	elif [[ "$ver" != "n/a" ]]; then
		echo "$dir : $ver"
	fi
done

echo ":: spec does not match directory structure:"

for ini in C*/*/info.ini; do
	dir="$(dirname "$ini")"

	while read spec; do
		[[ "$spec" == "$dir" || "$spec" == "$dir"-* ]] || echo "$dir: $spec"
	done < <(grep -Po '\.pdf=\K.+' "$ini")
done

echo "::done"
