"""Foto de perfil. Na linha de comando: python3 -m browmove.avatar"""
import argparse
import json
import os
import struct
import subprocess
import sys
from pathlib import Path

from . import backups
from .browsers import list_browsers, resolve, running
from .i18n import tr

GOOGLE = "Google Profile Picture.png"  # nome que o Chromium espera
VIVALDI = "browmove-avatar.png"           # o Vivaldi aceita qualquer caminho
SETTINGS = ("use_gaia_picture", "gaia_picture_file_name", "is_using_default_avatar")


def check_png(data):
    if len(data) > 4_000_000 or data[:8] != b"\x89PNG\r\n\x1a\n" or data[12:16] != b"IHDR":
        raise ValueError(tr("The picture must be a PNG of up to 4 MB."))
    width, height = struct.unpack(">II", data[16:24])
    if width != height or not 16 <= width <= 1024:
        raise ValueError(tr("The picture must be square, from 16 to 1024 pixels."))


def _state(root):
    return json.loads((root / "Local State").read_text(encoding="utf-8"))


def _entry(state, profile):
    return state.get("profile", {}).get("info_cache", {}).get(profile.name, {})


def _vivaldi_images(state):
    images = state.get("vivaldi", {}).get("profile_image_path")
    return images if isinstance(images, list) else []


def managed(state, profile):
    """Com conta Google conectada, é ela quem controla a foto."""
    return bool(_entry(state, profile).get("gaia_id"))


def current(key, state, profile):
    """Caminho da foto própria em uso, ou None se o perfil usa um ícone do navegador."""
    if key == "vivaldi":
        for item in _vivaldi_images(state):
            if item.get("profile_path") == str(profile):
                path = Path(item.get("image_path", ""))
                return path if path.is_file() else None
        return None
    path = profile / GOOGLE
    return path if _entry(state, profile).get("use_gaia_picture") and path.is_file() else None


def _settings(key, state, profile):
    """O que o navegador guarda sobre a foto: o caminho, no Vivaldi, ou as chaves do perfil."""
    if key == "vivaldi":
        return next((i.get("image_path") for i in _vivaldi_images(state) if i.get("profile_path") == str(profile)), None)
    return {k: v for k, v in _entry(state, profile).items() if k in SETTINGS}


def _apply(key, state, profile, settings):
    if key == "vivaldi":
        images = [i for i in _vivaldi_images(state) if i.get("profile_path") != str(profile)]
        if settings:
            images.append({"profile_path": str(profile), "image_path": settings})
        state.setdefault("vivaldi", {})["profile_image_path"] = images
        return
    entry = state["profile"]["info_cache"].setdefault(profile.name, {})
    for name in SETTINGS:
        entry.pop(name, None)
    entry.update(settings or {})


def _write(profile_id, reason, png, choose):
    """Troca a foto e os ajustes dela. `choose(settings, picture)` recebe os atuais e devolve os novos."""
    browser, root, profile = resolve(profile_id)
    key = browser["key"]

    def must_be_closed():
        if running(root):
            raise ValueError(tr("Close {browser} and try again. Nothing was changed.").format(browser=browser['label']))
    must_be_closed()
    state = _state(root)
    if key != "vivaldi" and managed(state, profile):
        raise ValueError(tr("This profile uses a Google account, which controls the picture."))
    picture = profile / (VIVALDI if key == "vivaldi" else GOOGLE)
    settings = _settings(key, state, profile)
    saved = backups.create(browser, profile_id, reason, "picture", [root / "Local State", picture], settings)
    _apply(key, state, profile, choose(settings, picture))

    temps = [(root / "Local State.browmove", root / "Local State", json.dumps(state, ensure_ascii=False).encode())]
    if png is not None:
        temps.insert(0, (profile / "avatar.browmove", picture, png))
    try:
        for temp, _, data in temps:
            temp.write_bytes(data)
            temp.chmod(0o600)
        must_be_closed()
        for temp, target, _ in temps:
            os.replace(temp, target)
    finally:
        for temp, _, _ in temps:
            temp.unlink(missing_ok=True)
    if png is None:
        picture.unlink(missing_ok=True)
    return saved


def set_avatar(profile_id, png=None):
    """Grava a foto (bytes PNG) ou, sem ela, volta ao ícone do navegador. Devolve o backup."""
    if png is not None:
        check_png(png)

    def choose(settings, picture):
        if picture.name == VIVALDI:
            return str(picture) if png is not None else None
        if png is not None:
            return {**settings, "use_gaia_picture": True, "gaia_picture_file_name": GOOGLE, "is_using_default_avatar": False}
        return {**settings, "use_gaia_picture": False, "gaia_picture_file_name": ""}
    return _write(profile_id, "picture", png, choose)


def restore(backup):
    """Volta a foto de um backup. O resto do Local State fica como está."""
    name = VIVALDI if backup.profile.startswith("vivaldi:") else GOOGLE
    png = (backup.folder / name).read_bytes() if name in backup.files else None
    return _write(backup.profile, "restore", png, lambda *_: backup.picture)


def overview():
    """Navegadores e perfis, com o caminho da foto própria de cada um."""
    found = []
    for browser in list_browsers():
        _, root, _ = resolve(browser["profiles"][0]["id"])
        try:
            state = _state(root)
        except (OSError, ValueError):
            state = {}
        found.append({**browser, "profiles": [
            {**p, "picture": current(browser["key"], state, root / p["dir"]),
             "managed": browser["key"] != "vivaldi" and managed(state, root / p["dir"])}
            for p in browser["profiles"]]})
    return found


def convert(image):
    """Corta no centro, em quadrado; [0] pega só o primeiro quadro de um GIF."""
    return subprocess.run(
        ["magick", f"{Path(image).resolve(strict=True)}[0]", "-auto-orient", "-resize", "256x256^",
         "-gravity", "center", "-extent", "256x256", "-strip", "PNG32:-"], check=True, stdout=subprocess.PIPE).stdout


def main():
    parser = argparse.ArgumentParser(prog="browmove.avatar", description=tr("Sets the picture of a profile."))
    parser.add_argument("profile", nargs="?", help=tr("such as brave:Default; leave it out to list the profiles"))
    parser.add_argument("image", nargs="?", help="PNG, JPG, WebP...")
    parser.add_argument("--remove", action="store_true", help=tr("go back to the browser icon"))
    args = parser.parse_args()
    if not args.profile:
        for browser in list_browsers():
            for profile in browser["profiles"]:
                print(f'"{profile["id"]}"  {profile["name"]}')
        return
    if bool(args.image) == args.remove:
        parser.error(tr("give an image or --remove"))
    try:
        set_avatar(args.profile, convert(args.image) if args.image else None)
    except (ValueError, OSError, subprocess.CalledProcessError) as error:
        sys.exit(tr("Error: {error}").format(error=error))
    print(tr("Done. Open the browser to see it."))


if __name__ == "__main__":
    main()
