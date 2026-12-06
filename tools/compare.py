"""Демонстрация этапов 4–5: реальное сравнение с Maven (отдельно от CLI)."""

import argparse
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

from src.depgraph.fetcher import build_pom_url
from src.depgraph.graph import build_graph
from src.depgraph.loader import load_order
from src.depgraph.maven import MavenRepository
from src.depgraph.visualizer import render_plantuml, open_image, to_plantuml
from src.depgraph.visualizer import save_plantuml

REPO = "https://repo.maven.apache.org/maven2"
PACKAGES = (
    "junit:junit:4.13.2",
    "org.apache.commons:commons-text:1.10.0",
    "org.slf4j:slf4j-simple:2.0.9",
)
DEPTH = 8
PLUGIN = "org.apache.maven.plugins:maven-dependency-plugin:3.8.1"


def write_demo_pom(folder, coordinate):
    """Создать POM проекта, зависящего от проверяемого пакета."""
    group, artifact, version = coordinate.split(":")
    pom = f"""<project xmlns="http://maven.apache.org/POM/4.0.0">
  <modelVersion>4.0.0</modelVersion>
  <groupId>demo</groupId><artifactId>comparison</artifactId>
  <version>1.0</version>
  <dependencies><dependency>
    <groupId>{group}</groupId><artifactId>{artifact}</artifactId>
    <version>{version}</version>
  </dependency></dependencies>
</project>
"""
    (folder / "pom.xml").write_text(pom, encoding="utf-8")


def run_maven(folder, local_repo, goal, *options):
    """Запустить Maven только для контрольного сравнения, записать лог."""
    mvn = shutil.which("mvn")
    if not mvn:
        raise ValueError("Maven не найден в PATH: проверь mvn -v")
    cmd = [mvn, "-B", "-Dstyle.color=never",
           f"-Dmaven.repo.local={local_repo}",
           f"{PLUGIN}:{goal}", *options]
    result = subprocess.run(cmd, cwd=folder, stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT, text=True,
                            encoding="utf-8", errors="replace")
    (folder / f"maven-{goal}.log").write_text(result.stdout, encoding="utf-8")
    if result.returncode:
        raise ValueError(f"Ошибка Maven, см. {folder / f'maven-{goal}.log'}")
    return result.stdout


def tgf_coordinate(label):
    """Преобразовать group:artifact:type[:classifier]:version:scope."""
    fields = label.rstrip(":").split(":")
    scopes = ("compile", "runtime", "test", "provided", "system", "import")
    version = fields[-2] if fields[-1] in scopes else fields[-1]
    return f"{fields[0]}:{fields[1]}:{version}"


def parse_tgf(text, root):
    """Разобрать штатный вывод Maven dependency:tree -DoutputType=tgf."""
    nodes = {}
    edges = []
    reading_edges = False
    for line in text.splitlines():
        if line.strip() == "#":
            reading_edges = True
            continue
        parts = line.split()
        if not parts:
            continue
        if reading_edges:
            edges.append(parts[:2])
        else:
            nodes[parts[0]] = parts[1]
    coordinates = {key: tgf_coordinate(label) for key, label in nodes.items()}
    graph = {name: [] for name in coordinates.values()}
    for src, dst in edges:
        graph[coordinates[src]].append(coordinates[dst])
    if root not in graph:
        raise ValueError(f"Maven не вывел ожидаемый пакет {root}")
    return build_graph(root, DEPTH, "", graph.__getitem__)


def observed_order(log, nodes):
    """Извлечь порядок завершения скачивания JAR из лога Maven."""
    paths = {build_pom_url(REPO, *n.split(":")).replace(".pom", ".jar"): n
             for n in nodes}
    order = []
    for line in log.splitlines():
        match = re.search(r"Downloaded from [^:]+: (https?://\S+\.jar)", line)
        if match and match[1] in paths and paths[match[1]] not in order:
            order.append(paths[match[1]])
    return order


def edges(graph):
    """Множество ориентированных ребер для сравнения."""
    return {(node, dep) for node, deps in graph.items() for dep in deps}


def difference(title, values):
    """Сформировать строки отчета для множества различий."""
    return [title, *(str(v) for v in sorted(values)),
            "(нет различий)" if not values else ""]


def report(ours, maven, observed):
    """Сравнить графы и наблюдаемый порядок скачивания."""
    order = load_order(ours)
    expected = [n for n in order if n in observed]
    lines = ["Порядок программы (зависимости раньше):", *order,
             "Порядок завершения скачивания JAR (Maven):", *observed,
             f"Наблюдалось {len(observed)} из {len(maven)} пакетов.",
             f"Совпадение порядка наблюдаемых: {expected == observed}"
             if observed else "Порядок не наблюдался; см. лог."]
    lines += difference("Только наши вершины:", set(ours) - set(maven))
    lines += difference("Только вершины Maven:", set(maven) - set(ours))
    lines += difference("Только наши ребра:", edges(ours) - edges(maven))
    lines += difference("Только ребра Maven:", edges(maven) - edges(ours))
    lines += ["Maven может менять граф из-за mediation, exclusions, BOM,",
              "profiles и областей видимости. Порядок скачивания зависит",
              "от кеша, параллелизма и сетевых задержек; он не обязан",
              "совпадать с топологической сортировкой."]
    return "\n".join(lines)


def compare(coordinate, render):
    """Построить два графа, получить реальный лог и сохранить сравнение."""
    folder = (Path("results") / coordinate.replace(":", "_")).resolve()
    folder.mkdir(parents=True, exist_ok=True)
    write_demo_pom(folder, coordinate)
    with tempfile.TemporaryDirectory(prefix="maven-compare-") as local:
        log = run_maven(folder, local, "resolve", "-DincludeScope=runtime")
        run_maven(folder, local, "tree", "-Dscope=runtime",
                  "-DoutputType=tgf", "-DoutputFile=tree.tgf")
    repo = MavenRepository(REPO)
    ours = build_graph(coordinate, DEPTH, "", repo.fetch_dependencies)
    tgf = (folder / "tree.tgf").read_text(encoding="utf-8")
    maven = parse_tgf(tgf, coordinate)
    text = report(ours, maven, observed_order(log, maven))
    (folder / "comparison.txt").write_text(text, encoding="utf-8")
    print(f"\n{coordinate}\n{text}\n")
    for name, graph in (("ours", ours), ("maven", maven)):
        path = str(folder / f"{name}.png")
        uml = to_plantuml(graph)
        if render:
            open_image(render_plantuml(uml, path))
        else:
            save_plantuml(uml, path)


def main():
    """Запустить сравнение для трех пакетов или одного выбранного."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--no-render", action="store_true")
    parser.add_argument("--package", choices=PACKAGES)
    args = parser.parse_args()
    try:
        for coordinate in (args.package,) if args.package else PACKAGES:
            compare(coordinate, not args.no_render)
    except (ValueError, OSError) as exc:
        print(f"Ошибка: {exc}")
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
