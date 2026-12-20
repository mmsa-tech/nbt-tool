# SPDX-License-Identifier: GPL-3.0-only
# run the C99 logic and PNG checks inside the host compiler container
set -eu

module=apps/boost-sport/screens/power
output=build/power
export TMPDIR="$PWD/$output"
cd /src

if test -f /usr/include/zlib.h; then
    zlib=-lz
else
    test -f "$output/zlib.h" && test -f "$output/zconf.h"
    zlib=-l:libz.so.1
fi

compile() {
    gcc -std=c99 -O2 -Wall -Wextra -Werror -I. -I"$output" "$@"
}

compile "$module/test_power.c" "$module/power.c" "$module/pull.c" -o "$output/test_power"
(
    cd "$output"
    gcc -c art.S -o art.o
)
compile "$module/test_frames.c" "$module/power.c" "$module/pull.c" "$module/draw.c" \
    "$module/graph.c" "$module/raster.c" "$output/art.o" "$zlib" -o "$output/test_frames"
"$output/test_power"
"$output/test_frames"
python3 -B "$module/test_png.py"
