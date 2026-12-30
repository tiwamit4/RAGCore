import logging
from contextvars import ContextVar
from time import perf_counter
from uuid import uuid4

from starlette.types import ASGIApp, Message, Receive, Scope, Send


class AppLogger(logging.LoggerAdapter):
    request_id = ContextVar("request_id", default="-")

    def process(self, msg, kwargs):
        return f"request_id={self.request_id.get()} {msg}", kwargs

    @classmethod
    def configure(cls):
        logger = logging.getLogger("rag")
        if not logger.handlers:
            handler = logging.StreamHandler()
            handler.setFormatter(
                logging.Formatter("%(asctime)s %(levelname)s %(message)s")
            )
            logger.addHandler(handler)
        logger.setLevel(logging.INFO)
        logger.propagate = False
        return cls(logger)


log = AppLogger.configure()


class RequestLoggingMiddleware:
    def __init__(self, app: ASGIApp):
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        token = log.request_id.set(uuid4().hex)
        started = perf_counter()
        status = 500
        finished = False

        async def track_response(message: Message):
            nonlocal status, finished
            if message["type"] == "http.response.start":
                status = message["status"]
            await send(message)
            if message["type"] == "http.response.body" and not message.get("more_body"):
                finished = True

        try:
            await self.app(scope, receive, track_response)
        finally:
            route = getattr(scope.get("route"), "path", "unmatched")
            if route != "unmatched" and not scope.get("path_params"):
                route = scope["path"]
            level = logging.INFO if finished and status < 500 else logging.ERROR
            log.log(
                level,
                "%s %s status=%d finished=%s duration_ms=%.1f",
                scope["method"],
                route,
                status,
                finished,
                (perf_counter() - started) * 1000,
            )
            log.request_id.reset(token)
