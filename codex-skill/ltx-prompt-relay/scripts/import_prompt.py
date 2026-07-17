#!/usr/bin/env python3
"""Import a Prompt Relay document through ComfyUI and wait for browser acknowledgement."""

from __future__ import annotations

import argparse
import json
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path


class ApiError(RuntimeError):
    def __init__(self, message: str, status: int | None = None, detail: dict | None = None):
        super().__init__(message)
        self.status = status
        self.detail = detail or {}


def make_opener() -> urllib.request.OpenerDirector:
    # LAN ComfyUI servers must not be sent through the machine's HTTP proxy.
    return urllib.request.build_opener(urllib.request.ProxyHandler({}))


def request_json(
    opener: urllib.request.OpenerDirector,
    url: str,
    method: str = "GET",
    payload: dict | None = None,
) -> tuple[int, dict]:
    body = None if payload is None else json.dumps(payload, ensure_ascii=False).encode("utf-8")
    headers = {"Accept": "application/json"}
    if body is not None:
        headers["Content-Type"] = "application/json"
    request = urllib.request.Request(url, data=body, headers=headers, method=method)
    try:
        with opener.open(request, timeout=10) as response:
            raw = response.read().decode("utf-8", errors="replace")
            return response.status, json.loads(raw) if raw else {}
    except urllib.error.HTTPError as exc:
        raw = exc.read().decode("utf-8", errors="replace")
        try:
            detail = json.loads(raw)
        except json.JSONDecodeError:
            detail = {"message": raw.strip() or exc.reason}
        raise ApiError(f"HTTP {exc.code} {url}: {detail}", exc.code, detail) from exc
    except (urllib.error.URLError, TimeoutError) as exc:
        raise ApiError(f"cannot reach {url}: {exc}") from exc


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path", type=Path, help="validated English Prompt Relay Markdown")
    parser.add_argument("--base-url", default="http://127.0.0.1:8188")
    parser.add_argument("--node-id")
    parser.add_argument("--client-id")
    parser.add_argument("--title")
    parser.add_argument("--timeout", type=float, default=30.0)
    parser.add_argument("--poll-interval", type=float, default=0.5)
    args = parser.parse_args()

    if args.timeout <= 0 or args.poll_interval <= 0:
        parser.error("--timeout and --poll-interval must be greater than zero")
    try:
        markdown = args.path.read_text(encoding="utf-8").strip()
    except OSError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    if not markdown:
        print("ERROR: prompt document is empty", file=sys.stderr)
        return 2

    base_url = args.base_url.rstrip("/")
    opener = make_opener()
    try:
        try:
            _, health = request_json(opener, f"{base_url}/prompt-relay/health")
        except ApiError as bridge_error:
            if bridge_error.status != 404:
                raise
            try:
                request_json(opener, f"{base_url}/system_stats")
            except ApiError:
                raise bridge_error
            raise ApiError(
                "ComfyUI is online, but the Prompt Relay HTTP bridge is not loaded. "
                "Install/sync the enhanced plugin, restart the ComfyUI process, and refresh the browser."
            ) from bridge_error
        clients = health.get("client_ids", [])
        print(
            f"bridge: online, browser_clients={health.get('browser_clients', len(clients))}, "
            f"pending={health.get('pending_imports', 0)}"
        )
        payload = {"markdown": markdown}
        if args.node_id is not None:
            payload["node_id"] = args.node_id
        if args.client_id is not None:
            payload["client_id"] = args.client_id
        if args.title:
            payload["title"] = args.title
        _, accepted = request_json(
            opener,
            f"{base_url}/prompt-relay/import",
            method="POST",
            payload=payload,
        )
        request_id = accepted["request_id"]
        status_url = urllib.parse.urljoin(
            f"{base_url}/", accepted.get("status_url", f"prompt-relay/import/{request_id}")
        )
        deadline = time.monotonic() + args.timeout
        last_status = None
        while time.monotonic() < deadline:
            _, job = request_json(opener, status_url)
            status = job.get("status")
            if status != last_status:
                print(f"job {request_id}: {status}")
                last_status = status
            if status == "applied":
                print(
                    f"APPLIED: request_id={request_id}, node_id={job.get('applied_node_id')}"
                )
                return 0
            if status == "failed":
                print(f"FAILED: {job.get('error') or 'browser rejected the import'}", file=sys.stderr)
                return 1
            time.sleep(args.poll_interval)
        print(
            f"NOT APPLIED: request_id={request_id}, last_status={last_status}; "
            "open ComfyUI with the target Prompt Relay timeline node and retry",
            file=sys.stderr,
        )
        return 1
    except (ApiError, KeyError, json.JSONDecodeError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
