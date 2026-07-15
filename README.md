# ✈️ Flight Monitor — Sudamérica → Japón

Sistema de monitoreo automático de vuelos internacionales. Todos los días a las
**09:00 (America/Argentina/Buenos_Aires)** busca vuelos ida y vuelta entre
Sudamérica (EZE, ASU) y Japón (NRT, HND, KIX, NGO, FUK, CTS) para **todo marzo
2027** con estadías de **20 a 25 días**, guarda el histórico completo de
precios, detecta bajas de precio / mínimos históricos / error fares, calcula un
score 0-100 por oferta y envía un **informe inteligente generado con OpenAI**
por Telegram y email.

## Stack

| Capa | Tecnología |
|---|---|
| Backend | Python 3.12 · FastAPI · SQLAlchemy 2 · Alembic · APScheduler |
| Base de datos | PostgreSQL 16 |
| Frontend | Jinja2 · Bootstrap 5 · Chart.js |
| IA | OpenAI |
| Logs | Loguru |
| Despliegue | Docker · Docker Compose · Nginx |

## Arquitectura

```
app/
├── api/          # Endpoints REST + dashboard (FastAPI + Jinja2)
├── core/         # Configuración (.env), logging (Loguru), excepciones
├── database/     # Engine, sesiones, base declarativa
├── models/       # ORM: flights, daily_best, alerts, settings
├── schemas/      # DTOs Pydantic (FlightOffer, análisis, respuestas)
├── providers/    # Capa de proveedores con interfaz común (BaseProvider)
├── services/     # Búsqueda, filtros, análisis, scoring, IA, notificaciones
├── scheduler/    # APScheduler (cron diario 09:00 AR + ejecución manual)
├── templates/    # HTML (Jinja2)
└── static/       # CSS + JS del dashboard
alembic/          # Migraciones
tests/            # Pruebas unitarias (pytest)
```

### Proveedores de datos

Todos implementan `BaseProvider` (`app/providers/base.py`). Un proveedor sin
API key queda **deshabilitado automáticamente** y el resto sigue funcionando.

| Proveedor | Fuente | Variable |
|---|---|---|
| `travelpayouts` | Aviasales / Travelpayouts Data API (cacheada, útil para cobertura amplia) | `TRAVELPAYOUTS_TOKEN` |
| `amadeus` | Amadeus Self-Service Flight Offers Search | `AMADEUS_API_KEY` + `AMADEUS_API_SECRET` |
| `google_flights` | Google Flights vía **SerpAPI** (recomendado, el más confiable) | `SERPAPI_API_KEY` |
| `skyscanner` | Skyscanner vía RapidAPI | `SKYSCANNER_API_KEY` |
| `kayak` | Kayak vía RapidAPI | `KAYAK_API_KEY` |
| `tripcom` | Trip.com vía RapidAPI | `TRIPCOM_API_KEY` |
| `expedia` | Expedia vía RapidAPI | `EXPEDIA_API_KEY` |
| `despegar` | API de afiliados de Despegar | `DESPEGAR_API_KEY` |

Para agregar una fuente nueva: crear una clase que herede de `BaseProvider`,
implementar `name`, `is_configured` y `_search`, y registrarla en
`app/providers/registry.py`.

## Instalación

### Requisitos

- Docker y Docker Compose (v2)
- Al menos un proveedor configurado (`TRAVELPAYOUTS_TOKEN`, `AMADEUS_*` o `SERPAPI_API_KEY`)
- `OPENAI_API_KEY` para el informe con IA (opcional pero recomendado)

### Pasos

```bash
git clone <repo> flight-monitor
cd flight-monitor
cp .env.example .env
# Editar .env: claves de API, SMTP, Telegram, password de Postgres
docker compose up -d --build
```

La app queda disponible en `http://localhost` (Nginx → FastAPI). Las
migraciones de Alembic se aplican automáticamente al arrancar el contenedor.

- **Dashboard:** `http://localhost/`
- **Documentación de la API (Swagger):** `http://localhost/docs`

### Desarrollo local (sin Docker)

