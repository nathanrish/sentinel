"""Language models that write candidates. Another provider needs only another adapter here (ADR-042)."""

from dataclasses import dataclass
from typing import Any, Literal
from typing import Protocol as Interface

import httpx2
from pydantic import SecretStr


@dataclass(frozen=True, slots=True)
class Message:
    role: Literal["system", "user", "assistant"]
    text: str


@dataclass(frozen=True, slots=True)
class Reply:
    text: str
    # What the provider counted, for the question and the answer together. None if it does not say.
    tokens: int | None


class ProviderError(Exception):
    """The model gave no answer. The message holds nothing that was sent."""


class LanguageModel(Interface):
    @property
    def name(self) -> str: ...

    def complete(self, messages: tuple[Message, ...], max_tokens: int) -> Reply: ...


@dataclass(frozen=True)
class OpenAiCompatible:
    """The interface of Ollama, vLLM and llama.cpp for open-weight models, and of many hosted services."""

    address: str
    name: str
    http: httpx2.Client
    key: SecretStr | None = None

    def complete(self, messages: tuple[Message, ...], max_tokens: int) -> Reply:
        body = {
            "model": self.name,
            "messages": [{"role": message.role, "content": message.text} for message in messages],
            "max_tokens": max_tokens,
        }
        headers = {"Authorization": f"Bearer {self.key.get_secret_value()}"} if self.key else {}
        try:
            response = self.http.post(
                f"{self.address.rstrip('/')}/chat/completions", json=body, headers=headers
            )
            if not response.is_success:
                raise ProviderError(f"The model's server answered HTTP {response.status_code}.")
            return _reply(response.json())
        except (httpx2.HTTPError, KeyError, IndexError, TypeError, ValueError) as error:
            raise ProviderError(f"The model gave no usable answer: {type(error).__name__}.") from error


def _reply(answer: dict[str, Any]) -> Reply:
    tokens = (answer.get("usage") or {}).get("total_tokens")
    return Reply(
        text=str(answer["choices"][0]["message"]["content"] or ""),
        tokens=int(tokens) if tokens is not None else None,
    )
