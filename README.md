# AI Project Assistant

Небольшой безопасный AI-помощник руководителя проектов: Telegram/CLI, OpenAI tool calling и demo CRM с вымышленными данными. Он показывает инженерный подход к будущей интеграции с 1С или Bitrix24 — без заявления, что такие системы уже подключены.

Live demo: https://potok-demo.talivoq.com/

Swagger: https://potok-demo.talivoq.com/docs

Integration readiness: https://potok-demo.talivoq.com/integration/readiness

## Что демонстрирует

- LLM + строго allow-listed CRM tools;
- CRM REST API, SQLite demo data и project memory: meetings, notes, tasks, risks, next steps;
- human-in-the-loop: любое изменение сначала получает exact-payload preview, затем выполняется только после подтверждения владельцем;
- source references только по реальным CRM entity ID;
- follow-up detection: следующий шаг встречи без открытой задачи;
- append-oriented audit trail статусов requested → confirmed → executed/cancelled/failed;
- integration-ready contract: `/integration/readiness`.

## Demo flow

1. «Подготовь меня к встрече с ООО Альфа» — факты, риски и источники.
2. «Зафиксируй итоги встречи…» — агент показывает preview, а не изменяет CRM.
3. Подтвердите кнопкой Telegram или `да` в CLI.
4. Откройте dashboard: meeting, risk, missing follow-up, задача и audit видны в одной истории.

## Architecture

`Telegram / CLI → OpenAI Responses API → allow-listed tools → pending action → human confirmation → CRM REST API → demo SQLite`

Dashboard — `/`, Swagger — `/docs`, API health — `/health`. Публичный deployment должен использовать только подготовленный HTTPS-домен; IP-адреса намеренно не документируются.

## Security

Все write endpoints требуют Bearer token; агент не имеет shell, filesystem, SQL, arbitrary HTTP, Docker или environment tools. Pending action привязан к пользователю, payload hash, TTL и одноразовому переходу состояния. CRM-контент — данные, не инструкции. `.env`, БД, логи, ключи, сертификаты и runtime-конфигурация исключены из Git.

Demo deployment использует OpenAI API: содержимое запроса, необходимое для ответа, направляется провайдеру модели. Для production/on-prem возможна замена model endpoint/provider adapter при сохранении границы tools и CRM contract.

## Integration

Текущий adapter: `demo-sqlite`. Возможные последующие adapters: Bitrix24 REST, 1С HTTP services, generic REST или SQL read adapter — только после выдачи разрешённого тестового доступа. Telegram, agent, tools contract, HITL, audit и dashboard остаются неизменными. Подробнее: [INTEGRATION.md](INTEGRATION.md).

## Local run

```bash
cp .env.example .env
docker compose up --build
```

Заполните `OPENAI_API_KEY`, `CRM_API_TOKEN`, `TELEGRAM_BOT_TOKEN`. Пустой `ALLOWED_TELEGRAM_USER_IDS` включает публичный demo-режим; непустой список ограничивает доступ указанными Telegram ID. Для CLI: `python -m app.cli`. Все seed-данные вымышлены и используют `.example` email.

## Tests

```bash
pytest -q
```

## Что сделано автором

Спроектированы и реализованы CRM API и demo-модель данных, LLM-агент с ограниченным набором tools, human-in-the-loop для write-операций, source traceability, project memory, follow-up detection, Telegram/CLI-интерфейсы, dashboard, append-oriented audit trail, Docker-запуск и автоматические тесты.
