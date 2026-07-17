import asyncio
import importlib.util
import json
import sys
import types
import unittest
from pathlib import Path


class FakeResponse:
    def __init__(self, data, status=200):
        self.data = data
        self.status = status


class FakeWeb:
    Response = FakeResponse

    @staticmethod
    def json_response(data, status=200):
        return FakeResponse(data, status)


class FakeRoutes:
    def _decorator(self, _path):
        return lambda func: func

    get = _decorator
    post = _decorator


class FakePromptServerInstance:
    def __init__(self):
        self.routes = FakeRoutes()
        self.sockets = {}
        self.sent = []

    async def send(self, event, data, sid=None):
        self.sent.append((event, data, sid))


class FakeRequest:
    def __init__(self, data=None, query=None, match_info=None):
        self._data = data
        self.rel_url = types.SimpleNamespace(query=query or {})
        self.match_info = match_info or {}

    async def json(self):
        if self._data is None:
            raise json.JSONDecodeError("missing", "", 0)
        return self._data


def load_agent_api():
    fake_instance = FakePromptServerInstance()
    server_module = types.ModuleType("server")
    server_module.PromptServer = types.SimpleNamespace(instance=fake_instance)
    aiohttp_module = types.ModuleType("aiohttp")
    aiohttp_module.web = FakeWeb
    previous_server = sys.modules.get("server")
    previous_aiohttp = sys.modules.get("aiohttp")
    sys.modules["server"] = server_module
    sys.modules["aiohttp"] = aiohttp_module
    try:
        path = Path(__file__).parents[1] / "agent_api.py"
        spec = importlib.util.spec_from_file_location("prompt_relay_agent_api_test", path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
    finally:
        if previous_server is None:
            sys.modules.pop("server", None)
        else:
            sys.modules["server"] = previous_server
        if previous_aiohttp is None:
            sys.modules.pop("aiohttp", None)
        else:
            sys.modules["aiohttp"] = previous_aiohttp
    return module, fake_instance


class AgentApiTests(unittest.TestCase):
    def setUp(self):
        self.api, self.server = load_agent_api()

    def run_async(self, coroutine):
        return asyncio.run(coroutine)

    def test_queued_import_is_claimed_and_acknowledged(self):
        response = self.run_async(self.api.prompt_relay_import(FakeRequest({
            "markdown": "# Global Prompt\nStyle: test.\n\n# Shot Prompts\nShot 1 1s, prompt: Look up.",
            "node_id": 42,
        })))
        self.assertEqual(response.status, 202)
        self.assertEqual(response.data["status"], "queued")
        request_id = response.data["request_id"]

        self.server.sockets["client-1"] = object()
        pending = self.run_async(self.api.prompt_relay_pending(FakeRequest(
            query={"client_id": "client-1"},
        )))
        self.assertEqual(pending.status, 200)
        self.assertEqual(pending.data["imports"][0]["request_id"], request_id)
        self.assertEqual(pending.data["imports"][0]["status"], "dispatched")

        ack = self.run_async(self.api.prompt_relay_ack(FakeRequest(
            {"status": "applied", "client_id": "client-1", "node_id": 42},
            match_info={"request_id": request_id},
        )))
        self.assertEqual(ack.status, 200)
        self.assertEqual(ack.data["status"], "applied")
        self.assertEqual(ack.data["applied_node_id"], 42)

    def test_online_client_receives_websocket_event(self):
        self.server.sockets["client-1"] = object()
        response = self.run_async(self.api.prompt_relay_import(FakeRequest({
            "markdown": "# Shot Prompts\nShot 1 1s, prompt: Look up.",
        })))
        self.assertEqual(response.data["status"], "dispatched")
        self.assertEqual(len(self.server.sent), 1)
        self.assertEqual(self.server.sent[0][0], "prompt-relay-import")
        self.assertEqual(self.server.sent[0][2], "client-1")

    def test_multiple_clients_require_explicit_target(self):
        self.server.sockets.update({"client-1": object(), "client-2": object()})
        response = self.run_async(self.api.prompt_relay_import(FakeRequest({
            "markdown": "# Shot Prompts\nShot 1 1s, prompt: Look up.",
        })))
        self.assertEqual(response.status, 409)
        self.assertEqual(response.data["client_ids"], ["client-1", "client-2"])


if __name__ == "__main__":
    unittest.main()
