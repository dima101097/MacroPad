# -*- coding: utf-8 -*-
"""Перевірка нової версії на GitHub (заготовка для майбутніх оновлень).

Коли з'явиться репозиторій — впишіть його у GITHUB_REPO у форматі
«користувач/репозиторій», і перевірка почне працювати без інших змін.
"""

import json
import re
import urllib.error
import urllib.request

from . import __version__
from .debuglog import logger

GITHUB_REPO = "dima101097/MacroPad"
GITHUB_URL = "https://github.com"
RELEASES_URL_TMPL = "https://github.com/{repo}/releases"
API_TMPL = "https://api.github.com/repos/{repo}/releases/latest"
TIMEOUT = 6


def is_configured() -> bool:
    return bool(GITHUB_REPO)


def repo_url() -> str:
    return (f"{GITHUB_URL}/{GITHUB_REPO}" if GITHUB_REPO else GITHUB_URL)


def releases_url() -> str:
    return (RELEASES_URL_TMPL.format(repo=GITHUB_REPO) if GITHUB_REPO
            else GITHUB_URL)


def _parse(version: str):
    """«v0.8.1» -> (0, 8, 1) для порівняння."""
    nums = re.findall(r"\d+", version or "")
    return tuple(int(n) for n in nums) or (0,)


def is_newer(remote: str, local: str = __version__) -> bool:
    r, l = _parse(remote), _parse(local)
    r += (0,) * (len(l) - len(r))
    l += (0,) * (len(r) - len(l))
    return r > l


def check_latest():
    """Повертає (статус, версія, url, опис).

    Статуси: not_configured | up_to_date | update | error
    """
    if not is_configured():
        return ("not_configured", __version__, GITHUB_URL,
                "Репозиторій ще не вказано — перевірка стане доступною "
                "після публікації проєкту на GitHub.")
    url = API_TMPL.format(repo=GITHUB_REPO)
    req = urllib.request.Request(
        url, headers={"Accept": "application/vnd.github+json",
                      "User-Agent": f"MacroPad/{__version__}"})
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        if e.code == 404:      # репозиторій є, але релізів ще не публікували
            return ("no_releases", __version__, releases_url(),
                    "Релізів ще не опубліковано — у вас найновіша версія.")
        logger.warning("Перевірка оновлень не вдалася: %s", e)
        return ("error", __version__, releases_url(),
                f"Не вдалося перевірити оновлення: {e}")
    except (urllib.error.URLError, OSError, ValueError) as e:
        logger.warning("Перевірка оновлень не вдалася: %s", e)
        return ("error", __version__, releases_url(),
                f"Не вдалося перевірити оновлення: {e}")

    tag = (data.get("tag_name") or data.get("name") or "").strip()
    page = data.get("html_url") or releases_url()
    notes = (data.get("body") or "").strip()
    if tag and is_newer(tag):
        return ("update", tag, page, notes)
    return ("up_to_date", tag or __version__, page, notes)
