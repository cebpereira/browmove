# Browmove

<img src="data/io.github.cebpereira.Browmove.svg" width="160" align="right" alt="Bro, a hermit crab whose shell is a browser window">

[Português](README.pt.md)

Move bookmarks and history between Vivaldi, Brave, Chrome and Chromium profiles, in any direction. You see what will go, choose item by item, and can undo it later. Browmove also sets profile pictures.

It is a native Linux application, made with GTK 4 and libadwaita. Everything happens on your computer: it does not use the network.

![Choosing the source and the destination profile](docs/images/home.en.png)

![Choosing the history that goes, site by site](docs/images/choose.en.png)

## Install

| Distribution | How |
|---|---|
| Arch | Download the `.pkg.tar.zst` from the [latest release](https://github.com/cebpereira/browmove/releases/latest) and run `sudo pacman -U ./browmove-*.pkg.tar.zst` |
| Debian 13, Ubuntu 25.04 or newer | Download the `.deb` from the [latest release](https://github.com/cebpereira/browmove/releases/latest) and run `sudo apt install ./browmove_*_all.deb` |
| Fedora 42 or newer | Download the `.rpm` from the [latest release](https://github.com/cebpereira/browmove/releases/latest) and run `sudo dnf install ./browmove-*.noarch.rpm` |

To update, download and install the new version the same way. Browmove is not in the AUR yet, because the AUR is not accepting new accounts for now.

Browmove needs libadwaita 1.7 or newer, so it does not run on Ubuntu 24.04. To install from the source code, see [CONTRIBUTING.md](CONTRIBUTING.md).

## What is moved

| Data | Moved? |
|---|---|
| Bookmarks and folders | Yes |
| History, with the date of each visit | Yes. Brave, Chrome and Chromium delete visits older than 90 days by themselves |
| Passwords | No. Browmove shows how to export and import them with the browsers' own CSV file |
| Cookies, open tabs, extensions, settings, notes and workspaces | No |

Moving the same profile again does not duplicate items.

## Your data

- **The source is only read.** It can stay open during the move.
- **The destination is copied before each change.** The browser must be closed, and must have been opened at least once.
- **To undo**, open **Menu → Backups** and click **Restore**. What you added to the profile after the backup leaves it, but is kept in a new backup.
- **An unknown format is refused.** If a browser update changes its files, Browmove changes nothing and tells you.
- The backups are in `~/.local/share/browmove/backups` and are never deleted automatically. They hold your bookmarks and history, so delete the ones you no longer need.

Browmove writes to the browsers' internal files and is not affiliated with any of them. For data you cannot lose, keep your own backup too.

## Profile pictures

In the **Profile pictures** tab, use letters on a color or an image. The browser must be closed.

- **Vivaldi:** uses the browser's own custom picture option.
- **Brave, Chrome and Chromium:** use the internal field of the Google account picture, which an update may change. Profiles signed in to a Google account are left out.

## Language

Browmove follows the system language: Portuguese or English. To choose one: `LANGUAGE=pt_BR browmove`.

## Who is the crab?

That is Bro. Hermit crabs change shells as they grow and carry on with their lives. Bro does it with browsers.

## Contributing

Bug reports, translations and code are welcome, in English or Portuguese. Start with [CONTRIBUTING.md](CONTRIBUTING.md).

## License

GPL-3.0-or-later. See [LICENSE](LICENSE).
