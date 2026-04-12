from unittest.mock import MagicMock

import pytest

import config
from src.providers.provider_factory import ProviderFactory


def test_provider_factory_cria_gemini(monkeypatch):
    fake_instance = object()
    fake_constructor = MagicMock(return_value=fake_instance)

    monkeypatch.setattr(config, "LLM_PROVIDER", "gemini")
    monkeypatch.setattr(config, "GEMINI_API_KEY", "gemini-key")
    monkeypatch.setattr(
        "src.providers.provider_factory.GeminiProvider",
        fake_constructor,
    )

    instance = ProviderFactory.create()

    assert instance is fake_instance
    fake_constructor.assert_called_once_with(api_key="gemini-key")


def test_provider_factory_cria_deepseek(monkeypatch):
    fake_instance = object()
    fake_constructor = MagicMock(return_value=fake_instance)

    monkeypatch.setattr(config, "LLM_PROVIDER", "deepseek")
    monkeypatch.setattr(config, "DEEPSEEK_API_KEY", "deepseek-key")
    monkeypatch.setattr(
        "src.providers.provider_factory.DeepSeekProvider",
        fake_constructor,
    )

    instance = ProviderFactory.create()

    assert instance is fake_instance
    fake_constructor.assert_called_once_with(api_key="deepseek-key")


def test_provider_factory_cria_openai(monkeypatch):
    fake_instance = object()
    fake_constructor = MagicMock(return_value=fake_instance)

    monkeypatch.setattr(config, "LLM_PROVIDER", "openai")
    monkeypatch.setattr(config, "OPENAI_API_KEY", "openai-key")
    monkeypatch.setattr(
        "src.providers.provider_factory.OpenAIProvider",
        fake_constructor,
    )

    instance = ProviderFactory.create()

    assert instance is fake_instance
    fake_constructor.assert_called_once_with(api_key="openai-key")


def test_provider_factory_rejeita_provider_invalido(monkeypatch):
    monkeypatch.setattr(config, "LLM_PROVIDER", "inexistente")

    with pytest.raises(ValueError, match="não suportado"):
        ProviderFactory.create()


@pytest.mark.parametrize(
    ("provider_name", "config_attr", "expected_message"),
    [
        ("gemini", "GEMINI_API_KEY", "GEMINI_API_KEY não configurada"),
        ("deepseek", "DEEPSEEK_API_KEY", "DEEPSEEK_API_KEY não configurada"),
        ("openai", "OPENAI_API_KEY", "OPENAI_API_KEY não configurada"),
    ],
)
def test_provider_factory_falha_sem_api_key(
    monkeypatch,
    provider_name,
    config_attr,
    expected_message,
):
    monkeypatch.setattr(config, "LLM_PROVIDER", provider_name)
    monkeypatch.setattr(config, config_attr, "")

    with pytest.raises(EnvironmentError, match=expected_message):
        ProviderFactory.create()
