#! /bin/bash

set -eu

cd "$(dirname "$(readlink -f "$BASH_SOURCE")")"

test -f env.extra && source env.extra

export PATH=$PATH:$(pwd)

cd ../sets

$SHELL
