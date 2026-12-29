#!/usr/bin/env python3
"""Keep Casks/diffgrove.rb at the newest stable release of Diffgrove for the Mac.

The release API of diffgrove.dev is the source of truth. Everything it answers is treated as
untrusted input: strict patterns for what becomes a name or an address, the release list, the latest
release and the update manifest have to agree, and the .dmg is checked by size and SHA-256 before the
cask names it. The version only goes down when the one the cask names has been withdrawn.
Running it again changes nothing. See docs/maintaining.md.
"""

import argparse
import hashlib
import json
import os
import re
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request

API_BASE = "https://api.diffgrove.dev"
DOWNLOAD_BASE = "https://diffgrove.dev/releases/"
MANIFEST_PATH = "/v1/updates/stable/latest.json"
USER_AGENT = "homebrew-tap/1.0"
CASK = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "Casks",
                    "diffgrove.rb")
MAX_SIZE = 1_000_000_000

NUMBER = r"(?:0|[1-9][0-9]{0,8})"
VERSION = re.compile(rf"({NUMBER}\.{NUMBER}\.{NUMBER})\+({NUMBER})")
SHA256 = re.compile(r"[0-9a-f]{64}")
OS_VERSION = re.compile(r"[0-9]{1,3}(\.[0-9]{1,3}){0,2}")
# The names Homebrew gives to the macOS releases the cask may ask for. A release that needs another
# one stops the run, so that a person decides what `depends_on macos:` says.
MACOS = {"tahoe": 26}

CASK_VERSION = re.compile(rf'^  version "({NUMBER}\.{NUMBER}\.{NUMBER}),({NUMBER})"$', re.M)
CASK_SHA256 = re.compile(r'^  sha256 "([0-9a-f]{64})"$', re.M)
CASK_MACOS = re.compile(r"^  depends_on macos: :([a-z_]+)$", re.M)


class UpdateError(Exception):
    """Something does not add up. The run stops, fails and leaves the cask alone."""


def order(number, build):
    return tuple(int(part) for part in number.split(".")) + (int(build),)


class Release:
    """One release of the Mac as the API gives it, checked."""

    def __init__(self, item):
        try:
            version = item["version"]
            match = VERSION.fullmatch(version)
            if not match or item["channel"] != "stable":
                raise UpdateError(f"unexpected version or channel: {version!r}")
            self.version = version
            self.number, self.build = match.groups()
            self.order = order(self.number, self.build)
            stem = f"Diffgrove_{self.number}-{self.build}_aarch64"
            self.installer = self._artifact(item["artifacts"], "installer", f"{stem}.dmg")
            self.updater = self._artifact(item["artifacts"], "updater", f"{stem}.app.tar.gz")
        except (KeyError, TypeError, ValueError, AttributeError) as problem:
            raise UpdateError(f"malformed release in the API answer: {problem!r}") from problem

    def _artifact(self, artifacts, kind, name):
        """The Mac artifact for Apple silicon of one kind, or None when the release has none."""
        found = [a for a in artifacts
                 if (a["platform"], a["arch"], a["kind"]) == ("macos", "arm64", kind)]
        if not found:
            return None
        if len(found) > 1:
            raise UpdateError(f"{self.version}: more than one {kind}")
        artifact = found[0]
        url, size = artifact["url"], artifact["size"]
        digest, min_os = artifact["sha256"], artifact["min_os"]
        if url != f"{DOWNLOAD_BASE}{self.number}-{self.build}/{name}":
            raise UpdateError(f"{self.version}: unexpected download address {url!r}")
        if type(size) is not int or not 0 < size <= MAX_SIZE:
            raise UpdateError(f"{self.version}: unexpected {kind} size {size!r}")
        if not isinstance(digest, str) or not SHA256.fullmatch(digest):
            raise UpdateError(f"{self.version}: unexpected {kind} SHA-256")
        if not isinstance(min_os, str) or not OS_VERSION.fullmatch(min_os):
            raise UpdateError(f"{self.version}: unexpected minimum system")
        return {"url": url, "size": size, "sha256": digest, "min_os": min_os,
                "signature": artifact.get("signature")}


class Cask:
    """The two lines of the cask this script writes, and the macOS it asks for."""

    def __init__(self, text):
        versions = CASK_VERSION.findall(text)
        digests = CASK_SHA256.findall(text)
        systems = CASK_MACOS.findall(text)
        if len(versions) != 1 or len(digests) != 1 or len(systems) != 1:
            raise UpdateError("the cask does not have exactly one version, sha256 and macOS line")
        if systems[0] not in MACOS:
            raise UpdateError(f"unknown macOS in the cask: {systems[0]}")
        self.text = text
        self.number, self.build = versions[0]
        self.version = f"{self.number}+{self.build}"
        self.order = order(self.number, self.build)
        self.sha256 = digests[0]
        self.macos = MACOS[systems[0]]

    def updated(self, release):
        text = CASK_VERSION.sub(f'  version "{release.number},{release.build}"', self.text)
        return CASK_SHA256.sub(f'  sha256 "{release.installer["sha256"]}"', text)


