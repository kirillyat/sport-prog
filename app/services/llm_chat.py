"""Один шаг разговора с моделью: реплики и инструменты туда, ответ обратно.

Разговор ведётся в нейтральной форме — реплики человека, ответы модели
с вызовами инструментов, результаты инструментов, — а каждый провайдер
переводит её в свой формат. Ответ модели хранится и в нейтральной форме,
и как пришёл (`raw`): Anthropic требует вернуть блоки размышлений как
есть, GigaChat — `functions_state_id`, и пересобирать их своими руками
значит однажды собрать неправильно.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any

import httpx

from app.services import llm
from app.services.llm import ANTHROPIC, GIGACHAT, Config, ModelUnavailable

# Потолок одного ответа модели. У моделей с размышлениями (Claude) в него
# входят и они, поэтому не впритык.
MAX_OUTPUT_TOKENS = 4096


@dataclass(frozen=True, slots=True)
class ToolSpec:
    name: str
    description: str
    parameters: dict


@dataclass(frozen=True, slots=True)
class Call:
    id: str
    name: str
    arguments: dict


@dataclass(slots=True)
class Reply:
    text: str = ""
    calls: list[Call] = field(default_factory=list)
    tokens: int = 0
    raw: Any = None
    refused: bool = False


# Нейтральные реплики. Человек и модель — текст; модель ещё и вызовы с `raw`;
# результаты инструментов — по одному на вызов, в порядке вызовов.
@dataclass(frozen=True, slots=True)
class UserTurn:
    text: str


@dataclass(frozen=True, slots=True)
class AssistantTurn:
    text: str
    calls: tuple[Call, ...] = ()
    raw: Any = None


@dataclass(frozen=True, slots=True)
class ToolResult:
    call: Call
    content: str
    is_error: bool = False


@dataclass(frozen=True, slots=True)
class ToolTurn:
    results: tuple[ToolResult, ...]


Turn = UserTurn | AssistantTurn | ToolTurn


def compact_schema(schema: dict) -> dict:
    """Схема параметров без того, что модели не нужно, а токенов стоит.

    pydantic пишет `title` у каждого поля, `default: null` и `anyOf` с `null`
    для необязательных. Модель понимает «необязательное» по `required`,
    а GigaChat `anyOf` не принимает вовсе. Ссылки `$ref` раскрываем на месте
    по той же причине.
    """
    defs = schema.get("$defs", {})

    def walk(node: Any) -> Any:
        if isinstance(node, list):
            return [walk(item) for item in node]
        if not isinstance(node, dict):
            return node
        if "$ref" in node:
            target = defs.get(node["$ref"].rsplit("/", 1)[-1], {})
            return walk({**target, **{k: v for k, v in node.items() if k != "$ref"}})
        options = node.get("anyOf")
        if isinstance(options, list):
            concrete = [option for option in options if option.get("type") != "null"]
            if len(concrete) == 1:
                merged = {**{k: v for k, v in node.items() if k != "anyOf"}, **concrete[0]}
                return walk(merged)
        result = {}
        for key, value in node.items():
            # `default` и `additionalProperties` — тоже токены, а модели
            # хватает описания поля; лишний аргумент отсечёт проверка pydantic.
            if key in ("title", "$defs", "default", "additionalProperties"):
                continue
            if key == "properties":
                result[key] = {name: walk(prop) for name, prop in value.items()}
            else:
                result[key] = walk(value)
        # Объект без `properties` GigaChat отклоняет с 422.
        if result.get("type") == "object":
            result.setdefault("properties", {})
        return result

    return walk(schema)


async def complete(
    cfg: Config, system: str, turns: list[Turn], tools: list[ToolSpec]
) -> Reply:
    if cfg.provider == ANTHROPIC:
        return await _anthropic(cfg, system, turns, tools)
    if cfg.provider == GIGACHAT:
        return await _gigachat(cfg, system, turns, tools)
    return await _openai(cfg, system, turns, tools)


async def _post(cfg: Config, path: str, payload: dict) -> dict:
    request_headers = await llm.headers(cfg)
    try:
        async with llm.client(cfg) as http:
            response = await http.post(f"{cfg.base}{path}", json=payload, headers=request_headers)
    except httpx.HTTPError as exc:
        raise llm._transport_error(exc) from exc
    if response.status_code in (401, 403):
        if cfg.provider == GIGACHAT:
            llm.forget_gigachat_token()
        raise ModelUnavailable("ключ не подошёл")
    if response.status_code == 429:
        raise ModelUnavailable("у модели кончился лимит или слишком много запросов сразу")
    if response.status_code == 402:
        raise ModelUnavailable("у ключа кончились деньги или токены")
    if response.status_code >= 400:
        raise ModelUnavailable(f"ответил {response.status_code}: {_error_text(response)}")
    try:
        return response.json()
    except ValueError as exc:
        raise ModelUnavailable("ответ не JSON") from exc


def _error_text(response: httpx.Response) -> str:
    try:
        body = response.json()
    except ValueError:
        return response.text[:200]
    error = body.get("error") if isinstance(body, dict) else None
    if isinstance(error, dict):
        return str(error.get("message", ""))[:200]
    if isinstance(body, dict) and "message" in body:
        return str(body["message"])[:200]
    return str(body)[:200]


# --- OpenAI Chat Completions --------------------------------------------------


async def _openai(cfg: Config, system: str, turns: list[Turn], tools: list[ToolSpec]) -> Reply:
    messages: list[dict] = [{"role": "system", "content": system}]
    for turn in turns:
        if isinstance(turn, UserTurn):
            messages.append({"role": "user", "content": turn.text})
        elif isinstance(turn, AssistantTurn):
            messages.append(turn.raw or {"role": "assistant", "content": turn.text})
        else:
            for result in turn.results:
                messages.append(
                    {"role": "tool", "tool_call_id": result.call.id, "content": result.content}
                )
    payload: dict = {"model": cfg.model, "messages": messages}
    # Пустой список инструментов часть совместимых серверов не принимает.
    if tools:
        payload["tools"] = [
            {
                "type": "function",
                "function": {
                    "name": tool.name,
                    "description": tool.description,
                    "parameters": tool.parameters,
                },
            }
            for tool in tools
        ]
    body = await _post(cfg, "/chat/completions", payload)
    try:
        message = body["choices"][0]["message"]
    except (KeyError, IndexError, TypeError) as exc:
        raise ModelUnavailable("ответ без choices") from exc
    calls = []
    for item in message.get("tool_calls") or []:
        function = item.get("function") or {}
        calls.append(
            Call(
                id=str(item.get("id", "")),
                name=str(function.get("name", "")),
                arguments=_arguments(function.get("arguments")),
            )
        )
    usage = body.get("usage") or {}
    return Reply(
        text=message.get("content") or "",
        calls=calls,
        tokens=int(usage.get("total_tokens") or 0),
        raw={k: v for k, v in message.items() if k in ("role", "content", "tool_calls")},
        refused=bool(message.get("refusal")),
    )


def _arguments(raw: Any) -> dict:
    """Аргументы приходят строкой JSON (OpenAI) или объектом (GigaChat)."""
    if isinstance(raw, dict):
        return raw
    if isinstance(raw, str) and raw.strip():
        try:
            parsed = json.loads(raw)
        except ValueError:
            return {}
        return parsed if isinstance(parsed, dict) else {}
    return {}


# --- Anthropic Messages -------------------------------------------------------


async def _anthropic(
    cfg: Config, system: str, turns: list[Turn], tools: list[ToolSpec]
) -> Reply:
    messages: list[dict] = []
    for turn in turns:
        if isinstance(turn, UserTurn):
            messages.append({"role": "user", "content": turn.text})
        elif isinstance(turn, AssistantTurn):
            # Блоки ответа — как пришли, включая размышления: API требует их назад.
            messages.append({"role": "assistant", "content": turn.raw or turn.text})
        else:
            # Все результаты одного шага — одним сообщением человека.
            messages.append({
                "role": "user",
                "content": [
                    {
                        "type": "tool_result",
                        "tool_use_id": result.call.id,
                        "content": result.content,
                        **({"is_error": True} if result.is_error else {}),
                    }
                    for result in turn.results
                ],
            })
    payload: dict = {
        "model": cfg.model,
        "max_tokens": MAX_OUTPUT_TOKENS,
        "system": system,
        "messages": messages,
    }
    if tools:
        payload["tools"] = [
            {"name": tool.name, "description": tool.description, "input_schema": tool.parameters}
            for tool in tools
        ]
    body = await _post(cfg, "/messages", payload)
    content = body.get("content") or []
    text = "".join(block.get("text", "") for block in content if block.get("type") == "text")
    calls = [
        Call(id=str(block.get("id", "")), name=str(block.get("name", "")),
             arguments=block.get("input") if isinstance(block.get("input"), dict) else {})
        for block in content
        if block.get("type") == "tool_use"
    ]
    usage = body.get("usage") or {}
    tokens = sum(
        int(usage.get(key) or 0)
        for key in ("input_tokens", "output_tokens", "cache_creation_input_tokens",
                    "cache_read_input_tokens")
    )
    return Reply(
        text=text, calls=calls, tokens=tokens, raw=content,
        refused=body.get("stop_reason") == "refusal",
    )


# --- GigaChat -----------------------------------------------------------------


async def _gigachat(cfg: Config, system: str, turns: list[Turn], tools: list[ToolSpec]) -> Reply:
    messages: list[dict] = [{"role": "system", "content": system}]
    for turn in turns:
        if isinstance(turn, UserTurn):
            messages.append({"role": "user", "content": turn.text})
        elif isinstance(turn, AssistantTurn):
            messages.append(turn.raw or {"role": "assistant", "content": turn.text})
        else:
            for result in turn.results:
                messages.append({
                    "role": "function",
                    "name": result.call.name,
                    # GigaChat ждёт здесь JSON-объект строкой.
                    "content": _as_json_object(result.content),
                })
    payload: dict = {"model": cfg.model, "messages": messages, "max_tokens": MAX_OUTPUT_TOKENS}
    if tools:
        payload["functions"] = [
            {"name": tool.name, "description": tool.description, "parameters": tool.parameters}
            for tool in tools
        ]
        payload["function_call"] = "auto"
    body = await _post(cfg, "/chat/completions", payload)
    try:
        choice = body["choices"][0]
        message = choice["message"]
    except (KeyError, IndexError, TypeError) as exc:
        raise ModelUnavailable("ответ без choices") from exc
    calls = []
    function_call = message.get("function_call")
    if isinstance(function_call, dict) and function_call.get("name"):
        # Вызов у GigaChat один за шаг и без своего id — id нужен только нам.
        calls.append(Call(
            id=str(message.get("functions_state_id") or "call"),
            name=str(function_call["name"]),
            arguments=_arguments(function_call.get("arguments")),
        ))
    usage = body.get("usage") or {}
    raw = {k: v for k, v in message.items()
           if k in ("role", "content", "function_call", "functions_state_id")}
    return Reply(
        text=message.get("content") or "",
        calls=calls,
        tokens=int(usage.get("total_tokens") or 0),
        raw=raw,
        refused=choice.get("finish_reason") == "blacklist",
    )


def _as_json_object(content: str) -> str:
    try:
        parsed = json.loads(content)
    except ValueError:
        parsed = None
    if isinstance(parsed, dict):
        return content
    return json.dumps({"result": parsed if parsed is not None else content}, ensure_ascii=False)
