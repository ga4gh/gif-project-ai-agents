"""GA4GH Service Registry MCP server.

Wraps the GA4GH Service Registry API
(https://github.com/ga4gh/ga4gh-service-registry) and returns every tool
response inside a standardized envelope — data, source, trace, policy,
errors, benchmark, provenance — so agent clients get one consistent,
machine-readable contract regardless of which registry they query.
"""

from __future__ import annotations

import json
import uuid

from dataclasses import dataclass
from enum import Enum

from datetime import datetime, timezone
from typing import Any

import httpx
from mcp.server.mcpserver import MCPServer

mcp = MCPServer("ga4gh-service-registry")

DEFAULT_REGISTRY_URL = "https://registry.ga4gh.org/v1"
USER_AGENT = "ga4gh-service-registry-mcp/1.0"
TIMEOUT_SECONDS = 30.0


class ErrorType(str , Enum):

    """Error categories"""

    TIMEOUT = "TimeoutError"
    NETWORK = "NetworkError"
    BAD_REQUEST = "BadRequestError"
    UNAUTHORIZED = "UnauthorizedError"
    FORBIDDEN = "ForbiddenError"
    NOT_FOUND = "NotFoundError"
    RATE_LIMIT = "RateLimitError"
    NOT_IMPLEMENTED = "NotImplementedError"
    UPSTREAM_CLIENT = "UpstreamClientError"
    UPSTREAM_SERVER = "UpstreamServerError"
    PARSE = "ParseError"
    UPSTREAM = "UpstreamError"


@dataclass(frozen=True)
class ToolError:
    type: ErrorType
    code: str 
    message: str 
    retryable: bool
    details: dict[str, Any] | None = None

    def to_dict(self) -> dict[str, Any]:

        payload: dict[str, Any] = {

            "type": self.type.value,
            "code": self.code,
            "message": self.message,
            "retryable": self.retryable,
        }

        if self.details:
            payload["details"] = self.details

        return payload

# Function to classify errors 

def classify_error(error : Exception , endpoint : str) -> ToolError:

    """Function to classify errors"""

    message = str(error)

    if isinstance(error , httpx.TimeoutException ):

        return ToolError(
            type= ErrorType.TIMEOUT,
            code= "TIMEOUT",
            message= message,
            retryable=True,
            details={
                "endpoint" : endpoint,
                "timeout_seconds" : TIMEOUT_SECONDS
            }
        )

    if isinstance(error , httpx.NetworkError ):

        return ToolError(
            type= ErrorType.NETWORK,
            code= "NETWORK",
            message= message,
            retryable=True,
            details={
                "endpoint" : endpoint,                
            }
        )

    if isinstance(error , httpx.HTTPStatusError ):

        status_code = error.response.status_code

        code = f"HTTP_{status_code}"

        details: dict[str , Any] = {"status_code" : status_code , "endpoint" : endpoint}

        if status_code == 400:

            error_type = ErrorType.BAD_REQUEST
            retryable = False

        elif status_code == 401:

            error_type = ErrorType.UNAUTHORIZED
            retryable = False

        elif status_code == 403:

            error_type = ErrorType.FORBIDDEN
            retryable = False

        elif status_code == 404:

            error_type = ErrorType.NOT_FOUND
            retryable = False

        elif status_code == 429:

            error_type = ErrorType.RATE_LIMIT
            retryable = True

            retry_after = error.response.headers.get("Retry-After")

            if retry_after is not None:
                details["retry_after"] = retry_after

        elif status_code == 501:

            error_type = ErrorType.NOT_IMPLEMENTED
            retryable = False

        elif status_code >= 400 and status_code <500:

            error_type = ErrorType.UPSTREAM_CLIENT
            retryable = False

        elif status_code >= 500:

            error_type = ErrorType.UPSTREAM_SERVER
            retryable = True

        else:

            error_type = ErrorType.UPSTREAM
            retryable = True

        return ToolError(
            type= error_type,
            code = code,
            message=message,
            retryable=retryable,
            details= details
        )

    if isinstance(error , ValueError):
        
        return ToolError(
            type= ErrorType.PARSE,
            code="INVALID_JSON",
            message=message,
            retryable=False,
            details={"endpoint" : endpoint}
        )

    
    return ToolError(
        type= ErrorType.UPSTREAM,
        code="REQUEST_FAILED",
        message=message,
        retryable=True,
        details={"endpoint" : endpoint , "exception" : type(error).__name__}
        
    )    




