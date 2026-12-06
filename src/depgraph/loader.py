"""Порядок загрузки зависимостей: алгоритм Кана."""

from collections import deque


def load_order(graph: dict[str, list[str]]) -> list[str]:
    """Вернуть зависимости раньше зависимых узлов; выявить цикл."""
    in_degree = {node: 0 for node in graph}
    for deps in graph.values():
        for dep in deps:
            in_degree[dep] += 1
    queue = deque(node for node in graph if in_degree[node] == 0)
    order = []
    while queue:
        node = queue.popleft()
        order.append(node)
        for dep in graph[node]:
            in_degree[dep] -= 1
            if in_degree[dep] == 0:
                queue.append(dep)
    if len(order) != len(graph):
        raise ValueError("Цикл: порядок загрузки определить невозможно")
    return order[::-1]
