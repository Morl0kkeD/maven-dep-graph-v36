"""Валидаторы параметров командной строки."""

import re
from pathlib import Path
from urllib.parse import urlsplit

MODES = ("url", "file")
NAME = r"[A-Za-z0-9_][A-Za-z0-9_.-]*"
MIN_DEPTH = 1


def validate_package_name(value: str, mode: str = "url") -> str:
    """Проверить координаты Maven или имя тестовой вершины."""
    pattern = rf"{NAME}:{NAME}" if mode == "url" else r"[A-Z]+"
    if not re.fullmatch(pattern, value):
        raise ValueError(f"Некорректное имя пакета: {value!r}")
    return value


def validate_repo_url(value: str, mode: str) -> str:
    """Проверить URL или существующий файл."""
    if mode == "file":
        if not Path(value).is_file():
            raise ValueError(f"Файл репозитория не найден: {value!r}")
        return value
    parsed = urlsplit(value)
    if (parsed.scheme not in ("http", "https") or not parsed.hostname
            or parsed.query or parsed.fragment or parsed.username
            or any(c.isspace() for c in value)):
        raise ValueError(f"Некорректный URL: {value!r}")
    _ = parsed.port
    return value


def validate_mode(value: str) -> str:
    """Проверить режим работы."""
    if value not in MODES:
        raise ValueError(f"Режим должен быть одним из {MODES}")
    return value


def validate_version(value: str) -> str:
    """Принять конкретную версию Maven, без диапазонов."""
    if not re.fullmatch(NAME, value) or value in ("LATEST", "RELEASE"):
        raise ValueError(f"Некорректная версия: {value!r}")
    return value


def validate_max_depth(value: str) -> int:
    """Проверить максимальную глубину анализа."""
    depth = int(value)
    if depth < MIN_DEPTH:
        raise ValueError("Глубина должна быть >= 1")
    return depth


def validate_filter(value: str) -> str:
    """Пустой фильтр допустим; управляющие символы запрещены."""
    if any(not c.isprintable() for c in value):
        raise ValueError("Фильтр содержит управляющие символы")
    return value
