"""Unified LLM client supporting free-tier providers: Gemini, Groq, and local Ollama."""

from __future__ import annotations

import json
import re
import time
from typing import TypeVar

from pydantic import BaseModel, ValidationError

from verifin.config import Settings, settings

T = TypeVar("T", bound=BaseModel)


def _describe_flat_fields(response_model: type[BaseModel]) -> str:
    """Build a flat, unambiguous JSON field guide so models never echo a 'properties' wrapper."""
    schema = response_model.model_json_schema()
    props = schema.get("properties", {})
    required = set(schema.get("required", []))
    lines: list[str] = []
    for name, meta in props.items():
        field_type = meta.get("type")
        if "enum" in meta:
            type_desc = f"one of {meta['enum']}"
        elif field_type == "array":
            item_type = meta.get("items", {}).get("type", "any")
            type_desc = f"array of {item_type}"
        else:
            type_desc = str(field_type or "string")
        req_tag = "required" if name in required else "optional"
        desc = meta.get("description", "")
        suffix = f" — {desc}" if desc else ""
        lines.append(f'  "{name}": <{type_desc}, {req_tag}>{suffix}')
    return "{\n" + "\n".join(lines) + "\n}"


def parse_structured_json(raw: str, response_model: type[T]) -> T:
    """Robustly extract, unwrap, and validate JSON from LLM responses."""
    cleaned = raw.strip()
    if cleaned.startswith("```"):
        lines = cleaned.splitlines()
        cleaned = "\n".join(lines[1:-1] if lines[-1].strip() == "```" else lines[1:]).strip()

    # Extract outermost JSON object if extra prose surrounds it
    if not cleaned.startswith("{"):
        match = re.search(r"\{.*\}", cleaned, re.DOTALL)
        if match:
            cleaned = match.group(0)

    data = json.loads(cleaned)

    # Unwrap accidental JSON-Schema wrapper like {"properties": {"route": "sql", ...}}
    model_fields = set(response_model.model_fields.keys())
    if isinstance(data, dict) and not (model_fields & set(data.keys())):
        for wrapper_key in ("properties", "data", "result", "output"):
            inner = data.get(wrapper_key)
            if isinstance(inner, dict) and (model_fields & set(inner.keys())):
                data = inner
                break

    return response_model.model_validate(data)


def _is_retryable_error(exc: Exception) -> bool:
    msg = f"{type(exc).__name__} {exc}".lower()
    return any(
        token in msg
        for token in (
            "429", "502", "503", "504",
            "rate limit", "rate_limit", "resource_exhausted",
            "too many requests", "unavailable", "high demand", "overloaded",
            "disconnected", "remoteprotocolerror", "connecterror",
            "readerror", "timeout", "timed out", "connection reset",
        )
    )


