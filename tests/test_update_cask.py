"""Tests of scripts/update_cask.py against an in-memory release API."""

import hashlib
import os
import re
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import update_cask as tap  # noqa: E402


def dmg(version):
    return ("dmg of " + version).encode()


def release(version, *, min_os="26.0", size=None, sha256=None, url=None):
    number, build = version.split("+")
    stem = f"Diffgrove_{number}-{build}_aarch64"
    base = f"https://diffgrove.dev/releases/{number}-{build}/{stem}"
    data = dmg(version)
    return {
        "version": version,
        "channel": "stable",
        "artifacts": [
            {"platform": "macos", "arch": "arm64", "kind": "installer",
             "url": url or f"{base}.dmg", "size": len(data) if size is None else size,
             "sha256": sha256 or hashlib.sha256(data).hexdigest(), "min_os": min_os,
             "signature": None},
            {"platform": "macos", "arch": "arm64", "kind": "updater",
             "url": f"{base}.app.tar.gz", "size": 1, "sha256": "0" * 64, "min_os": min_os,
             "signature": "c2lnbmF0dXJl"},
        ],
    }


class Api:
    """The releases as given; `manifest` and `latest` follow the newest unless set."""

    def __init__(self, *releases, withdrawn=(), latest=None, manifest=None, listed=None):
        self.releases = {r["version"]: r for r in releases}
        self.newest = max(releases, key=lambda r: tap.order(*r["version"].split("+")))
        self.latest = latest or self.newest
        self.listed = list(releases) if listed is None else listed
        updater = self.newest["artifacts"][1]
        self.manifest = manifest or {
            "version": self.newest["version"],
            "platforms": {"darwin-aarch64": {"url": updater["url"],
                                             "signature": updater["signature"]}},
        }
        self.withdrawn = set(withdrawn)

    def get_json(self, path):
        if path.startswith("/v1/releases?"):
            return 200, {"items": self.listed, "next": None}
        if path.startswith("/v1/releases/latest"):
            return 200, self.latest
        if path == tap.MANIFEST_PATH:
            return 200, self.manifest
        version = path.rsplit("/", 1)[1].replace("%2B", "+")
        return (200, self.releases[version]) if version in self.releases else (404, {})


def cask_text(version="1.0.0+10", sha256=None):
    """The cask of the repository, naming another version."""
    number, build = version.split("+")
    text = (ROOT / "Casks" / "diffgrove.rb").read_text(encoding="utf-8")
    text = re.sub(r'version "[^"]*"', f'version "{number},{build}"', text, count=1)
    digest = sha256 or hashlib.sha256(dmg(version)).hexdigest()
    return re.sub(r'sha256 "[0-9a-f]{64}"', f'sha256 "{digest}"', text, count=1)


