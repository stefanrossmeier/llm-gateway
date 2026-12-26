#!/bin/sh
# Build the already hash-verified upstream amalgamation as a runtime-only package.
set -eu
work=$(mktemp -d)
package="$work/package"
library="$package/usr/lib/$(gcc -print-multiarch)"
mkdir -p "$library" "$package/DEBIAN"
tar -xzf /tmp/sqlite.tar.gz -C "$work" --strip-components=1
gcc -O2 -fPIC -fstack-protector-strong -D_FORTIFY_SOURCE=2 \
    -DSQLITE_THREADSAFE=1 -DSQLITE_TRUSTED_SCHEMA=0 -DSQLITE_DQS=0 \
    -DSQLITE_SECURE_DELETE -DSQLITE_ENABLE_COLUMN_METADATA \
    -shared -Wl,-soname,libsqlite3.so.0,-z,relro,-z,now,-z,noexecstack \
    "$work/sqlite3.c" -lm -o "$library/libsqlite3.so.0.8.6"
ln -s libsqlite3.so.0.8.6 "$library/libsqlite3.so.0"
cat > "$package/DEBIAN/control" <<EOF
Package: libsqlite3-0
Source: sqlite3
Version: 3.55.0-0+gateway1
Architecture: $(dpkg --print-architecture)
Maintainer: LLM Gateway contributors
Depends: libc6 (>= 2.38)
Description: SQLite 3.55 runtime library for LLM Gateway
 Hash-pinned upstream amalgamation with the gateway runtime feature set.
EOF
printf '%s\n' 'activate-noawait ldconfig' > "$package/DEBIAN/triggers"
dpkg-deb --build --root-owner-group "$package" /tmp/sqlite.deb
rm -rf "$work"
