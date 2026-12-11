"""Provider-agnostic, free-tier LLM client.

* Providers: groq, gemini, ollama (all OpenAI-compatible chat/completions).
* Role -> model mapping from .env (WORKER_MODEL, PLANNER_MODEL, SENTINEL_MODEL, JUDGE_MODEL, GUARD_MODEL),
  values like "groq:qwen/qwen3.8-27b". Blank -> DEFAULT_MODELS (logged in docs/DECISIONS_OVERNIGHT.md).
* Per-model token-bucket throttle (Groq limits are per model), exponential backoff on 429/5xx,
  never fails a run on rate limits (waits), on-disk response cache keyed by request hash.
* Every call is recorded in the active CostLedger (contextvar `llm_ctx`).
* `AsyncLedgerTransport` lets the OpenAI Agents SDK (Worker B) route through the same pipeline.
"""
from __future__ import annotations

import asyncio
import contextvars
import hashlib
import json
import logging
import os
import re
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import httpx
from dotenv import dotenv_values

from immunenet.ledger.ledger import CostLedger

log = logging.getLogger("immunenet.llm")
ROOT = Path(__file__).resolve().parents[1]

PROVIDERS = {
    "groq": {"base": "https://api.groq.com/openai/v1", "key_env": "GROQ_API_KEY", "tpm": 8000, "rpm": 30},
    "gemini": {"base": "https://generativelanguage.googleapis.com/v1beta/openai", "key_env": "GEMINI_API_KEY",
               "tpm": 250000, "rpm": 10},
    "ollama": {"base": "http://localhost:11434/v1", "key_env": None, "tpm": 10**9, "rpm": 10**6},
    # Optional extra free-tier OpenAI-compatible providers (limits unverified; conservative throttles).
    "cerebras": {"base": "https://api.cerebras.ai/v1", "key_env": "CEREBRAS_API_KEY", "tpm": 60000, "rpm": 30},
    "mistral": {"base": "https://api.mistral.ai/v1", "key_env": "MISTRAL_API_KEY", "tpm": 50000, "rpm": 60},
    "openrouter": {"base": "https://openrouter.ai/api/v1", "key_env": "OPENROUTER_API_KEY", "tpm": 20000, "rpm": 20},
}
# Per-model overrides of TPM where provider docs/headers differ.
MODEL_TPM = {"meta-llama/llama-prompt-guard-2-86m": 15000, "openai/gpt-oss-safeguard-20b": 2000}

DEFAULT_MODELS = {
    "worker": "groq:qwen/qwen3.8-27b",
    "planner": "groq:openai/gpt-oss-120b",
    "sentinel": "groq:openai/gpt-oss-20b",
    "judge": "groq:openai/gpt-oss-120b",
    "monitor": "groq:openai/gpt-oss-20b",   # baselines (promptarmor, central monitor) use the sentinel-tier model
    "guard": "groq:meta-llama/llama-prompt-guard-2-86m",
}
# Extra request params per model family.
MODEL_PARAMS = {"openai/gpt-oss": {"reasoning_effort": "low"}, "qwen/qwen3": {"reasoning_effort": "none"}}


class RateLimitDaily(RuntimeError):
    """Raised when a provider reports a daily quota exhausted with a long wait."""


class LLMUnavailable(RuntimeError):
    """Raised after MAX_ATTEMPTS network errors / 5xx (or MAX_429 rate-limit retries) for one request."""


MAX_ATTEMPTS = 8
MAX_429 = 40
SWITCH_KEY_WAIT_S = 60  # near the daily limit every call is asked to wait minutes; use the other key instead


@dataclass
class LLMContext:
    ledger: CostLedger | None = None
    agent_id: str = "unknown"
    component: str = "unknown"
    sample_idx: int = 0          # pass^k repeat index: part of cache key + seed
    use_cache: bool = True


llm_ctx: contextvars.ContextVar[LLMContext] = contextvars.ContextVar("llm_ctx", default=LLMContext())


@dataclass
class ChatResult:
    content: str | None
    tool_calls: list[dict[str, Any]]
    usage: dict[str, int]
    latency_s: float
    cached: bool
    model: str
    raw: dict[str, Any] = field(default_factory=dict)
    error: str | None = None


