# 1. Мир · одна проверяемая карточка

Готовый проект для живого практикума — [`acme-mini`](acme-mini/). Скопируйте папку целиком и откройте [инструкцию внутри](acme-mini/README.md).

## Собрать acme-mini с нуля

1. Создайте пустую локальную папку `acme-mini`.
2. Внутри создайте [`AGENTS.md`](acme-mini/AGENTS.md), [`sources/week-note.md`](acme-mini/sources/week-note.md) и [`task.md`](acme-mini/task.md) по образцам.
3. Откройте эту папку в агенте и выполните [поручение](acme-mini/README.md).

## Повторить запуск из видео

В полном кейсе откройте папку `context-layer` и поручите агенту выполнить [`04-Tasks/risk-card.md`](../../context-layer/04-Tasks/risk-card.md). Проверьте карточку по [строке 11 оригинальной заметки](../../context-layer/02-Sources/inputs/current-week-notes.md#L11). После самостоятельной сверки откройте [учебный образец](risk-card-example.md).

В полном проекте карточка сохраняется в `05-Runs/risk-card/<run-id>/output.md`. Каждый новый запуск получает отдельную папку, чтобы можно было сравнить фактические ответы.
