"""Самостоятельный разбор XML Maven стандартными средствами Python."""

import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field

PROPERTY = re.compile(r"\$\{([^}]+)\}")
MAX_EXPANSIONS = 30


@dataclass
class Dependency:
    """Координаты и параметры зависимости из POM."""

    group: str
    artifact: str
    version: str = ""
    scope: str = ""
    optional: bool = False
    dep_type: str = "jar"
    classifier: str = ""

    @property
    def key(self):
        """Ключ Maven: groupId, artifactId, type, classifier."""
        return self.group, self.artifact, self.dep_type, self.classifier

    @property
    def coordinate(self):
        """Полные координаты вершины графа."""
        return f"{self.group}:{self.artifact}:{self.version}"


@dataclass
class PomModel:
    """Упрощенная модель POM: свойства, версии и зависимости."""

    properties: dict = field(default_factory=dict)
    managed: dict = field(default_factory=dict)
    dependencies: dict = field(default_factory=dict)


def parse_xml(pom_xml):
    """Разобрать XML и убрать пространство имен Maven."""
    try:
        root = ET.fromstring(pom_xml)
    except ET.ParseError as exc:
        raise ValueError("Некорректный XML в POM-файле") from exc
    for element in root.iter():
        element.tag = element.tag.rsplit("}", 1)[-1]
    if root.tag != "project":
        raise ValueError("Ожидался элемент project")
    return root


def text(node, name):
    """Прочитать текст элемента, по умолчанию пустую строку."""
    return (node.findtext(name) or "").strip()


def expand(value, properties):
    """Подставить свойства с ограничением числа итераций."""
    for _ in range(MAX_EXPANSIONS):
        result = PROPERTY.sub(
            lambda m: properties.get(m[1], m[0]), value
        )
        if result == value:
            return result
        value = result
    raise ValueError(f"Цикл при подстановке свойства: {value}")


def read_dependency(node, properties):
    """Прочитать одну запись dependency."""
    values = [expand(text(node, key), properties) for key in (
        "groupId", "artifactId", "version", "scope", "optional",
        "type", "classifier"
    )]
    group, artifact, version, scope, optional, dep_type, classifier = values
    if not group or not artifact:
        raise ValueError("В dependency отсутствует groupId или artifactId")
    return Dependency(group, artifact, version, scope, optional == "true",
                      dep_type or "jar", classifier)


def parse_dependencies(pom_xml):
    """Извлечь прямые зависимости из отдельного POM для этапа 2."""
    root = parse_xml(pom_xml)
    properties = {p.tag: p.text or "" for p in root.findall("properties/*")}
    deps = [read_dependency(d, properties)
            for d in root.findall("dependencies/dependency")]
    return [(d.group, d.artifact, d.version) for d in deps]


def project_properties(root, parent, coordinate):
    """Собрать свойства проекта и стандартные переменные Maven."""
    props = dict(parent.properties)
    props.update({p.tag: p.text or "" for p in root.findall("properties/*")})
    group, artifact, version = coordinate.split(":")
    for prefix in ("project.", "pom."):
        props.update({prefix + "groupId": group,
                      prefix + "artifactId": artifact,
                      prefix + "version": version})
    return props


def build_model(root, parent, coordinate):
    """Унаследовать свойства, управляемые и прямые зависимости."""
    props = project_properties(root, parent, coordinate)
    managed = dict(parent.managed)
    deps = dict(parent.dependencies)
    for node in root.findall("dependencyManagement/dependencies/dependency"):
        dep = read_dependency(node, props)
        managed[dep.key] = dep
    for node in root.findall("dependencies/dependency"):
        dep = read_dependency(node, props)
        deps[dep.key] = dep
    return PomModel(props, managed, deps)


def effective_dependency(dep, model):
    """Применить управляемую версию и область видимости."""
    managed = model.managed.get(dep.key, Dependency(dep.group, dep.artifact))
    return Dependency(
        dep.group, dep.artifact,
        expand(dep.version or managed.version, model.properties),
        expand(dep.scope or managed.scope or "compile", model.properties),
        dep.optional, dep.dep_type, dep.classifier,
    )