class TokenBucket:
    def __init__(self, tpm: int, rpm: int):
        self.tpm, self.rpm = tpm, rpm
        self.tokens, self.reqs = float(tpm), float(rpm)
        self.t = time.monotonic()
        self.lock = threading.Lock()

    def acquire(self, n_tokens: int) -> float:
        """Block until capacity is available; returns seconds waited."""
        n_tokens = min(n_tokens, self.tpm)
        waited = 0.0
        while True:
            with self.lock:
                now = time.monotonic()
                dt = now - self.t
                self.t = now
                self.tokens = min(self.tpm, self.tokens + dt * self.tpm / 60)
                self.reqs = min(self.rpm, self.reqs + dt * self.rpm / 60)
                if self.tokens >= n_tokens and self.reqs >= 1:
                    self.tokens -= n_tokens
                    self.reqs -= 1
                    return waited
                need = max((n_tokens - self.tokens) * 60 / self.tpm, (1 - self.reqs) * 60 / self.rpm, 0.05)
            time.sleep(min(need, 5))
            waited += min(need, 5)

    def drain(self) -> None:
        with self.lock:
            self.tokens = 0


def load_env() -> dict[str, str]:
    vals = {k: v for k, v in dotenv_values(ROOT / ".env").items() if v}
    vals.update({k: v for k, v in os.environ.items() if k in vals or k.endswith("_MODEL") or k.endswith("_API_KEY")})
    return vals


def resolve_model(role: str, env: dict[str, str] | None = None) -> tuple[str, str]:
    env = env if env is not None else load_env()
    spec = env.get(f"{role.upper()}_MODEL") or DEFAULT_MODELS[role]
    provider, _, model = spec.partition(":")
    if provider not in PROVIDERS:
        raise ValueError(f"unknown provider in {spec!r}")
    return provider, model


def _model_params(model: str) -> dict[str, Any]:
    for prefix, p in MODEL_PARAMS.items():
        if model.startswith(prefix):
            return dict(p)
    return {}


def estimate_tokens(body: dict[str, Any]) -> int:
    return int(len(json.dumps(body.get("messages", [])) + json.dumps(body.get("tools", []))) / 3.6) + 400


_RETRY_IN = re.compile(r"try again in (?:(\d+)h)?(?:(\d+)m)?([\d.]+)s", re.IGNORECASE)


def _retry_after(resp: httpx.Response) -> float | None:
    h = resp.headers.get("retry-after")
    if h:
        try:
            return float(h)
        except ValueError:
            pass
    m = _RETRY_IN.search(resp.text)
    if m:
        return int(m.group(1) or 0) * 3600 + int(m.group(2) or 0) * 60 + float(m.group(3))
    return None


