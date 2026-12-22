"""Volta um perfil ao que era em um backup."""
import os
import shutil

from . import avatar, backups, browsers, chromium
from .chromium import MigrationError
from .i18n import tr


def restore(backup):
    """Restaura e devolve a pasta com a cópia do que havia antes."""
    if any(name != os.path.basename(name) or not (backup.folder / name).is_file() for name in backup.files):
        raise MigrationError(tr("This backup is incomplete. Nothing was changed."))
    if backup.content == "picture":
        return avatar.restore(backup)
    return _restore_data(backup)


def _restore_data(backup):
    browser, root, profile = browsers.resolve(backup.profile)

    def must_be_closed():
        if browsers.running(root):
            raise MigrationError(tr("Close {browser} and try again. Nothing was changed.").format(browser=browser['label']))

    must_be_closed()
    paths = [profile / name for name in backups.DATA_FILES]
    saved = backups.create(browser, backup.profile, "restore", "data", paths)
    chromium.discard(profile)
    try:
        temps = {}
        for name in backups.DATA_FILES:
            if name in backup.files:
                temps[name] = profile / f"{name}.browmove"
                shutil.copy2(backup.folder / name, temps[name])
        must_be_closed()
        # Os diários do banco atual não podem sobrar ao lado do banco restaurado.
        for name in (*backups.DATA_FILES, "History-shm"):
            if name not in temps:
                (profile / name).unlink(missing_ok=True)
        for name, temp in temps.items():
            os.replace(temp, profile / name)
    finally:
        chromium.discard(profile)
    return saved
