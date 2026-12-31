"""Source provenance is derived from synthetic registry metadata, never a live service."""

import json
from unittest.mock import AsyncMock

import httpx
import pytest

import ga4gh_registry as reg
from helpers import call, connect_error, http_status_error


@pytest.mark.parametrize("tool,kwargs,path,data", [
    (reg.list_services, {}, "/services", []),
    (reg.list_service_types, {}, "/services/types", []),
    (reg.get_service, {"service_id": "example"}, "/services/example",
     {"type": {"version": "9.9.9"}, "version": "8.8.8"}),
])
@pytest.mark.parametrize("registry_url,version", [
    (None, "2.1.0"),
    ("https://custom.example.org/api", "3.4.0"),
])
async def test_source_version_comes_from_registry(monkeypatch, tool, kwargs, path, data, registry_url, version):
    base = registry_url or reg.DEFAULT_REGISTRY_URL
    info = {"type": {"version": version}, "version": "99.0.0"}
    async def fetch(endpoint):
        return ({base + path: data, base + "/service-info": info}[endpoint], None)

    mock_fetch = AsyncMock(side_effect=fetch)
    monkeypatch.setattr(reg, "_fetch", mock_fetch)
    envelope = await call(tool, registry_url=registry_url, **kwargs)

    assert envelope["source"] == {"endpoint": base + path, "version": version}
    assert envelope["errors"] == []
    assert mock_fetch.await_count == 2


@pytest.mark.parametrize("registry_url", [None, "https://custom.example.org/api"])
async def test_get_registry_info_reuses_payload(monkeypatch, registry_url):
    info = {"type": {"version": "4.0.0"}, "version": "9.0.0"}
    fetch = AsyncMock(return_value=(info, None))
    monkeypatch.setattr(reg, "_fetch", fetch)

    envelope = await call(reg.get_registry_info, registry_url=registry_url)

    base = registry_url or reg.DEFAULT_REGISTRY_URL
    assert envelope["data"] == info
    assert envelope["source"] == {"endpoint": base + "/service-info", "version": "4.0.0"}
    fetch.assert_awaited_once_with(base + "/service-info")


@pytest.mark.parametrize("metadata", [
    {},
    {"version": "7.0.0"},
    {"type": None},
    {"type": {"version": None}},
    {"type": {"version": " "}},
    {"type": {"version": 1}},
    [],
])
async def test_missing_spec_version_preserves_primary_success(monkeypatch, metadata):
    fetch = AsyncMock(side_effect=[([], None), (metadata, None)])
    monkeypatch.setattr(reg, "_fetch", fetch)

    envelope = await call(reg.list_services)

    assert envelope["source"]["version"] is None
    assert envelope["data"] == {"services": [], "count": 0}
    assert envelope["errors"] == []


@pytest.mark.parametrize("metadata_failure", [
    (None, connect_error()),
    json.JSONDecodeError("Malformed metadata JSON", "", 0),
])
async def test_metadata_failure_preserves_primary_success(monkeypatch, metadata_failure):
    fetch = AsyncMock(side_effect=[([], None), metadata_failure])
    monkeypatch.setattr(reg, "_fetch", fetch)

    envelope = await call(reg.list_service_types)

    assert envelope["source"]["version"] is None
    assert envelope["data"] == {"types": [], "count": 0}
    assert envelope["errors"] == []


async def test_primary_error_can_still_report_known_registry_version(monkeypatch):
    fetch = AsyncMock(side_effect=[
        (None, http_status_error(404)),
        ({"type": {"version": "2.0.0"}, "version": "8.0.0"}, None),
    ])
    monkeypatch.setattr(reg, "_fetch", fetch)
    envelope = await call(reg.get_service, service_id="missing")
    assert envelope["source"]["version"] == "2.0.0"
    assert envelope["data"] is None
    assert envelope["errors"][0]["code"] == "HTTP_404"


async def test_registry_info_error_has_unknown_version(monkeypatch):
    fetch = AsyncMock(return_value=(None, http_status_error(503)))
    monkeypatch.setattr(reg, "_fetch", fetch)
    envelope = await call(reg.get_registry_info)
    assert envelope["source"]["version"] is None
    assert envelope["errors"][0]["code"] == "HTTP_503"
    assert fetch.await_count == 1


@pytest.mark.parametrize("metadata_status,metadata_body,expected_version", [
    (200, '{"type":{"version":"5.1.0"},"version":"99.0.0"}', "5.1.0"),
    (200, "not JSON", None),
    (503, "temporarily unavailable", None),
])
async def test_registered_mcp_tool_uses_same_registry_http_requests(
    monkeypatch, metadata_status, metadata_body, expected_version
):
    base = "https://example.test/api/v2"
    paths = []
    def handler(request):
        paths.append(str(request.url))
        assert request.method == "GET"
        if str(request.url) == base + "/services":
            return httpx.Response(200, json=[])
        assert str(request.url) == base + "/service-info"
        return httpx.Response(metadata_status, content=metadata_body)

    real_client = httpx.AsyncClient
    monkeypatch.setattr(reg.httpx, "AsyncClient", lambda **kw: real_client(
        transport=httpx.MockTransport(handler), **kw
    ))
    result = await reg.mcp.call_tool("list_services", {"registry_url": base})
    assert result.is_error is False
    envelope = json.loads(result.content[0].text)
    assert envelope["source"] == {"endpoint": base + "/services", "version": expected_version}
    assert envelope["data"] == {"services": [], "count": 0}
    assert envelope["errors"] == []
    assert paths == [base + "/services", base + "/service-info"]
