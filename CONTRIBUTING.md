# Contributing

[Português](CONTRIBUTING.pt.md)

Issues and pull requests are welcome in English or Portuguese. The issue forms and the comments in the code are in Portuguese, but you can write in either language.

## Reporting a problem

Open an [issue](https://github.com/cebpereira/browmove/issues/new/choose) with the versions of Browmove (`browmove --version`) and of the browsers, what you did and what happened. **Do not paste your history, bookmarks or passwords**, and hide personal data in screenshots.

## Setting up

1. Install the dependencies:

   | Distribution | Command |
   |---|---|
   | Arch | `sudo pacman -S --needed make gettext python-gobject python-cairo gtk4 libadwaita` |
   | Debian, Ubuntu | `sudo apt install make gettext python3-gi python3-gi-cairo gir1.2-gtk-4.0 gir1.2-adw-1` |
   | Fedora | `sudo dnf install make gettext python3-gobject python3-cairo gtk4 libadwaita gobject-introspection` |

2. Clone the repository and turn on the commit check:

       git clone https://github.com/cebpereira/browmove.git
       cd browmove
       make hooks

| Command | What it does |
|---|---|
| `make run` | Runs from the source code |
| `make test` | Runs the tests. The interface tests need a graphical session and are skipped without one |
| `make install` | Installs only for you, in `~/.local`. `make uninstall` removes it |
| `make po` | Takes new texts from the code to the translation files |

### Do not test on your own profiles

Create throwaway profiles in another folder and point Browmove to it:

    mkdir -p ~/browmove-lab
    chromium --user-data-dir="$HOME/browmove-lab/chromium"
    vivaldi --user-data-dir="$HOME/browmove-lab/vivaldi"
    BROWMOVE_CONFIG_HOME=~/browmove-lab BROWMOVE_BACKUP_HOME=~/browmove-lab/backups make run

The folder names must be `vivaldi`, `chromium`, `google-chrome` or `BraveSoftware/Brave-Browser`.

## Where things are

| Path | What it holds |
|---|---|
| `browmove/browsers.py` | Finds browsers and profiles, and tells if they are open |
| `browmove/chromium.py` | Reads and writes bookmarks and history |
| `browmove/session.py` | One move between two profiles, without interface |
| `browmove/backups.py`, `browmove/restore.py` | Backups and how they are restored |
| `browmove/avatar.py` | Profile pictures |
| `browmove/ui/` | The screens |
| `po/` | Translations |
| `packaging/`, `scripts/`, `.github/workflows/` | Packages and releases |

## Rules that protect people's data

- The source is never written to.
- The destination is copied before any change, and the files are replaced only after everything is ready.
- Nothing is written while the browser is open.
- A format we have not tested is refused, not guessed.
- Changes to what is written need a test.

## Sending a change

1. Start from an issue. For anything larger than a small fix, agree on it there first.
2. Create the branch from `develop`: `feature/<issue>-<slug>`, `fix/<issue>-<slug>` or `chore/<issue>-<slug>`, such as `fix/12-empty-folder-names`.
3. Commit in English, following [Conventional Commits](https://www.conventionalcommits.org): `type(scope): subject`, in lowercase, up to 80 characters after the type and without a final period. For example: `fix(chromium): keep empty folder names`.
   - Types: `feat`, `fix`, `refactor`, `perf`, `test`, `docs`, `build`, `ci`, `chore`.
   - The type decides the next version, so use `feat` and `fix` with care.
4. Run `make test`.
5. Open the pull request **into `develop`**, with a title in the same format and `Closes #<issue>` in the first line.

Releases are published from `main` automatically. The details are in [docs/releases.md](docs/releases.md), in Portuguese.

## Translating

Texts in the code are in English, inside `tr()` or `ntr()`. A test fails if a text is left out of the translations.

To add a language, such as Spanish:

1. Copy `po/pt.po` to `po/es.po`, change `Language` and `Plural-Forms` at the top, and translate each `msgstr`.
2. Add `Comment[es]` and `Keywords[es]` to `data/io.github.cebpereira.Browmove.desktop.in`.
3. Run `make test`, and look at the screens with `LANGUAGE=es make run`.

## License

By contributing, you agree that your contribution is licensed under GPL-3.0-or-later, like the rest of the project.
