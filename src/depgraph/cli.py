"""Парсинг аргументов и запуск операций программы."""

import argparse
import sys

from .config import Config
from . import validators
from .maven import MavenRepository
from .testrepo import load_test_graph
from .graph import build_graph
from .loader import load_order
from .visualizer import to_plantuml, render_plantuml, open_image, save_plantuml


def build_parser() -> argparse.ArgumentParser:
    """Собрать парсер аргументов."""
    parser = argparse.ArgumentParser(description="Граф зависимостей Maven")
    parser.add_argument("--package", required=True, help="group:artifact / A")
    parser.add_argument("--repo", required=True, help="URL или путь к файлу")
    parser.add_argument("--mode", choices=validators.MODES, default="url")
    parser.add_argument("--version", required=True, help="Версия пакета")
    parser.add_argument("--depth", type=int, default=3, help="Глубина BFS")
    parser.add_argument("--filter", default="", help="Исключаемая подстрока")
    ops = parser.add_mutually_exclusive_group()
    ops.add_argument("--direct", action="store_true", help="Прямые зависимости")
    ops.add_argument("--show-graph", action="store_true", help="Граф BFS")
    ops.add_argument("--show-load-order", action="store_true", help="Порядок")
    ops.add_argument("--render", help="Сохранить и открыть PNG")
    ops.add_argument("--plantuml", help="Сохранить только текст PlantUML")
    parser.add_argument("--no-open", action="store_true",
                        help="Не открывать PNG")
    return parser


def parse_config(argv: list[str]) -> Config:
    """Разобрать argv и провалидировать параметры."""
    args = build_parser().parse_args(argv)
    mode = validators.validate_mode(args.mode)
    return Config(
        package_name=validators.validate_package_name(args.package, mode),
        repo_url=validators.validate_repo_url(args.repo, mode),
        repo_mode=mode,
        package_version=validators.validate_version(args.version),
        max_depth=validators.validate_max_depth(str(args.depth)),
        filter_substring=validators.validate_filter(args.filter),
        direct=args.direct, show_graph=args.show_graph,
        show_load_order=args.show_load_order, render=args.render,
        plantuml=args.plantuml, no_open=args.no_open,
    )


def print_config(config: Config) -> None:
    """Вывести шесть параметров конфигурации."""
    for key in ("package_name", "repo_url", "repo_mode", "package_version",
                "max_depth", "filter_substring"):
        print(f"{key} = {getattr(config, key)}")


def get_root(config: Config) -> str:
    """В режиме Maven включить версию в координаты корня."""
    if config.repo_mode == "file":
        return config.package_name
    return f"{config.package_name}:{config.package_version}"


def get_fetch_fn(config: Config):
    """Создать функцию загрузки прямых зависимостей."""
    if config.repo_mode == "file":
        data = load_test_graph(config.repo_url)
        if config.package_name not in data:
            raise ValueError(f"Нет пакета {config.package_name} в файле")
        return lambda node: data[node]
    repo = MavenRepository(config.repo_url)
    return lambda node: repo.fetch_dependencies(node, config.filter_substring)


def print_direct(config: Config) -> None:
    """Показать прямые зависимости, версии и области видимости."""
    print(f"Прямые зависимости для {get_root(config)}:")
    if config.repo_mode == "file":
        for dep in get_fetch_fn(config)(config.package_name):
            print(f"  {dep}")
        return
    repo = MavenRepository(config.repo_url)
    for dep in repo.direct(get_root(config)):
        print(f"  {dep.coordinate} [{dep.scope}]")


def print_graph(graph):
    """Вывести список смежности."""
    for node, deps in graph.items():
        print(f"  {node} -> {', '.join(deps) or '(нет)'}")


def visualize(config, graph):
    """Вывести PlantUML и при запросе открыть PNG."""
    uml = to_plantuml(graph)
    print(uml)
    if config.plantuml:
        print(f"PlantUML: {save_plantuml(uml, config.plantuml)}")
        return
    png = render_plantuml(uml, config.render)
    print(f"Изображение: {png}")
    if not config.no_open:
        open_image(png)


def execute(config):
    """Выбрать операцию над графом."""
    if config.direct:
        print_direct(config)
        return
    if not any((config.show_graph, config.show_load_order,
                config.render, config.plantuml)):
        print_config(config)
        return
    graph = build_graph(get_root(config), config.max_depth,
                        config.filter_substring, get_fetch_fn(config))
    if config.show_graph:
        print_graph(graph)
    elif config.show_load_order:
        print("Порядок загрузки:")
        for index, node in enumerate(load_order(graph), 1):
            print(f"  {index}. {node}")
    else:
        visualize(config, graph)


def main(argv: list[str] | None = None) -> int:
    """Точка входа CLI; ошибки выводятся в stderr."""
    try:
        config = parse_config(argv if argv is not None else sys.argv[1:])
        execute(config)
    except (ValueError, OSError) as exc:
        print(f"Ошибка: {exc}", file=sys.stderr)
        return 2
    return 0
