# Сириус.Еда — работы № 2–8

Самостоятельный учебный проект по семи приложенным заданиям. Начните с этого файла. Полные исходники с пояснениями собраны также в `CODE_WITH_EXPLANATIONS.md`. Ответы на все контрольные вопросы — в `docs/DEFENSE.md`.

## Что реализовано

| Работа | Решение | Дополнительная часть |
|---|---|---|
| 2 | Router / Service / Repository, порты, тест без БД | Рефакторинг users, menu, delivery |
| 3 | JWT, bcrypt, RBAC, защита IDOR | Redis rate limit, CORS, настройки production, защита дополнительных модулей |
| 4 | Cache-Aside, TTL, инвалидация | Категории, startup warm-up, lock от stampede |
| 5 | Celery, PDF, эмулятор email/SMS, retry и DLQ | Flower и Celery Beat |
| 6 | Отдельный gRPC-сервис и отдельная БД | Server Streaming (вариант А) |
| 7 | OrderPaid, RabbitMQ, consumers, дедупликация | Transactional Outbox (вариант Б) |
| 8 | Next.js с нуля, SSR, страницы блюд, loading/error | SEO, ISR, CSR; методика сравнительных измерений |

## Запуск через Docker Compose

Нужны Docker Engine с Compose v2 и доступ к реестрам образов/PyPI/npm. Сборка скачивает зависимости. Все команды выполняются из каталога `sirius_food`.

```bash
cp .env.example .env
```

Откройте `.env`. Замените JWT_SECRET и SERVICE_TOKEN разными случайными строками. Для генерации одной строки:

```bash
python3 -c "import secrets; print(secrets.token_hex(32))"
```

Демонстрационные пароли БД, RabbitMQ и seed также можно заменить. Для паролей в URL используйте латинские буквы и цифры либо корректное URL-кодирование.

```bash
docker compose up -d db delivery-db redis rabbitmq
docker compose build
docker compose run --rm api python -m scripts.init_db
docker compose run --rm api python seed.py
docker compose run --rm api python -c "from delivery.store import initialize; initialize()"
docker compose up -d
```

Таблицы создаются явной командой, до запуска API и workers. Микросервис доставки создаёт собственные таблицы при старте. Начальные данные: пять блюд и пять аккаунтов. Повтор seed не дублирует пользователей и не пополняет баланс существующим аккаунтам.

| Адрес | Назначение |
|---|---|
| http://localhost:8000/docs | Swagger (development) |
| http://localhost:3000/menu | SSR-меню |
| http://localhost:3000/menu/1 | Карточка блюда |
| http://localhost:3000/menu-isr | Отдельная демонстрация ISR |
| http://localhost:3000/menu-csr | CSR-версия |
| http://localhost:5555 | Flower |
| http://localhost:15672 | RabbitMQ Management: sirius / RABBIT_PASSWORD из .env |

Аккаунты: `student@example.com`, `student2@example.com`, `admin@example.com`, `cook@example.com`, `courier@example.com`. Пароль у них берётся из `SEED_PASSWORD`. Начальный тестовый баланс — 5000. Публичная регистрация создаёт нулевой баланс и роль student; учебного endpoint свободного пополнения нет.

В Swagger нажмите Authorize и используйте email как username. Токен действует 30 минут. За 60 секунд доступно 5 попыток входа на один аккаунт; успешные попытки тоже учитываются.

## Демонстрационный сценарий

1. Под student создайте заказ: `POST /orders/create`, тело `{"item_id":1,"quantity":1}`. Сохраните order_id. Баланс списан один раз, статус processing.
2. Выполните `POST /orders/{order_id}/pay`. Это подтверждает уже списанные средства, а не списывает повторно. Появляется OrderPaid.
3. Проверьте `/kitchen/orders` под cook и очередь delivery в RabbitMQ. Задержка обработки нормальна: обработчики асинхронны.
4. Под admin выполните `/delivery/assign` с order_id и courier_id из `/users/me` курьера (при свежем seed обычно 5; не полагайтесь на номер в изменённой БД).
5. Под courier прочитайте `/delivery/{order_id}` и завершите её через `/delivery/{order_id}/complete`.
6. Другой студент не должен прочитать чужую доставку или отменить чужой заказ. Для отмены создайте новый заказ и отмените его до pay. Повтор отмены не возвращает деньги второй раз.
7. В Flower проверьте задачу receipt. PDF и JSON-эмуляции находятся в volume receipts:

```bash
docker compose exec celery ls -l /artifacts
mkdir -p artifacts
docker compose cp celery:/artifacts/. ./artifacts/
```

8. Для потока статусов:

```bash
docker compose exec api python -m scripts.track 1
```

Замените 1 действующим order_id с доставкой. Поток учебный и не изменяет запись в БД.

## Архитектура

```mermaid
flowchart TD
  Browser[Браузер] --> Next[Next.js]
  Next --> API[FastAPI]
  API --> Service[Сервисы и порты]
  Service --> Repo[SQL-репозитории]
  Repo --> DB[(PostgreSQL)]
  Repo --> Redis[(Redis)]
  Service --> GRPC[gRPC-адаптер]
  GRPC --> Delivery[Сервис доставки]
  Delivery --> DDB[(БД доставки)]
```

