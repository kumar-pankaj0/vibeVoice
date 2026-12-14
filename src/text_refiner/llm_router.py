# src/text_refiner/llm_router.py
"""
This file is the main door to all AI text cleaners.
It tries different AI companies in order so we never fail.
"""

import os
import threading
from openai import OpenAIError
from src.text_refiner.providers.openai_client import run_refinement
from src import log
from src.utils.env_manager import check_api

# 1. Configuration for our Providers
# Fallback order: Groq → Cerebras.
# If Groq fails, we rotate to Cerebras automatically.
PROVIDERS = [
    {
        "name": "Groq",
        "env_var": "GROQ_API_KEY",
        "url": "https://api.groq.com/openai/v1/chat/completions",
        "model": "llama-3.3-70b-versatile",
        "description": "Fastest Performance",
        "feature": "Ultra-low latency",
    },
    {
        "name": "Cerebras",
        "env_var": "CEREBRAS_API_KEY",
        "url": "https://api.cerebras.ai/v1/chat/completions",
        "model": "llama3.1-8b",
        "description": "Fast Backup",
        "feature": "Llama 3.1 8B on Cerebras hardware",
    },
]

# 2. State to remember who is the current leader.
# We start with Groq (index 0).
current_provider_index = 0
# Lock to protect current_provider_index from concurrent read/modify/write races.
_provider_lock = threading.Lock()


def set_primary_provider(index: int) -> None:
    """
    Sets which AI provider we should try to use first.

    Args:
        index: The position in the PROVIDERS list (0 or 1).
    """
    global current_provider_index
    if 0 <= index < len(PROVIDERS):
        with _provider_lock:
            current_provider_index = index
        log.info(f"LLM Router: Primary provider set to {PROVIDERS[index]['name']}")


def refine_text(raw_text: str) -> str:
    """
    Clean the text using the current leader provider.
    If the leader is slow or broken, we return raw text INSTANTLY
     and switch leaders for the next time.

    Args:
        raw_text: The original spoken words.

    Returns:
        The cleaned words, or the original words if the current AI is broken.
    """
    global current_provider_index

    if not raw_text or not raw_text.strip():
        return raw_text

    with _provider_lock:
        provider = PROVIDERS[current_provider_index]
    provider_name = provider["name"]
    provider_env_var = provider["env_var"]

    try:
        # check_api ensures the key is present in os.environ.
        check_api(provider_name, provider_env_var)
        api_key = os.environ.get(provider_env_var, "")
        log.info(f"LLM Router: Using {provider_name} for text refine-ment.")

        return run_refinement(
            api_key=api_key,
            base_url=provider["url"].removesuffix("/chat/completions"),
            model=provider["model"],
            raw_text=raw_text,
        )
    except (OpenAIError, ValueError) as error:
        # If it fails (timeout, network, or key), we rotate to the next provider
        with _provider_lock:
            current_provider_index = (current_provider_index + 1) % len(PROVIDERS)
            next_provider = PROVIDERS[current_provider_index]["name"]

        log.warning(
            f"LLM Router: {provider_name} failed. "
            f"Rotating to {next_provider}. Error: {error}"
        )
        # return raw_text witout refine-ment ( speed reason )
        return raw_text