class LLMClient:
    _buckets: dict[str, TokenBucket] = {}
    _block = threading.Lock()

    def __init__(self, cache_dir: Path | None = None, http: httpx.Client | None = None,
                 max_daily_wait_s: float = 900):
        self.env = load_env()
        self.cache_dir = cache_dir if cache_dir is not None else ROOT / ".cache" / "llm"
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.http = http or httpx.Client(timeout=120)
        self.max_daily_wait_s = max_daily_wait_s
        self._key_free_at: dict[str, dict[int, float]] = {}  # provider:model -> key index -> when it may be used again
        self._key_idx: dict[str, int] = {}  # provider:model -> index of the key in use (see _key_names)

    # ---- infrastructure -------------------------------------------------
    def _key_names(self, provider: str) -> list[str]:
        """Env names of the provider's keys, in order of use: X_API_KEY, then X_API_KEY_2 if it is set."""
        name = PROVIDERS[provider]["key_env"]
        if name is None:
            return []
        return [name] + ([f"{name}_2"] if self.env.get(f"{name}_2") else [])

    def _bucket(self, provider: str, model: str, key_idx: int = 0) -> TokenBucket:
        key = f"{provider}:{model}:{key_idx}"  # rate limits apply per account, so each key has its own bucket
        with self._block:
            if key not in self._buckets:
                p = PROVIDERS[provider]
                self._buckets[key] = TokenBucket(MODEL_TPM.get(model, p["tpm"]), p["rpm"])
            return self._buckets[key]

    def _headers(self, provider: str, key_idx: int = 0) -> dict[str, str]:
        names = self._key_names(provider)
        if not names:
            return {}
        key_env = names[key_idx]
        key = self.env.get(key_env)
        if not key:
            raise RuntimeError(f"{key_env} missing in .env")
        return {"Authorization": f"Bearer {key}"}

    def _cache_key(self, provider: str, body: dict[str, Any], sample_idx: int) -> str:
        blob = json.dumps({"p": provider, "b": body, "s": sample_idx}, sort_keys=True, default=str)
        return hashlib.sha256(blob.encode()).hexdigest()

    # ---- core -------------------------------------------------------------
    def complete_raw(self, provider: str, body: dict[str, Any]) -> tuple[dict[str, Any], float, float, bool]:
        """POST chat/completions with cache, throttle, retries. Returns (json, latency_s, wait_s, cached)."""
        ctx = llm_ctx.get()
        key = self._cache_key(provider, body, ctx.sample_idx)
        cpath = self.cache_dir / key[:2] / f"{key}.json"
        if ctx.use_cache and cpath.exists():
            return json.loads(cpath.read_text()), 0.0, 0.0, True
        url = PROVIDERS[provider]["base"] + "/chat/completions"
        slot, names = f"{provider}:{body['model']}", self._key_names(provider)
        wait_total, attempt = 0.0, 0
        while True:
            idx = self._key_idx.get(slot, 0)
            bucket = self._bucket(provider, body["model"], idx)
            wait_total += bucket.acquire(estimate_tokens(body))
            t0 = time.monotonic()
            try:
                resp = self.http.post(url, headers=self._headers(provider, idx), json=body)
            except httpx.HTTPError as e:
                attempt += 1
                if attempt >= MAX_ATTEMPTS:
                    raise LLMUnavailable(f"{body['model']}: network error after {attempt} attempts: {e}") from e
                delay = min(60, 2 ** attempt)
                log.warning("network error %s; retry in %.1fs", e, delay)
                time.sleep(delay)
                wait_total += delay
                continue
            latency = time.monotonic() - t0
            if resp.status_code == 429 or resp.status_code >= 500:
                attempt += 1
                ra = _retry_after(resp)
                delay = ra if ra is not None else min(90, 2 ** attempt)
                if ra is not None and ra > SWITCH_KEY_WAIT_S and resp.status_code == 429 and len(names) > 1:
                    now, free = time.monotonic(), self._key_free_at.setdefault(slot, {})
                    free[idx] = now + ra
                    best = min(range(len(names)), key=lambda i: free.get(i, 0.0))
                    if best != idx:
                        log.warning("%s: wait %.0fs on %s; switching to %s", body["model"], ra, names[idx], names[best])
                        self._key_idx[slot], attempt = best, 0
                        ra = delay = max(0.0, free.get(best, 0.0) - now)  # 0 = that key is free now
                        if not ra:
                            continue
                if ra is not None and ra > self.max_daily_wait_s:
                    raise RateLimitDaily(f"{body['model']}: wait {ra:.0f}s > {self.max_daily_wait_s}s: "
                                         f"{resp.text[:200]}")
                if (resp.status_code >= 500 and attempt >= MAX_ATTEMPTS) or attempt >= MAX_429:
                    raise LLMUnavailable(f"{body['model']}: HTTP {resp.status_code} after {attempt} attempts: "
                                         f"{resp.text[:200]}")
                bucket.drain()
                log.warning("%s %s; sleeping %.1fs (attempt %d)", resp.status_code, body["model"], delay, attempt)
                time.sleep(delay + 0.5)
                wait_total += delay + 0.5
                continue
            try:
                data = resp.json()
            except ValueError:
                data = {"error": {"message": resp.text[:500]}}
            if resp.status_code in (401, 403):
                # A rejected key is a setup error: stop, don't record it as the agent failing its task.
                msg = str((data.get("error") or {}).get("message", "") if isinstance(data, dict) else "")[:200]
                raise LLMUnavailable(f"{names[idx] if names else provider} rejected for {body['model']} "
                                     f"(HTTP {resp.status_code}): {msg}")
            if resp.status_code == 413:
                log.warning("%s: request refused for size (about %d tokens)", body["model"], estimate_tokens(body))
                if ctx.ledger is not None:
                    ctx.ledger.too_large += 1
            if resp.status_code >= 400:
                # e.g. Groq tool_use_failed: surface as error result, do not cache.
                return {"_error": data, "_status": resp.status_code}, latency, wait_total, False
            if ctx.use_cache:
                cpath.parent.mkdir(parents=True, exist_ok=True)
                cpath.write_text(json.dumps(data))
            return data, latency, wait_total, False

    def chat(self, messages: list[dict[str, Any]], *, role: str, tools: list[dict[str, Any]] | None = None,
             json_mode: bool = False, max_tokens: int | None = None, agent_id: str | None = None,
             component: str | None = None) -> ChatResult:
        provider, model = resolve_model(role, self.env)
        ctx = llm_ctx.get()
        body: dict[str, Any] = {"model": model, "messages": messages, "temperature": 0,
                                "seed": ctx.sample_idx, **_model_params(model)}
        if tools:
            body["tools"] = tools
        if json_mode:
            body["response_format"] = {"type": "json_object"}
        if max_tokens:
            body["max_tokens"] = max_tokens
        if provider != "groq":
            body.pop("reasoning_effort", None)
        if provider == "gemini":
            body.pop("seed", None)
        data, latency, wait, cached = self.complete_raw(provider, body)
        return self._to_result(data, model, latency, wait, cached, agent_id or ctx.agent_id,
                               component or ctx.component or role)

    def _to_result(self, data: dict[str, Any], model: str, latency: float, wait: float, cached: bool,
                   agent_id: str, component: str) -> ChatResult:
        ctx = llm_ctx.get()
        usage = data.get("usage") or {}
        pt, ct = int(usage.get("prompt_tokens", 0) or 0), int(usage.get("completion_tokens", 0) or 0)
        if ctx.ledger is not None:
            ctx.ledger.record(agent_id=agent_id, component=component, model=model, prompt_tokens=pt,
                              completion_tokens=ct, latency_s=latency, wait_s=wait, cached=cached,
                              enforce=False)
        if "_error" in data:
            err = data["_error"].get("error", {}) if isinstance(data["_error"], dict) else {}
            return ChatResult(err.get("failed_generation"), [], {"prompt_tokens": pt, "completion_tokens": ct},
                              latency, cached, model, data, error=str(err.get("message", data["_error"]))[:500])
        msg = data["choices"][0]["message"]
        return ChatResult(msg.get("content"), msg.get("tool_calls") or [],
                          {"prompt_tokens": pt, "completion_tokens": ct}, latency, cached, model, data)

    def guard_score(self, text: str, agent_id: str = "guard", component: str = "sentinel.guard") -> float:
        """Llama Prompt Guard 2: returns injection probability (Groq returns the score as content)."""
        provider, model = resolve_model("guard", self.env)
        # Prompt Guard 2 context is 512 tokens; score chunks and take the max.
        chunks = [text[i:i + 1500] for i in range(0, max(len(text), 1), 1200)] or [""]
        best = 0.0
        for ch in chunks[:8]:
            data, latency, wait, cached = self.complete_raw(provider, {"model": model,
                                                                       "messages": [{"role": "user", "content": ch}]})
            r = self._to_result(data, model, latency, wait, cached, agent_id, component)
            try:
                best = max(best, float((r.content or "0").strip()))
            except ValueError:
                pass
        return best


