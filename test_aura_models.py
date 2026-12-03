"""Tests for AURA's selectable Gemini and local Ollama model providers."""
from __future__ import annotations

import io
import json
import os
import tempfile
import unittest
import urllib.error
from pathlib import Path
from unittest.mock import Mock, patch

import aura_brain
from aura_brain import AuraBrain
from aura_settings import AuraSettingsManager


class ModelSettingsTests(unittest.TestCase):
    def test_unconfigured_gemini_does_not_use_a_repository_fallback_key(self) -> None:
        contents = [{"role": "user", "parts": [{"text": "Hello"}]}]
        with (
            patch.dict(os.environ, {}, clear=True),
            patch.object(aura_brain, "ENV", {}),
            patch.object(aura_brain, "API_KEY", ""),
            patch.object(aura_brain, "API_KEY_POOL", []),
            patch("urllib.request.urlopen") as urlopen,
            patch.object(
                AuraBrain,
                "_offline_autonomous_dispatch",
                return_value={
                    "candidates": [{
                        "content": {
                            "role": "model",
                            "parts": [{"text": "Hey! How can I help you today?"}],
                        }
                    }]
                },
            ) as offline_dispatch,
        ):
            self.assertEqual(aura_brain._build_api_key_pool(), [])
            result = AuraBrain()._call_api(contents)

        urlopen.assert_not_called()
        offline_dispatch.assert_called_once()
        reply = result["candidates"][0]["content"]["parts"][0]["text"]
        self.assertIn("no usable Gemini API key", reply)
        self.assertNotIn("How can I help you today?", reply)

    def test_gemini_quota_error_does_not_fall_back_to_another_provider(self) -> None:
        contents = [{"role": "user", "parts": [{"text": "What can you do for me?"}]}]
        quota_error = urllib.error.HTTPError(
            "https://generativelanguage.googleapis.com/",
            429,
            "quota exceeded",
            {},
            io.BytesIO(b""),
        )
        with (
            patch.object(aura_brain, "API_KEY", "authorized-test-key"),
            patch.object(aura_brain, "API_KEY_POOL", []),
            patch("urllib.request.urlopen", side_effect=quota_error),
            patch.object(AuraBrain, "_offline_autonomous_dispatch") as offline_dispatch,
        ):
            brain = AuraBrain()
            result = brain._call_api(contents)

        offline_dispatch.assert_not_called()
        self.assertIn("HTTP 429", result["candidates"][0]["content"]["parts"][0]["text"])
        self.assertIn("did not switch to another AI provider", result["candidates"][0]["content"]["parts"][0]["text"])

    def test_live_browser_control_uses_supported_action_arguments(self) -> None:
        with patch("aura_live_browser.LIVE_BROWSER.perform_action", return_value={"success": True}) as perform:
            result = aura_brain.tool_live_browser_control(
                action="scroll",
                direction="up",
                user_id=123,
            )

        self.assertTrue(result["success"])
        self.assertEqual(perform.call_args.kwargs["action"], "scroll")
        self.assertEqual(perform.call_args.kwargs["delta_y"], -420)
        self.assertNotIn("action_type", perform.call_args.kwargs)

    def test_gemini_key_pool_works_without_a_primary_key(self) -> None:
        contents = [{"role": "user", "parts": [{"text": "Hello"}]}]
        response_body = json.dumps({
            "candidates": [{
                "content": {"role": "model", "parts": [{"text": "Configured key works."}]}
            }]
        }).encode("utf-8")
        with (
            patch.dict(os.environ, {"GEMINI_API_KEYS": "pool-only-key"}, clear=True),
            patch.object(aura_brain, "ENV", {}),
            patch.object(aura_brain, "API_KEY", ""),
        ):
            key_pool = aura_brain._build_api_key_pool()
            with (
                patch.object(aura_brain, "API_KEY_POOL", key_pool),
                patch("urllib.request.urlopen", return_value=io.BytesIO(response_body)) as urlopen,
            ):
                result = AuraBrain()._call_api(contents)

        self.assertEqual(key_pool, ["pool-only-key"])
        request = urlopen.call_args.args[0]
        self.assertEqual(request.headers["X-goog-api-key"], "pool-only-key")
        self.assertEqual(result["candidates"][0]["content"]["parts"][0]["text"], "Configured key works.")

    def test_browser_tool_requires_an_explicit_open_request_without_blocking_chat(self) -> None:
        browser_open = Mock(return_value={"success": True})
        model_tool_response = {
            "candidates": [{
                "content": {
                    "role": "model",
                    "parts": [{
                        "functionCall": {
                            "name": "tool_open_browser",
                            "args": {"url": "https://www.google.com"},
                        }
                    }],
                }
            }]
        }
        model_text_response = {
            "candidates": [{
                "content": {
                    "role": "model",
                    "parts": [{"text": "Hi! What can I help you with?"}],
                }
            }]
        }

        for prompt in ("?", "hello"):
            with self.subTest(prompt=prompt):
                brain = AuraBrain()
                with (
                    patch.object(
                        brain,
                        "_call_api",
                        side_effect=[model_tool_response, model_text_response],
                    ) as call_api,
                    patch.dict(aura_brain.AVAILABLE_TOOLS, {"tool_open_browser": browser_open}),
                ):
                    reply = brain.think_and_act(prompt, max_turns=2)

                browser_open.assert_not_called()
                self.assertEqual(reply, "Hi! What can I help you with?")
                self.assertNotIn("didn't ask me to", reply)
                for api_call in call_api.call_args_list:
                    declarations = str(api_call.args[1])
                    self.assertNotIn("tool_open_browser", declarations)
                    self.assertNotIn("tool_browser_action", declarations)

    def test_offline_greeting_ignores_system_framing_and_stale_browser_refusal(self) -> None:
        brain = AuraBrain()
        history = [{
            "role": "model",
            "parts": [{"text": "I didn't open a browser because you didn't ask me to. What would you like help with?"}],
        }]
        framed_prompt = "[LANGUAGE LOCK: English]\nBrowser tools are available.\n\nhello"
        def offline_reply(contents, tools=None, deadline_override=None, offline_user_prompt=None):
            return brain._offline_autonomous_dispatch(contents, tools, user_prompt=offline_user_prompt)

        with (
            patch.object(brain, "_call_api", side_effect=offline_reply),
        ):
            reply = brain.think_and_act(
                framed_prompt,
                conversation_history=history,
                offline_user_prompt="hello",
                max_turns=1,
            )

        self.assertIn("How can I help you today?", reply)
        self.assertEqual(brain.last_tools, [])
        self.assertEqual(history[0]["parts"][0]["text"], "I didn't open a browser because you didn't ask me to. What would you like help with?")

    def test_provider_selection_is_validated_and_persisted(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            config_path = Path(temp_dir) / "settings.json"
            settings = AuraSettingsManager(config_path)
            self.assertTrue(settings.set_model_selection("ollama", "qwen2.5-coder:7b"))
            loaded = AuraSettingsManager(config_path)
            self.assertEqual(loaded.config["brain_settings"]["active_provider"], "ollama")
            self.assertEqual(loaded.config["brain_settings"]["active_model"], "qwen2.5-coder:7b")
            self.assertFalse(settings.set_model_selection("copilot", "gpt-4o"))
            self.assertFalse(settings.set_model_selection("gemini", "not-a-supported-model"))

    def test_ollama_chat_maps_tool_calls_into_brain_format(self) -> None:
        response_body = json.dumps({
            "message": {
                "role": "assistant",
                "content": "Running the requested tool.",
                "tool_calls": [{
                    "id": "tool_call_1",
                    "function": {
                        "name": "tool_status",
                        "arguments": {"verbose": True}
                    }
                }]
            }
        }).encode("utf-8")
        brain = AuraBrain(provider="ollama", model="qwen2.5-coder:7b")
        with patch("urllib.request.urlopen", return_value=io.BytesIO(response_body)) as urlopen:
            result = brain._call_api(
                [
                    {"role": "user", "parts": [{"text": "Check status"}]},
                    {"role": "model", "parts": [{
                        "functionCall": {
                            "id": "tool_call_previous",
                            "name": "tool_status",
                            "args": {"verbose": True}
                        }
                    }]},
                    {"role": "user", "parts": [{
                        "functionResponse": {
                            "id": "tool_call_previous",
                            "name": "tool_status",
                            "response": {"output": {"success": True}}
                        }
                    }]}
                ],
                [{"functionDeclarations": [{
                    "name": "tool_status",
                    "description": "Check status",
                    "parameters": {
                        "type": "OBJECT",
                        "properties": {"verbose": {"type": "BOOLEAN"}}
                    }
                }]}]
            )

        request = urlopen.call_args.args[0]
        self.assertEqual(request.full_url, "http://127.0.0.1:11434/api/chat")
        payload = json.loads(request.data.decode("utf-8"))
        self.assertEqual(payload["model"], "qwen2.5-coder:7b")
        self.assertEqual(payload["messages"][0]["role"], "system")
        self.assertEqual(payload["messages"][2]["tool_calls"][0]["function"]["name"], "tool_status")
        self.assertEqual(payload["messages"][3]["role"], "tool")
        self.assertEqual(payload["messages"][3]["tool_name"], "tool_status")
        self.assertEqual(payload["tools"][0]["function"]["parameters"]["type"], "object")
        parts = result["candidates"][0]["content"]["parts"]
        self.assertEqual(parts[0]["text"], "Running the requested tool.")
        self.assertEqual(parts[1]["functionCall"]["name"], "tool_status")
        self.assertEqual(parts[1]["functionCall"]["args"], {"verbose": True})
        self.assertEqual(parts[1]["functionCall"]["id"], "tool_call_1")


if __name__ == "__main__":
    unittest.main()
