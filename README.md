# ACME Labs — референс AI Native

ACME Labs — вымышленная компания для практикумов AI Mindset AIN04. Надя Орлова ведет запуск AI Workspace Layer, собирает входы Engineering, Sales и Customer Success и готовит материалы для CEO.

**Начните с [референсной архитектуры](docs/REFERENCE.md).** Две точки входа, пять функциональных разделов, контракт задачи и подключаемая процедура. Пользователь формулирует намерение, рабочая папка определяет условия исполнения.

| Материал | Рабочая папка | Назначение |
| --- | --- | --- |
| Полный ACME | [context-layer](context-layer/00_START_HERE.md) | Срез на 22 мая, сохраненные учебные истории, задачи и проектные скиллы |
| 1. Мир | [acme-mini](practices/01-mir/README.md) | Историческое сокращенное упражнение первой практики — одна проверяемая карточка |
| 2. Я | [01-before-skill](practices/02-ya/01-before-skill/00_START_HERE.md) → [02-with-skill](practices/02-ya/02-with-skill/00_START_HERE.md) | Та же структура до и после формализации; маршрут трех прогонов |
| 3. OrgBrain для команды | [единый комплект практики](practices/03-kompaniya/README.md) | Карточка риска Нади, эвалы, проверка оценщика, одна итерация улучшения и передача напарнику |
| Свой проект | [шаблон](tools/workspace-templates/context-layer/00_START_HERE.md) | Пять разделов для наполнения |

## Быстрый старт

Скачайте репозиторий через Code → Download ZIP или скопируйте выбранную папку. Откройте **саму рабочую папку**, не весь репозиторий. Для второй практики начните с practices/02-ya/01-before-skill/ и команды «Выполни задачу risk-card». Дальше [сценарий упражнения](practices/02-ya/README.md) показывает, как создать и проверить скилл на том же и новом входе.

В полном проекте доступны «Выполни задачу risk-card» и «Выполни задачу weekly-launch-update». Проектные скиллы находятся в .agents/skills/ для Codex и .claude/skills/ для Claude Code; глобальная установка не нужна. Подробнее — [референс](docs/REFERENCE.md).

Для третьей практики используйте **[один актуальный комплект](practices/03-kompaniya/README.md)**. В нем есть открытые тестовые случаи для risk-card и учебный прототип improve-workflow с разобранным примером. Старые оценки Weekly Launch Update сохранены как история другой задачи и не являются результатами этой практики.

## Дополнительные материалы

- [Context Organizer](https://github.com/densmirnov/context-organizer/releases/tag/v1.4.1) и [веб-генератор AI Native](https://densmirnov.com/aim/contextlayer) для своей рутины.
- [Валидатор карточки](https://densmirnov.github.io/acme-labs/) и [руководство](tools/risk-card-validator/README.md).
- [Weekly Launch Update](context-layer/04-Tasks/weekly-launch-update/README.md) и [история](context-layer/05-Runs/weekly-launch-update/README.md).
- [Историческая редакция репозитория](https://github.com/densmirnov/acme-labs/tree/d39c72f32338602d2ca968ad6741775016a2834e) сохранена, старые учебные пути не удалены.

Структурная проверка из корня репозитория: python3 tools/check_reference.py. Поведенческие прогоны и проверка человека выполняются отдельно.
