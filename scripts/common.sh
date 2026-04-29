#! /bin/bash

set -eu

Synopsis()
{
	awk -v me="$ME" '/^#%/{gsub(/\$ME\>/,me); print substr($0,3)}' "$SCRIPT_PATH" >&2
}

Info()
{
	[[ "$1" != "-v" || -n "$VERBOSE" ]] || return 0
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

Pluralize()
{
	local s=
	[[ "$1" -ne 1 ]] && s=s
	echo "$1 $2$s"
}

ExpectArgs()
{
	local min="$1" max="$2" command="$3"
	shift 3

	local exactly=
	[[ "$min" -eq "$max" ]] && exactly=exactly

	if [[ "$min" -eq 0 && "$min" -eq "$max" && $# -gt 0 ]]; then
		Die -h "expected no args after '$command' but $# given: ${@@Q}"

	elif [[ "$min" -gt 0 && $# -eq 0 ]]; then
		Die -h "expected arg after '$command' but none given"

	elif [[ "$min" -gt $# ]]; then
		Die -h "expected ${exactly:-at least} $(Pluralize $min arg) after '$command' but $# given: ${@@Q}"

	elif [[ "$max" -gt 0 && "$max" -lt $# ]]; then
		Die -h "expected ${exactly:-at most} $(Pluralize $max arg) after '$command' but $# given: ${@@Q}"
	fi
}

ProcessCommonArgs()
{
	case "$1" in
		-h|-help|--help)
			Synopsis
			exit 0
			;;
		-v|--verbose)
			VERBOSE=-v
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

ME="$(basename "${BASH_SOURCE[${#BASH_SOURCE[@]}-1]}")"
SCRIPT_PATH="$(readlink -f "${BASH_SOURCE[${#BASH_SOURCE[@]}-1]}")"
VERBOSE=

[[ $# -gt 0 ]] || Die -h "no arguments provided"
