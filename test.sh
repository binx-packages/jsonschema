#!/bin/sh
# Runs the package's tests with coverage: ./test.sh [binx test arguments]
#
# Every line must run (100%). The official JSON-Schema-Test-Suite is in
# tests/data/ (MIT, see NOTICE): tests/suite_test.bx runs every file of it.
set -eu
cd "$(dirname "$0")"

binx test --coverage --min 100 "$@"