class UpdateCask(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = os.path.join(directory.name, "diffgrove.rb")
        self.downloads = []
        self.served = {}
        self.write(cask_text("1.0.0+10"))

    def write(self, text):
        with open(self.path, "w", encoding="utf-8") as stream:
            stream.write(text)

    def read(self):
        with open(self.path, encoding="utf-8") as stream:
            return stream.read()

    def download(self, url, target, limit):
        self.downloads.append(url)
        name = url.rsplit("/", 2)[1].replace("-", "+")
        with open(target, "wb") as stream:
            stream.write(self.served.get(name, dmg(name))[:limit])

    def run_update(self, api, **kwargs):
        return tap.update(api, self.download, self.path, log=lambda line: None, **kwargs)

    def assert_refused(self, api, pattern):
        before = self.read()
        with self.assertRaisesRegex(tap.UpdateError, pattern):
            self.run_update(api)
        self.assertEqual(before, self.read())

    def assert_cask(self, version):
        cask = tap.Cask(self.read())
        self.assertEqual(version, cask.version)
        self.assertEqual(hashlib.sha256(dmg(version)).hexdigest(), cask.sha256)

    def test_up_to_date_downloads_nothing(self):
        self.assertFalse(self.run_update(Api(release("1.0.0+10"))))
        self.assertEqual([], self.downloads)

    def test_new_release(self):
        self.assertTrue(self.run_update(Api(release("1.0.0+10"), release("1.1.0+11"))))
        self.assert_cask("1.1.0+11")
        self.assertEqual(
            ["https://diffgrove.dev/releases/1.1.0-11/Diffgrove_1.1.0-11_aarch64.dmg"],
            self.downloads)

    def test_versions_are_compared_as_numbers(self):
        self.write(cask_text("1.9.0+90"))
        self.run_update(Api(release("1.9.0+90"), release("1.10.0+91")))
        self.assert_cask("1.10.0+91")

    def test_new_build_of_the_same_version(self):
        self.run_update(Api(release("1.0.0+10"), release("1.0.0+12")))
        self.assert_cask("1.0.0+12")

    def test_dry_run_writes_nothing(self):
        before = self.read()
        self.assertTrue(self.run_update(Api(release("1.1.0+11")), dry_run=True))
        self.assertEqual(before, self.read())

    def test_withdrawn_release_takes_the_cask_back(self):
        self.write(cask_text("1.1.0+11"))
        self.run_update(Api(release("1.0.0+10"), withdrawn=["1.1.0+11"]))
        self.assert_cask("1.0.0+10")

    def test_older_answer_without_withdrawal_is_refused(self):
        self.write(cask_text("1.1.0+11"))
        both = Api(release("1.0.0+10"), release("1.1.0+11"), latest=release("1.0.0+10"),
                   listed=[release("1.0.0+10")])
        both.manifest = Api(release("1.0.0+10")).manifest
        self.assert_refused(both, "not withdrawn")

    def test_wrong_sha256_is_refused(self):
        self.served["1.1.0+11"] = b"x" * len(dmg("1.1.0+11"))
        self.assert_refused(Api(release("1.1.0+11")), "SHA-256 does not match")

    def test_wrong_size_is_refused(self):
        self.served["1.1.0+11"] = dmg("1.1.0+11") + b"more"
        self.assert_refused(Api(release("1.1.0+11")), "size does not match")

    def test_published_dmg_that_changed_is_refused(self):
        self.write(cask_text("1.0.0+10", sha256="1" * 64))
        self.assert_refused(Api(release("1.0.0+10")), "not the one the cask names")

    def test_foreign_download_address_is_refused(self):
        bad = release("1.1.0+11", url="https://example.com/Diffgrove_1.1.0-11_aarch64.dmg")
        self.assert_refused(Api(bad), "unexpected download address")

    def test_list_and_latest_have_to_agree(self):
        api = Api(release("1.0.0+10"), release("1.1.0+11"), latest=release("1.0.0+10"))
        self.assert_refused(api, "disagree")

    def test_manifest_has_to_agree(self):
        old = Api(release("1.0.0+10")).manifest
        self.assert_refused(Api(release("1.0.0+10"), release("1.1.0+11"), manifest=old),
                            "says something else")

    def test_other_minimum_macos_stops_the_run(self):
        self.assert_refused(Api(release("1.1.0+11", min_os="27.0")), "needs macOS 27")

    def test_cask_without_a_version_line_stops_the_run(self):
        self.write("cask \"diffgrove\" do\nend\n")
        self.assert_refused(Api(release("1.1.0+11")), "exactly one")

    def test_cask_of_the_repository_is_readable(self):
        text = (ROOT / "Casks" / "diffgrove.rb").read_text(encoding="utf-8")
        cask = tap.Cask(text)
        url = re.search(r'^  url "([^"]+)"$', text, re.M).group(1)
        for part, value in (("#{version.csv.first}", cask.number),
                            ("#{version.csv.second}", cask.build)):
            url = url.replace(part, value)
        self.assertEqual(
            f"{tap.DOWNLOAD_BASE}{cask.number}-{cask.build}/"
            f"Diffgrove_{cask.number}-{cask.build}_aarch64.dmg", url)


if __name__ == "__main__":
    unittest.main()
