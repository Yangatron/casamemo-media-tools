#!/usr/bin/env bash
set -euo pipefail

test "$MSYSTEM" = UCRT64
test "$(uname -m)" = x86_64
runtime_dir="$(mktemp -d)"
cd "$runtime_dir"
# Keep this binary archive group aligned with the runtime source pins.
cat > SHA256SUMS <<'EOF'
e863d0d1c5cef1269738f23dcc155b9b0d161d198b93d9d5aa481cb3a2f2cf53  mingw-w64-ucrt-x86_64-crt-14.0.0.r598.ge3d18511f-1-any.pkg.tar.zst
b3cec87298555a7c6694bd4d421d586d08a1cb47bc5bc76e79602cbf4421d3c9  mingw-w64-ucrt-x86_64-headers-14.0.0.r598.ge3d18511f-1-any.pkg.tar.zst
282485a1e453e972b86639cedcf43686e0000dfe5eff0421e47a4405ecdd85ce  mingw-w64-ucrt-x86_64-winpthreads-14.0.0.r598.ge3d18511f-1-any.pkg.tar.zst
c35d6be83d141c8cfbb61f1637dd4b53aac8f5562d766aa26d0741c40bad4e4d  mingw-w64-ucrt-x86_64-libwinpthread-14.0.0.r598.ge3d18511f-1-any.pkg.tar.zst
EOF
archive_url=https://repo.msys2.org/mingw/ucrt64
archives=()
while read -r _ archive; do
    for file in "$archive" "$archive.sig"; do
        curl --fail --location --silent --show-error --proto '=https' --proto-redir '=https' \
            --retry 2 --max-time 180 --output "$file" "$archive_url/$file"
    done
    archives+=("$archive")
done < SHA256SUMS
sha256sum --check SHA256SUMS
# Require trusted signatures for local archives. Resolve dependencies
# only from the installed packages and this single transaction.
cat > pacman.conf <<'EOF'
[options]
Architecture = auto
SigLevel = Required TrustedOnly
LocalFileSigLevel = Required TrustedOnly
EOF
pacman --config "$runtime_dir/pacman.conf" --noconfirm -U "${archives[@]}"
