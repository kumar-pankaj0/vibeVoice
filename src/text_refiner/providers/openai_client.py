"""Run text cleanup through any OpenAI-compatible chat API."""

from openai import OpenAI

from src.text_refiner.prompts.cleaner_prompt import (
    SYSTEM_CLEANUP_INSTRUCTION,
    refine_user_prompt,
)


def run_refinement(api_key: str, base_url: str, model: str, raw_text: str) -> str:
    """Clean raw text with one chat completion request.

    Raises OpenAIError on network or API failure, and ValueError when the
    reply has no message content.
    """
    client = OpenAI(api_key=api_key, base_url=base_url)
    response = client.chat.completions.create(
        model=model,
        temperature=0.2,
        max_tokens=512,
        messages=[
            {"role": "system", "content": SYSTEM_CLEANUP_INSTRUCTION},
            {"role": "user", "content": refine_user_prompt(raw_text)},
        ],
    )
    content = response.choices[0].message.content
    if content is None:
        raise ValueError("Provider returned an empty message")
    return content
