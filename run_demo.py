import os
import asyncio
import re
from datetime import datetime
from pathlib import Path

import ollama
import httpx

from nano_graphrag import GraphRAG, QueryParam
from nano_graphrag._storage import Neo4jStorage
from nano_graphrag._utils import compute_args_hash
from nano_graphrag.base import BaseKVStorage

# Tunables via environment variables
MODEL = os.getenv("OLLAMA_MODEL", "qwen2.5:7b-instruct")
BACKEND = os.getenv("GRAPH_BACKEND", "networkx").strip().lower()  # networkx | neo4j
RUN_TAG = os.getenv("RUN_TAG", datetime.now().strftime("%Y%m%d_%H%M%S"))
QUESTION = os.getenv("QUERY", "晋书中出现频率最高的10个人物是谁？")
BOOK_PATH = os.getenv("BOOK_PATH", "./data/jinshu_30000.txt")
BOOK_ENCODING = os.getenv("BOOK_ENCODING", "auto")
RUNS = int(os.getenv("RUNS", "1"))
BASE_SEED = int(os.getenv("OLLAMA_SEED", "42"))
OLLAMA_TIMEOUT_SECONDS = float(os.getenv("OLLAMA_TIMEOUT_SECONDS", "300"))
OLLAMA_MAX_RETRIES = int(os.getenv("OLLAMA_MAX_RETRIES", "6"))
OLLAMA_RETRY_BASE_SECONDS = float(os.getenv("OLLAMA_RETRY_BASE_SECONDS", "1.5"))
CHUNK_TOKEN_SIZE = int(os.getenv("CHUNK_TOKEN_SIZE", "1200"))
CHUNK_OVERLAP_TOKEN_SIZE = int(os.getenv("CHUNK_OVERLAP_TOKEN_SIZE", "100"))
ENTITY_EXTRACT_MAX_GLEANING = int(os.getenv("ENTITY_EXTRACT_MAX_GLEANING", "1"))
ENTITY_EXTRACTION_PROMPT = os.getenv("ENTITY_EXTRACTION_PROMPT", "auto").strip().lower()
QUERY_MODE = os.getenv("QUERY_MODE", "global").strip().lower()
ENABLE_LLM_CACHE = os.getenv("ENABLE_LLM_CACHE", "false")
MAX_INPUT_CHARS = int(os.getenv("MAX_INPUT_CHARS", "0"))
SKIP_INSERT = os.getenv("SKIP_INSERT", "false")
OLLAMA_NUM_GPU = os.getenv("OLLAMA_NUM_GPU")
OLLAMA_MAIN_GPU = os.getenv("OLLAMA_MAIN_GPU")
OLLAMA_LOW_VRAM = os.getenv("OLLAMA_LOW_VRAM")

CURRENT_SEED = BASE_SEED
OLLAMA_CLIENT = ollama.AsyncClient(
    host=os.getenv("OLLAMA_HOST", "http://127.0.0.1:11434"),
    trust_env=False,
)


def _strip_think_blocks(text: str) -> str:
    # Some reasoning models emit <think>...</think>, which hurts structured parsing.
    return re.sub(r"<think>.*?</think>", "", text, flags=re.DOTALL).strip()


def _parse_bool_env(v: str | None) -> bool | None:
    if v is None:
        return None
    return v.strip().lower() in {"1", "true", "yes", "y", "on"}


def _read_one_text_file(file_path: Path, encoding: str) -> str:
    if encoding.strip().lower() != "auto":
        return file_path.read_text(encoding=encoding)

    errors: list[str] = []
    for candidate in ("utf-8-sig", "utf-8", "utf-16", "gb18030"):
        try:
            return file_path.read_text(encoding=candidate)
        except UnicodeError as exc:
            errors.append(f"{candidate}: {exc}")
    raise UnicodeError(f"Cannot decode {file_path}. Tried: {' | '.join(errors)}")


