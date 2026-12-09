"""LLM providers. Every agent call returns a validated Pydantic object.

Provider is chosen automatically: Groq if GROQ_API_KEY is set, otherwise Claude.
Force one with LLM_PROVIDER=groq|claude.
"""
from __future__ import annotations

import asyncio
import json
import logging
import os
import re
from typing import Protocol, TypeVar

from pydantic import BaseModel, ValidationError

from .config import EFFORT, MODEL, USE_FALLBACKS

T = TypeVar("T", bound=BaseModel)
log = logging.getLogger("civora.llm")

GROQ_MODEL = os.getenv("GROQ_MODEL", "qwen/qwen3.8-27b")
GROQ_CONCURRENCY = int(os.getenv("GROQ_CONCURRENCY", "3"))  # free tier has low tokens-per-minute limits


THINK = re.compile(r"<think>.*?</think>", re.S)


class LLMError(RuntimeError):
    pass


class LLM(Protocol):
    model: str

    async def structured(self, system: str, context: str, user: str, schema: type[T]) -> T: ...


def provider() -> str:
    forced = os.getenv("LLM_PROVIDER", "").lower()
    if forced in ("groq", "claude"):
        return forced
    return "claude" if os.getenv("ANTHROPIC_API_KEY", "").startswith("sk-ant-") and not os.getenv("GROQ_API_KEY") else "groq"


def default_llm() -> LLM:
    return GroqLLM() if provider() == "groq" else ClaudeLLM()


def current_model() -> str:
    return GROQ_MODEL if provider() == "groq" else MODEL


def _compact_schema(schema: type[BaseModel]) -> str:
    """JSON schema without titles, minified (fewer prompt tokens)."""
    def strip(x):
        if isinstance(x, dict):
            return {k: strip(v) for k, v in x.items() if k != "title"}
        if isinstance(x, list):
            return [strip(v) for v in x]
        return x
    return json.dumps(strip(schema.model_json_schema()), separators=(",", ":"))


# Each Groq model has its own rate limit: when one is rate-limited, spill over to the next.
GROQ_MODELS = [m.strip() for m in os.getenv("GROQ_MODELS", f"{GROQ_MODEL},openai/gpt-oss-120b,openai/gpt-oss-20b").split(",") if m.strip()]


