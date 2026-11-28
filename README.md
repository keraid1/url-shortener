# URL Shortener

[![CI](https://github.com/keraid1/url-shortener/actions/workflows/ci.yml/badge.svg)](https://github.com/keraid1/url-shortener/actions/workflows/ci.yml)

Кидаешь длинную ссылку — получаешь короткий код. Открываешь короткую — перекидывает на исходную.

## Зачем я это сделал

Этот пет-проект создан для отработки полного production-цикла. Моя цель была собрать воедино всё, что я изучал: Flask, SQLite, Nginx (как reverse proxy), Prometheus (для сбора метрик), Docker Compose и настроить сквозной автодеплой через GitHub Actions на Self-Hosted раннере.

## Как устроено

```text
Клиент → Nginx :80 → Flask :5000 → SQLite (volume)
                         ↑
                   Prometheus (внутренняя сеть)
```

Снаружи торчит только Nginx (единственная точка входа). Flask и Prometheus живут во внутренней сети. Файл базы данных вынесен в Docker volume, поэтому ссылки переживают перезапуск контейнера.

Метрики, которые отдаёт Flask: `links_created_total` и `redirects_total`. Prometheus со своей стороны пишет `up` — 1 если Flask отвечает, 0 если нет.

## Что нужно для запуска

- Docker и Docker Compose v2
- curl
- *Для деплоя:* Multipass и настроенный SSH на VM.

## Запуск

```bash
git clone https://github.com/keraid1/url-shortener.git
cd url-shortener
docker compose up -d --build --wait
curl -fsS localhost/health   # ok
```

Пример: Создать ссылку и перейти по ней:

```bash
# Создание
curl -s -X POST -H "Content-Type: application/json" \
  -d '{"url": "https://example.com"}' localhost/shorten
# Ответ: {"code":"abc123"}

# Проверка редиректа
curl -s -o /dev/null -w '%{http_code} %{redirect_url}\n' localhost/abc123
# Ответ: 302 https://example.com
```

## Endpoints

| Метод | Путь | Что делает | Снаружи |
|---|---|---|---|
| GET | `/health` | `ok`, если сервис жив | доступен |
| POST | `/shorten` | Создаёт ссылку. Тело `{"url":"..."}`, ответ `{"code":"..."}`, код 201. Без `url` — 400 | доступен |
| GET | `/<code>` | 302 на исходный адрес, 404 если кода нет | доступен |
| GET | `/metrics` | Метрики для Prometheus | 403 |
| GET | `/db-check` | Сколько ссылок в базе (служебный) | 403 |

Prometheus сам слушает только `127.0.0.1:9090`, снаружи к нему не достучаться. Пример запроса:
```bash
curl -s "localhost:9090/api/v1/query?query=up"
```

## Остановить

```bash
docker compose down        # остановить, volume с базой остаётся
docker compose down -v     # остановить и снести базу
```

Если что-то не поднимается — сначала `docker compose ps` и `docker compose logs -f flask`, а не `up` по кругу.

## Деплой

`.github/workflows/ci.yml` гоняется на каждый push в `main`. Две джобы:

1. test (на облачном раннере GitHub) — проверяет `docker-compose.yml`, поднимает проект, стучится в `/health`, создаёт ссылку и проверяет, что переход даёт 302, проверяет что `/metrics` снаружи отдаёт 403.
2. deploy (на моём self-hosted раннере, только если `test` зелёный) — достаёт SSH-ключ из секретов, копирует проект на `prod-server` (Multipass VM), запускает `docker compose up -d --build --wait`, проверяет `/health`, удаляет ключ.

### Грабли: на VM уплывает время

Судя по всему, после сна компьютера (suspend/resume) Multipass VM отстаёт на дни. Из-за этого при сборке образа падает скачивание пакетов (pip) с ошибкой сертификата. Перед деплоем время ставится руками:

```bash
sudo date -s @$(date +%s)
```

Идея (не проверял): чтобы не повторялось после ребута, включить `systemd-timesyncd` на VM:
```bash
sudo systemctl enable --now systemd-timesyncd
```

## Структура проекта

```text
url-shortener/
├── flask/                    # app.py, Dockerfile, requirements.txt
├── nginx/default.conf        # reverse proxy, единственная точка входа
├── prometheus/prometheus.yml # скрейп flask:5000/metrics
├── docker-compose.yml
├── .github/workflows/ci.yml
└── README.md
```

---
> Примечание: Код, архитектура и настройка CI/CD написаны мной вручную в рамках обучения DevOps. Данный README был структурирован и оформлен с помощью ИИ для лучшей читаемости.
