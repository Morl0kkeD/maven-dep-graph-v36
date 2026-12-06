"""Модуль для построения графа зависимостей (BFS)."""

from collections import deque
from typing import Callable

MAVEN_SEPARATOR_COUNT = 2


def package_name(coordinate: str) -> str:
    """Убрать версию из имени Maven для фильтрации."""
    if coordinate.count(":") == MAVEN_SEPARATOR_COUNT:
        return coordinate.rsplit(":", 1)[0]
    return coordinate


def build_graph(root: str, depth_limit: int, filter_sub: str,
                fetch_fn: Callable[[str], list[str]]) -> dict[str, list[str]]:
    """Построить граф BFS без рекурсии; корень имеет глубину 0."""
    graph = {}
    queue = deque([(root, 0)])
    visited = {root}
    while queue:
        node, depth = queue.popleft()
        deps = fetch_fn(node) if depth < depth_limit else []
        graph[node] = list(dict.fromkeys(
            d for d in deps if not filter_sub or
            filter_sub not in package_name(d)
        ))
        for dep in graph[node]:
            if dep not in visited:
                visited.add(dep)
                queue.append((dep, depth + 1))
    return graph
