# Конфигурационное управление — работа №2, вариант 36

CLI-инструмент визуализации зависимостей Java-пакетов Maven.
Программа самостоятельно загружает POM по HTTP и разбирает XML стандартной
библиотекой Python. Maven используется только для контрольного сравнения
в отдельном скрипте `tools/compare.py`, не в основном алгоритме.

## Установка и запуск

Python 3.10+; для тестов — pytest. На Windows в PowerShell (из корня проекта):

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\run.bat --help
.\.venv\Scripts\python.exe -m pytest -v
```

На Linux/macOS: `make install`, `make run`, `make test`.
Вместо `run.bat` можно использовать `python -m src.depgraph`.
Компиляция Python не требуется. Для генерации PNG нужны Java и PlantUML,
для сравнения — Maven. Для работы без них доступны все текстовые операции.

## Этап 1. Настройки CLI

| Параметр | Назначение |
|---|---|
| `--package` | `groupId:artifactId` в режиме url, заглавные латинские буквы в file |
| `--repo` | HTTP(S)-URL репозитория или существующий тестовый файл |
| `--mode` | `url` (по умолчанию) или `file` |
| `--version` | Конкретная версия; в file проверяется формат, версия условная |
| `--depth` | Максимальная глубина BFS, целое число от 1, по умолчанию 3 |
| `--filter` | Исключаемая подстрока имени, пустая строка отключает фильтр |
| `--direct` | Показать прямые зависимости |
| `--show-graph` | Список смежности графа |
| `--show-load-order` | Топологический порядок загрузки |
| `--plantuml` | Путь сохранения текстовой диаграммы `.puml` |
| `--render` | Путь PNG; также сохраняется `.puml` и открывается изображение |
| `--no-open` | При render не открывать просмотрщик |

Без флагов операции выводятся шесть настроек в формате ключ = значение.
Пример и демонстрация ошибок каждого из шести параметров:

```powershell
$base = @('--package','A','--repo','tests/fixtures/chain.txt',
          '--mode','file','--version','1','--depth','3')
