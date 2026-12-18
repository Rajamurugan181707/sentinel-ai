"""The same read-only analyst loop as agent.py, on Gemini. Tools, rules and the shape of the answer are shared."""
import json
import logging
import time

from google import genai
from google.genai import errors, types
from sqlalchemy.orm import Session

from app.analyst.agent import SYSTEM
from app.analyst.tools import MAX_CHARS, TOOLS, render, run_tool
from app.config import settings

log = logging.getLogger("sentinel.analyst")
_RETRY_CODES = {429, 500, 503, 504}  # busy or briefly unavailable; anything else (bad key, bad request) fails at once
_WAITS = (1, 3, 8)


def _client():
    return genai.Client(api_key=settings.gemini_api_key.get_secret_value())


def _declaration(t: dict) -> types.FunctionDeclaration:
    schema = t["input_schema"]
    # Gemini rejects an object with no properties, so a tool that takes no arguments is declared without parameters.
    return types.FunctionDeclaration(name=t["name"], description=t["description"],
                                     parameters_json_schema=schema if schema.get("properties") else None)


def _generate(client, **kw):
    """Retries a busy model, then tries the fallback model. Returns (response, model that answered)."""
    models = [kw.pop("model")]
    if settings.analyst_gemini_fallback_model and settings.analyst_gemini_fallback_model != models[0]:
        models.append(settings.analyst_gemini_fallback_model)
    for i, model in enumerate(models):
        for wait in (*_WAITS, None):
            try:
                return client.models.generate_content(model=model, **kw), model
            except errors.APIError as e:
                if e.code not in _RETRY_CODES:
                    raise
                last = i == len(models) - 1
                if wait is None:
                    if last:
                        raise
                    log.warning("%s stayed busy (%s); trying %s", model, e.code, models[i + 1])
                    break
                log.warning("%s answered %s; retrying in %ss", model, e.code, wait)
                time.sleep(wait)


def _text(content) -> str:
    return "".join(p.text for p in (content.parts or []) if p.text and not p.thought)


def ask(dataset_id: int, question: str, history: list[dict], db: Session, client=None) -> dict:
    client = client or _client()
    contents = [types.Content(role="user" if t["role"] == "user" else "model", parts=[types.Part(text=t["content"])]) for t in history]
    contents.append(types.Content(role="user", parts=[types.Part(text=question)]))
    config = types.GenerateContentConfig(
        system_instruction=SYSTEM, max_output_tokens=8192,
        tools=[types.Tool(function_declarations=[_declaration(t) for t in TOOLS])],
        automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),  # we run the tools, so we can log them
    )
    sources, tokens = [], {"input": 0, "output": 0}
    model = settings.analyst_gemini_model
    for _ in range(settings.analyst_max_steps):
        resp, model = _generate(client, model=settings.analyst_gemini_model, contents=contents, config=config)
        u = resp.usage_metadata
        tokens["input"] += (u.prompt_token_count or 0) if u else 0
        tokens["output"] += (u.candidates_token_count or 0) if u else 0
        cand = resp.candidates[0] if resp.candidates else None
        if cand is None or cand.content is None:
            why = (cand.finish_reason if cand else None) or (resp.prompt_feedback.block_reason if resp.prompt_feedback else None)
            return {"answer": f"The model returned no answer{f' ({why})' if why else ''}.", "sources": sources, "model": model, "tokens": tokens}
        calls = [p.function_call for p in (cand.content.parts or []) if p.function_call]
        if not calls:
            return {"answer": _text(cand.content) or "(no answer)", "sources": sources, "model": model, "tokens": tokens}
        contents.append(cand.content)  # sent back unchanged, so the model's own reasoning markers stay attached
        results = []
        for c in calls:
            args = dict(c.args or {})
            sources.append({"tool": c.name, "input": args})
            text = render(run_tool(c.name, args, dataset_id, db))
            results.append(types.Part.from_function_response(name=c.name, response={"result": json.loads(text) if len(text) <= MAX_CHARS else text}))
        contents.append(types.Content(role="user", parts=results))  # every result of this turn in one message
    return {"answer": f"I could not finish within {settings.analyst_max_steps} steps. The tools I used are listed.",
            "sources": sources, "model": model, "tokens": tokens}
