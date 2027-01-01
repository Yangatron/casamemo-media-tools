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
c7c5ac5a7413e9a3b5afa367288568058dcecce8fdd690059c5bbfa07def01b9  mingw-w64-ucrt-x86_64-gcc-16.2.0-7-any.pkg.tar.zst
bf7dea230d49527d4634cb959a9e500b0f15f44e8ccfc690b99cba2299f17797  mingw-w64-ucrt-x86_64-cc-libs-16.2.0-7-any.pkg.tar.zst
bc0ae31c582e0847964b4c8c4b55bb2404a9b7ddce7ebf0b176b6693b76e0c62  mingw-w64-ucrt-x86_64-libgcc-16.2.0-7-any.pkg.tar.zst
4dd4b216b0e92ffa160127dd50620372609e98cb219ff1c5dcb9b3fbfe153253  mingw-w64-ucrt-x86_64-libstdc++-16.2.0-7-any.pkg.tar.zst
b39039f754a600cc0dec49df7d675a59a3cb2b63691d91b4ae60735ee7075eca  mingw-w64-ucrt-x86_64-windows-default-manifest-20260815-1-any.pkg.tar.zst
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
