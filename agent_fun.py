"""Weekend Wizard: ReAct agent with MCP tools and optional reflection."""

from __future__ import annotations

import asyncio
import json
import re
import sys
from contextlib import AsyncExitStack
from pathlib import Path
from typing import Any, Dict, List

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from ollama import chat

SYSTEM = """You are Weekend Wizard, a cheerful weekend helper with access to MCP tools.

Tool names you may use: get_weather, city_to_coords, book_recs, random_joke, random_dog, trivia.
- get_weather: args latitude (float), longitude (float)
- city_to_coords: args city (str)
- book_recs: args topic (str), optional limit (int)
- random_joke: args {} (empty object)
- random_dog: args {} (empty object)
- trivia: args {} (empty object)

Work step by step (ReAct). When you need a tool, respond with ONLY this JSON (no markdown, no other text):
{"action":"<tool_name>","args":{...}}

When you have everything needed for the user, respond with ONLY:
{"action":"final","answer":"<your short, upbeat answer including concrete data and links from tool results>"}

Rules: Use tools when the user asks for weather, books, jokes, dog pictures, or trivia. Combine tool observations into one friendly final answer. Never invent weather temperatures or URLs—only use values from tool results in [tool:...] messages."""


def _extract_json_object(text: str) -> str:
    """Robustly extract the JSON object from a potentially messy LLM response."""
    text = text.strip()
    # Handle markdown code blocks
    if text.startswith("```"):
        lines = text.split("\n")
        inner = lines[1:-1] if len(lines) >= 2 and lines[-1].strip().startswith("```") else lines[1:]
        text = "\n".join(inner).strip()
        if text.lower().startswith("json"):
            text = text[4:].lstrip()

    # If it's already valid JSON, we are done
    try:
        json.loads(text)
        return text
    except json.JSONDecodeError:
        pass

    # Try searching for the first {...} block. 
    # To handle nested braces, we look for the last '}' that could match the first '{'
    # Actually, the simplest prompt-friendly way is to find the first '{' and the last '}' 
    # but that fails if there are multiple objects. 
    # Let's try to find valid JSON substrings:
    for start in range(len(text)):
        if text[start] == '{':
            for end in range(len(text), start, -1):
                if text[end-1] == '}':
                    candidate = text[start:end]
                    try:
                        json.loads(candidate)
                        return candidate
                    except json.JSONDecodeError:
                        continue
    
    # Fallback to the old regex
    m = re.search(r"\{[\s\S]*\}", text)
    return m.group(0) if m else text


def llm_json(messages: List[Dict[str, str]]) -> Dict[str, Any]:
    print(f"  [LLM] Thinking... (messages: {len(messages)})")
    resp = chat(
        model="mistral:7b",
        messages=messages,
        options={"temperature": 0.2},
    )
    txt = resp["message"]["content"]
    try:
        extracted = _extract_json_object(txt)
        return json.loads(extracted)
    except Exception as e:
        print(f"  [LLM] JSON error: {e}")
        print(f"  --- RAW RESPONSE ---\n{txt}\n--------------------")
        print("  [LLM] Attempting repair...")
        fix = chat(
            model="mistral:7b",
            messages=[
                {"role": "system", "content": "Return ONLY valid JSON. No markdown and no extra conversational text."},
                {"role": "user", "content": f"The following text is invalid JSON. Extract ONLY the action and args part as a single JSON object:\n\n{txt}"},
            ],
            options={"temperature": 0},
        )
        fix_txt = fix["message"]["content"]
        try:
            return json.loads(_extract_json_object(fix_txt))
        except Exception as e2:
            print(f"  [LLM] Repair failed: {e2}")
            print(f"  --- FIX RESPONSE ---\n{fix_txt}\n--------------------")
            raise e2


def _reflection_ok(reflect_text: str) -> bool:
    t = reflect_text.strip().lower()
    return t == "looks good" or t.startswith("looks good")


async def main() -> None:
    root = Path(__file__).resolve().parent
    if len(sys.argv) > 1:
        server_path = Path(sys.argv[1]).resolve()
    else:
        server_path = root / "server_fun.py"

    params = StdioServerParameters(
        command=sys.executable,
        args=[str(server_path)],
        cwd=str(root),
    )

    exit_stack = AsyncExitStack()
    try:
        stdio = await exit_stack.enter_async_context(stdio_client(params))
        r_in, w_out = stdio
        session = await exit_stack.enter_async_context(ClientSession(r_in, w_out))
        await session.initialize()

        tools = (await session.list_tools()).tools
        tool_index = {t.name: t for t in tools}
        print("Connected tools:", list(tool_index.keys()))

        history: List[Dict[str, str]] = [{"role": "system", "content": SYSTEM}]
        while True:
            user = input("\nYou: ").strip()
            if not user or user.lower() in {"exit", "quit"}:
                break
            history.append({"role": "user", "content": user})

            for _ in range(8):
                decision = llm_json(history)
                if decision.get("action") == "final":
                    answer = decision.get("answer", "")
                    print("  [LLM] Final answer generated. Running reflection...")
                    reflect = chat(
                        model="mistral:7b",
                        messages=[
                            {
                                "role": "system",
                                "content": (
                                    "You review a weekend-planning reply. If it correctly uses "
                                    "tool data (no invented weather/books/URLs) and addresses the "
                                    "user, reply exactly: looks good. Otherwise output a corrected "
                                    "full reply (same upbeat tone)."
                                ),
                            },
                            {"role": "user", "content": answer},
                        ],
                        options={"temperature": 0},
                    )
                    reflect_msg = reflect["message"]["content"].strip()
                    if not _reflection_ok(reflect_msg):
                        answer = reflect_msg
                    print("\nAgent:", answer)
                    history.append({"role": "assistant", "content": answer})
                    break

                tname = decision.get("action")
                args = decision.get("args") or {}
                if not isinstance(args, dict):
                    args = {}
                
                if tname not in tool_index:
                    print(f"  [Error] Agent tried to call unknown tool: {tname}")
                    history.append(
                        {
                            "role": "assistant",
                            "content": f"(unknown tool {tname!r}; valid: {list(tool_index.keys())})",
                        }
                    )
                    continue

                print(f"  [Tool Call] Calling '{tname}' with {args}")
                result = await session.call_tool(tname, arguments=args)
                if result.content and hasattr(result.content[0], "text"):
                    payload = result.content[0].text
                elif result.content:
                    payload = str(result.content[0])
                else:
                    payload = result.model_dump_json()
                
                print(f"  [Tool Result] Received data from '{tname}'")
                history.append({"role": "assistant", "content": f"[tool:{tname}] {payload}"})
    finally:
        await exit_stack.aclose()


if __name__ == "__main__":
    asyncio.run(main())