def _read_text(path: str, encoding: str) -> str:
    file_path = Path(path)
    if file_path.is_dir():
        parts = []
        for txt_file in sorted(file_path.glob("*.txt")):
            content = _read_one_text_file(txt_file, encoding)
            parts.append(f"\n\n===== SOURCE FILE: {txt_file.name} =====\n\n{content}")
        if not parts:
            raise FileNotFoundError(f"No .txt files found in directory: {file_path}")
        return "\n".join(parts)

    return _read_one_text_file(file_path, encoding)


def _resolve_entity_extraction_prompt(path: str, text: str) -> str:
    if ENTITY_EXTRACTION_PROMPT not in {"auto", "default"}:
        return ENTITY_EXTRACTION_PROMPT

    path_hint = Path(path).stem.lower()
    sample = text[:4000]
    history_markers = ("晋书", "帝纪", "列传", "志第", "本纪")
    industry_markers = ("年度报告", "营收", "营业收入", "净利润", "毛利率", "公司", "客户", "供应商")
    science_markers = (
        "perovskite",
        "solar cell",
        "efficiency",
        "passivation",
        "device",
        "材料",
        "器件",
        "效率",
        "钙钛矿",
    )

    if "jinshu" in path_hint or any(marker in sample for marker in history_markers):
        return "history"
    if any(k in path_hint for k in ("激光", "年度报告", "report", "finance")) or any(
        marker in sample for marker in industry_markers
    ):
        return "industry"
    if any(
        k in path_hint for k in ("nature", "solar", "perovskite", "science", "review")
    ) or any(marker in sample.lower() for marker in science_markers):
        return "science"
    return "default"


async def ollama_model_if_cache(
    prompt, system_prompt=None, history_messages=None, **kwargs
) -> str:
    kwargs.pop("max_tokens", None)
    response_format = kwargs.pop("response_format", None)
    if isinstance(response_format, dict):
        if response_format.get("type") == "json_object":
            # OpenAI-style json_object -> Ollama JSON mode
            kwargs.setdefault("format", "json")

    messages = []
    if system_prompt:
        messages.append({"role": "system", "content": system_prompt})
    messages.extend(history_messages or [])
    messages.append({"role": "user", "content": prompt})

    hashing_kv: BaseKVStorage = kwargs.pop("hashing_kv", None)
    if hashing_kv is not None:
        args_hash = compute_args_hash(MODEL, CURRENT_SEED, messages)
        if_cache_return = await hashing_kv.get_by_id(args_hash)
        if if_cache_return is not None:
            return if_cache_return["return"]

    options = kwargs.pop("options", {})
    options.setdefault("temperature", 0)
    options.setdefault("seed", CURRENT_SEED)
    if "OLLAMA_NUM_CTX" in os.environ:
        options.setdefault("num_ctx", int(os.getenv("OLLAMA_NUM_CTX", "4096")))
    if "OLLAMA_NUM_PREDICT" in os.environ:
        options.setdefault("num_predict", int(os.getenv("OLLAMA_NUM_PREDICT", "1024")))
    if OLLAMA_NUM_GPU is not None:
        options.setdefault("num_gpu", int(OLLAMA_NUM_GPU))
    if OLLAMA_MAIN_GPU is not None:
        options.setdefault("main_gpu", int(OLLAMA_MAIN_GPU))
    parsed_low_vram = _parse_bool_env(OLLAMA_LOW_VRAM)
    if parsed_low_vram is not None:
        options.setdefault("low_vram", parsed_low_vram)

    response = None
    last_exc = None
    for attempt in range(1, OLLAMA_MAX_RETRIES + 1):
        try:
            response = await asyncio.wait_for(
                OLLAMA_CLIENT.chat(
                    model=MODEL, messages=messages, options=options, **kwargs
                ),
                timeout=OLLAMA_TIMEOUT_SECONDS,
            )
            break
        except asyncio.TimeoutError as exc:
            last_exc = exc
            if attempt >= OLLAMA_MAX_RETRIES:
                raise
            await asyncio.sleep(OLLAMA_RETRY_BASE_SECONDS * (2 ** (attempt - 1)))
        except ollama.ResponseError as exc:
            last_exc = exc
            status_code = getattr(exc, "status_code", None)
            transient = status_code in {429, 500, 502, 503, 504}
            if (not transient) or attempt >= OLLAMA_MAX_RETRIES:
                raise
            await asyncio.sleep(OLLAMA_RETRY_BASE_SECONDS * (2 ** (attempt - 1)))
        except httpx.RequestError as exc:
            last_exc = exc
            if attempt >= OLLAMA_MAX_RETRIES:
                raise
            await asyncio.sleep(OLLAMA_RETRY_BASE_SECONDS * (2 ** (attempt - 1)))

    if response is None:
        raise RuntimeError(
            f"Ollama request failed after {OLLAMA_MAX_RETRIES} attempts: {last_exc}"
        )
    result = _strip_think_blocks(response["message"]["content"])

    if hashing_kv is not None:
        await hashing_kv.upsert(
            {args_hash: {"return": result, "model": MODEL, "seed": CURRENT_SEED}}
        )

    return result