```mermaid
flowchart TD
  Payment[Подтверждение оплаты] --> TX[SQL-транзакция]
  TX --> Order[(Статус заказа)]
  TX --> Outbox[(Outbox)]
  Outbox --> Publisher[Publisher]
  Publisher --> Exchange[RabbitMQ exchange]
  Exchange --> KitchenQ[Очередь кухни]
  Exchange --> DeliveryQ[Очередь доставки]
  KitchenQ --> Kitchen[Consumer кухни]
  DeliveryQ --> Delivery[Consumer доставки]
```

`order.created` идёт через outbox в Celery; `order.paid` — в RabbitMQ. Publisher сначала объявляет durable topology, затем публикует. `audit_queue` получает `order.*`, отправленные в RabbitMQ, для учебного просмотра. Сообщения в ней нужно периодически забирать/удалять, иначе она растёт.

## Проверка и границы результатов

Фактический протокол лежит в `docs/test_results.txt`, сборка — `docs/frontend_build.txt`. Выполнено 23 pytest-теста. Использованы SQLite, fakeredis и настоящий локальный gRPC transport. Это не интеграционная проверка Docker Compose. Production-сборка Next.js и TypeScript прошли. HTML-проверки зафиксированы отдельно в `docs/frontend_checks.json`.

```bash
docker compose run --rm api pytest -q
```

