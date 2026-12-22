"""Foto de perfil. Na linha de comando: python3 -m browmove.avatar"""
import argparse
import json
import os
import shutil
import struct
import subprocess
import sys
from datetime import datetime
from pathlib import Path

from .browsers import list_browsers, resolve, running

GOOGLE = "Google Profile Picture.png"  # nome que o Chromium espera
VIVALDI = "browmove-avatar.png"           # o Vivaldi aceita qualquer caminho


def check_png(data):
    if len(data) > 4_000_000 or data[:8] != b"\x89PNG\r\n\x1a\n" or data[12:16] != b"IHDR":
        raise ValueError("A foto precisa ser um PNG de até 4 MB.")
    width, height = struct.unpack(">II", data[16:24])
    if width != height or not 16 <= width <= 1024:
        raise ValueError("A foto precisa ser quadrada, de 16 a 1024 pixels.")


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


def set_avatar(profile_id, png=None):
    """Grava a foto (bytes PNG) ou, sem ela, volta ao ícone do navegador. Devolve o backup."""
    browser, root, profile = resolve(profile_id)

    def must_be_closed():
        if running(root):
            raise ValueError(f"Feche o {browser['label']} e tente de novo. Nada foi alterado.")
    must_be_closed()
    if png is not None:
        check_png(png)
    state, vivaldi = _state(root), browser["key"] == "vivaldi"
    if not vivaldi and managed(state, profile):
        raise ValueError("Este perfil usa uma conta Google, que controla a foto.")
    picture = profile / (VIVALDI if vivaldi else GOOGLE)

    if vivaldi:
        images = [i for i in _vivaldi_images(state) if i.get("profile_path") != str(profile)]
        if png is not None:
            images.append({"profile_path": str(profile), "image_path": str(picture)})
        state.setdefault("vivaldi", {})["profile_image_path"] = images
    else:
        entry = state["profile"]["info_cache"].setdefault(profile.name, {})
        if png is not None:
            entry.update(use_gaia_picture=True, gaia_picture_file_name=GOOGLE, is_using_default_avatar=False)
        else:
            entry.update(use_gaia_picture=False, gaia_picture_file_name="")

    base = Path(os.environ.get("BROWMOVE_BACKUP_HOME") or Path.home() / ".local/share/browmove/backups")
    saved = base / f"{datetime.now():%Y-%m-%d_%H-%M-%S-%f}_{browser['key']}_foto_{profile.name.replace(' ', '-')}"
    saved.mkdir(parents=True, mode=0o700)
    for path in (root / "Local State", picture):
        if path.exists():
            shutil.copy2(path, saved / path.name)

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
    parser = argparse.ArgumentParser(prog="browmove.avatar", description="Define a foto de um perfil.")
    parser.add_argument("perfil", nargs="?", help='por exemplo "brave:Profile 1"; sem nada, lista os perfis')
    parser.add_argument("imagem", nargs="?", help="PNG, JPG, WebP...")
    parser.add_argument("--remover", action="store_true", help="volta ao ícone do navegador")
    args = parser.parse_args()
    if not args.perfil:
        for browser in list_browsers():
            for profile in browser["profiles"]:
                print(f'"{profile["id"]}"  {profile["name"]}')
        return
    if bool(args.imagem) == args.remover:
        parser.error("informe uma imagem ou --remover")
    try:
        set_avatar(args.perfil, convert(args.imagem) if args.imagem else None)
    except (ValueError, OSError, subprocess.CalledProcessError) as error:
        sys.exit(f"Erro: {error}")
    print("Pronto. Abra o navegador para ver.")


if __name__ == "__main__":
    main()
