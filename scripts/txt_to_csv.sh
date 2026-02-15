#! /bin/bash

set -eu

Synopsis()
{
	echo -e "usage: $ME [-v|--verbose] [-r|--reverse] <dir>...\n" >&2
}

Info()
{
	[[ "$1" != "-v" || "$VERBOSE" -ne 0 ]] || return 0
	[[ "$1" != "-v" ]] || shift
	echo ":: $*" >&2
}

Warn()
{
	echo "warning: $*" >&2
}

Die()
{
	echo "$ME: $*" >&2
	exit 1
}

ReadInput()
{
	# Remove UTF-8 BOM, modify CRLF -> LF, ensure file ends with a newline
	sed -r '1s/^\xEF\xBB\xBF//; s/\r$//; $a\' "$1"
}

VerifyPieceNum()
{
	if [[ -z "${PIECE_NUM_REGEX-}" ]]; then
		# cspell:disable
		local piece_nums=(
			'J[ABCDEFGHJKMQRTVX]\d{8}'  # JH20160001, standard format
			'J[ABCDEFHJMRTVX]\d{4}\.\d{2}'  # JH2016.01, old standard format
			'JX4045[LR]\d{4}'           # JX4045L0019, JX4045R0020, extension to standard format
			'J[TV]\d{4}'                # JT8001, JV8026, electronics have color omitted in newer instructions
			'\d{3}RJ[ABCDEFHGJKMTQVX]\d{8}' # 202RJF30520001, extended format, FYI standard is extended with 201R omitted
			'2050J[FHV]\d{8}'           # 2050JV80580001, maybe similar to the previous one
			'2050JF\d{4}\.\d{2}'        # 2050JF9050.01, old style for the previous one
			'204RC\d{9}'                # 204RC660260001, 204RC550270006, combined pieces
			'(JJ60190002\.04|JX40330013.05)' # standard format with extra, seen in C61042/1, C61043/1
			'(\d{3}R)?J[A-Z]\d{8}\.ERR' # piece num is known to be invalid, e.g. duplicate in the same BOM
			# Exceptions for pieces containing no brick-compatible connections:
			205R00GS120001              # optical sight (C81053)
			205RC000350001              # cat's arm (C59062)
			206R0000040039              # Nerf darts (C81053)
			406AR0000000036             # rope (C66013)
			406AR0000000064             # rope (C66014)
			414AR0000000004             # some fabric (C67002)
			414AR000M820001             # belt (C81053)
			304001R0000000072           # spring from shock absorber (C61048)
			304004R0000000297           # (C66031)
			304013R0000000001           # hex key (C81057)
			RC710080001                 # printed cardboard piece (C71008)
			# Sets for 3+ yo
			'(20\dR)?D[ABCDFGHJMRX]\d{8}'
			407ARC310110001             # C31011/1
			'407ARC31012000[12]'        # C31012/1
		)
		PIECE_NUM_REGEX="$(IFS='|'; echo "${piece_nums[*]}")"
		# cspell:enable
	fi

	grep -Pxq "$PIECE_NUM_REGEX" <<< "$1"
}

Convert()
{
	local file=inventory.txt
	if [[ ! -f "$file" ]]; then
		echo "skipped (no $file)"
		return
	fi
	echo processing...

	local pieces=0
	local quantity=
	local index=0
	local quantity_regex="[0-9]+x"
	local -A existing=()
	local has_dupes=0
	local line

	while read -r line; do
		((++index))
		[[ -n "$line" ]] || continue
		Info -v "processing line '$line'"

		if [[ -z "$quantity" ]]; then
			if [[ "$pieces" -eq 0 ]]; then
				# Some instructions use 'x<N>' instead of '<N>x'
				[[ "$line" =~ ^$quantity_regex$ ]] || quantity_regex="x[0-9]+"
				# Some instructions use 'X<N>'
				[[ "$line" =~ ^$quantity_regex$ ]] || quantity_regex="X[0-9]+"
				[[ "$line" =~ ^$quantity_regex$ ]] || Die "first line '$line' in $file does not match any known quantity format"
			fi
			[[ "$line" =~ ^$quantity_regex$ ]] || Die "expected '$quantity_regex' but found '$line' at $file:$index"
			quantity="${line,,}"
			quantity="${quantity/x/}"
			((pieces+=quantity))
			Info -v "pieces so far: $pieces"
		else
			grep -Pxq "[A-Z0-9]+(\\.([0-9]+|ERR))?" <<< "$line" || Die "invalid piece num format '$line' at $file:$index"
			VerifyPieceNum "$line" || Warn "unexpected piece num format '$line' at $file:$index"
			if [[ -v existing["$line"] ]]; then
				Warn "duplicate piece num $line at lines ${existing["$line"]} and $index"
				has_dupes=1
			else
				existing["$line"]="$index"
			fi
			echo "$quantity,$line"
			quantity=
		fi
	done < <(ReadInput "$file") > inventory.csv

	[[ -z "$quantity" ]] || Die "file does not end with piece num"
	[[ "$has_dupes" -eq 0 ]] || Die "file has duplicates"

	grep -v ^total_bom= info.ini | sed "\$a total_bom=$pieces" | sort -fo info.ini.sorted
	mv info.ini.sorted info.ini

	Info "pieces: $pieces"
}

Reverse()
{
	local file=inventory.csv
	if [[ ! -f "$file" ]]; then
		echo "skipped (no $file)"
		return
	fi
	echo processing...

	while IFS=, read -r quantity piece_num; do
		echo "x${quantity}"
		echo "$piece_num"
	done < "$file" > inventory.txt
}

ME="$(basename "$BASH_SOURCE")"

export LC_ALL="C.UTF-8"

VERBOSE=0
REVERSE=0

while [[ $# -gt 0 ]]; do
	case "$1" in
		-v|--verbose)
			VERBOSE=1
			shift
			;;
		-h|-help|--help)
			Synopsis
			exit 0
			;;
		-r|--reverse)
			REVERSE=1
			shift
			;;
		-*)
			Synopsis
			Die "invalid argument: $1"
			;;
		*)
			break
			;;
	esac
done

[[ $# -gt 0 ]] || { Synopsis; Die "no directories provided"; }

for DIR in "$@"; do
	pushd "$DIR" > /dev/null
	printf ":: %-10s " "$DIR"

	if [[ "$REVERSE" -ne 0 ]]; then
		Reverse
	else
		Convert
	fi

	popd > /dev/null
done
