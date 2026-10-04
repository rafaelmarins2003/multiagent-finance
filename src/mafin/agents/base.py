import json
import re
import time
import uuid
from abc import ABC, abstractmethod
from datetime import UTC, datetime
from json import JSONDecodeError
from typing import Any

from langchain_core.messages import HumanMessage, SystemMessage
from pydantic import BaseModel, ValidationError

from mafin.config import (
    DEFAULT_TEMPERATURE,
    OLLAMA_NUM_PREDICT,
    OLLAMA_REASONING,
    OLLAMA_TIMEOUT_SECONDS,
    STRUCTURED_OUTPUT_MAX_RETRIES,
    STRUCTURED_OUTPUT_MODE,
    STRUCTURED_OUTPUT_RETRY_BASE_SECONDS,
    STRUCTURED_OUTPUT_RETRY_MAX_SECONDS,
    normalize_ollama_model,
)
from mafin.llm.ollama import make_chat
from mafin.tracing import SQLiteTraceStore, get_trace_context
from mafin.tracing.execution import (
    BlockOverloadError,
    admission,
    current_execution,
    current_node_id,
)


def _json_object_candidates(text: str) -> list[Any]:
    """Top-level JSON objects in order of appearance; nested objects are not separate."""
    decoder = json.JSONDecoder()
    candidates, index = [], text.find("{")
    while index != -1:
        try:
            parsed, end = decoder.raw_decode(text, index)
        except JSONDecodeError:
            index = text.find("{", index + 1)
            continue
        candidates.append(parsed)
        index = text.find("{", end)
    return candidates


def _message_to_jsonable(message: Any) -> dict[str, Any] | str | None:
    if message is None:
        return None
    if hasattr(message, "model_dump"):
        return message.model_dump(mode="json")
    return str(message)


def _model_to_jsonable(value: Any) -> Any:
    if value is None:
        return None
    if hasattr(value, "model_dump"):
        return value.model_dump(mode="json")
    return value


def _parse_structured_json(content: str, schema: type[BaseModel]) -> BaseModel:
    """The last top-level JSON object in the response that validates against the schema.

    Some models reason in the visible answer even with reasoning disabled and quote
    JSON fragments before the final object, so the first decodable object is not
    necessarily the answer. Without a valid object, the error of the largest
    candidate is raised.
    """
    candidates = _json_object_candidates(content)
    if not candidates:
        raise ValueError("No JSON object found in model response.")
    errors = []
    for raw in reversed(candidates):
        serialized = json.dumps(raw, ensure_ascii=False)
        try:
            return schema.model_validate_json(serialized)
        except ValidationError as exc:
            coerced = _coerce_single_per_ticker_output(raw, schema)
            if coerced is not None:
                return schema.model_validate(coerced)
            errors.append((len(serialized), exc))
    raise max(errors, key=lambda pair: pair[0])[1]


def _coerce_single_per_ticker_output(
    raw: Any,
    schema: type[BaseModel],
) -> dict[str, Any] | None:
    fields = getattr(schema, "model_fields", {})
    if "per_ticker" not in fields or "overall" not in fields:
        return None
    if isinstance(raw, list):
        return {
            "per_ticker": raw,
            "overall": "Resumo não fornecido explicitamente pelo modelo.",
        }
    if not isinstance(raw, dict):
        return None
    if "per_ticker" in raw or "overall" in raw:
        return None
    if "ticker" not in raw:
        return None
    return {
        "per_ticker": [raw],
        "overall": raw.get("summary") or "Resumo não fornecido explicitamente pelo modelo.",
    }


def _usage_metadata(message: Any) -> dict[str, Any]:
    usage = getattr(message, "usage_metadata", None)
    return dict(usage) if usage else {}


def _response_metadata(message: Any) -> dict[str, Any]:
    metadata = getattr(message, "response_metadata", None)
    return dict(metadata) if metadata else {}


def _retry_after_seconds(error: Exception) -> float | None:
    text = f"{type(error).__name__}: {error}".lower()
    if not any(
        marker in text
        for marker in (
            "status code: 429",
            "status code: 500",
            "status code: 502",
            "status code: 503",
            "status code: 504",
            "temporarily overloaded",
            "timeout",
            "timed out",
        )
    ):
        return None

    match = re.search(r"retry(?:-|\s*)after[:=]\s*(\d+(?:\.\d+)?)", text)
    if match:
        return float(match.group(1))
    return STRUCTURED_OUTPUT_RETRY_BASE_SECONDS


