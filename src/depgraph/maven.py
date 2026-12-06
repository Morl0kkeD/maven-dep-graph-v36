"""Получение POM по URL и разрешение конкретных версий."""

from .fetcher import build_pom_url, fetch_pom
from .parser import (PomModel, build_model, effective_dependency, expand,
                     parse_xml, text)
from .validators import validate_package_name, validate_version

SCOPES = ("compile", "runtime")


def parent_coordinate(root):
    """Получить координаты родительского POM, если он указан."""
    parent = root.find("parent")
    if parent is None:
        return None
    props = {p.tag: p.text or "" for p in root.findall("properties/*")}
    fields = [expand(text(parent, key), props)
              for key in ("groupId", "artifactId", "version")]
    return ":".join(fields)


class MavenRepository:
    """Кэш моделей POM; не использует Maven для получения зависимостей."""

    def __init__(self, repo_url, fetch=fetch_pom):
        """Сохранить URL и функцию загрузки XML."""
        self.repo_url = repo_url
        self.fetch = fetch
        self.cache = {}

    def model(self, coordinate):
        """Получить модель с учетом цепочки родителей без рекурсии."""
        pending = []
        seen = set()
        current = coordinate
        while current and current not in self.cache:
            if current in seen:
                raise ValueError(f"Цикл родительских POM: {current}")
            seen.add(current)
            root = self.read_pom(current)
            pending.append((current, root))
            current = parent_coordinate(root)
        parent = self.cache.get(current, PomModel())
        for name, root in reversed(pending):
            parent = build_model(root, parent, name)
            self.cache[name] = parent
        return self.cache[coordinate]

    def read_pom(self, coordinate):
        """Скачать XML по полным координатам пакета."""
        group, artifact, version = coordinate.split(":")
        validate_package_name(f"{group}:{artifact}")
        validate_version(version)
        url = build_pom_url(self.repo_url, group, artifact, version)
        return parse_xml(self.fetch(url))

    def direct(self, coordinate):
        """Вернуть все прямые зависимости, включая test/provided."""
        model = self.model(coordinate)
        return [effective_dependency(d, model)
                for d in model.dependencies.values()]

    def fetch_dependencies(self, coordinate, filter_sub=""):
        """Получить compile/runtime зависимости с известными версиями."""
        result = []
        for dep in self.direct(coordinate):
            if dep.optional or dep.scope not in SCOPES:
                continue
            if filter_sub and filter_sub in f"{dep.group}:{dep.artifact}":
                continue
            try:
                validate_package_name(f"{dep.group}:{dep.artifact}")
                validate_version(dep.version)
            except ValueError as exc:
                raise ValueError(
                    f"Не разрешена зависимость: {dep.coordinate}"
                ) from exc
            result.append(dep.coordinate)
        return result
