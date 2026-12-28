"""Unified LLM client supporting free-tier providers: Gemini, Groq, and local Ollama."""

from __future__ import annotations

import json
from typing import TypeVar

from pydantic import BaseModel

from verifin.config import Settings, settings

T = TypeVar("T", bound=BaseModel)


class FreeLLMClient:
    """Thin abstraction over Gemini Free Tier, Groq Free Tier, and local Ollama."""

    def __init__(self, cfg: Settings | None = None) -> None:
        self.cfg = cfg or settings
        self.provider = self.cfg.llm_provider

    @property
    def model_name(self) -> str:
        if self.provider == "gemini":
            return self.cfg.gemini_model
        if self.provider == "groq":
            return self.cfg.groq_model
        return self.cfg.ollama_model

    def generate(self, system_prompt: str, user_prompt: str, temperature: float = 0.0) -> str:
        """Generate plain text completion using the configured free provider."""
        if self.provider == "gemini":
            return self._call_gemini(system_prompt, user_prompt, temperature)
        if self.provider == "groq":
            return self._call_openai_compat(
                base_url="https://api.groq.com/openai/v1",
                api_key=self.cfg.groq_api_key,
                model=self.cfg.groq_model,
                system_prompt=system_prompt,
                user_prompt=user_prompt,
                temperature=temperature,
            )
        return self._call_openai_compat(
            base_url=self.cfg.ollama_base_url,
            api_key="ollama",
            model=self.cfg.ollama_model,
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            temperature=temperature,
        )

    def generate_structured(
        self,
        system_prompt: str,
        user_prompt: str,
        response_model: type[T],
        temperature: float = 0.0,
    ) -> T:
        """Generate a JSON response validated against a Pydantic model."""
        schema_json = json.dumps(response_model.model_json_schema(), indent=2)
        augmented_system = (
            f"{system_prompt}\n\n"
            "You MUST respond ONLY with a valid JSON object matching this JSON Schema:\n"
            f"{schema_json}\n"
            "Do not wrap the JSON in markdown code fences or include any extra text."
        )
        raw = self.generate(augmented_system, user_prompt, temperature=temperature).strip()
        # Strip accidental markdown fences if a model adds them
        if raw.startswith("```"):
            lines = raw.splitlines()
            raw = "\n".join(lines[1:-1] if lines[-1].strip() == "```" else lines[1:]).strip()
        return response_model.model_validate_json(raw)

    def _call_gemini(self, system_prompt: str, user_prompt: str, temperature: float) -> str:
        if not self.cfg.gemini_api_key or self.cfg.gemini_api_key == "your_gemini_api_key_here":
            raise RuntimeError(
                "GEMINI_API_KEY belum diisi. Dapatkan API key gratis di "
                "https://aistudio.google.com/apikey lalu masukkan ke file .env"
            )
        from google import genai
        from google.genai import types

        client = genai.Client(api_key=self.cfg.gemini_api_key)
        response = client.models.generate_content(
            model=self.cfg.gemini_model,
            contents=user_prompt,
            config=types.GenerateContentConfig(
                system_instruction=system_prompt,
                temperature=temperature,
            ),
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
    ) -> str:
        if self.provider == "groq" and (not api_key or api_key == "your_groq_api_key_here"):
            raise RuntimeError(
                "GROQ_API_KEY belum diisi. Dapatkan API key gratis di "
                "https://console.groq.com/keys lalu masukkan ke file .env"
            )
        from openai import OpenAI

        client = OpenAI(base_url=base_url, api_key=api_key)
        resp = client.chat.completions.create(
            model=model,
            temperature=temperature,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        )
        return resp.choices[0].message.content or ""
