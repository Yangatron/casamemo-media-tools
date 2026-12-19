# CasaMemo Media Tools

Build and verify the Media Tools used by CasaMemo. FFmpeg and FFprobe are built from the same FFmpeg source. The macOS ExifTool payload retains the official standalone source distribution and uses macOS's system Perl. The Windows candidate builds ExifTool against CasaMemo's security-patched native UCRT64 Perl.

## Build and validate

Use a worktree path without spaces. Install Python 3.9+, Bash, curl, make, patch, Meson, Ninja and pkgconf in your build environment. NASM enables x64 SIMD. A Git checkout needs Git for the archive inventory check. macOS requires Xcode or the Command Line Tools. Windows requires an MSYS2 UCRT64 shell with Python 3.14 or later for Zstandard archives, plus the Git, GCC, CMake, Meson, Ninja, NASM and pkgconf packages listed in the [CI workflow](.github/workflows/build.yml).

```sh
python3 -m unittest discover -s tests
bash tests/test_build.sh
bash scripts/build.sh macos-arm64
python3 tests/runtime.py dist/macos-arm64
```

Use `macos-x64` for an Intel build or a cross-build on Apple silicon. Use `windows-x64` in UCRT64 and set `PYTHON=python` if needed. `--architecture-only` validates a package without executing it. Record Rosetta runs as translated evidence and follow the native QA requirements in the [owner release checklist](docs/RELEASING.md).

In UCRT64, run `PYTHON=python bash scripts/build.sh windows-x64` and then
`python tests/runtime.py dist/windows-x64`. The build checks the installed MSYS2
runtime revisions against their source pins and records the selected linker
objects. Windows CI provisions the exact compatible runtime package group
from the official MSYS2 archive, checks the pinned binary hashes and requires
trusted package signatures. The same build applies the pinned security
patches to the verified MSYS2 Perl recipe and compiles Perl, core XS, the
ExifTool launcher and the external extensions in a workspace-local directory.
It runs focused Perl regex tests and records the built DLL identities, loaded
library versions and per-binary linker inputs. The Windows ZIP includes the launcher, runtime DLLs
and selected modules, with no end-user Perl or MSYS2 installation required.

Source downloads are cached in `build/downloads`. Set `MEDIA_SOURCE_CACHE` to reuse an external verified cache. Every build rechecks hashes and uses a fresh build directory. `JOBS` controls parallel work. `REVISION` defaults to `r1`. The build refuses an existing destination under `dist`. Use a fresh output directory or move a prior candidate out of that location before rebuilding.

The FFmpeg build enables raw H.264 and HEVC demuxing. A small source patch keeps
the initial probe buffer when the caller requests a zero input offset for these
two elementary stream formats. The source companion includes the patch.

## Rebuild from a downloaded source companion

Obtain the `casamemo-sources-<platform>-<revision>.zip` corresponding to the
runtime, and check its SHA-256 against the published index and checksum list.
Extract the ZIP into a fresh directory. On Windows use a short path without
spaces, such as `C:\cm-src`, because deeply nested compiler paths can fail.
The extracted `recipe/` directory contains the build scripts, source lock and
patches. The sibling `upstream/` directory contains the pinned source inputs.
The private CasaMemo application repository is unnecessary.

On Windows, use a dedicated, current MSYS2 installation with a trusted MSYS2
package keyring. Open its x64 UCRT64 shell and install the build prerequisites:

```sh
pacman -S --needed make patch curl diffutils \
  mingw-w64-ucrt-x86_64-{cmake,gcc,git,meson,nasm,ninja,pkgconf,python}
cd /c/cm-src/recipe
bash scripts/provision-windows-runtime.sh
python scripts/windows_runtime.py
```

