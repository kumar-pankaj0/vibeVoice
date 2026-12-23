# tests/test_llm_router.py

from unittest.mock import patch

from openai import OpenAIError
from src.text_refiner.llm_router import refine_text


def make_mock_api_error():
    """Helper to make a fake API error like a rate limit (429)"""
    return OpenAIError("Rate Limit")


@patch("src.text_refiner.llm_router.check_api")
@patch("src.text_refiner.llm_router.run_refinement")
@patch("src.text_refiner.llm_router.os.environ.get")
def test_router_stays_on_provider_on_failure(mock_env_get, mock_call_api, mock_check_key):
    """Test that the router returns raw text and stays on openRouter, the only provider, if it fails."""
    import src.text_refiner.llm_router as router

    router.current_provider_index = 0  # Reset state
    mock_env_get.return_value = "fake-key"

    # First call fails on openRouter
    mock_call_api.side_effect = make_mock_api_error()
    result1 = router.refine_text("hello")

    assert result1.lower() == "hello"  # Returns raw text immediately
    assert router.current_provider_index == 0  # Stays on openRouter, the only provider

    # Verify first call used openRouter config
    args, kwargs = mock_call_api.call_args_list[0]
    assert kwargs["base_url"] == "https://openrouter.ai/api/v1"
    assert kwargs["model"] == "openrouter/free"


def test_router_empty_input_returns_empty():
    """Test that empty strings return immediately without calling APIs."""
    result = refine_text("")
    assert result == ""
