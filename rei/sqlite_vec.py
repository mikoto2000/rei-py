from __future__ import annotations

import platform as platform_module
import hashlib
import json
import tarfile
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Callable


@dataclass(frozen=True)
class SqliteVecPlatform:
    id: str
    library_file_name: str


@dataclass(frozen=True)
class SqliteVecArtifact:
    asset_name: str
    library_file_name: str


class SqliteVecPlatformDetector:
    def detect_current(self) -> SqliteVecPlatform:
        return self.detect(platform_module.system(), platform_module.machine())

    def detect(self, os_name: str | None, os_arch: str | None) -> SqliteVecPlatform:
        normalized_os = (os_name or "").lower()
        normalized_arch = _normalize_arch(os_arch)
        if "linux" in normalized_os:
            if normalized_arch in ("x86_64", "aarch64"):
                return SqliteVecPlatform(f"linux-{normalized_arch}", "vec0.so")
            raise _unsupported(os_name, os_arch)
        if "mac" in normalized_os or "darwin" in normalized_os:
            if normalized_arch in ("x86_64", "aarch64"):
                return SqliteVecPlatform(f"macos-{normalized_arch}", "vec0.dylib")
            raise _unsupported(os_name, os_arch)
        if "win" in normalized_os:
            if normalized_arch == "x86_64":
                return SqliteVecPlatform("windows-x86_64", "vec0.dll")
            raise _unsupported(os_name, os_arch)
        raise _unsupported(os_name, os_arch)


class SqliteVecAssetResolver:
    def resolve(self, version: str, platform: SqliteVecPlatform) -> SqliteVecArtifact:
        return SqliteVecArtifact(
            f"sqlite-vec-{version}-loadable-{platform.id}.tar.gz",
            platform.library_file_name,
        )


class SqliteVecExtensionLoader:
    def __init__(self, extension_path_resolver: Callable[[], Path]):
        self.extension_path_resolver = extension_path_resolver

    def load(self, connection) -> None:
        extension_path = self.extension_path_resolver()
        try:
            connection.enable_load_extension(True)
            connection.execute("SELECT load_extension(?)", (str(extension_path),))
        except Exception as error:
            raise RuntimeError(f"sqlite-vec extension のロードに失敗しました: {extension_path}") from error
        finally:
            if hasattr(connection, "enable_load_extension"):
                connection.enable_load_extension(False)


class SqliteVecInstaller:
    def __init__(
        self,
        *,
        version: str,
        auto_download: bool,
        cache_dir: Path,
        extension_path: Path | None = None,
        release_base_url: str = "https://github.com/asg017/sqlite-vec/releases/download",
        platform_detector: Callable[[], SqliteVecPlatform] | None = None,
        asset_resolver: SqliteVecAssetResolver | None = None,
        http_get: Callable[[str], bytes] | None = None,
    ):
        self.version = version
        self.auto_download = auto_download
        self.cache_dir = cache_dir
        self.extension_path = extension_path
        self.release_base_url = release_base_url.rstrip("/")
        self.platform_detector = platform_detector or SqliteVecPlatformDetector().detect_current
        self.asset_resolver = asset_resolver or SqliteVecAssetResolver()
        self.http_get = http_get or _http_get

    def resolve_extension_path(self) -> Path:
        if self.extension_path is not None:
            if self.extension_path.exists():
                return self.extension_path
            raise RuntimeError(f"sqlite-vec extension が見つかりません: {self.extension_path}")

        platform = self.platform_detector()
        artifact = self.asset_resolver.resolve(self.version, platform)
        library_path = self.cache_dir / self.version / platform.id / artifact.library_file_name
        if library_path.exists():
            return library_path
        if not self.auto_download:
            raise RuntimeError(f"sqlite-vec extension が未配置で、自動ダウンロードも無効です: {library_path}")

        self._download_and_extract(artifact, library_path)
        if not library_path.exists():
            raise RuntimeError(f"sqlite-vec extension の展開に失敗しました: {library_path}")
        return library_path

    def _download_and_extract(self, artifact: SqliteVecArtifact, library_path: Path) -> None:
        version_path = f"v{self.version}"
        manifest_url = f"{self.release_base_url}/{version_path}/sqlite-dist-manifest.json"
        asset_url = f"{self.release_base_url}/{version_path}/{artifact.asset_name}"
        manifest = json.loads(self.http_get(manifest_url).decode("utf-8"))
        expected_sha256 = _manifest_sha256(manifest, artifact.asset_name)
        archive_bytes = self.http_get(asset_url)
        actual_sha256 = hashlib.sha256(archive_bytes).hexdigest()
        if expected_sha256 and expected_sha256 != actual_sha256:
            raise RuntimeError("sqlite-vec archive の checksum が一致しません")
        _extract_library(archive_bytes, artifact.library_file_name, library_path)


def _normalize_arch(os_arch: str | None) -> str:
    normalized = (os_arch or "").lower()
    if normalized in ("amd64", "x86_64"):
        return "x86_64"
    if normalized in ("arm64", "aarch64"):
        return "aarch64"
    return normalized


def _unsupported(os_name: str | None, os_arch: str | None) -> RuntimeError:
    return RuntimeError(f"sqlite-vec 未対応の platform です: os={os_name}, arch={os_arch}")


def _http_get(url: str) -> bytes:
    with urllib.request.urlopen(url) as response:
        return response.read()


def _manifest_sha256(manifest: dict, asset_name: str) -> str | None:
    assets = manifest.get("assets", [])
    if not isinstance(assets, list):
        return None
    for asset in assets:
        if isinstance(asset, dict) and asset.get("name") == asset_name:
            value = asset.get("sha256")
            return None if value is None else str(value)
    raise RuntimeError(f"sqlite-vec asset が manifest にありません: {asset_name}")


def _extract_library(archive_bytes: bytes, library_file_name: str, library_path: Path) -> None:
    import io

    library_path.parent.mkdir(parents=True, exist_ok=True)
    with tarfile.open(fileobj=io.BytesIO(archive_bytes), mode="r:gz") as archive:
        for member in archive.getmembers():
            member_name = Path(member.name)
            if member_name.name != library_file_name:
                continue
            if member_name.is_absolute() or ".." in member_name.parts:
                raise RuntimeError(f"sqlite-vec archive に不正な entry があります: {member.name}")
            source = archive.extractfile(member)
            if source is None:
                continue
            library_path.write_bytes(source.read())
            return
    raise RuntimeError(f"sqlite-vec archive に library がありません: {library_file_name}")