The provisioning script uses the same four versioned packages as CI (CRT,
headers, winpthreads and libwinpthread, all `14.0.0.r598.ge3d18511f-1`).
It verifies the archive SHA-256 values and requires trusted MSYS2 detached
signatures in a single local package transaction. It changes the selected
MSYS2 installation. Use a dedicated build environment to preserve other work.
The runtime check also requires GCC, libgcc and libstdc++ `16.2.0-7` and
windows-default-manifest `20260815-1`. If the installed toolchain has newer
revisions, obtain the exact compatible signed packages from the [official
MSYS2 UCRT64 archive](https://repo.msys2.org/mingw/ucrt64/) and use a compatible
environment. Preserve trusted-signature verification and the runtime version
checks. Python 3.14 or later is required for Windows Zstandard archives.

From `recipe/` in UCRT64:

```sh
export MEDIA_SOURCE_CACHE="$(cd ../upstream && pwd -P)"
PYTHON=python bash scripts/build.sh windows-x64 --ffmpeg-only
```

On macOS, install the build tools described above (including Xcode or its
Command Line Tools), enter the extracted `recipe/` directory and run:

```sh
export MEDIA_SOURCE_CACHE="$(cd ../upstream && pwd -P)"
bash scripts/build.sh macos-arm64 --ffmpeg-only
# For Intel, use macos-x64 instead.
```

The command prints the paths of the two standalone tools under the fresh
`build/<platform>.<random>/ffmpeg/` directory. On Windows they have the `.exe`
suffix. Build configuration and toolchain evidence are in the sibling
`metadata/` directory. The same source verification, FFmpeg configuration and
Windows runtime and linker checks apply. This mode skips ExifTool and creates
no candidate ZIPs, artifact index or finalization records.

To modify FFmpeg, leave the original archive, its SHA-256 and existing patch
pins in `sources.json` intact. Create a unified diff relative to the FFmpeg
source root (with `a/` and `b/` prefixes for `patch -p1`), add it to the
extracted `recipe/patches/` directory and add its relative path and SHA-256
to the `patches` object for `ffmpeg` in `sources.json`. Calculate the digest
with `sha256sum patches/your-change.patch`. The build checks the original
archive and every listed patch before applying them in order to a fresh
source tree. Use `--ffmpeg-only` for the modified build and retain your patch
and build instructions with it. Recipient changes produce local executables
for independent use and do not acquire CasaMemo release or signing status.

To build the complete distribution from unmodified recipe files, use the
same cache and omit `--ffmpeg-only` (on Windows `PYTHON=python bash scripts/build.sh windows-x64`;
on macOS `bash scripts/build.sh macos-arm64` or `macos-x64`). The Windows
full build additionally needs four exact external binary build inputs:

| Input | Pinned version | Use |
| --- | --- | --- |
| `mingw-w64-ucrt-x86_64-make` | `4.4.1-7` | Native Make to compile Perl |
| `mingw-w64-ucrt-x86_64-libgcc` | `16.2.0-7` | `libgcc_s_seh-1.dll` |
| `mingw-w64-ucrt-x86_64-libstdc++` | `16.2.0-7` | `libstdc++-6.dll` |
| `mingw-w64-ucrt-x86_64-libwinpthread` | `14.0.0.r598.ge3d18511f-1` | `libwinpthread-1.dll` |

The exact filenames, HTTPS URLs and SHA-256 values are in `sources.json`
under `msys2-native-make`, `msys2-libgcc`, `msys2-libstdc++` and
`msys2-libwinpthread`. These binary archives are separate from the source
companion. Obtain them and their detached signatures from the official MSYS2
archive, verify the pinned hashes and trusted signatures, and place them in
`MEDIA_SOURCE_CACHE`. Use retained authenticated copies if an archive is
unavailable from MSYS2. The full build retrieves any missing
input by its pinned HTTPS URL, checks the SHA-256, and checks the shipped DLL
bytes and their `.BUILDINFO` recipe digests. Keep exact verified copies of
these inputs and the pinned toolchain group available for future rebuilds,
together with the immutable source companion and associated runtime archives.

## Packages

| Artifact | Contents |
| --- | --- |
| `casamemo-ffmpeg-9.1-<platform>-r1.zip` | FFmpeg under `bin/`, build records and licence notices. The Windows ZIP also contains FFprobe. |
| `casamemo-ffprobe-9.1-<macos-platform>-r1.zip` | FFprobe under `bin/`, with the matching FFmpeg version, records and notices |
| `casamemo-exiftool-13.64-<macos-platform>-r1.tar.gz` | The byte-identical upstream ExifTool source distribution, including its `lib/` tree and licence |
| `casamemo-exiftool-13.64-windows-x64-r1.zip` | `exiftool.exe` with sibling `exiftool_files/`, runtime inventory, PE imports and licence notices |
| `casamemo-sources-<platform>-r1.zip` | Pinned source archives, build records, licence texts and the build recipe |
| `artifacts.json` and `SHA256SUMS` | Artifact hashes, sizes, package roles and provisioning information |

CasaMemo schema v1 requires separate matching FFmpeg and FFprobe entries on macOS. Both entries use ZIP archive hashes and the ExifTool entry uses its TAR.GZ archive hash. The Windows FFmpeg ZIP contains both executables and uses a null `ffprobe` entry. The Windows ExifTool entry uses its ZIP hash. These candidate indexes supply metadata for a later manifest update.

Use the artifact verifier from the matching source companion for historical
candidate revisions. The source inventory evolves with the recipe while
the provisioning schema remains stable.

CasaMemo remains proprietary. CasaMemo Media Tools is independently distributed as open-source software. Once approved for release, the official binary packages and their exact corresponding source packages will be publicly accessible without charge. CasaMemo retains strict checksum verification of approved archives and installed trees. See the [licensing inventory](THIRD_PARTY_NOTICES.md) for recipients' rights and distribution requirements.

CI builds and tests all three target architectures. Binary candidate uploads are temporarily disabled on every platform and may resume only after licensing and corresponding-source compliance acceptance and owner approval. Windows finalization remains blocked. The [owner release checklist](docs/RELEASING.md#casamemo-122-release-record) records the Windows x64 r3 validation, deferred QA and gates that still block public distribution for CasaMemo 1.2.2. See the [security record](docs/SECURITY.md) for source and risk acceptance details.
