from contextlib import asynccontextmanager

from fastapi import FastAPI

from src.logger import RequestLoggingMiddleware, log
from src.v1.router import V1Router


class Application(FastAPI):
    def __init__(self):
        super().__init__(lifespan=self.lifespan)
        self.add_middleware(RequestLoggingMiddleware)
        self.include_router(V1Router())

    @staticmethod
    @asynccontextmanager
    async def lifespan(app: FastAPI):
        log.info("API started")
        try:
            yield
        finally:
            log.info("API stopped")