def _now() -> datetime:
    return datetime.now(timezone.utc)


def _iso(dt: datetime) -> str:
    return dt.isoformat(timespec="milliseconds").replace("+00:00", "Z")


def _dumps(envelope: dict[str, Any]) -> str:
    return json.dumps(envelope, indent=2, default=str)


async def _fetch(endpoint: str) -> tuple[Any, Exception | None]:

    """GET an endpoint once. Returns `(payload, None)` or `(None, error)`."""

    headers = {"User-Agent": USER_AGENT, "Accept": "application/json"}

    async with httpx.AsyncClient(timeout=TIMEOUT_SECONDS) as client:

        try:
            response = await client.get(endpoint, headers=headers)
            response.raise_for_status()
            return response.json(), None

        except ( httpx.HTTPError , ValueError ) as exc:
            return None, exc


def _spec_version(service_info: Any) -> str | None:
    """Return the registry's API specification version, not its software version."""
    service_type = service_info.get("type") if isinstance(service_info, dict) else None
    version = service_type.get("version") if isinstance(service_type, dict) else None
    return version if isinstance(version, str) and version.strip() else None


async def _registry_spec_version(base_url: str) -> str | None:
    """Resolve source metadata from the same registry without inventing a version."""
    try:
        payload, error = await _fetch(f"{base_url}/service-info")
    except json.JSONDecodeError:  # The optional metadata response could be invalid JSON.
        return None
    return _spec_version(payload) if error is None else None


def _match_service_type(service_type: Any, filter_str: str) -> bool:
    """Match a GA4GH ServiceType object against an artifact filter (e.g. 'trs')."""
    if isinstance(service_type, dict):
        return service_type.get("artifact", "").lower() == filter_str.lower()
    return str(service_type).lower() == filter_str.lower()


def _envelope(
    *,
    data: Any,
    endpoint: str,
    source_version: str | None,
    request_id: str,
    start: datetime,
    end: datetime,
    decision: str,
    reason_code: str,
    reason_message: str,
    query: dict[str, Any],
    errors: list[dict[str, Any]] | None = None,
    benchmark: dict[str, Any] | None = None,
) -> dict[str, Any]:
    response_time = _now()
    return {
        "data": data,
        "source": {
            "endpoint": endpoint,
            "version": source_version,
        },
        "trace": {
            "request_id": request_id,
            "timing": {
                "start": _iso(start),
                "end": _iso(end),
                "duration_ms": round((end - start).total_seconds() * 1000),
            },
        },
        "policy": {
            "decision": decision,
            "reason": {
                "code": reason_code,
                "message": reason_message,
            },
        },
        "errors": errors or [],
        "benchmark": benchmark,
        "provenance": {
            "query_provenance": query,
            "response_provenance": {
                "source_endpoint": endpoint,
                "retrieved_at": _iso(end),
            },
            "timestamp": _iso(response_time),
        },
    }


def _error_envelope(
    error: httpx.HTTPError,
    endpoint: str,
    request_id: str,
    start: datetime,
    query: dict[str, Any],
    *,
    source_version: str | None,
) -> str:

    end = _now()

    errors = classify_error(error,endpoint)    

    return _dumps(_envelope(
        data=None,
        endpoint=endpoint,
        source_version=source_version,
        request_id=request_id,
        start=start,
        end=end,
        decision="allow",
        reason_code=errors.code,
        reason_message=errors.message,
        query=query,
        errors=[errors.to_dict()],
    ))


