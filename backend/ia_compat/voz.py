"""Voz: transcrição (fala para texto) e leitura em voz alta (texto para fala), modelos da OpenAI via LiteLLM."""
from types import SimpleNamespace

from . import parametros


class OpenAISpeechToText:
    def __init__(self, api_key: str = ""):
        self.api_key = api_key

    async def transcribe(self, file, model: str = "whisper-1", language: str | None = None, response_format: str = "json", prompt: str | None = None, **_):
        from litellm import atranscription
        p = parametros("openai", model, self.api_key)
        r = await atranscription(**p, file=file, response_format=response_format, **({"language": language} if language else {}), **({"prompt": prompt} if prompt else {}))
        return r if hasattr(r, "text") else SimpleNamespace(text=(r or {}).get("text", "") if isinstance(r, dict) else str(r))


class OpenAITextToSpeech:
    def __init__(self, api_key: str = ""):
        self.api_key = api_key

    async def generate_speech(self, text: str, model: str = "tts-1", voice: str = "alloy", speed: float = 1.0, response_format: str = "mp3", instructions: str | None = None) -> bytes:
        from litellm import aspeech
        p = parametros("openai", model, self.api_key)
        extra = {**({"speed": speed} if speed != 1.0 else {}), **({"response_format": response_format} if response_format != "mp3" else {}),
                 **({"instructions": instructions} if instructions else {})}
        r = await aspeech(**p, input=text, voice=voice, **extra)
        return r.content if hasattr(r, "content") else r.read() if hasattr(r, "read") else bytes(r)