Для локальной разработки с Python 3.12:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python -m grpc_tools.protoc -Iproto --python_out=. --grpc_python_out=. proto/delivery.proto
pytest -q
```

Тесты сами задают тестовое окружение. Для запуска приложения вне Docker нужно экспортировать JWT_SECRET, SERVICE_TOKEN, DATABASE_URL и адреса настоящих Redis/RabbitMQ/gRPC. Compose не публикует наружу порты БД, Redis и AMQP; команды тестирования инфраструктуры ниже выполняются внутри контейнеров.

CI-конфигурация `.github/workflows/tests.yml` включена. Запуск GitHub Actions не выполнялся. Удалённого репозитория в комплекте нет. Git-историю исходного MVP восстановить невозможно из документов; после распаковки можно начать собственную историю:

```bash
git init
git add .
git commit -m "Implement Sirius Food works 2-8"
```

## Работа 4: воспроизводимые замеры 500 пользователей

Эти замеры НЕ выполнялись. Сначала установите CACHE_ENABLED=0 в `.env`, пересоздайте API, затем повторите с CACHE_ENABLED=1. Между прогонами сохраняйте одинаковую конфигурацию ресурсов, данные и длительность; при кешировании дождитесь прогрева.

```bash
docker compose up -d --force-recreate api
docker compose run --rm api locust -f locustfile.py --headless -u 500 -r 50 -t 60s --host http://api:8000 --csv /artifacts/menu_before
```

После включения кеша повторите с `--csv /artifacts/menu_after`. Заберите CSV через `docker compose cp`. RPS и p95 берутся из Locust CSV; Load Average фиксируется на том же хосте, например `uptime`. Для нагрузки БД используйте `pg_stat_statements` после его отдельного включения либо наблюдайте запросы в PostgreSQL. Число HTTP-пользователей не равно числу одновременно исполняемых SQL-запросов.

| Метрика | Без кеша | С кешем |
|---|---|---|
| RPS | Не измерено | Не измерено |
| p95 latency, мс | Не измерено | Не измерено |
| Load Average, 1 мин | Не измерено | Не измерено |
| SQL-запросы к меню | Не измерено | Не измерено |

Коэффициент роста RPS = RPS_after / RPS_before. Снижение p95 (%) = (p95_before - p95_after) / p95_before × 100. Нельзя заменять измеренные данные ожидаемым эффектом.

## Работа 5: фоновые задачи, отказ и измерения

Для детерминированного отказа добавьте `DEMO_FAIL_ORDER_ID=<номер>` в `.env` и пересоздайте celery. После 1 первоначальной попытки и 3 повторов запись появится в Redis DLQ:

```bash
docker compose up -d --force-recreate celery
docker compose exec redis redis-cli LRANGE dlq 0 -1
```

Удалите переменную и пересоздайте worker перед повторным запуском. Повтор выполняется явно с проверенным номером заказа:

```bash
docker compose exec api python -c "from app.tasks.receipts import receipt; receipt.delay(1)"
```

Для сравнительного скрипта остановите outbox, чтобы он не запускал тот же чек параллельно. Выполните `scripts.benchmark` внутри api, подставив токен студента. Скрипт создаст 6 заказов при стандартных 3 повторах на режим, поэтому убедитесь в достаточном балансе. Это стоимость API плюс локального обработчика, а не измерение реального SMTP/SMS-провайдера.

```bash
docker compose stop outbox
docker compose exec api python -m scripts.benchmark --token YOUR_ACCESS_TOKEN --base http://localhost:8000 --runs 3
docker compose start outbox
```

| Метрика | Синхронный обработчик | Фоновый обработчик |
|---|---|---|
| 3 времени ответа, мс | Не измерено | Не измерено |
| Медиана, мс | Не измерено | Не измерено |

Скриншоты Flower нужно сделать после запуска: список задач, успешная receipt, failure/retry. В комплекте нет сгенерированных вместо настоящих скриншотов.

## Работа 7: проверка реального RabbitMQ

- Остановите RabbitMQ, оплатите заказ и проверьте, что запись outbox остаётся unpublished. После старта брокера publisher должен доставить событие.
- Через Management повторно опубликуйте в sirius_events с routing key order.paid тот же JSON и тот же event_id. Проверьте отсутствие второй записи кухни/доставки.
- Опубликуйте некорректный JSON. Он должен оказаться в kitchen_dlq и delivery_dlq; следующий корректный заказ должен обработаться.
- Прервите consumer между обработкой и ack, затем запустите. Проверьте повторную доставку и отсутствие дубля.

Это сценарии ручной интеграционной проверки, не заявление об их прохождении здесь. Бонус integration tests из варианта В не выбран: реализован Outbox (вариант Б).

## Работа 8: SSR, ISR, CSR

SSR остаётся по `/menu`. Дополнительный `/menu-isr` позволяет не смешивать SSR и ISR в сравнении. Это явное расширение структуры задания, где предлагалось переключить сам `/menu` на ISR. Карточки блюд используют свежую серверную загрузку и SEO. Проверка:

```bash
curl -s http://localhost:3000/menu
curl -s http://localhost:3000/menu/1
curl -s http://localhost:3000/menu-csr
```

В SSR/карточке ищите название блюда в HTML; в исходном CSR-ответе его быть не должно. Elements после выполнения JS для такой проверки не подходит.

Для ISR откройте `/menu-isr` дважды, измените блюдо через API под admin, дождитесь истечения 60 секунд, сделайте запрос, затем повторите после завершения фоновой регенерации. Не обещается обновление ровно по таймеру на 60-й секунде.

Для ошибки остановите API и откройте некешированную `/menu/999999`; должна сработать граница error. После восстановления API кнопка обновляет Router и сбрасывает boundary. При работающем API несуществующее блюдо показывает not-found.

Для сравнения откройте Chrome DevTools → Performance/Network, включите Disable cache. Сделайте 3 независимых перезагрузки `/menu` и `/menu-csr` при одинаковом throttling. Фиксируйте момент появления именно списка блюд, а не только FCP заголовка страницы; сравните медианы. Точные значения заполняются после реального браузерного прогона.

| Измерение | SSR | CSR |
|---|---|---|
| Данные в серверном HTML | Да (проверено) | Нет (проверено) |
| Время до списка: 1 / 2 / 3, мс | Не измерено | Не измерено |
| Медиана, мс | Не измерено | Не измерено |
| Запрос браузера к REST API | Не нужен для меню | Выполняется после mount |

SSR отдаёт блюда в исходном HTML. CSR начинает загрузку списка после клиентского JavaScript. Какая версия быстрее в миллисекундах, устанавливается измерениями; общий победитель без условий не утверждается. SSR подходит публичной витрине, CSR полезен интерактивным интерфейсам, ISR — относительно редко меняющимся публичным данным.

## Ограничения учебной реализации

- Нет настоящего SMTP/SMS-провайдера: используются явно обозначенные JSON-эмуляции. PDF — учебный чек, не фискальный документ.
- Outbox обеспечивает повторяемую отправку, а не exactly-once. Для Celery с Redis остаются ограничения персистентности брокера и окна сбоев; production требует наблюдения и политики восстановления.
- Аренда cache-lock 30 секунд. Для длительных запросов нужны продление/версионирование и метрики. Ошибка после SQL commit может оставить старый кеш до TTL.
- SQLAlchemy create_all используется для учебной установки вместо миграций Alembic.
- Чаты bidirectional, Saga, OAuth2-провайдер и GraphQL не реализованы: это альтернативные бонусы.
- Внешняя публикация требует отдельной настройки TLS, аутентификации мониторинга, секретов, backup и ограничений ресурсов.

## Источники

Главный источник требований — семь исходных DOCX пользователя. Пояснения реализации сверяются с приложенными файлами кода и тестами. Дополнительные официальные материалы:

- FastAPI: https://fastapi.tiangolo.com/tutorial/security/oauth2-jwt/
- Celery Tasks: https://docs.celeryq.dev/en/stable/userguide/tasks.html
- RabbitMQ acknowledgements/confirms: https://www.rabbitmq.com/docs/confirms
- gRPC Python: https://grpc.io/docs/languages/python/basics/
- Next.js dynamic params: https://nextjs.org/docs/app/api-reference/file-conventions/dynamic-routes
- Next.js ISR: https://nextjs.org/docs/app/guides/incremental-static-regeneration
- Next.js errors: https://nextjs.org/docs/app/getting-started/error-handling
