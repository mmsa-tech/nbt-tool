#!/bin/sh
# host test: stands for /var/opt/hmi/data/rw/Plugins/NbtXdMode/nbt_xdrive
if [ -n "$FAKE_HELPER_MISSING" ]; then exit 127; fi
exec "$(dirname "$0")/nbt_xdrive_host" "$@"
