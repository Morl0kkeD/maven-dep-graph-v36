"""Формирование PlantUML, генерация и открытие PNG."""

import os
import re
import subprocess
import sys
from pathlib import Path


def to_plantuml(graph: dict[str, list[str]]) -> str:
    """Сгенерировать PlantUML с уникальными идентификаторами узлов."""
    lines = ["@startuml", "skinparam linetype ortho"]
    aliases = {}
    for index, node in enumerate(graph):
        alias = node if re.fullmatch(r"[A-Z]+", node) else f"n{index}"
        aliases[node] = alias
        lines.append(f'node "{node}" as {alias}')
    for node, deps in graph.items():
        for dep in deps:
            lines.append(f"{aliases[node]} --> {aliases[dep]}")
    return "\n".join(lines + ["@enduml"])


def save_plantuml(uml_text: str, output_path: str) -> Path:
    """Записать текст диаграммы."""
    puml_file = Path(output_path).resolve().with_suffix(".puml")
    puml_file.parent.mkdir(parents=True, exist_ok=True)
    puml_file.write_text(uml_text, encoding="utf-8")
    return puml_file


def render_plantuml(uml_text: str, output_path: str) -> str:
    """Сохранить PlantUML и вызвать Java для получения PNG."""
    puml_file = save_plantuml(uml_text, output_path)
    jar = Path("plantuml.jar").resolve()
    if not jar.is_file():
        raise ValueError("Помести plantuml.jar в корень проекта")
    png = puml_file.with_suffix(".png")
    png.unlink(missing_ok=True)
    try:
        subprocess.run(["java", "-jar", str(jar), "-tpng", str(puml_file)],
                       check=True)
    except subprocess.CalledProcessError as exc:
        raise ValueError("PlantUML завершился с ошибкой") from exc
    if not png.is_file():
        raise ValueError("PlantUML не создал PNG")
    return str(png)


def open_image(path: str) -> None:
    """Открыть PNG в стандартном просмотрщике системы."""
    if sys.platform == "win32":
        os.startfile(path)
    else:
        command = "open" if sys.platform == "darwin" else "xdg-open"
        subprocess.Popen([command, path])
