from unittest.mock import MagicMock

import httpx
import pytest

import config
from src.tools.news_search import NewsSearchTool


class FakeResponse:
    def __init__(self, status_code: int, payload=None, text: str = ""):
        self.status_code = status_code
        self._payload = payload or {}
        self.text = text or ""

    def json(self):
        return self._payload

    def raise_for_status(self):
        if self.status_code >= 400:
            request = httpx.Request("GET", "https://newsdata.io/api/1/latest")
            response = httpx.Response(
                self.status_code,
                request=request,
                text=self.text or f"status {self.status_code}",
            )
            raise httpx.HTTPStatusError(
                "erro http",
                request=request,
                response=response,
            )


class FakeAsyncClient:
    def __init__(self, responses):
        self._responses = list(responses)
        self.calls = []

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc, tb):
        return False

    async def get(self, url, params=None, timeout=None):
        self.calls.append({"url": url, "params": params, "timeout": timeout})
        return self._responses.pop(0)


@pytest.mark.asyncio
async def test_news_search_retorna_artigos_quando_sucesso(monkeypatch):
    fake_client = FakeAsyncClient(
        [
            FakeResponse(
                200,
                payload={
                    "results": [
                        {
                            "title": "Titulo",
                            "link": "https://exemplo.com",
                            "source_id": "fonte",
                            "description": "Resumo",
                        }
                    ]
                },
            )
        ]
    )

    monkeypatch.setattr(config, "NEWSDATA_API_KEY", "news-key")
    monkeypatch.setattr("src.tools.news_search.httpx.AsyncClient", lambda: fake_client)

    result = await NewsSearchTool().execute("conv-1", query="últimas notícias de IA")

    assert result["ok"] is True
    assert result["count"] == 1
    assert result["articles"][0]["title"] == "Titulo"
    assert fake_client.calls[0]["params"]["q"] == "de ia"


@pytest.mark.asyncio
async def test_news_search_retried_503_and_then_succeeds(monkeypatch):
    fake_client = FakeAsyncClient(
        [
            FakeResponse(503, text="temporariamente indisponivel"),
            FakeResponse(200, payload={"results": []}),
        ]
    )
    sleep_mock = MagicMock()

    async def fake_sleep(_seconds):
        sleep_mock()

    monkeypatch.setattr(config, "NEWSDATA_API_KEY", "news-key")
    monkeypatch.setattr("src.tools.news_search.httpx.AsyncClient", lambda: fake_client)
    monkeypatch.setattr("src.tools.news_search.asyncio.sleep", fake_sleep)

    result = await NewsSearchTool().execute("conv-1", query="notícias do brasil")

    assert result["ok"] is True
    assert result["count"] == 0
    assert len(fake_client.calls) == 2
    assert sleep_mock.call_count == 1


@pytest.mark.asyncio
async def test_news_search_retorna_erro_estruturado_quando_503_persiste(monkeypatch):
    fake_client = FakeAsyncClient(
        [
            FakeResponse(503, text="temporariamente indisponivel"),
            FakeResponse(503, text="temporariamente indisponivel"),
        ]
    )

    async def fake_sleep(_seconds):
        return None

    monkeypatch.setattr(config, "NEWSDATA_API_KEY", "news-key")
    monkeypatch.setattr("src.tools.news_search.httpx.AsyncClient", lambda: fake_client)
    monkeypatch.setattr("src.tools.news_search.asyncio.sleep", fake_sleep)

    result = await NewsSearchTool().execute("conv-1", query="ultimas noticias")

    assert result["ok"] is False
    assert result["status_code"] == 503
    assert result["retryable"] is True
    assert result["suggested_fallback"] == "web_search"
