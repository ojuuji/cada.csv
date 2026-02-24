#! /bin/bash

set -eu

Synopsis()
{
	awk -v me="$ME" '/^#%/{gsub(/\$ME\>/,me); print substr($0,3)}' "$SCRIPT_PATH" >&2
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
	[[ "${1:-}" == "-h" ]] && { shift; Synopsis; }
	echo "$ME: $*" >&2
	exit 1
}

ExpectArg()
{
	[[ $# -gt 1 ]] || Die "expected argument after '$1' but none given"
}

ExpectArgsAtMost()
{
	local count="$1"
	local command="$2"
	shift 2
	[[ $# -le "$count" ]] || Die "command '$command' expects not more than $count arg(s) but $# args were given"
}

ProcessCommonArgs()
{
	case "$1" in
		-h|-help|--help)
			Synopsis
			exit 0
			;;
		-v|--verbose)
			VERBOSE=1
			return 1
			;;
		--)
			return 0
			;;
		*)
			Synopsis
			Die "invalid argument: $1"
			;;
	esac
}

RunMagick()
{
	if [[ -z "$MAGICK" ]]; then
		if which magick &> /dev/null; then
			MAGICK=magick
		elif which convert &> /dev/null; then
			MAGICK=convert
		else
			Die "magick/convert executable not found"
		fi
	fi

	$MAGICK "$@"
}

SafeSort()
{
	sort -fo "$1.sorted" "$1"
	local orig="$(grep -o . "$1" | sort | md5sum | cut -f1 -d' ')"
	local sorted="$(grep -o . "$1.sorted" | sort | md5sum | cut -f1 -d' ')"
	[[ -n "$orig" && "$orig" == "$sorted" ]] || Die "failed to sort '$1'"
	mv "$1.sorted" "$1"
}

ME="$(basename "${BASH_SOURCE[${#BASH_SOURCE[@]}-1]}")"
SCRIPT_PATH="$(readlink -f "${BASH_SOURCE[${#BASH_SOURCE[@]}-1]}")"
VERBOSE=0
MAGICK=

[[ $# -gt 0 ]] || Die -h "no arguments provided"
