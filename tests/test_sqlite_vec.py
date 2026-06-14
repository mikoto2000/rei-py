from __future__ import annotations

import io
import tarfile
import tempfile
import unittest
from pathlib import Path

from rei.sqlite_vec import (
    SqliteVecAssetResolver,
    SqliteVecExtensionLoader,
    SqliteVecInstaller,
    SqliteVecPlatformDetector,
)


class SqliteVecPlatformDetectorTest(unittest.TestCase):
    def test_detects_linux_x86_64(self):
        self.assertEqual("linux-x86_64", SqliteVecPlatformDetector().detect("Linux", "amd64").id)

    def test_detects_macos_aarch64(self):
        self.assertEqual("macos-aarch64", SqliteVecPlatformDetector().detect("Mac OS X", "arm64").id)

    def test_detects_windows_x86_64(self):
        platform = SqliteVecPlatformDetector().detect("Windows 11", "x86_64")

        self.assertEqual("windows-x86_64", platform.id)
        self.assertEqual("vec0.dll", platform.library_file_name)

    def test_rejects_unsupported_platform(self):
        with self.assertRaisesRegex(RuntimeError, "sqlite-vec 未対応の platform"):
            SqliteVecPlatformDetector().detect("Solaris", "sparc")


class SqliteVecAssetResolverTest(unittest.TestCase):
    def test_resolves_release_asset_name_and_library_file_name(self):
        platform = SqliteVecPlatformDetector().detect("Linux", "amd64")

        artifact = SqliteVecAssetResolver().resolve("0.1.9", platform)

        self.assertEqual("sqlite-vec-0.1.9-loadable-linux-x86_64.tar.gz", artifact.asset_name)
        self.assertEqual("vec0.so", artifact.library_file_name)


class FakeConnection:
    def __init__(self):
        self.enabled_values = []
        self.executed = []

    def enable_load_extension(self, enabled):
        self.enabled_values.append(enabled)

    def execute(self, sql, params):
        self.executed.append((sql, params))


class SqliteVecExtensionLoaderTest(unittest.TestCase):
    def test_load_enables_extension_loading_and_calls_load_extension(self):
        connection = FakeConnection()
        extension_path = Path("/tmp/vec0.so")

        SqliteVecExtensionLoader(lambda: extension_path).load(connection)

        self.assertEqual([True, False], connection.enabled_values)
        self.assertEqual([("SELECT load_extension(?)", (str(extension_path),))], connection.executed)


class SqliteVecInstallerTest(unittest.TestCase):
    def test_resolve_extension_path_uses_configured_existing_path(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            extension = Path(tmpdir) / "vec0.so"
            extension.write_text("sqlite-vec", encoding="utf-8")
            installer = SqliteVecInstaller(
                version="0.1.9",
                auto_download=False,
                cache_dir=Path(tmpdir) / "cache",
                extension_path=extension,
            )

            self.assertEqual(extension, installer.resolve_extension_path())

    def test_resolve_extension_path_rejects_missing_configured_path(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            installer = SqliteVecInstaller(
                version="0.1.9",
                auto_download=False,
                cache_dir=Path(tmpdir) / "cache",
                extension_path=Path(tmpdir) / "missing.so",
            )

            with self.assertRaisesRegex(RuntimeError, "sqlite-vec extension が見つかりません"):
                installer.resolve_extension_path()

    def test_resolve_extension_path_rejects_missing_cache_when_auto_download_is_disabled(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            installer = SqliteVecInstaller(
                version="0.1.9",
                auto_download=False,
                cache_dir=Path(tmpdir) / "cache",
                platform_detector=lambda: SqliteVecPlatformDetector().detect("Linux", "amd64"),
            )

            with self.assertRaisesRegex(RuntimeError, "自動ダウンロードも無効です"):
                installer.resolve_extension_path()

    def test_resolve_extension_path_downloads_and_extracts_release_asset(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            cache_dir = Path(tmpdir) / "cache"
            asset_name = "sqlite-vec-0.1.9-loadable-linux-x86_64.tar.gz"
            archive = _tar_gz({"vec0.so": b"sqlite-vec"})
            responses = {
                "https://example.test/v0.1.9/sqlite-dist-manifest.json": (
                    b'{"assets":[{"name":"sqlite-vec-0.1.9-loadable-linux-x86_64.tar.gz","sha256":"'
                    + __import__("hashlib").sha256(archive).hexdigest().encode("ascii")
                    + b'"}]}'
                ),
                f"https://example.test/v0.1.9/{asset_name}": archive,
            }
            installer = SqliteVecInstaller(
                version="0.1.9",
                auto_download=True,
                cache_dir=cache_dir,
                release_base_url="https://example.test",
                platform_detector=lambda: SqliteVecPlatformDetector().detect("Linux", "amd64"),
                http_get=lambda url: responses[url],
            )

            installed = installer.resolve_extension_path()

            self.assertEqual(cache_dir / "0.1.9" / "linux-x86_64" / "vec0.so", installed)
            self.assertEqual("sqlite-vec", installed.read_text(encoding="utf-8"))


def _tar_gz(files: dict[str, bytes]) -> bytes:
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w:gz") as archive:
        for name, content in files.items():
            info = tarfile.TarInfo(name)
            info.size = len(content)
            archive.addfile(info, io.BytesIO(content))
    return buffer.getvalue()


if __name__ == "__main__":
    unittest.main()
