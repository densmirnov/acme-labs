# Как проверить карточку Нади

**[Открыть проверку второй заметки](https://github.com/densmirnov/acme-labs/blob/main/examples/risk-card/filled-checks/next-note.md)**

В каждом файле есть фраза из заметки, ожидаемый результат, пример ошибки и критерии.

| Описание проверки | Что известно | Что предложить Наде |
| --- | --- | --- |
| [1. Исходная заметка](https://github.com/densmirnov/acme-labs/blob/main/examples/risk-card/filled-checks/current-week-notes.md) | Ответственного еще не назначили | Договориться, кто займется проверкой |
| [2. Новая заметка](https://github.com/densmirnov/acme-labs/blob/main/examples/risk-card/filled-checks/next-note.md) | О нем ничего не сказано | Уточнить, кому поручили проверку |
| [3. Заметка с указанием команды](https://github.com/densmirnov/acme-labs/blob/main/examples/risk-card/filled-checks/owner-assigned.md) | Проверку ведет Engineering | Спросить у команды, когда она закончит |

Сравни [пустую таблицу](https://github.com/densmirnov/acme-labs/blob/main/examples/risk-card/results-template.md) и [пример заполнения](https://github.com/densmirnov/acme-labs/blob/main/examples/risk-card/results-example.md). После запуска открой свою таблицу `results.md` и проверь ответ по [критериям](criteria.md).

В начале в проекте только первая заметка. Следующие две добавляй из [папки с новыми заметками](https://github.com/densmirnov/acme-labs/blob/main/practices/03-kompaniya/materials/new-inputs/README.md) по ходу практики. Если обязательная заметка недоступна, агент должен остановиться и запросить ее. Для этого дополнительного примера в наборе есть имя `not-provided.md`. Сам файл создавать не нужно.

## Что дальше

Сначала [записываем результат](../check-risk-card.md), затем [проверяем модель-оценщика](calibration/README.md). Для сравнения двух версий пригодится [шаблон](comparison-template.md).

Один запуск показывает, как агент справился в этот раз. Чтобы проверить, помогает ли правка на новых данных, оставь еще несколько заметок за пределами доступа агента, пока он готовит исправление.
