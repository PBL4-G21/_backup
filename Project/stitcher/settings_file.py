"""!
@file settings_file.py
@brief Changes single values in a settings file, keeping the rest and a backup.
"""
import json
import os
import shutil
import tempfile


def update_settings(path, changes):
    """!
    @brief Write new values into a settings JSON file.

    The old file is kept as <path>.bak; the new file is written to a temporary file first
    and then renamed, so a crash never leaves a half-written file.

    @param[in] path    Settings file.
    @param[in] changes Dict of key paths to values, e.g. {("keystone", "left"): [[0, 0], ...]}.
                       A plain string key changes a top-level value.
    """
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)
    for key, value in changes.items():
        keys = (key,) if isinstance(key, str) else tuple(key)
        node = data
        for k in keys[:-1]:
            if not isinstance(node.get(k), dict):
                node[k] = {}
            node = node[k]
        node[keys[-1]] = value
    shutil.copy2(path, str(path) + ".bak")
    folder = os.path.dirname(os.path.abspath(path))
    fd, tmp = tempfile.mkstemp(dir=folder, prefix=".settings-", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)
            f.write("\n")
        os.replace(tmp, path)
    except BaseException:
        if os.path.exists(tmp):
            os.remove(tmp)
        raise