def _build_graphrag(working_dir: str) -> GraphRAG:
    addon_params = {
        "entity_extraction_prompt": RESOLVED_ENTITY_EXTRACTION_PROMPT,
    }
    common_kwargs = dict(
        working_dir=working_dir,
        enable_local=False,  # global-only: no embedding model required
        enable_llm_cache=bool(_parse_bool_env(ENABLE_LLM_CACHE)),
        addon_params=addon_params,
        best_model_func=ollama_model_if_cache,
        cheap_model_func=ollama_model_if_cache,
        best_model_max_async=1,
        cheap_model_max_async=1,
        chunk_token_size=CHUNK_TOKEN_SIZE,
        chunk_overlap_token_size=CHUNK_OVERLAP_TOKEN_SIZE,
        entity_extract_max_gleaning=ENTITY_EXTRACT_MAX_GLEANING,
    )

    if BACKEND == "neo4j":
        addon_params.update(
            {
                "neo4j_url": os.getenv("NEO4J_URL", "bolt://localhost:7687"),
                "neo4j_auth": (
                    os.getenv("NEO4J_USER", "neo4j"),
                    os.environ["NEO4J_PASSWORD"],
                ),
            }
        )
        return GraphRAG(
            graph_storage_cls=Neo4jStorage,
            **common_kwargs,
        )

    return GraphRAG(**common_kwargs)


def main() -> None:
    global CURRENT_SEED, RESOLVED_ENTITY_EXTRACTION_PROMPT

    text = _read_text(BOOK_PATH, BOOK_ENCODING)
    if MAX_INPUT_CHARS > 0:
        text = text[:MAX_INPUT_CHARS]

    RESOLVED_ENTITY_EXTRACTION_PROMPT = _resolve_entity_extraction_prompt(
        BOOK_PATH, text
    )

    for i in range(RUNS):
        CURRENT_SEED = BASE_SEED + i
        working_dir = f"./runs/{RUN_TAG}_{BACKEND}_r{i+1}"
        graph_func = _build_graphrag(working_dir)
        print(
            f"[run {i+1}/{RUNS}] backend={BACKEND}, model={MODEL}, "
            f"seed={CURRENT_SEED}, prompt={RESOLVED_ENTITY_EXTRACTION_PROMPT}, "
            f"book={BOOK_PATH}, chars={len(text)}, working_dir={working_dir}"
        )

        if _parse_bool_env(SKIP_INSERT):
            print("[query-only] skip insert; using existing storage in working_dir")
        else:
            graph_func.insert(text)
        answer = graph_func.query(QUESTION, param=QueryParam(mode=QUERY_MODE))
        print(f"\n--- Answer (run {i+1}) ---\n{answer}\n")


RESOLVED_ENTITY_EXTRACTION_PROMPT = "default"


if __name__ == "__main__":
    main()
