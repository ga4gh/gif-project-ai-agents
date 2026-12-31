import ga4gh_registry as reg
from helpers import ENVELOPE_FIELDS, call, fake_fetch, fetch_fail, fetch_ok, http_status_error ,timeout_error , connect_error 

import json

# Tests for timeout , ratelimit , auth and parse errors

async def test_timeout_error(monkeypatch):

    error = timeout_error()

    # Replaces _fetch function in ga4gh_registry with the fake_fetch function
    monkeypatch.setattr(reg , "_fetch" , fake_fetch(fetch_fail(error)))

    envelope = await call(reg.list_services)

    assert envelope["errors"][0]["type"] == "TimeoutError"
    assert envelope["errors"][0]["code"] == "TIMEOUT" 
    assert envelope["errors"][0]["retryable"] == True
    assert envelope["errors"][0]["details"]["timeout_seconds"] == 30.0


async def test_ratelimit_error(monkeypatch):

    error = http_status_error(429 , headers={"Retry-After" : "60" })

    monkeypatch.setattr(reg , "_fetch" , fake_fetch(fetch_fail(error)))

    envelope = await call(reg.list_services)

    assert envelope["errors"][0]["type"] == "RateLimitError"
    assert envelope["errors"][0]["code"] == "HTTP_429" 
    assert envelope["errors"][0]["retryable"] == True
   


async def test_unauthorized_error(monkeypatch):

    error = http_status_error(401)

    monkeypatch.setattr(reg , "_fetch" , fake_fetch(fetch_fail(error)))

    envelope = await call(reg.list_services)

    assert envelope["errors"][0]["type"] == "UnauthorizedError"
    assert envelope["errors"][0]["code"] == "HTTP_401" 
    assert envelope["errors"][0]["retryable"] == False


async def test_forbidden_error(monkeypatch):

    error = http_status_error(403)

    monkeypatch.setattr(reg, "_fetch", fake_fetch(fetch_fail(error)))

    envelope = await call(reg.list_services)

    assert envelope["errors"][0]["type"] == "ForbiddenError"
    assert envelope["errors"][0]["code"] == "HTTP_403"
    assert envelope["errors"][0]["retryable"] == False
    

async def test_bad_request_error(monkeypatch):

    error = http_status_error(400)

    monkeypatch.setattr(reg, "_fetch", fake_fetch(fetch_fail(error)))

    envelope = await call(reg.list_services)

    assert envelope["errors"][0]["type"] == "BadRequestError"
    assert envelope["errors"][0]["code"] == "HTTP_400"
    assert envelope["errors"][0]["retryable"] is False


async def test_not_implemented_error(monkeypatch):

    error = http_status_error(501)

    monkeypatch.setattr(reg, "_fetch", fake_fetch(fetch_fail(error)))

    envelope = await call(reg.list_services)

    assert envelope["errors"][0]["type"] == "NotImplementedError"
    assert envelope["errors"][0]["code"] == "HTTP_501"
    assert envelope["errors"][0]["retryable"] == False


async def test_parse_error(monkeypatch):

    error = ValueError("Invalid JSON")

    monkeypatch.setattr(reg , "_fetch" , fake_fetch(fetch_fail(error)))

    envelope = await call(reg.list_services)

    assert envelope["errors"][0]["type"] == "ParseError"
    assert envelope["errors"][0]["code"] == "INVALID_JSON" 
    assert envelope["errors"][0]["retryable"] == False
    assert envelope["errors"][0]["details"]["endpoint"] == "https://registry.ga4gh.org/v1/services"

    

