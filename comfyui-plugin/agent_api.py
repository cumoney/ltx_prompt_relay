"""HTTP-to-browser bridge for external Prompt Relay agent imports."""

from __future__ import annotations

import time
import uuid
from collections import OrderedDict

from aiohttp import web
from server import PromptServer


API_VERSION = 1
EVENT_NAME = "prompt-relay-import"
MAX_IMPORT_CHARS = 200_000
MAX_JOBS = 100
JOB_TTL_MS = 60 * 60 * 1000
_JOBS: OrderedDict[str, dict] = OrderedDict()


def _now_ms() -> int:
    return int(time.time() * 1000)


def _cleanup_jobs() -> None:
    cutoff = _now_ms() - JOB_TTL_MS
    for request_id in list(_JOBS):
        if _JOBS[request_id]["created_at"] < cutoff:
            _JOBS.pop(request_id, None)
    while len(_JOBS) > MAX_JOBS:
        _JOBS.popitem(last=False)


def _public_job(job: dict, include_payload: bool = False) -> dict:
    result = {
        "request_id": job["request_id"],
        "status": job["status"],
        "node_id": job["node_id"],
        "target_client_id": job["target_client_id"],
        "applied_node_id": job["applied_node_id"],
        "error": job["error"],
        "created_at": job["created_at"],
        "updated_at": job["updated_at"],
    }
    if include_payload:
        result.update({"markdown": job["markdown"], "title": job["title"]})
    return result


def _json_error(message: str, status: int, **extra) -> web.Response:
    return web.json_response({"success": False, "message": message, **extra}, status=status)


async def _request_json(request) -> dict | None:
    try:
        value = await request.json()
    except Exception:
        return None
    return value if isinstance(value, dict) else None


routes = PromptServer.instance.routes


@routes.get("/prompt-relay/health")
async def prompt_relay_health(_request):
    _cleanup_jobs()
    client_ids = list(PromptServer.instance.sockets.keys())
    pending = sum(job["status"] in {"queued", "dispatched"} for job in _JOBS.values())
    return web.json_response({
        "success": True,
        "api_version": API_VERSION,
        "browser_clients": len(client_ids),
        "client_ids": client_ids,
        "pending_imports": pending,
        "ready_for_automatic_import": len(client_ids) == 1,
    })


@routes.post("/prompt-relay/import")
async def prompt_relay_import(request):
    _cleanup_jobs()
    data = await _request_json(request)
    if data is None:
        return _json_error("Request body must be a JSON object.", 400)

    markdown = data.get("markdown", data.get("text"))
    if not isinstance(markdown, str) or not markdown.strip():
        return _json_error("'markdown' or 'text' must be a non-empty string.", 400)
    markdown = markdown.strip()
    if len(markdown) > MAX_IMPORT_CHARS:
        return _json_error(f"Prompt document exceeds {MAX_IMPORT_CHARS} characters.", 413)

    node_id = data.get("node_id", data.get("nodeId"))
    requested_client = data.get("client_id", data.get("clientId"))
    if requested_client is not None:
        requested_client = str(requested_client)
    client_ids = list(PromptServer.instance.sockets.keys())
    if requested_client and requested_client not in client_ids:
        return _json_error(
            "Requested browser client is not connected.",
            409,
            client_ids=client_ids,
        )
    if not requested_client and len(client_ids) > 1:
        return _json_error(
            "Multiple ComfyUI browser clients are connected; provide 'client_id'.",
            409,
            client_ids=client_ids,
        )

    target_client = requested_client or (client_ids[0] if len(client_ids) == 1 else None)
    request_id = uuid.uuid4().hex
    now = _now_ms()
    job = {
        "request_id": request_id,
        "status": "dispatched" if target_client else "queued",
        "markdown": markdown,
        "title": str(data.get("title") or ""),
        "node_id": node_id,
        "target_client_id": target_client,
        "applied_node_id": None,
        "error": None,
        "created_at": now,
        "updated_at": now,
    }
    _JOBS[request_id] = job

    event_data = _public_job(job, include_payload=True)
    if target_client:
        await PromptServer.instance.send(EVENT_NAME, event_data, sid=target_client)

    return web.json_response({
        "success": True,
        **_public_job(job),
        "browser_clients": len(client_ids),
        "status_url": f"/prompt-relay/import/{request_id}",
    }, status=202)


@routes.get("/prompt-relay/import/pending")
async def prompt_relay_pending(request):
    _cleanup_jobs()
    client_id = request.rel_url.query.get("client_id", "").strip()
    if not client_id:
        return _json_error("Query parameter 'client_id' is required.", 400)
    if client_id not in PromptServer.instance.sockets:
        return _json_error("Browser client is not connected.", 409)

    now = _now_ms()
    pending = []
    for job in _JOBS.values():
        if job["status"] == "queued" and job["target_client_id"] is None:
            job["status"] = "dispatched"
            job["target_client_id"] = client_id
            job["updated_at"] = now
        if job["status"] == "dispatched" and job["target_client_id"] == client_id:
            pending.append(_public_job(job, include_payload=True))
    return web.json_response({"success": True, "imports": pending})


@routes.post("/prompt-relay/import/{request_id}/ack")
async def prompt_relay_ack(request):
    _cleanup_jobs()
    request_id = request.match_info["request_id"]
    job = _JOBS.get(request_id)
    if job is None:
        return _json_error("Import request not found or expired.", 404)

    data = await _request_json(request)
    if data is None:
        return _json_error("Request body must be a JSON object.", 400)
    status = data.get("status")
    if status not in {"applied", "failed"}:
        return _json_error("'status' must be 'applied' or 'failed'.", 400)
    client_id = str(data.get("client_id", data.get("clientId")) or "")
    if job["target_client_id"] and client_id != job["target_client_id"]:
        return _json_error("Acknowledgement came from a different browser client.", 409)

    if job["status"] not in {"applied", "failed"}:
        job["status"] = status
        job["applied_node_id"] = data.get("node_id", data.get("nodeId"))
        job["error"] = str(data.get("error") or "") or None
        job["updated_at"] = _now_ms()
    return web.json_response({"success": True, **_public_job(job)})


@routes.get("/prompt-relay/import/{request_id}")
async def prompt_relay_import_status(request):
    _cleanup_jobs()
    job = _JOBS.get(request.match_info["request_id"])
    if job is None:
        return _json_error("Import request not found or expired.", 404)
    return web.json_response({"success": True, **_public_job(job)})
