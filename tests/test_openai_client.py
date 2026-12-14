from unittest.mock import Mock, patch
from src.text_refiner.providers.openai_client import run_refinement
import pytest
from openai import OpenAIError


@patch("src.text_refiner.providers.openai_client.OpenAI")
def test_run_refinement_success(mock_openai_cls):
    mock_client = Mock()
    mock_client.chat.completions.create.return_value = Mock(
        choices=[Mock(message=Mock(content="Cleaned text"))]
    )
    mock_openai_cls.return_value = mock_client

    result = run_refinement(
        api_key="test_api",
        base_url="https://api.test.com/v1",
        model="test_model",
        raw_text="dirty text",
    )
    assert result.choices[0].message.content == "Cleaned text"
    kwargs = mock_client.chat.completions.create.call_args.kwargs
    assert kwargs["model"] == "test_model"
    assert "dirty text" in str(kwargs["messages"])


@patch("src.text_refiner.,providers.openai_client.OpenAI")
def test_run_refinement_error(mock_openai_cls):
    mock_client = Mock()
    mock_client.chat.completions.create.side_effect = OpenAIError("boom")
    mock_openai_cls.return_value = mock_client
    with pytest.raises(OpenAIError):
        run_refinement(
            api_key="wrong_key",
            base_url="https://api.test.com/v1",
            model="test-model",
            raw_text="text",
        )
