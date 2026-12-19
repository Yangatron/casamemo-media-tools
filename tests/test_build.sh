#!/usr/bin/env bash
set -euo pipefail

root=$(cd -- "$(dirname -- "$0")/.." && pwd -P)
fixture=$(mktemp -d)
fixture=$(cd -- "$fixture" && pwd -P)
trap 'rm -rf -- "$fixture"' EXIT
mkdir -p "$fixture/bin"

# Exercise the actual entry point without compiling media libraries in unit CI.
cat > "$fixture/bin/stub" <<'STUB'
#!/usr/bin/env bash
set -euo pipefail
case "${0##*/}" in
    python-fixture)
        case "${1##*/}" in
            inputs.py)
                printf 'inputs %s\n' "${*:4}" >> "$TRACE"
                for name in "${@:4}"; do
                    source="$3/$name-fixture"
                    mkdir -p "$source"
                    printf '#!/usr/bin/env bash\nexit 0\n' > "$source/configure"
                    chmod +x "$source/configure"
                    if [[ "$name" == lcms2 ]]; then touch "$source/lcms2.pc"; fi
                done
                ;;
            windows_runtime.py)
                printf 'runtime %s\n' "$2" >> "$TRACE"
                if [[ "$2" == --notices ]]; then mkdir -p "$3"; fi
                if [[ "$2" == --report ]]; then touch "$3"; fi
                ;;
            windows_exiftool.py) printf 'exiftool\n' >> "$TRACE" ;;
            artifacts.py)
                printf 'package %s\n' "$3" >> "$TRACE"
                mkdir -p "$6"
                ;;
            *) exit 1 ;;
        esac
        ;;
    make)
        if [[ ${PWD##*/} == zlib-fixture ]]; then
            touch libz.a zlib.h zconf.h
        elif [[ ${PWD##*/} == ffmpeg-fixture ]]; then
            touch ffmpeg ffprobe ffmpeg.exe ffprobe.exe config.h config_components.h
        fi
        ;;
    uname)
        if [[ "$1" == -s ]]; then printf 'Darwin\n'; else printf '%s\n' "$TEST_ARCH"; fi
        ;;
    cygpath) printf '%s\n' "$2" ;;
    *) printf 'fixture tool\n' ;;
esac
STUB
for name in python-fixture make uname cygpath gcc clang meson ninja pkg-config nasm pacman sw_vers xcrun; do
    cp "$fixture/bin/stub" "$fixture/bin/$name"
    chmod +x "$fixture/bin/$name"
done

export PATH="$fixture/bin:$PATH" PYTHON=python-fixture MSYSTEM=UCRT64
for platform in windows-x64 macos-arm64 macos-x64; do
    export TEST_ARCH=x86_64
    if [[ "$platform" == macos-arm64 ]]; then export TEST_ARCH=arm64; fi
    for variant in full standalone; do
        recipe="$fixture/$platform-$variant"
        mkdir -p "$recipe/scripts"
        cp "$root/scripts/build.sh" "$recipe/scripts/build.sh"
        export TRACE="$recipe/trace"
        options=()
        if [[ "$variant" == standalone ]]; then options=(--ffmpeg-only); fi
        bash "$recipe/scripts/build.sh" "$platform" "${options[@]+"${options[@]}"}" > "$recipe/output"
        grep -Fx 'inputs ffmpeg libwebp zlib lcms2 dav1d' "$TRACE"
        suffix=
        if [[ "$platform" == windows-x64 ]]; then
            suffix=.exe
            grep -Fx 'runtime --notices' "$TRACE"
            grep -Fx 'runtime --report' "$TRACE"
        fi
        work=("$recipe/build/$platform."*)
        test -f "${work[0]}/ffmpeg/ffmpeg$suffix"
        test -f "${work[0]}/ffmpeg/ffprobe$suffix"
        test -f "${work[0]}/metadata/toolchain.txt"
        if [[ "$variant" == standalone ]]; then
            grep -Fx 'Standalone build (no candidate packages):' "$recipe/output"
            grep -Fx "${work[0]}/ffmpeg/ffmpeg$suffix" "$recipe/output"
            grep -Fx "${work[0]}/ffmpeg/ffprobe$suffix" "$recipe/output"
            ! grep -Eq '^(exiftool|package)' "$TRACE" || exit 1
            test ! -e "$recipe/dist"
        else
            grep -Fx "package $platform" "$TRACE"
            test -d "$recipe/dist/$platform"
            if [[ "$platform" == windows-x64 ]]; then
                grep -Fx exiftool "$TRACE"
            else
                ! grep -Eq '^(runtime|exiftool)' "$TRACE" || exit 1
            fi
        fi
    done
done

if bash "$fixture/windows-x64-full/scripts/build.sh" windows-x64 --unknown; then
    echo 'An unknown build option was accepted' >&2
    exit 1
else
    test "$?" -eq 2
fi
printf 'Build mode checks passed\n'