class FreeLLMClient:
    """Thin abstraction over Gemini Free Tier, Groq Free Tier, and local Ollama."""

    def __init__(self, cfg: Settings | None = None, max_retries: int = 3) -> None:
        self.cfg = cfg or settings
        self.provider = self.cfg.llm_provider
        self.max_retries = max_retries

    @property
    def model_name(self) -> str:
        if self.provider == "gemini":
            return self.cfg.gemini_model
        if self.provider == "groq":
            return self.cfg.groq_model
        return self.cfg.ollama_model

    def generate(self, system_prompt: str, user_prompt: str, temperature: float = 0.0) -> str:
        """Generate plain text completion using the configured free provider."""
        return self._call_with_retry(
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            temperature=temperature,
            response_model=None,
            json_mode=False,
        )

    def generate_structured(
        self,
        system_prompt: str,
        user_prompt: str,
        response_model: type[T],
        temperature: float = 0.0,
    ) -> T:
        """Generate a JSON response validated against a Pydantic model with auto-repair retry."""
        field_guide = _describe_flat_fields(response_model)
        augmented_system = (
            f"{system_prompt}\n\n"
            "Respond ONLY with a single flat JSON object using these exact top-level keys:\n"
            f"{field_guide}\n"
            "IMPORTANT: Put the keys directly at the top level of the JSON object. "
            "Do NOT wrap them inside a 'properties' object, and do NOT include markdown fences."
        )

        last_error: Exception | None = None
        prompt_to_send = user_prompt

        for attempt in range(2):
            raw = self._call_with_retry(
                system_prompt=augmented_system,
                user_prompt=prompt_to_send,
                temperature=temperature,
                response_model=response_model,
                json_mode=True,
            )
            try:
                return parse_structured_json(raw, response_model)
            except (json.JSONDecodeError, ValidationError) as exc:
                last_error = exc
                if attempt == 0:
                    prompt_to_send = (
                        f"{user_prompt}\n\n"
                        f"Your previous JSON output failed validation with error:\n{exc}\n"
                        f"Previous output:\n{raw}\n\n"
                        "Return ONLY a corrected flat JSON object with the exact required keys."
                    )

        raise RuntimeError(
            f"Failed to parse structured output for {response_model.__name__}: {last_error}"
        ) from last_error

    def _call_with_retry(
        self,
        system_prompt: str,
        user_prompt: str,
        temperature: float,
        response_model: type[BaseModel] | None,
        json_mode: bool,
    ) -> str:
        """Retry free-tier rate-limit (HTTP 429) responses with exponential backoff."""
        for attempt in range(self.max_retries):
            try:
                if self.provider == "gemini":
                    return self._call_gemini(
                        system_prompt=system_prompt,
                        user_prompt=user_prompt,
                        temperature=temperature,
                        response_model=response_model,
                        json_mode=json_mode,
                    )
                if self.provider == "groq":
                    return self._call_openai_compat(
                        base_url="https://api.groq.com/openai/v1",
                        api_key=self.cfg.groq_api_key,
                        model=self.cfg.groq_model,
                        system_prompt=system_prompt,
                        user_prompt=user_prompt,
                        temperature=temperature,
                        json_mode=json_mode,
                    )
                return self._call_openai_compat(
                    base_url=self.cfg.ollama_base_url,
                    api_key="ollama",
                    model=self.cfg.ollama_model,
                    system_prompt=system_prompt,
                    user_prompt=user_prompt,
                    temperature=temperature,
                    json_mode=json_mode,
                )
            except Exception as exc:
                if _is_retryable_error(exc) and attempt < self.max_retries - 1:
                    time.sleep(2.0 * (2**attempt))
                    continue
                raise
        raise RuntimeError("Exceeded max retries calling LLM provider.")

    def _call_gemini(
        self,
        system_prompt: str,
        user_prompt: str,
        temperature: float,
        response_model: type[BaseModel] | None = None,
        json_mode: bool = False,
    ) -> str:
        if not self.cfg.gemini_api_key or self.cfg.gemini_api_key == "your_gemini_api_key_here":
            raise RuntimeError(
                "GEMINI_API_KEY belum diisi. Dapatkan API key gratis di "
                "https://aistudio.google.com/apikey lalu masukkan ke file .env"
            )
        from google import genai
        from google.genai import types

        client = genai.Client(api_key=self.cfg.gemini_api_key)
        config_kwargs: dict = {
            "system_instruction": system_prompt,
            "temperature": temperature,
        }
        if json_mode:
            config_kwargs["response_mime_type"] = "application/json"
            if response_model is not None:
                config_kwargs["response_schema"] = response_model

        response = client.models.generate_content(
            model=self.cfg.gemini_model,
            contents=user_prompt,
            config=types.GenerateContentConfig(**config_kwargs),
        )
        return response.text or ""

    def _call_openai_compat(
        self,
        base_url: str,
        api_key: str,
        model: str,
        system_prompt: str,
        user_prompt: str,
        temperature: float,
        json_mode: bool = False,
    ) -> str:
        if self.provider == "groq" and (not api_key or api_key == "your_groq_api_key_here"):
            raise RuntimeError(
                "GROQ_API_KEY belum diisi. Dapatkan API key gratis di "
                "https://console.groq.com/keys lalu masukkan ke file .env"
            )
        from openai import OpenAI

        client = OpenAI(base_url=base_url, api_key=api_key)
        kwargs: dict = {
            "model": model,
            "temperature": temperature,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        }
        if json_mode:
            kwargs["response_format"] = {"type": "json_object"}

        resp = client.chat.completions.create(**kwargs)
        return resp.choices[0].message.content or ""
