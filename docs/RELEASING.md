# Owner release checklist

1. Review the source lock, dependency inventory, relevant advisories, test reports and exact build records. Verify the three native CI jobs. The standard QA matrix covers native runtime on macOS 13 Apple silicon, macOS 13 on physical Intel hardware and the supported Windows 10 x64 baseline, plus installed-package QA on a physical Intel Mac. Document any owner-approved release-specific deferral. Newer CI hosts and Rosetta provide additional evidence. On Windows, run `python tests/runtime.py <candidate-directory>` with UCRT64 binutils available. Verify ordinary metadata, both compressed JPEG XL metadata boxes, Unicode filenames and directory traversal, and the application’s provisioning layout with the candidate ZIP.
2. Review the bundled terms and verify that the exact corresponding source is complete. Demonstrate that recipients can rebuild or relink the distributed FFmpeg components as required by the LGPL, and review operating system trust or signing restrictions with the owner. Match the Windows FFmpeg and FFprobe link records to the MSYS2 source packages. For Windows ExifTool, verify the patched Perl build identity, source and patch inventory, runtime DLL ownership and per-binary linker evidence. Confirm GPLv3 Section 6 source access for the GCC DLLs. Check the CRT, headers (including ReactOS DDK attribution), winpthreads and GeoNames notices. Assess codec patents for the intended distribution and obtain licensing acceptance before publication. [Windows source and notices](SECURITY.md#native-sources-and-notices).
3. Choose a fresh public release tag and artifact revision. For each platform and artifact revision, record the exact source-tree commit used for the build, each candidate filename and SHA-256 (including the matching source ZIP), CI run, build logs, toolchain and licence decisions. Compare the packaged recipe files with that commit before recording official provenance. Preserve the original build commit through repackaging and signing. Extracted or locally modified recipe trees do not establish a Git commit by themselves. Keep the release record with the per-platform index; the provisioning index schema and hashes remain unchanged. Retain runtime assets, corresponding source and exact verified build inputs together. Any change to final package bytes, including source archive changes, repackaging or signing output, requires a fresh artifact revision. Retain the original candidate and its provenance.
4. On a trusted host, the owner extracts the macOS executable ZIPs to a private staging directory. Apply the CasaMemo release signing, notarization and Gatekeeper verification procedure to the appropriate deliverable. Use official platform tooling and keep signing materials outside this repository. Follow the equivalent owner-controlled Windows signature policy for eligible Windows components.
5. Rebuild the versioned runtime ZIPs with the final executable bytes and original build provenance, paths and notices. Preserve Unix regular-file attributes and executable modes. From the unpacked package root, use the appropriate layout with `final_zip` set to a new absolute output path.
   - FFmpeg and FFprobe ZIPs (including the combined Windows package): `find bin build licenses -type f -print | LC_ALL=C sort | zip -X "$final_zip" -@`
   - Windows ExifTool ZIP: `find exiftool.exe exiftool_files build licenses -type f -print | LC_ALL=C sort | zip -X "$final_zip" -@`. Keep `exiftool.exe` and the complete `exiftool_files/` tree at the archive root. An approved Windows finalization procedure must refresh the member hashes in `build/windows-exiftool.json` for any eligible files changed by signing and include that identical record in the corresponding-source ZIP. Preserve the original build provenance, exact pinned third-party DLL bytes and matching notices. Retain the original candidate records separately.
   - The macOS ExifTool TAR.GZ retains the exact upstream archive bytes.

   Generate the final index after signing and any other byte-changing work. The tooling only describes and verifies local files.
6. Once finalization is allowed for the platform, run `python3 scripts/artifacts.py finalize-index <platform> <staging-directory> --revision <selected-revision>` with the selected revision from step 3 (for example, `r4`) and `python3 tests/runtime.py <staging-directory>` for each required native platform. `owner-finalized` identifies when hashes were refreshed. Confirm the signing, licence and release gates separately. Check `SHA256SUMS` and the application provisioning layout against the exact final packages.
7. The owner publishes the reviewed runtime archives, exact corresponding source archives, per-platform index and SHA-256 lists to an immutable GitHub Release. Make the binaries and matching source publicly accessible without charge. Preserve each platform's index and sums under distinct public asset names. Download every published file from the intended URL and verify size and SHA-256 against the reviewed final index. Verify provisioning using a test application environment before selecting assets in the production manifest.

CI continues to build and test all three platforms. Binary candidate uploads are temporarily disabled on every platform and may resume only after licensing and corresponding-source compliance acceptance and owner approval. The artifact tooling rejects `owner-finalized` Windows indexes. Windows binary uploads and local finalization remain blocked pending source-completeness acceptance, independent security and licensing review and Windows x64 native acceptance, including CasaMemo provisioning. The Windows 10 baseline is the normal native acceptance environment, subject to the 1.2.2 deferral below. Release preparation and publication are owner-controlled. Retain public source for as long as the associated binaries are available, subject to any longer licence obligations. Preserve support for old approved download URLs and use a subsequent revision for fixes.

## CasaMemo 1.2.2 release record

### Security remediation recipe and r5 preparation

The current main recipe pins ExifTool 13.68 from the official CPAN author
archive. The pinned archive is 8,044,122 bytes and has SHA-256
`5924f8d1c12f1ac2327eaa0fc59516506d3ae14fdaf5e691b025a0946c2453ef`.
CPAN CHECKSUMS and the production-release MetaCPAN record independently
identify that archive. The exact local archive bytes must be reverified
before extraction and build use.

The r5 revision is not generated or approved by this recipe change. r5 will
require separate current-head CI, independent review and fresh isolated
native outputs. r4 private/historical bytes and source records remain
unchanged.

CVE-2026-151084 is remediated in the ExifTool recipe only after 13.68 source
verification. CVE-2026-150003 and CVE-2026-150646 remain unresolved FFmpeg
release blockers because no verified fixed FFmpeg 9.1 source revision or
safe narrowly scoped regression-tested backport is recorded. CVE-2026-137076
retains only the separately reviewed CasaMemo process-isolation acceptance;
it does not cover these new advisories or independent redistributors.

### Owner-approved QA deferrals

The owner deferred the following environments for 1.2.2 only. All remain untested for the release.

| Deferred environment | QA deferred |
| --- | --- |
| Windows 10 x64 | Minimum-OS runtime QA |
| macOS 13 Apple silicon and Intel | Minimum-OS runtime QA on both architectures |
| Physical Intel Mac | Native runtime and installed-package QA |

The supported targets remain Windows x64, macOS Apple silicon and macOS Intel. The minimum OS targets remain Windows 10 x64 and macOS 13. Final packaged CasaMemo QA remains required on Apple silicon and Windows x64, including actual provisioning and running the provisioned tools.

### Verified CI evidence

The `macos-arm64`, `macos-x64` and `windows-x64` jobs all passed at source revision `32c928feb86978f4f67b8870343bc5ee5c9dd625`. [GitHub Actions run 46166247625](https://github.com/Yangatron/casamemo-media-tools/actions/runs/46166247625).

A later PR run passed all 22 Windows unit tests and failed the build at the strict MSYS2 runtime version check after upstream package revisions changed. CI now provisions the pinned compatible group. Current-head CI validation remains required. [GitHub Actions Windows job 155665627633](https://github.com/Yangatron/casamemo-media-tools/actions/runs/50449967899/job/155665627633).

### Owner-supplied Windows native evidence

The Windows x64 `r3` candidate retained in `build/qa-acceptance-r3/candidate` was built from source revision `32c928feb86978f4f67b8870343bc5ee5c9dd625`. The native runtime suite passed on Windows 11 Pro 25H2 x64, build 26200.9974, with FFmpeg and FFprobe 9.1 and ExifTool 13.64 using patched Perl 5.44.0. The evidence covers runtime DLL closure, Unicode paths, HEIC, AVIF, compressed JPEG XL metadata, raw H.264 and HEVC, and ordinary media fixtures. Original media hashes were unchanged. All 36 recipe files matched the approved Git tree, and all 18 pinned upstream source entries and required notices were present. Actual provisioning through CasaMemo remains untested.

An independent recipient-style build from the original `r3` source companion
successfully modified and rebuilt FFmpeg and FFprobe. The review found the
separate MSYS2 headers recipe was absent even though the upstream MinGW-w64
headers source was included. The current recipe requires that additional
authenticated source package and the original DDK attribution. The `r3`
checksums and source revision below remain the historical candidate record.
Create a fresh artifact revision for subsequently prepared corrected packages.
The [recipient rebuild instructions](../README.md#rebuild-from-a-downloaded-source-companion)
describe the standalone FFmpeg-only build, which produces no release candidate.

| Windows x64 `r3` candidate archive | Candidate SHA-256 |
| --- | --- |
| `casamemo-ffmpeg-9.1-windows-x64-r3.zip` (FFmpeg and FFprobe) | `5d346ec61467ca09a49b0a4286c9bdeb8ad1d5ce0724a2af23fb21334fdc142e` |
| `casamemo-exiftool-13.64-windows-x64-r3.zip` | `92781ce911450b79ea0770a101c2d542020e7773efb66700b3ff440630beb477` |
| `casamemo-sources-windows-x64-r3.zip` (corresponding source) | `f55fb91f6bca658d0ad79f537517f04a273d7452c512883a0a6581859e08884f` |

Final signed artifact hashes will be generated from the final packages after signing and other byte-changing work.

### Outstanding release acceptance

Access Advance has provided conditional low-volume HEVC licensing guidance. Via Licensing Alliance H.264 clarification remains outstanding following the owner's additional enquiry. Official correspondence uses `support@casamemo.com`. Patent licensing acceptance remains open.

Public binary distribution remains blocked pending patent licensing resolution and remaining release acceptance. Open requirements include final corresponding-source completeness, practical rebuild or relink verification, independent security and licensing review, owner-controlled signing and finalization, and the required packaged CasaMemo QA above. [Third-party notices](../THIRD_PARTY_NOTICES.md) and [FFmpeg risk acceptance](SECURITY.md#cve-2026-137076).
