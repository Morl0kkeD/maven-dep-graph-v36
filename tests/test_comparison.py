"""Проверки разбора штатного формата Maven и отчета сравнения."""

from tools.compare import parse_tgf, observed_order, report


def test_parse_tgf():
    """Исключить искусственный проект и сохранить зависимости пакета."""
    tgf = ("1 demo:comparison:jar:1.0:\n2 g:a:jar:1:compile\n"
           "3 g:b:jar:2:runtime\n#\n1 2 compile\n2 3 runtime\n")
    assert parse_tgf(tgf, "g:a:1") == {"g:a:1": ["g:b:2"], "g:b:2": []}


def test_observed_order():
    """Отличить скачивание JAR от POM и постороннего плагина."""
    prefix = "Downloaded from central: https://repo.maven.apache.org/maven2/"
    log = "\n".join(prefix + item for item in (
        "g/a/1/a-1.pom", "g/b/2/b-2.jar", "g/a/1/a-1.jar"
    ))
    assert observed_order(log, ["g:a:1", "g:b:2"]) == ["g:b:2", "g:a:1"]


def test_report():
    """Отчет явно показывает разницу в ребрах и вершинах."""
    result = report({"A": ["B"], "B": []}, {"A": []}, ["A"])
    assert "('A', 'B')" in result
    assert "Только наши вершины:" in result
