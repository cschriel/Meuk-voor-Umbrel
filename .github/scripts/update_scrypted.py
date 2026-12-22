"""Prepare the stable Scrypted full image for this store, on request only."""
import argparse
import json
from pathlib import Path
import re
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[2]
APP = ROOT / "koningkoffie-scrypted"
HUB = "https://hub.docker.com/v2/repositories/koush/scrypted/tags/"
SOURCE = "https://github.com/koush/scrypted/tree/v"
VERSION = r"[0-9]+\.[0-9]+\.[0-9]+"
DIGEST = r"sha256:[a-f0-9]{64}"


def fetch(url):
    with urlopen(url, timeout=30) as response:
        return json.load(response)


def stable_image():
    # Scrypted's GitHub Releases can lag behind the stable server and Docker tags.
    version = fetch("https://registry.npmjs.org/@scrypted%2fserver/latest")["version"]
    if not re.fullmatch(VERSION, version):
        raise ValueError("Expected a stable server version")
    image = fetch(HUB + f"v{version}-noble-full")
    digest = image["digest"]
    if not re.fullmatch(DIGEST, digest) or digest != fetch(HUB + "latest")["digest"]:
        raise ValueError("The versioned full image and stable Docker tag must agree")
    platforms = {(i["os"], i["architecture"]) for i in image["images"]}
    if not {("linux", "amd64"), ("linux", "arm64")} <= platforms:
        raise ValueError("The image must support both amd64 and arm64")
    return version, digest


def replace_once(pattern, replacement, text):
    result, count = re.subn(pattern, lambda _: replacement, text, flags=re.MULTILINE)
    if count != 1:
        raise ValueError(f"Expected one match for {pattern}, found {count}")
    return result


def update(manifest, compose, readme, version, digest):
    # A fourth component identifies an Umbrel-only packaging revision.
    match = re.search(rf'^version: "({VERSION})(?:\.[0-9]+)?"$', manifest, re.MULTILINE)
    if not match:
        raise ValueError("Missing Scrypted version")
    old = match[1]
    if tuple(map(int, version.split("."))) < tuple(map(int, old.split("."))):
        raise ValueError("Refusing to downgrade Scrypted")
    image = f"    image: koush/scrypted:v{version}-noble-full@{digest}"
    new_compose = replace_once(rf"^    image: koush/scrypted:v{re.escape(old)}-noble-full@{DIGEST}$",
                               image, compose)
    row = f"| Scrypted | [{old}]({SOURCE}{old}) |"
    readme = replace_once("^" + re.escape(row) + "$", row.replace(old, version), readme)
    if old == version:
        if new_compose != compose:
            raise ValueError("Refusing a changed digest for the same version")
        return manifest, compose, readme
    manifest = replace_once(r'^version: .*$', f'version: "{version}"', manifest)
    notes = f"Updated Scrypted from {old} to {version}. Back up in Settings before upgrading. {SOURCE}{version}"
    manifest = replace_once(r"^releaseNotes: [^\n]*(?:\n  [^\n]*)*", "releaseNotes: " + json.dumps(notes), manifest)
    return manifest, new_compose, readme


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    paths = (APP / "umbrel-app.yml", APP / "docker-compose.yml", ROOT / "README.md")
    current = tuple(path.read_text() for path in paths)
    version, digest = stable_image()
    result = update(*current, version, digest)
    print(f"Stable Scrypted {version} ({digest})")
    if result == current:
        print("Already up to date.")
    elif not args.dry_run:
        for path, content in zip(paths, result):
            path.write_text(content)
        print("Updated the package and catalogue.")


if __name__ == "__main__":
    main()
