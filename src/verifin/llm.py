"""Unified LLM client with cost-aware model routing and automatic cross-provider failover."""

from __future__ import annotations

import json
import re
import time
from typing import TypeVar

from pydantic import BaseModel, ValidationError

from verifin.cache.router import ModelRouter, ModelTarget, TaskTier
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


def _is_immediate_failover_error(exc: Exception) -> bool:
    """Errors where retrying the same model immediately is pointless (RPD/OTPM/404)."""
    msg = f"{type(exc).__name__} {exc}".lower()
    return any(
        token in msg
        for token in (
            "requests per day",
            "rpd",
            "otpm",
            "output tokens per minute",
            "404",
            "does not exist",
            "not found",
        )
    )


def _is_retryable_error(exc: Exception) -> bool:
    msg = f"{type(exc).__name__} {exc}".lower()
    return any(
        token in msg
        for token in (
            "429",
            "502",
            "503",
            "504",
            "rate limit",
            "rate_limit",
            "resource_exhausted",
            "too many requests",
            "unavailable",
            "high demand",
            "overloaded",
            "disconnected",
            "remoteprotocolerror",
            "connecterror",
            "readerror",
            "timeout",
            "timed out",
            "connection reset",
        )
    )


class FreeLLMClient:
    """Resilient LLM client supporting Gemini, Groq, Ollama, fast/strong routing, and failover."""

    def __init__(self, cfg: Settings | None = None, max_retries: int = 3) -> None:
        self.cfg = cfg or settings
        self.provider = self.cfg.llm_provider
        self.max_retries = max_retries
        self.router = ModelRouter(self.cfg)
        self.last_provider_label: str = f"{self.provider}:{self.model_name}"
        self.last_tier: TaskTier = "fast"
        self.last_fallback_used: bool = False

    @property
    def model_name(self) -> str:
        if self.provider == "gemini":
            return self.cfg.gemini_model
        if self.provider == "groq":
            return self.cfg.groq_model
        return self.cfg.ollama_model

    def generate(
        self,
        system_prompt: str,
        user_prompt: str,
        temperature: float = 0.0,
        tier: TaskTier = "fast",
    ) -> str:
        """Generate plain text completion using routed model with automatic failover."""
        return self._call_with_failover(
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            temperature=temperature,
            response_model=None,
            json_mode=False,
            tier=tier,
        )

    def generate_structured(
        self,
        system_prompt: str,
        user_prompt: str,
        response_model: type[T],
        temperature: float = 0.0,
        tier: TaskTier = "fast",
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
            raw = self._call_with_failover(
                system_prompt=augmented_system,
                user_prompt=prompt_to_send,
                temperature=temperature,
                response_model=response_model,
                json_mode=True,
                tier=tier if attempt == 0 else "strong",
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

    def _invoke_target(
        self,
        target: ModelTarget,
        system_prompt: str,
        user_prompt: str,
        temperature: float,
        response_model: type[BaseModel] | None,
        json_mode: bool,
    ) -> str:
        if target.provider == "gemini":
            return self._call_gemini(
                model=target.model,
                system_prompt=system_prompt,
                user_prompt=user_prompt,
                temperature=temperature,
                response_model=response_model,
                json_mode=json_mode,
            )
        if target.provider == "groq":
            return self._call_openai_compat(
                provider_name="groq",
                base_url="https://api.groq.com/openai/v1",
                api_key=self.cfg.groq_api_key,
                model=target.model,
                system_prompt=system_prompt,
                user_prompt=user_prompt,
                temperature=temperature,
                json_mode=json_mode,
            )
        return self._call_openai_compat(
            provider_name="ollama",
            base_url=self.cfg.ollama_base_url,
            api_key="ollama",
            model=target.model,
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            temperature=temperature,
            json_mode=json_mode,
        )

    def _call_with_failover(
        self,
        system_prompt: str,
        user_prompt: str,
        temperature: float,
        response_model: type[BaseModel] | None,
        json_mode: bool,
        tier: TaskTier = "fast",
    ) -> str:
        """Execute across routed primary + fallback candidates with smart retry & failover."""
        candidates = self.router.get_candidates(tier=tier)
        last_exc: Exception | None = None

        for idx, target in enumerate(candidates):
            has_next = idx < len(candidates) - 1
            retries_for_target = 2 if has_next else self.max_retries

            for attempt in range(retries_for_target):
                try:
                    output = self._invoke_target(
                        target=target,
                        system_prompt=system_prompt,
                        user_prompt=user_prompt,
                        temperature=temperature,
                        response_model=response_model,
                        json_mode=json_mode,
                    )
                    self.last_provider_label = target.label
                    self.last_tier = target.tier
                    self.last_fallback_used = idx > 0
                    return output
                except Exception as exc:
                    last_exc = exc
                    if _is_immediate_failover_error(exc) and has_next:
                        break  # Immediately move to next model/provider without sleeping
                    if _is_retryable_error(exc):
                        if attempt < retries_for_target - 1:
                            time.sleep(1.5 * (2**attempt))
                            continue
                        if has_next:
                            break  # Exhausted retries on this candidate; try fallback candidate
                    raise

        if last_exc is not None:
            raise last_exc
        raise RuntimeError("No LLM provider candidates available.")

    def _call_gemini(
        self,
        model: str,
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
            model=model,
            contents=user_prompt,
            config=types.GenerateContentConfig(**config_kwargs),
        )
        return response.text or ""

    def _call_openai_compat(
        self,
        provider_name: str,
        base_url: str,
        api_key: str,
        model: str,
        system_prompt: str,
        user_prompt: str,
        temperature: float,
        json_mode: bool = False,
    ) -> str:
        if provider_name == "groq" and (not api_key or api_key == "your_groq_api_key_here"):
            raise RuntimeError(
                "GROQ_API_KEY belum diisi. Dapatkan API key gratis di "
                "https://console.groq.com/keys lalu masukkan ke file .env"
            )
        from openai import OpenAI

        client = OpenAI(base_url=base_url, api_key=api_key)
        # Reasoning models (e.g. gpt-oss-20b/120b) need headroom for thinking + JSON;
        # keep qwen models capped to respect Groq's 1000 OTPM free-tier limit.
        max_tokens = 800 if "qwen" in model.lower() else 2048
        kwargs: dict = {
            "model": model,
            "temperature": temperature,
            "max_tokens": max_tokens,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        }
        if json_mode:
            kwargs["response_format"] = {"type": "json_object"}

        try:
            resp = client.chat.completions.create(**kwargs)
            return resp.choices[0].message.content or ""
        except Exception as exc:
            err_msg = str(exc).lower()
            if json_mode and any(
                tok in err_msg
                for tok in (
                    "failed to validate json",
                    "failed to generate json",
                    "json_validate_failed",
                )
            ):
                # Fallback: let our local parse_structured_json extract & validate JSON
                kwargs.pop("response_format", None)
                resp = client.chat.completions.create(**kwargs)
                return resp.choices[0].message.content or ""
            raise
