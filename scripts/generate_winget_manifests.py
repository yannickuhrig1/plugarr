"""Genere les 4 manifestes WinGet (schema 1.9.0) pour PlugArr."""

from __future__ import annotations

import argparse
import hashlib
from pathlib import Path

import yaml

PACKAGE_ID = "PlugArr.PlugArr"
PUBLISHER = "PlugArr"
MANIFEST_VERSION = "1.9.0"
DEFAULT_LOCALE = "fr-FR"
APP_ID = "{8C5B2E57-3E1F-4B8A-9D3A-6F1B2C7A9E41}_is1"
REPO_URL = "https://github.com/yannickuhrig1/plugarr"


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        while chunk := fh.read(65536):
            h.update(chunk)
    return h.hexdigest().upper()


def generate_manifests(
    version: str,
    sha256: str,
    out_dir: Path,
) -> list[Path]:
    ver = version.lstrip("v").strip()
    digest = sha256.strip().upper()
    if not ver:
        raise ValueError("version vide")
    if len(digest) != 64 or any(c not in "0123456789ABCDEF" for c in digest):
        raise ValueError("sha256 invalide (64 caracteres hexadecimaux attendus)")

    installer_url = f"{REPO_URL}/releases/download/v{ver}/PlugArr-Setup-{ver}.exe"
    release_url = f"{REPO_URL}/releases/tag/v{ver}"

    version_manifest = {
        "PackageIdentifier": PACKAGE_ID,
        "PackageVersion": ver,
        "DefaultLocale": DEFAULT_LOCALE,
        "ManifestType": "version",
        "ManifestVersion": MANIFEST_VERSION,
    }

    installer_manifest = {
        "PackageIdentifier": PACKAGE_ID,
        "PackageVersion": ver,
        "InstallerType": "inno",
        "Scope": "user",
        "UpgradeBehavior": "install",
        "Commands": ["plugarr"],
        "Installers": [
            {
                "Architecture": "x64",
                "InstallerUrl": installer_url,
                "InstallerSha256": digest,
            }
        ],
        "AppsAndFeaturesEntries": [
            {
                "DisplayName": "PlugArr",
                "Publisher": PUBLISHER,
                "ProductCode": APP_ID,
            }
        ],
        "ManifestType": "installer",
        "ManifestVersion": MANIFEST_VERSION,
    }

    locale_fr = {
        "PackageIdentifier": PACKAGE_ID,
        "PackageVersion": ver,
        "PackageLocale": "fr-FR",
        "Publisher": PUBLISHER,
        "PublisherUrl": REPO_URL,
        "PublisherSupportUrl": f"{REPO_URL}/issues",
        "PackageName": "PlugArr",
        "PackageUrl": "https://plugarr-site.vercel.app",
        "License": "MIT",
        "LicenseUrl": f"{REPO_URL}/blob/main/LICENSE",
        "ShortDescription": "Déploie, câble et vérifie une stack multimédia Docker (*arr).",
        "Description": (
            "PlugArr déploie, câble et vérifie automatiquement une stack multimédia "
            "Docker complète (Sonarr, Radarr, Prowlarr, qBittorrent, Jellyfin, Plex, "
            "Gluetun, etc.) avec une console d'administration locale et un assistant web."
        ),
        "Tags": ["docker", "media", "sonarr", "radarr", "prowlarr", "jellyfin", "plex", "arr"],
        "ReleaseNotesUrl": release_url,
        "ManifestType": "defaultLocale",
        "ManifestVersion": MANIFEST_VERSION,
    }

    locale_en = {
        "PackageIdentifier": PACKAGE_ID,
        "PackageVersion": ver,
        "PackageLocale": "en-US",
        "Publisher": PUBLISHER,
        "PublisherUrl": REPO_URL,
        "PublisherSupportUrl": f"{REPO_URL}/issues",
        "PackageName": "PlugArr",
        "PackageUrl": "https://plugarr-site.vercel.app",
        "License": "MIT",
        "LicenseUrl": f"{REPO_URL}/blob/main/LICENSE",
        "ShortDescription": "Deploy, wire, and verify a Docker *arr media stack automatically.",
        "Description": (
            "PlugArr automatically deploys, wires, and verifies a complete Docker media "
            "stack (Sonarr, Radarr, Prowlarr, qBittorrent, Jellyfin, Plex, Gluetun, and more) "
            "with a local admin console and web setup wizard."
        ),
        "Tags": ["docker", "media", "sonarr", "radarr", "prowlarr", "jellyfin", "plex", "arr"],
        "ReleaseNotesUrl": release_url,
        "ManifestType": "locale",
        "ManifestVersion": MANIFEST_VERSION,
    }

    out_dir.mkdir(parents=True, exist_ok=True)
    files = {
        f"{PACKAGE_ID}.yaml": version_manifest,
        f"{PACKAGE_ID}.installer.yaml": installer_manifest,
        f"{PACKAGE_ID}.locale.fr-FR.yaml": locale_fr,
        f"{PACKAGE_ID}.locale.en-US.yaml": locale_en,
    }
    written: list[Path] = []
    for name, data in files.items():
        path = out_dir / name
        header = (
            "# Created by scripts/generate_winget_manifests.py\n"
            f"# yaml-language-server: $schema=https://aka.ms/winget-manifest.{data['ManifestType']}.{MANIFEST_VERSION}.schema.json\n\n"
        )
        path.write_text(
            header + yaml.safe_dump(data, sort_keys=False, allow_unicode=True),
            encoding="utf-8",
        )
        written.append(path)
    return written


def main() -> int:
    parser = argparse.ArgumentParser(description="Genere les manifestes WinGet pour PlugArr.")
    parser.add_argument("--version", required=True, help="Version cible (ex. 0.23.5)")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--sha256", help="Empreinte SHA-256 de PlugArr-Setup-<version>.exe")
    group.add_argument("--installer", type=Path, help="Chemin vers PlugArr-Setup-<version>.exe")
    parser.add_argument("--out", type=Path, default=None, help="Dossier de sortie")
    args = parser.parse_args()

    ver = args.version.lstrip("v").strip()
    digest = args.sha256 if args.sha256 else sha256_file(args.installer)
    out_dir = args.out or Path("dist/winget/manifests/p/PlugArr/PlugArr") / ver
    paths = generate_manifests(ver, digest, out_dir)
    for p in paths:
        print(p)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