@mcp.tool()
async def list_services(service_type: str | None = None, registry_url: str | None = None) -> str:
    """List services registered in a GA4GH Service Registry.

    Calls GET {registry_url}/services and, if `service_type` is given,
    filters client-side on the service's `type.artifact` field (e.g.
    "trs", "wes", "tes", "drs").

    Args:
        service_type: Optional artifact filter (trs, wes, tes, drs, etc.)
        registry_url: Optional custom registry base URL (defaults to the
            official GA4GH registry)
    """
    base_url = registry_url or DEFAULT_REGISTRY_URL
    endpoint = f"{base_url}/services"
    request_id = f"req-{uuid.uuid4().hex[:12]}"
    query = {"operation": "getServices", "registry_url": base_url, "service_type": service_type}
    start = _now()

    payload, error = await _fetch(endpoint)
    source_version = await _registry_spec_version(base_url)
    if error is not None:
        return _error_envelope(error, endpoint, request_id, start, query, source_version=source_version)

    services = payload if isinstance(payload, list) else []
    if service_type:
        services = [s for s in services if _match_service_type(s.get("type"), service_type)]

    return _dumps(_envelope(
        data={"services": services, "count": len(services)},
        endpoint=endpoint,
        source_version=source_version,
        request_id=request_id,
        start=start,
        end=_now(),
        decision="allow",
        reason_code="POLICY_OK",
        reason_message="Request allowed.",
        query=query,
    ))


@mcp.tool()
async def get_service(service_id: str, registry_url: str | None = None) -> str:
    """Get details for a specific GA4GH service by ID.

    Calls GET {registry_url}/services/{serviceId}.

    Args:
        service_id: Service ID to retrieve
        registry_url: Optional custom registry base URL
    """
    base_url = registry_url or DEFAULT_REGISTRY_URL
    endpoint = f"{base_url}/services/{service_id}"
    request_id = f"req-{uuid.uuid4().hex[:12]}"
    query = {"operation": "getServiceById", "registry_url": base_url, "service_id": service_id}
    start = _now()

    payload, error = await _fetch(endpoint)
    source_version = await _registry_spec_version(base_url)
    if error is not None:
        return _error_envelope(error, endpoint, request_id, start, query, source_version=source_version)

    return _dumps(_envelope(
        data=payload,
        endpoint=endpoint,
        source_version=source_version,
        request_id=request_id,
        start=start,
        end=_now(),
        decision="allow",
        reason_code="POLICY_OK",
        reason_message="Request allowed.",
        query=query,
    ))


@mcp.tool()
async def list_service_types(registry_url: str | None = None) -> str:
    """List all distinct service types exposed by a GA4GH Service Registry.

    Calls GET {registry_url}/services/types.

    Args:
        registry_url: Optional custom registry base URL
    """
    base_url = registry_url or DEFAULT_REGISTRY_URL
    endpoint = f"{base_url}/services/types"
    request_id = f"req-{uuid.uuid4().hex[:12]}"
    query = {"operation": "getServiceTypes", "registry_url": base_url}
    start = _now()

    payload, error = await _fetch(endpoint)
    source_version = await _registry_spec_version(base_url)
    if error is not None:
        return _error_envelope(error, endpoint, request_id, start, query, source_version=source_version)

    types = payload if isinstance(payload, list) else []
    return _dumps(_envelope(
        data={"types": types, "count": len(types)},
        endpoint=endpoint,
        source_version=source_version,
        request_id=request_id,
        start=start,
        end=_now(),
        decision="allow",
        reason_code="POLICY_OK",
        reason_message="Request allowed.",
        query=query,
    ))


@mcp.tool()
async def get_registry_info(registry_url: str | None = None) -> str:
    """Get service-info metadata about the registry itself.

    Calls GET {registry_url}/service-info.

    Args:
        registry_url: Optional custom registry base URL
    """
    base_url = registry_url or DEFAULT_REGISTRY_URL
    endpoint = f"{base_url}/service-info"
    request_id = f"req-{uuid.uuid4().hex[:12]}"
    query = {"operation": "getServiceInfo", "registry_url": base_url}
    start = _now()

    payload, error = await _fetch(endpoint)
    source_version = _spec_version(payload) if error is None else None
    if error is not None:
        return _error_envelope(error, endpoint, request_id, start, query, source_version=source_version)

    return _dumps(_envelope(
        data=payload,
        endpoint=endpoint,
        source_version=source_version,
        request_id=request_id,
        start=start,
        end=_now(),
        decision="allow",
        reason_code="POLICY_OK",
        reason_message="Request allowed.",
        query=query,
    ))


def main() -> None:
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
