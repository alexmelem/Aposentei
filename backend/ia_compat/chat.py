"""Conversa com LLM (texto, arquivos, imagens e geração de imagem) via LiteLLM."""
import base64
from dataclasses import dataclass
from typing import Any, Dict, List, Optional

from . import parametros


class ChatError(Exception):
    pass


@dataclass
class Usage:
    input_tokens: int = 0
    output_tokens: int = 0
    total_tokens: int = 0


@dataclass
class TextDelta:
    content: str


@dataclass
class StreamDone:
    finish_reason: str = "stop"
    usage: Optional[Usage] = None


class FileContent:
    def __init__(self, content_type: str, file_content_base64: str) -> None:
        self.content_type = content_type
        self.file_content_base64 = file_content_base64


class ImageContent(FileContent):
    def __init__(self, image_base64: str) -> None:
        super().__init__("image", image_base64)

    @staticmethod
    def get_mime_type(b64: str) -> str:
        cab = base64.b64decode(b64[:32] + "=" * (-len(b64[:32]) % 4))
        if cab.startswith(b"\x89PNG"):
            return "image/png"
        if cab[:4] == b"RIFF" and cab[8:12] == b"WEBP":
            return "image/webp"
        if cab.startswith(b"GIF8"):
            return "image/gif"
        return "image/jpeg"


class FileContentWithMimeType(FileContent):
    def __init__(self, mime_type: str, file_path: str) -> None:
        with open(file_path, "rb") as f:
            super().__init__(mime_type, base64.b64encode(f.read()).decode())


class UserMessage:
    def __init__(self, text: Optional[str] = None, file_contents: Optional[List[FileContent]] = None) -> None:
        self.text = text
        self.file_contents = file_contents or []


def _usage(raw: Any) -> Usage:
    u = getattr(raw, "usage", None)
    if u is None:
        return Usage()
    i = getattr(u, "prompt_tokens", None) or getattr(u, "input_tokens", 0) or 0
    o = getattr(u, "completion_tokens", None) or getattr(u, "output_tokens", 0) or 0
    return Usage(i, o, getattr(u, "total_tokens", i + o) or i + o)


class LlmChat:
    def __init__(self, api_key: str, session_id: str, system_message: str, initial_messages: Optional[List[Dict[str, Any]]] = None,
                 custom_headers: Optional[Dict[str, str]] = None):
        self.api_key, self.session_id, self.custom_headers = api_key, session_id, custom_headers or {}
        self.messages: List[Dict[str, Any]] = initial_messages or [{"role": "system", "content": system_message}]
        self.provider, self.model, self.extra_params = "openai", "gpt-5.2", {}

    def with_model(self, provider: str, model: str) -> "LlmChat":
        self.provider, self.model = provider, model
        return self

    def with_params(self, **params) -> "LlmChat":
        self.extra_params.update(params)
        return self

    def _params(self, messages) -> dict:
        return {**parametros(self.provider, self.model, self.api_key, self.custom_headers), "messages": messages, **self.extra_params}

    def _add_user(self, m: UserMessage):
        """Texto e anexos numa única mensagem do usuário (os provedores nativos exigem papéis alternados)."""
        partes = [{"type": "text", "text": m.text}] if m.text else []
        for c in m.file_contents:
            if c.content_type == "image":
                url = f"data:{ImageContent.get_mime_type(c.file_content_base64)};base64,{c.file_content_base64}"
                partes.append({"type": "image_url", "image_url": {"url": url}})
            else:
                partes.append({"type": "file", "file": {"file_data": f"data:{c.content_type};base64,{c.file_content_base64}"}})
        if partes:
            self.messages.append({"role": "user", "content": partes})

    def _extract_usage(self, raw: Any) -> Usage:
        return _usage(raw)

    async def _execute_completion(self, messages: List[Dict[str, Any]]) -> Any:
        import litellm
        return await litellm.acompletion(**self._params(messages))

    async def send_message(self, user_message: UserMessage) -> str:
        self._add_user(user_message)
        try:
            r = await self._execute_completion(self.messages)
            texto = r.choices[0].message.content if r.choices and r.choices[0].message else None
        except Exception as e:
            raise ChatError(f"Failed to generate chat completion: {e}") from e
        if texto is None:
            raise ChatError("resposta vazia")
        self.messages.append({"role": "assistant", "content": texto})
        return texto

    async def stream_message(self, user_message: Optional[UserMessage] = None):
        import litellm
        if user_message is not None:
            self._add_user(user_message)
        try:
            stream = await litellm.acompletion(**self._params(self.messages), stream=True, stream_options={"include_usage": True})
        except Exception as e:
            raise ChatError(f"Failed to start streaming completion: {e}") from e
        buf, usage, fim = [], None, "stop"
        async for ch in stream:
            if getattr(ch, "usage", None):
                usage = _usage(ch)
            for c in getattr(ch, "choices", None) or []:
                d = getattr(c, "delta", None)
                t = getattr(d, "content", None) if d else None
                if t:
                    buf.append(t)
                    yield TextDelta(t)
                if getattr(c, "finish_reason", None):
                    fim = c.finish_reason
        self.messages.append({"role": "assistant", "content": "".join(buf)})
        yield StreamDone(fim, usage)

    async def send_message_multimodal_response(self, user_message: UserMessage):
        """Texto e imagens da resposta (geração de imagem do Gemini): imagens = [{"mime_type", "data" (base64)}]."""
        self._add_user(user_message)
        try:
            r = await self._execute_completion(self.messages)
        except Exception as e:
            raise ChatError(f"Failed to generate multimodal completion: {e}") from e
        texto, imgs = None, []
        msg = r.choices[0].message if r.choices else None
        if msg is not None:
            for im in getattr(msg, "images", None) or []:
                url = (im.get("image_url") or {}).get("url", "") if isinstance(im, dict) else ""
                if url.startswith("data:") and ";base64," in url:
                    mt, data = url.split(";base64,", 1)
                    imgs.append({"mime_type": mt[5:], "data": data})
            texto = msg.content
        if texto:
            self.messages.append({"role": "assistant", "content": texto})
        return texto, imgs
