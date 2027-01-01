from pathlib import Path
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import call, patch
from zipfile import ZipFile, ZipInfo

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import artifacts
from artifacts import archive_zip, provisioning, verify_zip
from inputs import require_hash, sha256
import windows_perl
import windows_runtime


class MsysToolsTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        self.msys = self.root / "MSYS2 tools" / "usr/bin"
        self.msys.mkdir(parents=True)
        for name in ("cygpath.exe", "bash.exe", "msys-2.0.dll", "pacman.exe"):
            (self.msys / name).touch(mode=0o755)

    def test_perl_launch_uses_msys2_bash_and_converts_all_paths(self):
        system = self.root / "System32"
        system.mkdir()
        (system / "bash.exe").touch(mode=0o755)
        recipe, patches, tools = self.root / "recipe", [self.root / "fix.patch"], self.root / "tools"
        arguments = [windows_perl.ROOT / "scripts/build-windows-perl.sh", recipe, *patches, tools]
        converted = ["/build/build-windows-perl.sh", "/build/recipe", "/build/fix.patch", "/build/tools"]
        with patch.dict(os.environ, PATH=os.pathsep.join(map(str, (system, self.msys))), MSYSTEM="UCRT64"):
            with patch.object(windows_perl.subprocess, "check_output",
                              side_effect=[path + "\n" for path in converted]) as convert:
                with patch.object(windows_perl.subprocess, "run") as run:
                    self.assertEqual(windows_perl.compile_perl(recipe, tools, patches, 4), recipe / "build-UCRT64")
        self.assertEqual(convert.call_args_list, [
            call([self.msys / "cygpath.exe", "-u", str(path)], text=True) for path in arguments
        ])
        run.assert_called_once_with([self.msys / "bash.exe", *converted, "4"], check=True)

    def test_missing_msys2_bash_fails_before_launch_even_with_a_path_fallback(self):
        (self.msys / "bash.exe").unlink()
        other = self.root / "other"
        other.mkdir()
        (other / "bash.exe").touch(mode=0o755)
        with patch.dict(os.environ, PATH=os.pathsep.join(map(str, (other, self.msys)))):
            with patch.object(windows_perl.subprocess, "run") as run:
                with self.assertRaisesRegex(ValueError, r"Could not resolve MSYS2 /usr/bin/bash\.exe.*UCRT64"):
                    windows_perl.compile_perl(self.root, self.root, (), 4)
        run.assert_not_called()

    def test_non_msys2_cygpath_is_rejected(self):
        (self.msys / "pacman.exe").unlink()
        with patch.dict(os.environ, PATH=str(self.msys)):
            with self.assertRaisesRegex(ValueError, r"Could not resolve MSYS2 /usr/bin/bash\.exe"):
                windows_perl.msys_tool("bash.exe")


class ArchiveTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.work = Path(temporary.name)

    def test_pinned_exiftool_mirror_and_windows_runtime_packages(self):
        exiftool = artifacts.SOURCES["exiftool"]
        self.assertEqual(exiftool["version"], "13.68")
        self.assertEqual(exiftool["sha256"],
                         "5924f8d1c12f1ac2327eaa0fc59516506d3ae14fdaf5e691b025a0946c2453ef")
        self.assertEqual(exiftool["url"],
                         "https://www.cpan.org/authors/id/E/EX/EXIFTOOL/"
                         "Image-ExifTool-13.68.tar.gz")
        self.assertEqual(exiftool["file"], "Image-ExifTool-13.68.tar.gz")
        self.assertEqual(exiftool["directory"], "Image-ExifTool-13.68")
        lgpl = artifacts.ROOT / "licenses/ffmpeg/COPYING.LGPLv2.1"
        self.assertEqual(sha256(lgpl),
                         "246041b6ecf9bc32d718a62c57877c78b5eb397b6467e74ed7ae2626ab189c30")
        self.assertIn("licenses/ffmpeg/COPYING.LGPLv2.1",
                      artifacts.EXIFTOOL_PACKAGE_NOTICES)

        provision = (artifacts.ROOT / "scripts/provision-windows-runtime.sh").read_text(encoding="utf-8")
        expected = {
            "mingw-w64-ucrt-x86_64-gcc-16.2.0-7-any.pkg.tar.zst":
                "c7c5ac5a7413e9a3b5afa367288568058dcecce8fdd690059c5bbfa07def01b9",
            "mingw-w64-ucrt-x86_64-cc-libs-16.2.0-7-any.pkg.tar.zst":
                "bf7dea230d49527d4634cb959a9e500b0f15f44e8ccfc690b99cba2299f17797",
            "mingw-w64-ucrt-x86_64-libgcc-16.2.0-7-any.pkg.tar.zst":
                "bc0ae31c582e0847964b4c8c4b55bb2404a9b7ddce7ebf0b176b6693b76e0c62",
            "mingw-w64-ucrt-x86_64-libstdc++-16.2.0-7-any.pkg.tar.zst":
                "4dd4b216b0e92ffa160127dd50620372609e98cb219ff1c5dcb9b3fbfe153253",
            "mingw-w64-ucrt-x86_64-windows-default-manifest-20260815-1-any.pkg.tar.zst":
                "b39039f754a600cc0dec49df7d675a59a3cb2b63691d91b4ae60735ee7075eca",
        }
        for filename, digest in expected.items():
            self.assertIn(f"{digest}  {filename}", provision)
        gcc = artifacts.SOURCES["msys2-gcc"]
        manifest = artifacts.SOURCES["msys2-default-manifest"]
        self.assertEqual(gcc["binarySha256"], expected["mingw-w64-ucrt-x86_64-gcc-16.2.0-7-any.pkg.tar.zst"])
        self.assertEqual(gcc["ccLibsSha256"], expected["mingw-w64-ucrt-x86_64-cc-libs-16.2.0-7-any.pkg.tar.zst"])
        self.assertEqual(manifest["binarySha256"],
                         expected["mingw-w64-ucrt-x86_64-windows-default-manifest-20260815-1-any.pkg.tar.zst"])
        self.assertEqual(artifacts.SOURCES["msys2-libgcc"]["sha256"],
                         "bc0ae31c582e0847964b4c8c4b55bb2404a9b7ddce7ebf0b176b6693b76e0c62")
        self.assertEqual(artifacts.SOURCES["msys2-libstdc++"]["sha256"],
                         "4dd4b216b0e92ffa160127dd50620372609e98cb219ff1c5dcb9b3fbfe153253")
        self.assertIn("SigLevel = Required TrustedOnly", provision)
        self.assertIn("LocalFileSigLevel = Required TrustedOnly", provision)

    def test_checksum_rejects_changed_bytes(self):
        sample = self.work / "sample"
        sample.write_bytes(b"original")
        checksum = sha256(sample)
        require_hash(sample, checksum)
        sample.write_bytes(b"tampered")
        with self.assertRaisesRegex(ValueError, "SHA-256 mismatch"):
            require_hash(sample, checksum)

    def test_zip_is_stable_across_input_order(self):
        item = self.work / "item"
        item.write_bytes(b"binary")
        first, second = self.work / "first.zip", self.work / "second.zip"
        members = [("bin/ffprobe", item, 0o755), ("bin/ffmpeg", item, 0o755)]
        archive_zip(first, members)
        archive_zip(second, reversed(members))
        verify_zip(first)
        self.assertEqual(sha256(first), sha256(second))

    def test_archive_rejects_paths_that_escape_extraction_root(self):
        package = self.work / "malformed.zip"
        sample = self.work / "sample"
        sample.write_bytes(b"archive traversal fixture")
        archive_zip(package, [("../elsewhere", sample, 0o644)])
        with self.assertRaisesRegex(ValueError, "Unsafe ZIP member"):
            verify_zip(package)

    def test_archive_rejects_case_collisions_and_symlinks(self):
        sample = self.work / "sample"
        sample.write_bytes(b"file")
        collision = self.work / "collision.zip"
        archive_zip(collision, [("bin/ffmpeg", sample, 0o755), ("bin/FFMPEG", sample, 0o755)])
        with self.assertRaisesRegex(ValueError, "Unsafe ZIP member"):
            verify_zip(collision)
        symlink = self.work / "symlink.zip"
        with ZipFile(symlink, "w") as archive:
            entry = ZipInfo("bin/ffmpeg")
            entry.create_system = 3
            entry.external_attr = 0o120777 << 16
            archive.writestr(entry, "elsewhere")
        with self.assertRaisesRegex(ValueError, "Unsafe ZIP member"):
            verify_zip(symlink)

    def test_windows_exiftool_has_its_own_zip(self):
        windows = provisioning("windows-x64", "r1")
        self.assertEqual(windows["exiftool"]["asset"], "casamemo-exiftool-13.68-windows-x64-r1.zip")
        self.assertEqual(windows["exiftool"]["checksumTarget"], "archive")
        self.assertIsNone(windows["ffprobe"])

    def representative_native_exiftool_fixture(self):
        work = self.work / "real-native-work"
        exiftool = work / "exiftool"
        exiftool.mkdir(parents=True)
        native_names = (
            "exiftool.exe",
            "exiftool_files/perl544.dll",
            "exiftool_files/libgcc_s_seh-1.dll",
            "exiftool_files/libstdc++-6.dll",
            "exiftool_files/libwinpthread-1.dll",
            "exiftool_files/exiftool.pl",
            "exiftool_files/lib/Image/ExifTool.pm",
            "exiftool_files/lib/Image/ExifTool/Geolocation.dat",
            "exiftool_files/lib/File/RandomAccess.pm",
            "exiftool_files/lib/Win32API/File/cFile.pc",
            "exiftool_files/lib/auto/Compress/Raw/Bzip2/Bzip2.dll",
            "exiftool_files/lib/auto/Compress/Raw/Zlib/Zlib.dll",
            "exiftool_files/lib/auto/Cwd/Cwd.dll",
            "exiftool_files/lib/auto/Digest/MD5/MD5.dll",
            "exiftool_files/lib/auto/Digest/SHA/SHA.dll",
            "exiftool_files/lib/auto/Encode/Byte/Byte.dll",
            "exiftool_files/lib/auto/Encode/CN/CN.dll",
            "exiftool_files/lib/auto/Encode/EBCDIC/EBCDIC.dll",
            "exiftool_files/lib/auto/Encode/Encode.dll",
            "exiftool_files/lib/auto/Encode/JP/JP.dll",
            "exiftool_files/lib/auto/Encode/KR/KR.dll",
            "exiftool_files/lib/auto/Encode/Symbol/Symbol.dll",
            "exiftool_files/lib/auto/Encode/TW/TW.dll",
            "exiftool_files/lib/auto/Encode/Unicode/Unicode.dll",
            "exiftool_files/lib/auto/Fcntl/Fcntl.dll",
            "exiftool_files/lib/auto/File/DosGlob/DosGlob.dll",
            "exiftool_files/lib/auto/File/Glob/Glob.dll",
            "exiftool_files/lib/auto/IO/Compress/Brotli/Brotli.dll",
            "exiftool_files/lib/auto/IO/IO.dll",
            "exiftool_files/lib/auto/List/Util/Util.dll",
            "exiftool_files/lib/auto/MIME/Base64/Base64.dll",
            "exiftool_files/lib/auto/POSIX/POSIX.dll",
            "exiftool_files/lib/auto/Time/HiRes/HiRes.dll",
            "exiftool_files/lib/auto/Time/Piece/Piece.dll",
            "exiftool_files/lib/auto/Win32/API/API.dll",
            "exiftool_files/lib/auto/Win32/API/Callback/Callback.dll",
            "exiftool_files/lib/auto/Win32/FindFile/FindFile.dll",
            "exiftool_files/lib/auto/Win32/Win32.dll",
            "exiftool_files/lib/auto/Win32API/File/File.dll",
            "licenses/exiftool/Artistic",
            "licenses/exiftool/README",
            "licenses/msys2/COPYING.MinGW-w64-CRT-ZPL-2.1.txt",
            "licenses/msys2/COPYING.MinGW-w64-runtime.txt",
            "licenses/msys2/COPYING.MinGW-w64.txt",
            "licenses/msys2/COPYING.RUNTIME",
            "licenses/msys2/COPYING.winpthreads",
            "licenses/msys2/COPYING3",
            "licenses/msys2/ddk-readme.txt",
            "licenses/perl-brotli/README",
            "licenses/perl-brotli/brotli/LICENSE",
            "licenses/perl-findfile/META.yml",
            "licenses/perl-findfile/README",
            "licenses/perl-win32-api/META.json",
            "licenses/perl-win32-api/README",
            "licenses/perl-zlib/README",
            "licenses/perl/Artistic",
            "licenses/perl/Copying",
            "licenses/perl/Readme",
            "licenses/perl/bzip2-LICENSE",
            "licenses/zlib/LICENSE",
        )
        entries = {}
        for name in native_names:
            path = exiftool / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(b"synthetic native fixture")
            entries[name] = sha256(path)
        record = exiftool / artifacts.RUNTIME_BUILD
        record.parent.mkdir(parents=True)
        record.write_text(json.dumps({"members": entries}), encoding="utf-8")
        return work, entries, record

    def test_windows_exiftool_package_assembles_lgpl_exactly_once(self):
        work, entries, record = self.representative_native_exiftool_fixture()
        with patch.object(artifacts, "validate_windows_build"):
            members = artifacts.windows_exiftool_members(work)

        package = self.work / "exiftool.zip"
        archive_zip(package, members)
        with ZipFile(package) as archive:
            notice = "licenses/ffmpeg/COPYING.LGPLv2.1"
            self.assertEqual(archive.namelist().count(notice), 1)
            self.assertEqual(hashlib.sha256(archive.read(notice)).hexdigest(),
                             "246041b6ecf9bc32d718a62c57877c78b5eb397b6467e74ed7ae2626ab189c30")
        verify_zip(package)

    def test_windows_exiftool_package_rejects_missing_tampered_duplicate_lgpl(self):
        work, entries, record = self.representative_native_exiftool_fixture()
        notice = "licenses/ffmpeg/COPYING.LGPLv2.1"

        missing_native = dict(entries)
        missing_native.pop("exiftool_files/lib/auto/Win32/Win32.dll")
        record.write_text(json.dumps({"members": missing_native}), encoding="utf-8")
        with patch.object(artifacts, "validate_windows_build"), \
                self.assertRaisesRegex(
                    ValueError,
                    "missing: exiftool_files/lib/auto/Win32/Win32.dll"):
            artifacts.windows_exiftool_members(work)

        record.write_text(json.dumps({"members": entries}), encoding="utf-8")
        missing_root = self.work / "missing-root"
        missing_root.mkdir()
        for name, path in artifacts.EXIFTOOL_PACKAGE_NOTICES.items():
            if name != notice:
                destination = missing_root / path
                destination.parent.mkdir(parents=True, exist_ok=True)
                destination.write_bytes((artifacts.ROOT / path).read_bytes())
        with patch.object(artifacts, "ROOT", missing_root), \
                patch.object(artifacts, "validate_windows_build"), \
                self.assertRaisesRegex(ValueError, "Missing required archive input"):
            artifacts.windows_exiftool_members(work)

        tampered_root = self.work / "tampered-root"
        for name, path in artifacts.EXIFTOOL_PACKAGE_NOTICES.items():
            if name != notice:
                destination = tampered_root / path
                destination.parent.mkdir(parents=True, exist_ok=True)
                destination.write_bytes((artifacts.ROOT / path).read_bytes())
        tampered_notice = tampered_root / notice
        tampered_notice.parent.mkdir(parents=True)
        tampered_notice.write_text("tampered licence text", encoding="utf-8")
        with patch.object(artifacts, "ROOT", tampered_root), \
                patch.object(artifacts, "validate_windows_build"), \
                self.assertRaisesRegex(ValueError, "SHA-256 mismatch"):
            artifacts.windows_exiftool_members(work)

        duplicate_entries = {**entries, notice: "0" * 64}
        record.write_text(json.dumps({"members": duplicate_entries}), encoding="utf-8")
        with patch.object(artifacts, "validate_windows_build"), \
                self.assertRaisesRegex(ValueError, "Unexpected Windows ExifTool member"):
            artifacts.windows_exiftool_members(work)

    def test_headers_source_is_a_separate_required_windows_input(self):
        self.assertEqual(windows_runtime.SOURCE_PACKAGES["headers"], "msys2-headers")
        self.assertIn("msys2-headers", artifacts.source_inputs("windows-x64"))
        self.assertNotIn("msys2-headers", artifacts.source_inputs("macos-arm64"))
        self.assertNotIn("msys2-headers", artifacts.source_inputs("macos-x64"))
        header = artifacts.SOURCES["msys2-headers"]
        self.assertEqual(header["version"], artifacts.SOURCES["msys2-crt"]["version"])
        self.assertNotEqual(header["file"], artifacts.SOURCES["msys2-crt"]["file"])
        self.assertIn("ddk-readme.txt", windows_runtime.WINDOWS_NOTICES)

    def test_macos_has_separate_ffprobe_at_the_same_version(self):
        for platform in ("macos-arm64", "macos-x64"):
            tools = provisioning(platform, "r1")
            self.assertNotEqual(tools["ffmpeg"]["asset"], tools["ffprobe"]["asset"])
            self.assertEqual(tools["ffmpeg"]["version"], tools["ffprobe"]["version"])
            self.assertEqual(tools["ffprobe"]["checksumTarget"], "archive")


    def test_recipe_excludes_local_and_unapproved_files(self):
        scripts = self.work / "scripts"
        scripts.mkdir()
        (scripts / "build.sh").write_text("build instructions")
        (scripts / "signing.p12").write_text("synthetic local signing material")
        (scripts / "private.md").write_text("synthetic unapproved file")
        with patch.multiple(artifacts, ROOT=self.work, RECIPE_PATHS=("scripts/build.sh",)):
            package = self.work / "source.zip"
            archive_zip(package, artifacts.recipe_files())
            with ZipFile(package) as archive:
                self.assertEqual(archive.namelist(), ["recipe/scripts/build.sh"])

    def test_recipe_rejects_ignored_approved_path(self):
        (self.work / ".git").mkdir()
        ignored = subprocess.CompletedProcess([], returncode=0, stdout=b"scripts/build.sh")
        with patch.multiple(artifacts, ROOT=self.work, RECIPE_PATHS=("scripts/build.sh",)):
            with patch.object(artifacts.subprocess, "run", return_value=ignored) as git:
                with self.assertRaisesRegex(ValueError, "ignored by Git"):
                    artifacts.recipe_files()
                self.assertIn("--no-index", git.call_args.args[0])

    def test_recipe_requires_git_in_checkout(self):
        (self.work / ".git").mkdir()
        with patch.object(artifacts, "ROOT", self.work):
            with patch.object(artifacts.subprocess, "run", side_effect=FileNotFoundError):
                with self.assertRaisesRegex(ValueError, "Git executable not found on PATH"):
                    artifacts.recipe_files()

    def test_public_input_rejects_an_escaped_local_windows_path(self):
        sample = self.work / "disclosure.json"
        private_path = self.work.as_posix().replace("/", "\\\\").upper()
        sample.write_text(private_path, encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "local build path"):
            artifacts.require_public_binary(sample, self.work)

    def test_recipe_rejects_symlinked_file_or_directory(self):
        outside = self.work / "outside"
        outside.mkdir()
        (outside / "build.sh").write_text("synthetic private file")
        for directory_link in (True, False):
            staged = self.work / str(directory_link)
            staged.mkdir()
            try:
                if directory_link:
                    (staged / "scripts").symlink_to(outside, target_is_directory=True)
                else:
                    (staged / "scripts").mkdir()
                    (staged / "scripts" / "build.sh").symlink_to(outside / "build.sh")
            except OSError:
                self.skipTest("Local symlink creation is unavailable")
            with self.subTest(directory_link=directory_link):
                with patch.multiple(artifacts, ROOT=staged, RECIPE_PATHS=("scripts/build.sh",)):
                    with self.assertRaisesRegex(ValueError, "Unsafe archive input"):
                        artifacts.recipe_files()

    def test_verify_rejects_missing_inventory_after_reindexing(self):
        sample = self.work / "sample"
        sample.write_bytes(b"placeholder payload")
        platform, revision = "windows-x64", "r1"
        runtime, _, exiftool, sources = artifacts.layout(platform, revision)
        records = artifacts.notice_names() | artifacts.build_record_names(platform)
        source_records = records | artifacts.EXIFTOOL_RECORDS
        upstream = {f"upstream/{artifacts.SOURCES[name]['file']}" for name in artifacts.source_inputs(platform)}
        recipe = {f"recipe/{name}" for name in artifacts.RECIPE_PATHS}
        bins = {f"bin/{name}" for name in artifacts.binary_names(platform)}
        missing_cases = (
            ("licenses/ffmpeg/COPYING.LGPLv2.1", True, True),
            ("build/toolchain.txt", True, True),
            ("build/windows-notices/COPYING.winpthreads", True, True),
            ("build/windows-notices/COPYING.MinGW-w64-CRT-ZPL-2.1.txt", True, False),
            ("build/windows-notices/COPYING.MinGW-w64.txt", False, True),
            ("licenses/msys2/COPYING.MinGW-w64-CRT-ZPL-2.1.txt", True, False),
            ("build/windows-notices/ddk-readme.txt", True, False),
            ("build/windows-notices/ddk-readme.txt", False, True),
            ("licenses/msys2/ddk-readme.txt", True, False),
            ("recipe/scripts/build.sh", True, False),
            ("recipe/scripts/build-windows-perl.sh", True, False),
            (f"upstream/{artifacts.SOURCES['msys2-perl']['file']}", True, False),
            (f"upstream/{artifacts.SOURCES['msys2-headers']['file']}", True, False),
            (f"upstream/{artifacts.SOURCES['msys2-perl-win32-api']['file']}", True, False),
            (f"upstream/{artifacts.SOURCES['msys2-mingw-recipes-license']['file']}", True, False),
            (f"upstream/{artifacts.SOURCES['perl-regex-fix']['file']}", True, False),
            ("licenses/perl/Third-Party.txt", True, False),
            (min(upstream), True, False),
            ("licenses/libwebp/PATENTS", False, True),
        )
        for i, (missing, omit_source, omit_runtime) in enumerate(missing_cases):
            with self.subTest(missing=missing):
                folder = self.work / str(i)
                folder.mkdir()
                archive_zip(folder / sources, [(name, sample, 0o644)
                            for name in source_records | upstream | recipe
                            if name != missing or not omit_source])
                archive_zip(folder / runtime, [(name, sample, 0o755 if name in bins else 0o644)
                            for name in records | bins if name != missing or not omit_runtime])
                archive_zip(folder / exiftool, [("placeholder", sample, 0o644)])
                artifacts.index(folder, platform, revision, "ci-candidate")
                with self.assertRaisesRegex(ValueError, "Missing required archive member:") as error:
                    artifacts.verify(folder)
                self.assertIn(missing, str(error.exception))

    def test_windows_exiftool_inventory_rejects_extra_files_and_traversal(self):
        required = dict.fromkeys(artifacts.EXIFTOOL_REQUIRED, "0" * 64)
        artifacts.validate_exiftool_inventory(required)
        for name in ("exiftool_files/perl.exe", "exiftool_files/lib/../private.pm"):
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, "Windows ExifTool member"):
                artifacts.validate_exiftool_inventory({**required, name: "0" * 64})
        with self.assertRaisesRegex(ValueError, "Unexpected Windows ExifTool native binary inventory"):
            artifacts.validate_exiftool_inventory(
                {**required, "exiftool_files/lib/auto/Unknown/Unknown.dll": "0" * 64})

    def test_windows_exiftool_requires_all_crt_and_headers_notices(self):
        required = dict.fromkeys(artifacts.EXIFTOOL_REQUIRED, "0" * 64)
        for filename in windows_runtime.WINDOWS_NOTICES:
            member = f"licenses/msys2/{filename}"
            with self.subTest(member=member), self.assertRaisesRegex(
                    ValueError, "Windows ExifTool runtime inventory is incomplete"):
                artifacts.validate_exiftool_inventory({name: sha for name, sha in required.items() if name != member})

    def test_source_companion_checks_exact_recipe_patch_and_crt_and_headers_notice_bytes(self):
        patches = {f"recipe/{name}": (artifacts.ROOT / name).read_bytes()
                   for name in artifacts.SOURCES["ffmpeg"]["patches"]}
        lgpl = {"licenses/ffmpeg/COPYING.LGPLv2.1":
                (artifacts.ROOT / "licenses/ffmpeg/COPYING.LGPLv2.1").read_bytes()}
        recipe_lgpl = {"recipe/licenses/ffmpeg/COPYING.LGPLv2.1":
                       (artifacts.ROOT / "licenses/ffmpeg/COPYING.LGPLv2.1").read_bytes()}
        locked = {**artifacts.SOURCES}
        names = set()
        for package in ("msys2-crt", "msys2-headers"):
            notice_hashes = {name: hashlib.sha256(name.encode()).hexdigest()
                             for name in artifacts.SOURCES[package]["noticeSha256"]}
            names.update(notice_hashes)
            locked[package] = {**artifacts.SOURCES[package], "noticeSha256": notice_hashes}
        notices = {f"{directory}/{name}": name.encode()
                   for name in names for directory in ("build/windows-notices", "licenses/msys2")}
        members = {**patches, **lgpl, **recipe_lgpl, **notices}
        for i, changed in enumerate((None, *members)):
            archive = self.work / f"companion-{i}.zip"
            with ZipFile(archive, "w") as z:
                for name, data in members.items():
                    z.writestr(name, data + b"\n" if name == changed else data)
            with self.subTest(changed=changed), patch.object(artifacts, "SOURCES", locked), ZipFile(archive) as z:
                if changed is None:
                    artifacts.verify_recipe_inputs(z, windows=True)
                else:
                    with self.assertRaisesRegex(ValueError, "differs from the source lock"):
                        artifacts.verify_recipe_inputs(z, windows=True)

    def test_ffmpeg_lgpl_notice_rejects_missing_tampered_or_incorrect_text(self):
        source_member = "licenses/ffmpeg/COPYING.LGPLv2.1"
        recipe_member = f"recipe/{source_member}"
        expected = artifacts.SOURCES["ffmpeg"]["noticeSha256"]["COPYING.LGPLv2.1"]
        exact = (artifacts.ROOT / source_member).read_bytes()
        self.assertEqual(hashlib.sha256(exact).hexdigest(), expected)
        patch_members = {
            f"recipe/{name}": (artifacts.ROOT / name).read_bytes()
            for name in artifacts.SOURCES["ffmpeg"]["patches"]
        }
        valid = {**patch_members,
                 source_member: exact,
                 recipe_member: exact}
        for member in (source_member, recipe_member):
            for windows in (False, True):
                with self.subTest(path=member, case="missing", windows=windows):
                    archive = self.work / f"{member.replace('/', '-')}-missing-{windows}.zip"
                    with ZipFile(archive, "w") as z:
                        for name, bytes_data in valid.items():
                            if name != member:
                                z.writestr(name, bytes_data)
                    with ZipFile(archive) as z:
                        diagnostic = "Missing required FFmpeg LGPL"
                        with self.assertRaisesRegex(ValueError, diagnostic):
                            artifacts.verify_recipe_inputs(z, windows=windows)

                for case, data in (("tampered", exact + b"\n"),
                                   ("wrong-text", b"incorrect licence text")):
                    with self.subTest(path=member, case=case, windows=windows):
                        archive = self.work / f"{member.replace('/', '-')}-{case}-{windows}.zip"
                        with ZipFile(archive, "w") as z:
                            for name, bytes_data in valid.items():
                                z.writestr(name, data if name == member else bytes_data)
                        with ZipFile(archive) as z:
                            with self.assertRaisesRegex(ValueError, "differs from the source lock"):
                                artifacts.verify_recipe_inputs(z, windows=windows)

    def test_installed_headers_notices_are_checked_before_staging(self):
        prefix = self.work / "ucrt64"
        licenses = prefix / "share/licenses"
        for package, files in (("libgcc", ("COPYING.RUNTIME", "COPYING3")),
                               ("winpthreads", ("COPYING",))):
            (licenses / package).mkdir(parents=True)
            for filename in files:
                (licenses / package / filename).write_bytes(filename.encode())
        locked = {**windows_runtime.SOURCES}
        for package in windows_runtime.NOTICE_PACKAGES:
            source = windows_runtime.SOURCE_PACKAGES[package]
            (licenses / package).mkdir(parents=True)
            hashes = {}
            for name in locked[source]["noticeSha256"]:
                filename = "COPYING" if name == "COPYING.MinGW-w64-CRT-ZPL-2.1.txt" else name
                path = licenses / package / filename
                path.write_bytes(filename.encode())
                hashes[name] = sha256(path)
            locked[source] = {**locked[source], "noticeSha256": hashes}
        with patch.object(windows_runtime, "SOURCES", locked):
            output = self.work / "notices"
            windows_runtime.stage_notices(prefix, output)
            self.assertEqual(set(path.name for path in output.iterdir()), set(windows_runtime.WINDOWS_NOTICES))
            self.assertEqual((output / "ddk-readme.txt").read_bytes(), b"ddk-readme.txt")
            for filename in ("COPYING", "ddk-readme.txt"):
                header_notice = licenses / "headers" / filename
                original = header_notice.read_bytes()
                header_notice.write_bytes(b"modified")
                bad = self.work / f"bad-{filename}"
                with self.subTest(filename=filename), self.assertRaisesRegex(ValueError, "SHA-256 mismatch"):
                    windows_runtime.stage_notices(prefix, bad)
                self.assertFalse(bad.exists())
                header_notice.write_bytes(original)
            (licenses / "headers/ddk-readme.txt").unlink()
            with self.assertRaises(FileNotFoundError):
                windows_runtime.stage_notices(prefix, self.work / "missing")

    def test_verify_rejects_modified_windows_source_after_reindexing(self):
        sample = self.work / "member"
        sample.write_bytes(b"substitute source bytes")
        platform, revision = "windows-x64", "r1"
        runtime, _, exiftool, sources = artifacts.layout(platform, revision)
        records = artifacts.notice_names() | artifacts.build_record_names(platform)
        bins = {f"bin/{name}" for name in artifacts.binary_names(platform)}
        dependencies = artifacts.source_inputs(platform)
        upstream = {f"upstream/{artifacts.SOURCES[name]['file']}" for name in dependencies}
        recipe = {f"recipe/{name}" for name in artifacts.RECIPE_PATHS}
        source_members = records | artifacts.EXIFTOOL_RECORDS | upstream | recipe
        archive_zip(self.work / sources, [(name, sample, 0o644) for name in source_members])
        archive_zip(self.work / runtime, [(name, sample, 0o755) for name in records | bins])
        archive_zip(self.work / exiftool, [("placeholder", sample, 0o644)])
        for changed in ("msys2-perl", "msys2-headers"):
            locked = {**artifacts.SOURCES, **{
                name: {**artifacts.SOURCES[name], "sha256": sha256(sample)}
                for name in dependencies if name != changed
            }}
            with self.subTest(changed=changed), patch.object(artifacts, "SOURCES", locked), patch.object(artifacts, "validate_config"):
                artifacts.index(self.work, platform, revision, "ci-candidate")
                with self.assertRaisesRegex(ValueError, f"Corresponding source mismatch: {changed}"):
                    artifacts.verify(self.work)

    def test_windows_build_record_rejects_bad_runtime_and_link_provenance(self):
        dlls = {
            name: {"package": package, "sha256": artifacts.SOURCES[package]["memberSha256"],
                   "recipeSha256": artifacts.SOURCES[package]["recipeSha256"]}
            for name, package in artifacts.RUNTIME_DLL_OWNERS.items()
        }
        members = {f"exiftool_files/{name}": data["sha256"] for name, data in dlls.items()}
        imports = {name: ["kernel32.dll"] for name in artifacts.NATIVE_FILES}
        inputs = {"ucrt64/lib/libgcc.a": {"owner": "gcc", "sha256": "0" * 64},
                  "ucrt64/lib/crt2.o": {"owner": "crt", "sha256": "0" * 64}}
        local = {name: {"owner": spec[0], "sha256": "0" * 64}
                 for name, spec in artifacts.LOCAL_LINK_ARCHIVES.items()}
        record = {
            "perlAbi": artifacts.PERL_ABI, "perlIdentity": artifacts.PERL_IDENTITY,
            "securityPatches": [artifacts.SOURCES[name]["sha256"] for name in artifacts.PERL_PATCHES],
            "compiledRegex": dict.fromkeys(("regexec.c", "regexp.h", "regexec.o"), "0" * 64),
            "perlCompiler": ["cc=gcc", "ld=g++", "ccflags=flags", "optimize=-Os", "ldflags=-s"],
            "nativeVersions": {"brotli": artifacts.BROTLI_VERSION, "zlib": artifacts.SOURCES["zlib"]["version"]},
            "members": members, "peImports": imports, "runtimeDlls": dlls, "linkInputs": inputs | local,
            "linkage": {name: {item: ["test.o"] for item in inputs.keys() | artifacts.required_local_archives(name)}
                        for name in artifacts.NATIVE_FILES - members.keys()},
        }
        artifacts.validate_windows_build(record)
        with self.assertRaisesRegex(ValueError, "MSYS2 DLL mismatch: libstdc"):
            artifacts.validate_windows_build(
                {**record, "members": {**members, "exiftool_files/libstdc++-6.dll": "0" * 64}})
        with self.assertRaisesRegex(ValueError, "Unexpected Windows ExifTool PE dependency"):
            artifacts.validate_windows_build(
                {**record, "peImports": {**imports, "exiftool.exe": ["msys-2.0.dll"]}})
        with self.assertRaisesRegex(ValueError, "Unreviewed Windows ExifTool link input"):
            artifacts.validate_windows_build(
                {**record, "linkInputs": {**record["linkInputs"], "ucrt64/lib/libforeign.a":
                                            {"owner": "foreign", "sha256": "0" * 64}}})

    def test_windows_exiftool_requires_shared_notice(self):
        placeholder = self.work / "placeholder"
        placeholder.write_bytes(b"placeholder")
        record = self.work / "exiftool.json"
        entries = dict.fromkeys(artifacts.EXIFTOOL_REQUIRED, sha256(placeholder))
        record.write_text(json.dumps({
            "members": entries,
            "perlAbi": "5.42.3|MSWin32-x64-multi-thread|13.2.0|xs.dll",
            "perlZlib": artifacts.SOURCES["zlib"]["version"],
            "peImports": {name: [] for name in entries if name.endswith((".exe", ".dll"))},
        }), encoding="utf-8")
        exe_and_records = [(name, placeholder, 0o755) for name in entries]
        exe_and_records.append((artifacts.RUNTIME_BUILD, record, 0o644))
        archive = self.work / "exiftool.zip"
        archive_zip(archive, exe_and_records)
        with self.assertRaisesRegex(ValueError, "Missing required archive member: licenses/THIRD_PARTY"):
            artifacts.verify_windows_exiftool(archive, None)

    def test_windows_release_index_is_withheld(self):
        with self.assertRaisesRegex(ValueError, "redistribution review"):
            artifacts.index(self.work, "windows-x64", "r1", "owner-finalized")
        self.assertFalse((self.work / "artifacts.json").exists())


if __name__ == "__main__":
    unittest.main()
