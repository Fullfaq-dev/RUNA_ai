from __future__ import annotations

import json
import logging
import time
import uuid
from typing import Callable

from starlette.types import ASGIApp, Receive, Scope, Send


class JsonRequestLoggingMiddleware:
	def __init__(self, app: ASGIApp, logger: logging.Logger | None = None) -> None:
		self.app = app
		self.logger = logger or logging.getLogger("mitai.api")

	async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
		if scope.get("type") != "http":
			await self.app(scope, receive, send)
			return
		req = scope
		method = req.get("method")
		path = req.get("path")
		headers = {k.decode(): v.decode() for k, v in req.get("headers", [])}
		trace_id = headers.get("x-trace-id") or str(uuid.uuid4())
		start = time.time()

		async def send_wrapper(message):
			if message["type"] == "http.response.start":
				status = message["status"]
				duration_ms = int((time.time() - start) * 1000)
				# Попробуем взять trace_id из OpenTelemetry, если есть
				otel_trace_id = None
				try:
					from opentelemetry import trace as ot_trace
					span = ot_trace.get_current_span()
					ctx = span.get_span_context()
					if ctx and ctx.trace_id:
						otel_trace_id = format(ctx.trace_id, "032x")
				except Exception:
					pass
				self.logger.info(json.dumps({
					"trace_id": otel_trace_id or trace_id,
					"method": method,
					"path": path,
					"status": status,
					"duration_ms": duration_ms,
				}))
				# метрики HTTP
				try:
					from apps.api.src.lib.metrics import record_http_request
					record_http_request(method, path, status, duration_ms / 1000.0)
				except Exception:
					pass
			await send(message)

		scope.setdefault("state", {})
		scope["state"]["trace_id"] = trace_id
		await self.app(scope, receive, send_wrapper)