.\run.bat @base
.\run.bat @base --package abc
.\run.bat @base --repo missing.txt
.\run.bat @base --mode invalid
.\run.bat @base --version '../bad'
.\run.bat @base --depth 0
.\run.bat @base --filter "bad`nfilter"
```

В ошибочных случаях ожидаются диагностические сообщения и ненулевой код
завершения. Некорректный URL также отклоняется.

## Этап 2. Сбор данных

Для координат `group:artifact:version` строится URL:
`repo/group/with/slashes/artifact/version/artifact-version.pom`.
XML разбирается через `xml.etree.ElementTree`, загрузка через `urllib.request`.
Прямые зависимости выводятся вместе с версиями и scope. Поддерживаются
обычные свойства POM, цепочка parent и наследуемый dependencyManagement.

```powershell
$repo = 'https://repo.maven.apache.org/maven2'
.\run.bat --package junit:junit --version 4.13.2 --repo $repo --direct
```

## Этап 3. BFS и тестовый репозиторий

Очередь FIFO содержит пары (пакет, глубина). Корень имеет глубину 0.
Каждая вершина добавляется в очередь один раз; цикл не вызывает зависания.
Вершины на предельной глубине остаются в графе, но не раскрываются.
Версия входит в идентификатор Maven-вершины. Фильтр применяется к имени
зависимости без версии; явно выбранный корень всегда сохраняется.

Тестовый файл состоит из строк `A: B, C`, `B: D`, `C: D`, `D:`.

```powershell
.\run.bat @base --show-graph --depth 2
.\run.bat @base --repo tests/fixtures/diamond.txt --show-graph
.\run.bat @base --repo tests/fixtures/cycle.txt --show-graph
.\run.bat @base --repo tests/fixtures/filter.txt --filter TEST --show-graph
```

Ожидаемые результаты: цепочка до C при глубине 2; ромб A→B,C; B,C→D;
цикл A→B→C→A; при фильтре TEST остаются A, B, C.

## Этап 4. Порядок загрузки

Используется топологическая сортировка Кана. Поскольку ребро направлено
от пакета к его зависимости, результат сортировки разворачивается.
Для цепочки A→B→C→D получается D, C, B, A; для ромба D, C, B, A
или иной допустимый порядок B и C. При цикле возвращается ошибка,
поскольку топологический порядок невозможен.

```powershell
.\run.bat @base --show-load-order
.\run.bat @base --repo tests/fixtures/diamond.txt --show-load-order
.\run.bat @base --repo tests/fixtures/cycle.txt --show-load-order
```

Сравнение с фактическим Maven выполняется совместно с этапом 5 (см. ниже).

## Этап 5. Визуализация

Скачать `plantuml.jar` с https://plantuml.com/download и положить в корень
проекта. Установить JDK (например, 17) и проверить Java. При необходимости
установить Graphviz и проверить `java -jar plantuml.jar -testdot`.

```powershell
java -version
java -jar plantuml.jar -version
.\run.bat @base --plantuml results/chain.puml
.\run.bat @base --render results/chain.png
```

Три реальные конфигурации для демонстрации:

```powershell
.\run.bat --package junit:junit --version 4.13.2 --repo $repo --depth 8 --render results/junit.png
.\run.bat --package org.apache.commons:commons-text --version 1.10.0 --repo $repo --depth 8 --render results/text.png
.\run.bat --package org.slf4j:slf4j-simple --version 2.0.9 --repo $repo --depth 8 --render results/slf4j.png
```

Граф выводится на экран стандартным просмотрщиком. `.puml` содержит узлы
с полными координатами и ориентированные стрелки зависимостей.

### Практическое сравнение со штатным Maven (этапы 4 и 5)

Установить Apache Maven: https://maven.apache.org/install.html
и добавить каталог `bin` в PATH. Проверить `mvn -v`.

```powershell
.\.venv\Scripts\python.exe -m tools.compare
```

Без PlantUML (при наличии Java и Maven) можно добавить `--no-render`.
Для запуска только одного пакета использовать `--package junit:junit:4.13.2`.
Скрипт создает три минимальных POM, запускает `dependency:resolve` и
`dependency:tree` (TGF) в отдельном временном кеше Maven. Затем сравнивает
наш граф со штатным деревом Maven и порядок с наблюдаемой последовательностью
завершения скачивания JAR. Сохраняет в `results/<пакет>/`:
`maven-resolve.log`, `maven-tree.log`, `tree.tgf`, `comparison.txt`,
`ours.puml`, `maven.puml`, а при включенном рендеринге — два PNG.
В README после запуска следует добавить реальные итоги из `comparison.txt`
для трех пакетов, объяснения конкретных расхождений и примеры результатов.
Файлы логов/PNG и локальный кеш не следует добавлять в Git.

### Границы реализации и причины различий

Это учебный анализатор, а не полная реализация Maven. Прямой список показывает
все объявления; граф включает compile/runtime зависимости без optional (как для
подключенной библиотеки). Не реализованы импорт BOM, разрешение диапазонов
версий, профили, exclusions, полная модель наследования и mediation версий.
Разные версии одного артефакта считаются отдельными вершинами. Неразрешенная
версия и ошибка HTTP не скрываются. Maven выбирает версии и может исключать
ребра; дерево Maven не обязательно сохраняет все связи исходного графа.
Порядок завершения скачивания зависит от кеша, параллелизма и сети, поэтому
не эквивалентен топологическому порядку. Сравнение не подменяет наш алгоритм.

## Структура и основные функции

| Модуль | Функции и назначение |
|---|---|
| `cli.py` | `build_parser`, `parse_config` — опции; `print_config`, `print_direct`, `print_graph` — вывод; `get_root`, `get_fetch_fn` — выбор источника; `visualize`, `execute`, `main` — выполнение |
| `config.py` | `Config` — параметры запуска |
| `validators.py` | `validate_*` — проверка каждого параметра |
| `fetcher.py` | `build_pom_url`, `fetch_pom` — адрес и загрузка XML |
| `parser.py` | `parse_xml`, `text`, `expand`, `read_dependency`, `parse_dependencies` — XML и свойства; `project_properties`, `build_model`, `effective_dependency` — модель POM |
| `maven.py` | `parent_coordinate`, `MavenRepository.model`, `read_pom`, `direct`, `fetch_dependencies` — получение зависимостей и кеш моделей |
| `testrepo.py` | `load_test_graph` — чтение тестового файла |
| `graph.py` | `package_name`, `build_graph` — фильтрация и BFS |
| `loader.py` | `load_order` — алгоритм Кана |
| `visualizer.py` | `to_plantuml`, `save_plantuml`, `render_plantuml`, `open_image` |
| `tools/compare.py` | Сценарий контрольного сравнения Maven: создание POM, запуск Maven, разбор TGF, анализ лога и отчет |

## Тестирование

```powershell
.\.venv\Scripts\python.exe -m pytest -v
```

Тесты проверяют валидацию всех шести параметров, BFS, фильтрацию, глубину,
циклы, XML, версии транзитивных зависимостей, наследуемые свойства,
области видимости, ошибки загрузки, порядок и PlantUML. Сетевые ответы в
модульных тестах имитируются; реальная сеть проверяется отдельным сценарием.

## Учебные и справочные материалы

- П.Н. Советов, А.В. Горчаков. Конфигурирование программного обеспечения
  вычислительных систем, 2025, раздел «Менеджеры пакетов».
- Лекции по командной строке, менеджерам пакетов, Git и системам сборки.
- Maven Dependency Plugin: https://maven.apache.org/plugins/maven-dependency-plugin/examples/tree-mojo.html
- PlantUML: https://plantuml.com/command-line
