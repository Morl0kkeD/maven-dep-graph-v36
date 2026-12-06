"""Тесты визуализатора."""

from depgraph.visualizer import to_plantuml


def test_to_plantuml() -> None:
    """Тест генерации PlantUML-кода."""
    graph = {"A": ["B", "C"], "B": ["D"], "C": ["D"], "D": []}
    uml = to_plantuml(graph)
    assert "@startuml" in uml
    assert "@enduml" in uml
    assert "A --> B" in uml
    assert "A --> C" in uml
    assert "B --> D" in uml


def test_aliases():
    """Разные версии и похожие имена получают разные псевдонимы."""
    graph = {"g:a-b:1": ["g:a_b:1", "g:a-b:2"],
             "g:a_b:1": [], "g:a-b:2": []}
    uml = to_plantuml(graph)
    assert 'node "g:a-b:1" as n0' in uml
    assert "n0 --> n1" in uml
    assert "n0 --> n2" in uml
