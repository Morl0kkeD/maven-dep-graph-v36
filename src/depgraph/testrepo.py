"""Чтение тестового графа из файла."""

import re

LINE_RE = re.compile(r"([A-Z]+):(.*)")


def load_test_graph(path: str) -> dict[str, list[str]]:
    """Прочитать строки A: B, C; проверить имена и повторы."""
    graph = {}
    with open(path, "r", encoding="utf-8-sig") as file:
        for line in file:
            line = line.strip()
            if not line:
                continue
            match = LINE_RE.fullmatch(line)
            if not match:
                raise ValueError(f"Некорректная строка: {line}")
            node, raw = match.groups()
            deps = [d.strip() for d in raw.split(",")] if raw.strip() else []
            if node in graph or any(not re.fullmatch(r"[A-Z]+", d)
                                    for d in deps):
                raise ValueError(f"Некорректная строка: {line}")
            graph[node] = deps
    for dep in [d for deps in graph.values() for d in deps]:
        graph.setdefault(dep, [])
    return graph
