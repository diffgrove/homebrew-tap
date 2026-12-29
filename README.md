# Homebrew tap for Diffgrove

[Diffgrove](https://diffgrove.dev) is a local Git client for macOS, with a Linux beta, for reviewing what AI coding agents change across worktrees.

**Diffgrove is not open source.** The source code of the app is not public. This repository holds the Homebrew cask that installs it on a Mac.

## Install

```sh
brew install --cask diffgrove/tap/diffgrove
```

It needs macOS 26 or later and a Mac with Apple silicon. With the full name, Homebrew installs the cask and trusts only this cask of the tap.

The cask downloads the same `.dmg` file as [diffgrove.dev/download](https://diffgrove.dev/download): signed with a Developer ID and notarized by Apple. Homebrew checks its SHA-256. Git comes with the app.

## Update

The app updates itself; you can turn that off in **Settings › Updates**. `brew upgrade` brings the newer version when your app is older than the cask, and leaves a newer app as it is. Quit Diffgrove before `brew upgrade`, so that the app is not replaced while it runs. The cask can follow a new release some hours later.

## Uninstall

Quit Diffgrove first. If you connected Claude Code or Codex in **Settings**, choose **Disconnect** there before you uninstall, so that they are not left with a server that is gone.

```sh
brew uninstall --cask diffgrove
```

This keeps your settings, comments and review state: install again and they are there.

`--zap` removes them too. **It takes the comments you have not sent yet, the state of your reviews and what ⌘Z in the app needs to take back its steps.**

```sh
brew uninstall --zap --cask diffgrove
```

It moves to the Trash the data folder `~/.diffgrove` and the caches and settings files macOS keeps for the app. It does not touch your repositories or their worktrees, and the app's items in the Keychain stay. If you chose a folder for new worktrees inside `~/.diffgrove`, move those worktrees out first.

## Linux

This tap does not install the Linux beta. Get the AppImage for Ubuntu 24.04 on ARM64 from [diffgrove.dev/download](https://diffgrove.dev/download).

## Help

[Documentation](https://diffgrove.dev/docs) · [Report a bug](https://github.com/diffgrove/diffgrove/issues/new/choose) · [Support](https://github.com/diffgrove/diffgrove/blob/main/SUPPORT.md) · [Privacy](https://diffgrove.dev/privacy)

How this cask is kept up to date: [docs/maintaining.md](docs/maintaining.md).
