from fastapi import APIRouter

from src.v1.routers.chat import ChatRouter


class V1Router(APIRouter):
    def __init__(self):
        super().__init__(prefix="/v1")
        self.include_router(ChatRouter())
