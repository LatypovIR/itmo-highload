#!/bin/sh
set -eu

for user in default analyst_ro; do
    file="/init/.$user"
    if [ ! -s "$file" ]; then
        (umask 077; tr -d '\n' < /proc/sys/kernel/random/uuid > "$file.tmp")
        chown 101:101 "$file.tmp"
        mv "$file.tmp" "$file"
    fi
done

hash=$(sha256sum /init/.analyst_ro | cut -d' ' -f1)
cp /work/init/01_schema.sql /work/init/03_seed.sh /init/
sed "s/__ANALYST_HASH__/$hash/" /work/init/02_users.sql > /init/02_users.sql