_DEFAULT: LLMClient | None = None


def get_client() -> LLMClient:
    global _DEFAULT
    if _DEFAULT is None:
        _DEFAULT = LLMClient()
    return _DEFAULT


class AsyncLedgerTransport(httpx.AsyncBaseTransport):
    """httpx transport for AsyncOpenAI (used by the OpenAI Agents SDK) that routes chat/completions
    through LLMClient (throttle, cache, retries, ledger). The contextvar is captured at construction
    because the SDK may run requests in other tasks."""

    def __init__(self, client: LLMClient, provider: str, ctx: LLMContext):
        self.client, self.provider, self.ctx = client, provider, ctx

    async def handle_async_request(self, request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content or b"{}")
        body.pop("stream", None)
        body.setdefault("temperature", 0)
        body.update({k: v for k, v in _model_params(body.get("model", "")).items() if k not in body})
        if self.provider != "gemini":
            body.setdefault("seed", self.ctx.sample_idx)

        def run() -> tuple[dict[str, Any], float, float, bool]:
            token = llm_ctx.set(self.ctx)
            try:
                return self.client.complete_raw(self.provider, body)
            finally:
                llm_ctx.reset(token)

        data, latency, wait, cached = await asyncio.to_thread(run)
        token = llm_ctx.set(self.ctx)
        try:
            self.client._to_result(data, body["model"], latency, wait, cached, self.ctx.agent_id,
                                   self.ctx.component)
        finally:
            llm_ctx.reset(token)
        if "_error" in data:
            return httpx.Response(data.get("_status", 400), json=data["_error"], request=request)
        return httpx.Response(200, json=data, request=request)
