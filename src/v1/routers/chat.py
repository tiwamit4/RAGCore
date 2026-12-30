from typing import Annotated

from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse

from src.v1.controllers.chat import ChatController
from src.v1.dependencies import ChatDependencies
from src.v1.schemas.chat import ChatRequest


class ChatRouter(APIRouter):
    def __init__(self):
        super().__init__(prefix="/chat")
        self.add_api_route(
            "/stream", self.chat, methods=["POST"], response_class=StreamingResponse
        )

    async def chat(
        self,
        request: ChatRequest,
        controller: Annotated[ChatController, Depends(ChatDependencies.controller)],
    ) -> StreamingResponse:
        content = await controller.stream(request.message)
        return StreamingResponse(content, media_type="text/plain")
