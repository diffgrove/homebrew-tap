# How the cask follows the releases

The workflow **Update cask** (`.github/workflows/update-cask.yml`) reads the public release API and writes the version and the SHA-256 of the newest stable release for the Mac into `Casks/diffgrove.rb`. It uses only its own `GITHUB_TOKEN`; there is no other secret.

Before it changes anything, the release list, the latest release and the update manifest have to agree, the download address has to be the expected one, and the downloaded `.dmg` has to have the size and SHA-256 the API gives. If anything does not add up, the run fails and the cask stays as it was.

The version only goes up. It goes down in one case: the version the cask names has been withdrawn, so the API answers `404` for it.

## Why the cask is for macOS only

Homebrew can install an AppImage, but not the Linux beta of Diffgrove without harm:

- Homebrew cannot read the version of an AppImage. After the app has updated itself, `brew upgrade --greedy` or `brew upgrade --cask diffgrove` would put the version of the cask back, which can be an older one.
- Homebrew writes the menu entry of an AppImage to `~/.local/share/applications/com.diffgrove.Diffgrove.desktop`, the file that **Add to applications menu** in the app writes. The install fails when the person used the button, or the app no longer manages the entry.

## Run it by hand

In the browser: **Actions → Update cask → Run workflow**. Or:

```sh
gh workflow run update-cask.yml --repo diffgrove/homebrew-tap
```

To see what it would do without writing anything (it downloads the `.dmg` when the cask is behind):

```sh
python3 -B scripts/update_cask.py --dry-run
```

The workflow also runs by itself. Its schedule says every hour, but GitHub starts such a schedule far less often (4 to 11 hours apart, measured on the public release copy), so run it by hand after a release and after a withdrawal. GitHub also turns a schedule off in a public repository after 60 days without activity. Turn it on again in **Actions → Update cask → Enable workflow**, or with `gh workflow enable update-cask.yml --repo diffgrove/homebrew-tap`.

## A release was withdrawn

Wait about two minutes after the withdrawal (the public release list is cached), then run the workflow by hand: the cask goes back to the newest release that is left. Until then `brew install` offers the withdrawn version, or fails when its file is gone.

Nobody is taken back by this. An app that already has the withdrawn version keeps it, also after `brew upgrade`, until a higher version is released.

**When no release is left to go back to** (every one is withdrawn), the workflow fails and the cask keeps the withdrawn version: add `disable! date: "YYYY-MM-DD", because: "has a serious fault"` to the cask by hand, and remove it when a fixed release is out.

**While the server is down** it cannot take the withdrawal, and the workflow cannot learn about it. First turn the workflow off, then `git revert` the `diffgrove <version>` commit, which brings back the previous version. When the server is back, withdraw the release there, wait two minutes and turn the workflow on again; turned on earlier, it would bring the version back.

## When a run fails

| Message | Meaning and what to do |
|---|---|
| `the release list answered …`, `the latest release answered …`, `the release API cannot be read` | The server, or the way to it, is down. Nothing was changed; the next run tries again. |
| `the list and the latest release disagree`, `the update manifest says something else` | A release was being published or withdrawn during the run. Run it again. |
| `the newest release is … is not withdrawn` | The API offers an older version while the cask's is still published. Nothing was changed. If it stays, find out why before anything else. |
| `the size does not match`, `the SHA-256 does not match`, `the published .dmg is not the one the cask names` | A file differs from what was released. Do not edit the cask by hand; find out which is right. |
| `needs macOS …` | The app's minimum macOS changed: change `depends_on macos:` and add it to `MACOS` in `scripts/update_cask.py`. |

## Undo

Stop the updates: `gh workflow disable update-cask.yml --repo diffgrove/homebrew-tap`. Undo one of them: `git revert <commit>` and push.