class GroqLLM:
    """Groq with JSON mode; output is validated against the Pydantic schema."""

    _sem: asyncio.Semaphore | None = None
    _cooldown: dict[str, float] = {}  # model -> time when it may be used again

    def __init__(self, model: str = GROQ_MODEL):
        import groq

        self.groq = groq
        self.client = groq.AsyncGroq(max_retries=2)
        self.model = model
        self.models = [model] + [m for m in GROQ_MODELS if m != model]

    @staticmethod
    def _extra(model: str) -> dict:
        m = model.lower()
        if "qwen" in m:
            return {"reasoning_effort": "none"}
        if "gpt-oss" in m:
            return {"reasoning_effort": "low", "include_reasoning": False}
        return {}

    async def _call(self, messages: list, max_tokens: int):
        """Try models in order, skipping ones that are cooling down after a rate limit."""
        loop = asyncio.get_running_loop()
        deadline = loop.time() + 900  # thorough mode: wait out rate limits instead of failing
        while True:
            now = loop.time()
            for model in self.models:
                if GroqLLM._cooldown.get(model, 0) > now:
                    continue
                try:
                    async with GroqLLM._sem:
                        return await self.client.chat.completions.create(
                            model=model, messages=messages, temperature=0.3, max_completion_tokens=max_tokens,
                            response_format={"type": "json_object"}, **self._extra(model),
                        )
                except self.groq.RateLimitError as e:
                    retry = 10.0
                    try:
                        retry = float(e.response.headers.get("retry-after", retry))
                    except (TypeError, ValueError):
                        pass
                    GroqLLM._cooldown[model] = loop.time() + retry
                    log.info("Groq %s rate-limited; cooling down %.0fs", model, retry)
            if loop.time() > deadline:
                raise LLMError("All Groq models are rate-limited. Wait a minute and try again, or use 8 rounds.")
            wait = max(0.5, min(GroqLLM._cooldown.values()) - loop.time())
            await asyncio.sleep(min(wait, 15))

    async def structured(self, system: str, context: str, user: str, schema: type[T]) -> T:
        if GroqLLM._sem is None:
            GroqLLM._sem = asyncio.Semaphore(GROQ_CONCURRENCY)
        messages = [
            {"role": "system", "content": f"{system}\n\n{context}".strip()},
            {"role": "user", "content": f"{user}\n\nRespond with ONLY a JSON object matching this JSON schema (all fields required):\n{_compact_schema(schema)}"},
        ]
        max_tokens = 4000 if schema.__name__.startswith("AllAgents") else 1500
        last_err = ""
        for attempt in range(3):
            if last_err:
                messages.append({"role": "user", "content": f"Your previous JSON was invalid: {last_err[:400]}. Return corrected JSON only."})
            try:
                resp = await self._call(messages, max_tokens)
            except self.groq.AuthenticationError as e:
                raise LLMError("Groq authentication failed. Check GROQ_API_KEY in backend/.env.") from e
            except self.groq.APIStatusError as e:
                if e.status_code == 400 and attempt < 2:  # e.g. JSON generation failed server-side
                    last_err = str(e)
                    continue
                raise LLMError(f"Groq API error {e.status_code}: {e}") from e
            except self.groq.APIConnectionError as e:
                raise LLMError("Could not reach the Groq API (check your internet connection).") from e
            u = resp.usage
            log.info("Groq %s %s: %s in / %s out tokens", resp.model, schema.__name__, u.prompt_tokens, u.completion_tokens)
            text = THINK.sub("", resp.choices[0].message.content or "").strip()
            try:
                return schema.model_validate_json(text)
            except ValidationError as e:
                last_err = str(e)
        raise LLMError(f"Groq returned invalid JSON for {schema.__name__} after 3 attempts.")


class ClaudeLLM:
    """Claude with structured outputs (`system` = agent instructions, `context` = cached evidence dossier)."""

    def __init__(self, model: str = MODEL, effort: str = EFFORT):
        import anthropic

        self.anthropic = anthropic
        self.client = anthropic.AsyncAnthropic()
        self.model = model
        self.effort = effort

    async def structured(self, system: str, context: str, user: str, schema: type[T]) -> T:
        anthropic = self.anthropic
        system_blocks = [{"type": "text", "text": system}]
        if context:
            system_blocks.append({"type": "text", "text": context, "cache_control": {"type": "ephemeral"}})
        kwargs: dict = dict(
            model=self.model, max_tokens=16000, system=system_blocks,
            messages=[{"role": "user", "content": user}],
            output_format=schema, output_config={"effort": self.effort},
        )
        if USE_FALLBACKS:
            kwargs.update(betas=["server-side-fallback-2026-07-01"], fallbacks="default")
        try:
            resp = await self.client.beta.messages.parse(**kwargs)
        except anthropic.AuthenticationError as e:
            raise LLMError("Anthropic authentication failed. Set ANTHROPIC_API_KEY.") from e
        except anthropic.RateLimitError as e:
            raise LLMError("Anthropic rate limit reached. Try again shortly.") from e
        except anthropic.APIStatusError as e:
            raise LLMError(f"Anthropic API error {e.status_code}: {e.message}") from e
        except anthropic.APIConnectionError as e:
            raise LLMError("Could not reach the Anthropic API.") from e
        if resp.stop_reason == "refusal":
            raise LLMError("The model declined this request (refusal).")
        if resp.stop_reason == "max_tokens":
            raise LLMError("The model response was cut off (max_tokens).")
        if resp.parsed_output is None:
            raise LLMError("The model returned no structured output.")
        return resp.parsed_output