```bash
python -m venv .venv
.venv\Scripts\activate            # Windows  ·  source .venv/bin/activate en Linux
pip install -r requirements-dev.txt
# Levantar solo Postgres:
docker compose up -d db
set DATABASE_URL=postgresql+psycopg2://flights:flights@localhost:5432/flights
alembic upgrade head
uvicorn app.main:app --reload
```

### Pruebas

```bash
pip install -r requirements-dev.txt
pytest
```

Las pruebas usan SQLite en memoria: no necesitan Postgres ni claves de API.

## Configuración

Todas las variables viven en `.env` (ver `.env.example` comentado). Las más
importantes:

| Variable | Descripción | Default |
|---|---|---|
| `DATABASE_URL` | Conexión SQLAlchemy a Postgres | (la arma docker-compose) |
| `TIMEZONE` / `SCHEDULE_HOUR` | Cron de la búsqueda diaria | `America/Argentina/Buenos_Aires` / `9` |
| `SEARCH_ORIGINS` / `SEARCH_DESTINATIONS` | Aeropuertos IATA | `EZE,ASU` / `NRT,HND,KIX,NGO,FUK,CTS` |
| `SEARCH_YEAR` / `SEARCH_MONTH` | Mes objetivo | `2027` / `3` |
| `STAY_MIN_DAYS` / `STAY_MAX_DAYS` | Estadía | `20` / `25` |
| `MAX_COMBINATIONS_PER_RUN` | Límite de consultas por corrida (0 = todas) | `0` |
| `DEPARTURE_STEP_DAYS` / `STAY_STEP_DAYS` | Muestreo de fechas para ahorrar cuota | `1` / `1` |
| `MIN_BAGGAGE_KG` / `MAX_STOPS` / `MAX_LAYOVER_MINUTES` | Filtros | `23` / `2` / `480` |
| `LAYOVER_SAVINGS_THRESHOLD_USD` | Ahorro que justifica escala > 8 h | `250` |
| `PRICE_DROP_ALERT_USD` / `ERROR_FARE_RATIO` | Umbrales de alerta | `100` / `0.6` |
| `OPENAI_API_KEY` / `AI_MODEL` | Informe con OpenAI | — / `gpt-4.1-mini` |

> ⚠️ **Cuotas de API:** la búsqueda completa son 2 orígenes × 6 destinos × 31
> salidas × 6 estadías = **2232 consultas por proveedor por día**. SerpAPI
> gratuito da 250 búsquedas/mes. Usá `MAX_COMBINATIONS_PER_RUN`,
> `DEPARTURE_STEP_DAYS` (p. ej. `3`) y `STAY_STEP_DAYS` (p. ej. `2`) para
> ajustar el volumen a tu plan.

## Obtención de claves API

