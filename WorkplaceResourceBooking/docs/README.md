# Диаграммы проекта

Исходники диаграмм хранятся в формате Graphviz DOT:

| Файл | Содержание |
|---|---|
| idef0_context.dot | Контекстная модель A-0 |
| idef0_decomposition.dot | Декомпозиция функции A0 |
| idef3_process.dot | Сценарий создания бронирования |
| dfd_level0.dot | Потоки данных уровня 0 |
| erd.dot | Реляционная модель шести таблиц |
| use_case_employee.dot | UML Use Case для сотрудника |
| use_case_admin.dot | UML Use Case для администратора |

## Построение PNG

Установите Graphviz и выполните команды из этой папки:

    dot -Tpng idef0_context.dot -o idef0_context.png
    dot -Tpng idef0_decomposition.dot -o idef0_decomposition.png
    dot -Tpng idef3_process.dot -o idef3_process.png
    dot -Tpng dfd_level0.dot -o dfd_level0.png
    dot -Tpng erd.dot -o erd.png
    dot -Tpng use_case_employee.dot -o use_case_employee.png
    dot -Tpng use_case_admin.dot -o use_case_admin.png

Команда dot -Tsvg source.dot -o output.svg формирует векторный SVG.


## ER-модели

Три уровня модели данных системы вынесены в отдельные исходники:

- [Концептуальная ER-модель](erd_conceptual.dot) — сущности предметной области и их смысловые связи.
- [Реляционная ER-модель](erd_relational.dot) — таблицы, PK, FK и кратности.
- [Физическая ER-модель](erd_physical.dot) — типы SQLite, ограничения, индексы и триггеры.
- [Описание и словарь данных](МОДЕЛИ_ДАННЫХ.md) — назначение таблиц и правила согласованности с реализацией.

Для просмотра диаграмм используйте Graphviz Online: загрузите соответствующий DOT-файл и экспортируйте SVG или PNG.
