from __future__ import annotations

from prometheus_client import Counter, Histogram


# HTTP общие метрики
http_requests_total = Counter(
	"mitai_http_requests_total",
	"Всего HTTP запросов",
	["method", "path", "status"],
)

http_request_duration_seconds = Histogram(
	"mitai_http_request_duration_seconds",
	"Длительность HTTP запросов в секундах",
	["method", "path", "status"],
	# типичные buckets для веб-запросов
	buckets=(0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0),
)


# Telegram webhook
webhook_updates_total = Counter(
	"mitai_webhook_updates_total",
	"Обработанные Telegram webhook обновления",
	["ok"],
)


# Routing решения
routing_text_decisions_total = Counter(
	"mitai_routing_text_decisions_total",
	"Решения роутинга текста по tier/фоллбеку",
	["tier", "fell_back"],
)


# S3 presign
s3_presign_requests_total = Counter(
	"mitai_s3_presign_requests_total",
	"Количество presign запросов к S3",
	["op"],  # put|get
)


# Usage логи
usage_logs_total = Counter(
	"mitai_usage_logs_total",
	"Количество записей usage логов",
	[],
)


def record_http_request(method: str, path: str, status: int, duration_seconds: float) -> None:
	label_status = str(status)
	http_requests_total.labels(method=method, path=path, status=label_status).inc()
	http_request_duration_seconds.labels(method=method, path=path, status=label_status).observe(duration_seconds)


def inc_webhook_update(ok: bool) -> None:
	webhook_updates_total.labels(ok="true" if ok else "false").inc()


def inc_routing_text_decision(tier: int, fell_back: bool) -> None:
	routing_text_decisions_total.labels(tier=str(tier), fell_back="true" if fell_back else "false").inc()


def inc_s3_presign(op: str) -> None:
	s3_presign_requests_total.labels(op=op).inc()


def inc_usage_logged() -> None:
	usage_logs_total.inc()