def _sleep_before_retry(error: Exception, attempt: int) -> float:
    """Fixed, capped exponential backoff; return measured sleep, not its request."""
    base = _retry_after_seconds(error)
    if base is None or base <= 0:
        return 0.0
    delay = min(STRUCTURED_OUTPUT_RETRY_MAX_SECONDS, base * (2 ** (attempt - 1)))
    started = time.perf_counter()
    time.sleep(delay)
    return time.perf_counter() - started


STRICT_JSON = (
    "Responda somente com um objeto JSON válido, sem Markdown, sem comentários "
    "e sem campos fora do schema abaixo. Use respostas concisas."
)
RETRY_JSON = (
    "A tentativa anterior falhou no parsing. Corrija estritamente: "
    "retorne apenas um objeto JSON completo, fechado e válido."
)
NATIVE_FALLBACK_JSON = (
    "A resposta anterior não respeitou o schema esperado. Responda agora somente com um "
    "objeto JSON válido, sem Markdown, sem comentários e sem campos fora do schema abaixo."
)


def _method(schema: type[BaseModel] | None, native: bool) -> str:
    if schema is None:
        return "raw"
    return "structured_json_schema" if native else "structured_json_manual"


def _attempt_prompt(user_prompt: str, schema: type[BaseModel] | None, attempt_index: int) -> str:
    """Prompt text per attempt. The former cap of five list items was removed because
    a v2 answer must list every planned check."""
    if schema is None or (STRUCTURED_OUTPUT_MODE == "json_schema" and attempt_index == 1):
        return user_prompt
    schema_json = json.dumps(schema.model_json_schema(), ensure_ascii=False)
    after_native = STRUCTURED_OUTPUT_MODE == "json_schema"
    instruction = NATIVE_FALLBACK_JSON if after_native else STRICT_JSON
    prompt = f"{user_prompt}\n\n{instruction}\n\nJSON Schema:\n{schema_json}"
    if attempt_index > (2 if after_native else 1):
        prompt = f"{prompt}\n\n{RETRY_JSON}"
    return prompt


def _error_kind(error: Exception, has_response: bool) -> str:
    message = f"{type(error).__name__}: {error}".lower()
    if any(marker in message for marker in ("overload", "status code: 429", "status code: 503")):
        return "overload"
    if not has_response and any(marker in message for marker in (
        "status code: 402", "usage limit", "quota exceeded", "quota exhausted",
    )):
        return "overload"
    return "parsing" if has_response else "provider"