| Servicio | Cómo obtenerla |
|---|---|
| **Travelpayouts / Aviasales Data API** | Registrarse en <https://www.travelpayouts.com/> y usar el token del perfil. La Data API es abierta para partners con token; la Search API real-time exige requisitos adicionales. |
| **Amadeus** | Crear cuenta en <https://developers.amadeus.com/>. Tiene cuota gratuita mensual en producción y pago por uso por encima de ese límite. |
| **SerpAPI** | Crear cuenta en <https://serpapi.com> → *Manage API key*. Plan gratuito disponible. |
| **RapidAPI** (Skyscanner/Kayak/Trip.com/Expedia) | Crear cuenta en <https://rapidapi.com>, suscribirse a la API correspondiente y copiar la `X-RapidAPI-Key`. Si el host difiere del default, ajustar `*_API_HOST` en `.env`. |
| **Despegar** | Solicitar acceso al programa de afiliados en <https://developers.despegar.com>. |
| **OpenAI** | Crear una API key en <https://platform.openai.com/api-keys>. |
| **Telegram** | Hablar con [@BotFather](https://t.me/BotFather) → `/newbot` → copiar el token. Para el `chat_id`: escribirle al bot y consultar `https://api.telegram.org/bot<TOKEN>/getUpdates`. |
| **SMTP (Gmail)** | Activar verificación en 2 pasos y generar una *App Password* en <https://myaccount.google.com/apppasswords>. Usar `SMTP_HOST=smtp.gmail.com`, `SMTP_PORT=587`. |

## Uso

### Automático

El scheduler corre la búsqueda todos los días a las 09:00 (AR). El flujo:

1. Genera todas las combinaciones de fechas de marzo 2027 (estadía 20-25 días).
2. Consulta todos los proveedores habilitados.
3. Filtra: solo economy, ≥23 kg despachados incluidos, ≤2 escalas, y escalas
   > 8 h solo si ahorran más de USD 250.
4. Guarda **todas** las ofertas en `flights` (histórico inmutable, nunca se
   sobreescribe).
5. Compara contra el histórico: variación absoluta/%, mín/máx/promedio.
6. Dispara alertas inmediatas (Telegram + email) si: baja > USD 100, nuevo
   mínimo histórico, o error fare (precio < 60 % del promedio).
7. Calcula el score (precio 45 % · duración 20 % · escalas 20 % · aerolínea
   15 %), guarda el ranking en `daily_best`.
8. Genera el informe con OpenAI (resumen ejecutivo, mejor compra, mejor
   precio/calidad, ofertas destacadas, comparación con días anteriores y
   recomendación: comprar ahora / esperar / seguir monitoreando) y lo envía.

### Manual

Botón **"Ejecutar búsqueda"** en el dashboard, o:

```bash
curl -X POST http://localhost/api/search/run
```

### API REST

| Método | Endpoint | Descripción |
|---|---|---|
| `GET` | `/api/search` | Búsqueda filtrable (`origin`, `destination`, `provider`, `airline`, `month=YYYY-MM`, `max_price`, `q`, `limit`, `offset`) |
| `POST` | `/api/search/run` | Dispara la búsqueda completa en segundo plano |
| `GET` | `/api/flights` | Histórico (filtros: `search_date`, `origin`, `destination`, `provider`) |
| `GET` | `/api/best` | Ranking del día (`day`, `limit`) |
| `GET` | `/api/alerts` | Alertas (`type`, `limit`, `offset`) |
| `GET` | `/api/stats` | KPIs, histórico para el gráfico y catálogos de filtros |
| `GET` | `/api/health` | Healthcheck |

## Despliegue

### Producción con Docker Compose

```bash
docker compose up -d --build     # build + arranque
docker compose logs -f app       # logs de la aplicación
docker compose ps                # estado y healthchecks
docker compose pull && docker compose up -d --build   # actualizar
```

Nginx expone el puerto `80` (configurable con `HTTP_PORT`). Para HTTPS,
poner un certificado en `nginx.conf` o un proxy externo (Caddy, Traefik,
Cloudflare Tunnel).

### Migraciones

```bash
# Se aplican solas al arrancar; para correrlas a mano:
docker compose exec app alembic upgrade head
# Nueva migración tras cambiar modelos:
docker compose exec app alembic revision --autogenerate -m "descripcion"
```

## Backup

```bash
# Backup completo de la base
docker compose exec db pg_dump -U flights -d flights -Fc > backup_$(date +%F).dump

# Restauración
docker compose exec -T db pg_restore -U flights -d flights --clean < backup_2026-07-14.dump
```

Backup diario automático (cron del host):

```cron
0 3 * * * cd /ruta/flight-monitor && docker compose exec -T db pg_dump -U flights -d flights -Fc > backups/flights_$(date +\%F).dump
```

Los logs rotan solos (Loguru: 10 MB por archivo, 30 días de retención,
comprimidos en `logs/`).

## Solución de problemas

| Síntoma | Causa probable |
|---|---|
| "Ningún proveedor está configurado" en logs | Faltan API keys en `.env` |
| La búsqueda no corre a las 09:00 | Revisar `TIMEZONE`, `SCHEDULER_ENABLED=true` y los logs del contenedor |
| Sin informe IA | Falta `OPENAI_API_KEY`; ver errores `AIServiceError` en logs |
| Notificaciones no llegan | Ver `TELEGRAM_*` / `SMTP_*`; los errores quedan logueados sin frenar el run |
| Se agota la cuota de SerpAPI | Bajar `MAX_COMBINATIONS_PER_RUN` o subir `DEPARTURE_STEP_DAYS` |