def latest_release(api):
    """The newest release of the Mac, as the list, the latest release and the manifest all say."""
    releases, after = [], None
    for _ in range(100):
        query = {"channel": "stable", "limit": "100"}
        if after is not None:
            query["after"] = after
        status, page = api.get_json("/v1/releases?" + urllib.parse.urlencode(query))
        if status != 200 or not isinstance(page.get("items"), list):
            raise UpdateError(f"the release list answered {status}")
        releases += [Release(item) for item in page["items"]]
        after = page.get("next")
        if after is None:
            break
    else:
        raise UpdateError("the release list does not end")

    status, item = api.get_json("/v1/releases/latest?platform=macos&arch=arm64")
    if status != 200:
        raise UpdateError(f"the latest release answered {status}")
    latest = Release(item)
    with_installer = [r for r in releases if r.installer]
    if not with_installer or max(with_installer, key=lambda r: r.order).version != latest.version:
        raise UpdateError(f"the list and the latest release ({latest.version}) disagree")
    if latest.updater is None:
        raise UpdateError(f"{latest.version}: no update archive")

    status, manifest = api.get_json(MANIFEST_PATH)
    if status != 200:
        raise UpdateError(f"the update manifest answered {status}")
    try:
        platform = manifest["platforms"]["darwin-aarch64"]
        same = (manifest["version"] == latest.version
                and platform["url"] == latest.updater["url"]
                and platform["signature"] == latest.updater["signature"])
    except (KeyError, TypeError) as problem:
        raise UpdateError(f"malformed update manifest: {problem!r}") from problem
    if not same:
        raise UpdateError(f"{latest.version}: the update manifest says something else")
    return latest


def verify_download(download, release):
    """Fetches the .dmg and checks it against the size and SHA-256 of the API."""
    installer = release.installer
    with tempfile.TemporaryDirectory() as directory:
        path = os.path.join(directory, "download.dmg")
        download(installer["url"], path, installer["size"] + 1)
        digest = hashlib.sha256()
        with open(path, "rb") as stream:
            for chunk in iter(lambda: stream.read(1 << 20), b""):
                digest.update(chunk)
        if os.path.getsize(path) != installer["size"]:
            raise UpdateError("the .dmg: the size does not match")
        if digest.hexdigest() != installer["sha256"]:
            raise UpdateError("the .dmg: the SHA-256 does not match")


def update(api, download, path, *, log=print, dry_run=False):
    """Brings the cask at `path` to the newest release. True when it changed (or would)."""
    with open(path, encoding="utf-8") as stream:
        cask = Cask(stream.read())
    latest = latest_release(api)

    system = int(latest.installer["min_os"].split(".")[0])
    if system != cask.macos:
        raise UpdateError(f"{latest.version} needs macOS {system}, the cask asks for {cask.macos}: "
                          "change `depends_on macos:` by hand")

    if latest.order == cask.order:
        if latest.installer["sha256"] != cask.sha256:
            raise UpdateError(f"{latest.version}: the published .dmg is not the one the cask names")
        log(f"up to date: {latest.version}")
        return False
    if latest.order < cask.order:
        status, _ = api.get_json("/v1/releases/" + urllib.parse.quote(cask.version, safe=""))
        if status != 404:
            raise UpdateError(f"the newest release is {latest.version}, but the cask's "
                              f"{cask.version} answers {status} and is not withdrawn: "
                              "nothing is changed")
        log(f"{cask.version} was withdrawn: back to {latest.version}")
    else:
        log(f"new release: {cask.version} -> {latest.version}")

    verify_download(download, latest)
    if not dry_run:
        temporary = path + ".new"
        with open(temporary, "w", encoding="utf-8") as stream:
            stream.write(cask.updated(latest))
        os.replace(temporary, path)
    return True


def open_url(url, timeout=120):
    """GET with a few retries for the errors that pass on their own."""
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    for attempt in range(4):
        try:
            return urllib.request.urlopen(request, timeout=timeout)
        except urllib.error.HTTPError as error:
            if error.code != 429 and error.code < 500 or attempt == 3:
                raise
        except (urllib.error.URLError, TimeoutError):
            if attempt == 3:
                raise
        time.sleep(5 * (attempt + 1))


class ReleaseApi:
    def get_json(self, path):
        try:
            with open_url(API_BASE + path) as response:
                if response.status == 204:  # the manifest of a channel without an update
                    return response.status, {}
                return response.status, json.load(response)
        except urllib.error.HTTPError as error:
            return error.code, {}
        except (urllib.error.URLError, TimeoutError, ValueError) as problem:
            raise UpdateError(f"the release API cannot be read: {problem}") from problem


def download_file(url, target, limit):
    try:
        with open_url(url) as response, open(target, "wb") as file:
            left = limit
            while left > 0:
                chunk = response.read(min(left, 1 << 20))
                if not chunk:
                    break
                file.write(chunk)
                left -= len(chunk)
    except (urllib.error.URLError, TimeoutError, ConnectionError) as problem:
        raise UpdateError(f"download failed: {url}: {problem}") from problem


def main(arguments=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    parser.add_argument("--cask", default=CASK, help="the cask to update")
    parser.add_argument("--dry-run", action="store_true", help="read and verify, write nothing")
    options = parser.parse_args(arguments)
    try:
        update(ReleaseApi(), download_file, options.cask, dry_run=options.dry_run,
               log=lambda line: print(line, flush=True))
    except (UpdateError, OSError) as problem:
        print(f"::error::{problem}".replace("\n", " "), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