class Agent(ABC):
    role: str
    system_prompt: str

    def __init__(self, model: str, temperature: float = DEFAULT_TEMPERATURE):
        self.model = model
        self.temperature = temperature
        self.llm = make_chat(model=model, temperature=temperature)
        self._llm_call_count = 0
        self.sample_index: int | None = None

    def reset_runtime_metrics(self) -> None:
        self._llm_call_count = 0

    def consume_runtime_metrics(self) -> dict[str, Any]:
        call_count = self._llm_call_count
        self._llm_call_count = 0
        return {
            "llm_calls": call_count,
            "calls_by_model": {self.model: call_count} if call_count else {},
        }

    def _invoke(self, user_prompt: str) -> str:
        return self._invoke_attempts(user_prompt, schema=None)

    def _invoke_structured(self, user_prompt: str, schema: type[BaseModel]):
        return self._invoke_attempts(user_prompt, schema=schema)

    def _invoke_attempts(self, user_prompt: str, schema: type[BaseModel] | None):
        """Run one logical call under the fixed retry policy, recording every attempt.

        Raw calls get one attempt. Structured calls get STRUCTURED_OUTPUT_MAX_RETRIES
        attempts in total, including a native-schema first attempt when configured.
        An overload ends the experimental block instead of retrying.
        """
        invocation_id = uuid.uuid4().hex
        maximum = STRUCTURED_OUTPUT_MAX_RETRIES if schema else 1
        if maximum < 1:
            raise ValueError("structured output requires at least one attempt")
        error: Exception | None = None
        for attempt_index in range(1, maximum + 1):
            native = schema is not None and STRUCTURED_OUTPUT_MODE == "json_schema"
            native = native and attempt_index == 1
            prompt = _attempt_prompt(user_prompt, schema, attempt_index)
            messages = [SystemMessage(content=self.system_prompt), HumanMessage(content=prompt)]
            backoff = _sleep_before_retry(error, attempt_index - 1) if error else 0.0
            msg, parsed, error, kind = None, None, None, None
            # A call waiting behind a detected overload never reaches the provider
            # and is not invented as a billed attempt.
            with admission() as queue_seconds:
                started_at = datetime.now(UTC).isoformat()
                started = time.perf_counter()
                self._llm_call_count += 1
                sdk_seconds, parse_seconds = 0.0, None if native else 0.0
                try:
                    if native:
                        msg, parsed = self._native_structured(messages, schema)
                        sdk_seconds = time.perf_counter() - started
                    else:
                        msg = self.llm.invoke(messages)
                        sdk_seconds = time.perf_counter() - started
                        parse_started = time.perf_counter()
                        try:
                            content = msg.content if isinstance(msg.content, str) else str(
                                msg.content
                            )
                            parsed = _parse_structured_json(content, schema) if schema else content
                        finally:
                            parse_seconds = time.perf_counter() - parse_started
                except Exception as exc:
                    if msg is None:
                        sdk_seconds = time.perf_counter() - started
                    error, kind = exc, _error_kind(exc, msg is not None)
                elapsed = time.perf_counter() - started
            if error is None:
                status = "ok"
            elif attempt_index < maximum and kind != "overload":
                status = "retry_error"
            else:
                status = "error"
            self._record_attempt({
                "attempt_id": uuid.uuid4().hex, "invocation_id": invocation_id,
                "attempt_index": attempt_index, "sample_index": self.sample_index,
                "node_id": current_node_id(), "agent_role": self.role,
                "model": self.model, "method": _method(schema, native),
                "schema_name": schema.__name__ if schema else None,
                "schema": schema.model_json_schema() if schema else None,
                "status": status, "error_kind": kind, "started_at": started_at,
                "latency_seconds": elapsed, "sdk_invoke_seconds": sdk_seconds,
                "admission_queue_seconds": queue_seconds, "parse_seconds": parse_seconds,
                "backoff_seconds": backoff, "system_prompt": self.system_prompt,
                "prompt": prompt, "raw_response": _message_to_jsonable(msg),
                "parsed_response": _model_to_jsonable(parsed),
                "error": f"{type(error).__name__}: {error}" if error else None,
                "usage_metadata": _usage_metadata(msg),
                "response_metadata": _response_metadata(msg),
                "effective_settings": self.effective_settings(),
            })
            if kind == "overload":
                raise BlockOverloadError("provider overload ended the block") from error
            if error is None:
                return parsed
        raise RuntimeError(
            f"LLM invocation exhausted {maximum} attempt(s) for {self.role}"
        ) from error

    def _native_structured(self, messages: list, schema: type[BaseModel]):
        result = self.llm.with_structured_output(
            schema, method="json_schema", include_raw=True,
        ).invoke(messages)
        if not isinstance(result, dict):
            return None, schema.model_validate(result)
        msg, parsed, parse_error = result.get("raw"), result.get("parsed"), result.get(
            "parsing_error"
        )
        if parse_error or parsed is None:
            raise ValueError(f"native structured parsing failed: {parse_error}")
        return msg, schema.model_validate(parsed)

    def effective_settings(self) -> dict[str, Any]:
        """Generation settings read from the client actually used for this agent."""
        return {
            "model": normalize_ollama_model(self.model),
            "temperature": getattr(self.llm, "temperature", self.temperature),
            "num_predict": getattr(self.llm, "num_predict", OLLAMA_NUM_PREDICT),
            "reasoning": getattr(self.llm, "reasoning", OLLAMA_REASONING),
            "inference_seed": getattr(self.llm, "seed", None),
            "timeout_seconds": OLLAMA_TIMEOUT_SECONDS,
        }

    def _record_attempt(self, attempt: dict[str, Any]) -> None:
        ledger = current_execution()
        if ledger:
            ledger.add_attempt(attempt)
        context = get_trace_context()
        if context is None:
            return
        fields = (
            "method", "schema_name", "status", "started_at", "latency_seconds",
            "system_prompt", "prompt", "raw_response", "parsed_response", "error",
            "usage_metadata", "response_metadata", "backoff_seconds",
        )
        SQLiteTraceStore(context.db_path).record_llm_call(
            run_id=context.run_id, baseline=context.baseline, case_id=context.case_id,
            agent_role=self.role, model=self.model,
            **{key: attempt[key] for key in fields},
            attempt_id=attempt["attempt_id"], invocation_id=attempt["invocation_id"],
            attempt_index=attempt["attempt_index"], telemetry=attempt,
        )

    @abstractmethod
    def run(self, state: dict[str, Any]) -> dict[str, Any]:
        """Read state, call LLM, return partial state update."""
