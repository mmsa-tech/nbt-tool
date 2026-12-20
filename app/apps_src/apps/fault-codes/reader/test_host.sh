# SPDX-License-Identifier: GPL-3.0-only
# compile and run the fault reader host tests
set -eu
ROOT=$(cd "$(dirname "$0")/../../.." && pwd)
READER="$ROOT/apps/fault-codes/reader"
MOST="$ROOT/platform/most-dsi"
mkdir -p "$ROOT/build/fault-codes"
WORK=$(mktemp -d "$ROOT/build/fault-codes/host.XXXXXX")
trap 'rm -rf "$WORK"' EXIT
cd "$WORK"
export TMPDIR="$WORK"

compile() {
    g++ -std=c++11 -Wall -Wextra -Werror -I"$ROOT" -I"$MOST" -pthread "$@"
}

compile "$READER/test_protocol_host.cpp" "$READER/protocol.cpp" "$READER/most_wire.cpp" -o protocol
./protocol
echo "UDS and MOST wire tests passed"
compile "$READER/test_files_host.cpp" "$READER/protocol.cpp" "$READER/files.cpp" "$READER/records.cpp" \
    "$READER/texts.cpp" -o records
./records "$ROOT/apps/fault-codes/texts/dtc-texts.txt"
echo "Lock, text and RAM record tests passed"
compile "$READER/test_hsfz_host.cpp" "$READER/scan.cpp" "$READER/hsfz.cpp" "$READER/protocol.cpp" \
    "$READER/most_wire.cpp" "$READER/most_transport.cpp" "$READER/most_callbacks.cpp" \
    "$READER/files.cpp" "$READER/records.cpp" "$READER/texts.cpp" \
    "$MOST/dsi_client.cpp" "$MOST/most/client.cpp" -ldl -o local
./local
echo "HSFZ and clear sequencing tests passed"

compile -Wl,--wrap=clock_gettime "$READER/test_most_host.cpp" "$READER/protocol.cpp" \
    "$READER/most_wire.cpp" "$READER/most_transport.cpp" "$READER/most_callbacks.cpp" \
    "$READER/scan.cpp" "$READER/files.cpp" "$READER/records.cpp" "$READER/texts.cpp" -o most
./most
echo "MOST reply routing and clear outcome tests passed"
