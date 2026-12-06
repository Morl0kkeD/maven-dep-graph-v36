"""Проверки реальных правил POM без сети, с подменой загрузчика."""

import pytest
from depgraph.graph import build_graph
from depgraph.maven import MavenRepository
from depgraph.fetcher import build_pom_url

BASE = "https://example.org/maven"


def pom(body):
    """Обертка POM для тестового XML."""
    return ('<project xmlns="http://maven.apache.org/POM/4.0.0">'
            f"{body}</project>")


def dependency(artifact, version="", extra=""):
    """Сформировать одну зависимость."""
    return (f"<dependency><groupId>g</groupId><artifactId>{artifact}"
            f"</artifactId><version>{version}</version>{extra}</dependency>")


def dependencies(*items):
    """Сформировать список зависимостей."""
    return f"<dependencies>{''.join(items)}</dependencies>"


def fake_repo(models):
    """Подменить HTTP-ответы по точным URL."""
    urls = {build_pom_url(BASE, *key.split(":")): value
            for key, value in models.items()}

    def fetch(url):
        """Вернуть XML или имитировать отсутствующий POM."""
        if url not in urls:
            raise ValueError(f"POM не найден: {url}")
        return urls[url]
    return MavenRepository(BASE, fetch)


def test_transitive_versions():
    """Каждый узел использует собственную версию, не версию корня."""
    repo = fake_repo({
        "g:a:1": pom(dependencies(dependency("b", "2"))),
        "g:b:2": pom(dependencies(dependency("c", "3"))),
        "g:c:3": pom(""),
    })
    graph = build_graph("g:a:1", 3, "", repo.fetch_dependencies)
    assert graph == {"g:a:1": ["g:b:2"], "g:b:2": ["g:c:3"],
                     "g:c:3": []}


def test_parent_management():
    """Версия наследуется из dependencyManagement родителя."""
    parent = ("<parent><groupId>g</groupId><artifactId>p</artifactId>"
              "<version>1</version></parent>")
    managed = ("<properties><b.version>2</b.version></properties>"
               "<dependencyManagement>" + dependencies(
                   dependency("b", "${b.version}")) + "</dependencyManagement>")
    repo = fake_repo({"g:p:1": pom(managed),
                      "g:a:1": pom(parent + dependencies(dependency("b")))})
    assert repo.fetch_dependencies("g:a:1") == ["g:b:2"]


def test_scopes_and_optional():
    """Прямой список полный, граф включает compile/runtime."""
    repo = fake_repo({"g:a:1": pom(dependencies(
        dependency("b", "2"),
        dependency("c", "3", "<scope>runtime</scope>"),
        dependency("d", "4", "<scope>test</scope>"),
        dependency("e", "5", "<optional>true</optional>"),
    ))})
    assert len(repo.direct("g:a:1")) == 4
    assert repo.fetch_dependencies("g:a:1") == ["g:b:2", "g:c:3"]


def test_missing_pom():
    """Не скрывать ошибку скачивания транзитивного POM."""
    repo = fake_repo({"g:a:1": pom(dependencies(dependency("b", "2")))})
    with pytest.raises(ValueError, match="POM не найден"):
        build_graph("g:a:1", 3, "", repo.fetch_dependencies)


def test_filter_before_version():
    """Исключить пакет до проверки его версии."""
    repo = fake_repo({"g:a:1": pom(dependencies(dependency("skip")))})
    assert repo.fetch_dependencies("g:a:1", "skip") == []
    with pytest.raises(ValueError, match="Не разрешена зависимость"):
        repo.fetch_dependencies("g:a:1")


def test_jar_and_test_jar_do_not_overwrite():
    """Обычная зависимость не теряется при наличии test-jar."""
    parent = ("<parent><groupId>g</groupId><artifactId>p</artifactId>"
              "<version>1</version></parent>")
    managed = ("<dependencyManagement>" + dependencies(
        dependency("b", "2")) + "</dependencyManagement>")
    test_jar = dependency("b", "2", "<type>test-jar</type>"
                          "<scope>test</scope>")
    repo = fake_repo({
        "g:p:1": pom(managed),
        "g:a:1": pom(parent + dependencies(dependency("b"), test_jar)),
        "g:b:2": pom(""),
    })
    assert len(repo.direct("g:a:1")) == 2
    assert repo.fetch_dependencies("g:a:1") == ["g:b:2"]
    assert build_graph("g:a:1", 3, "", repo.fetch_dependencies) == {
        "g:a:1": ["g:b:2"], "g:b:2": []}
