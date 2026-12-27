#!/usr/bin/env python3
"""Regression tests: plugin manifest shape and registry/transport parity.

Run: python3 -m unittest test_plugin_manifest -v   (from this directory)
"""
from __future__ import annotations

import importlib.util
import json
import sys
import unittest
from pathlib import Path

MCP_DIR = Path(__file__).parent
PLUGIN_JSON = MCP_DIR.parent / "plugin.json"
SERVER = MCP_DIR / "server.py"


def load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


class PluginManifestTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.manifest = json.loads(PLUGIN_JSON.read_text())
        cls.registry_module = load_module("registry", MCP_DIR / "registry.py")
        cls.registry = cls.registry_module.list_all()
        cls.server = load_module("mordecai_mcp_server", SERVER)

    def test_manifest_is_valid_json_with_required_fields(self):
        self.assertEqual(self.manifest["name"], "mordecai-plugin")
        self.assertIn("mcp", self.manifest)
        self.assertTrue(self.manifest["instructions"])
        self.assertTrue(self.manifest["skills"])

    def test_python_server_is_authoritative_default(self):
        default = self.manifest["mcp"]["mordecai-plugin"]
        self.assertEqual(default["type"], "stdio")
        self.assertEqual(default["command"][0], "python3")

    def test_optional_java_entry_is_optional(self):
        java = self.manifest["mcp"].get("mordecai-plugin-java")
        self.assertIsNotNone(java, "optional Java MCP entry missing")
        self.assertTrue(java.get("optional"))
        self.assertEqual(java["type"], "stdio")
        self.assertIn("mcp-java", java["workingDirectory"])

    def test_registry_tools_are_exposed_by_transport(self):
        registry_names = {tool.name for tool in self.registry}
        definitions = set(self.server.TOOL_DEFINITIONS)
        self.assertTrue(registry_names.issubset(definitions),
                        "registry tools missing from TOOL_DEFINITIONS: "
                        + ", ".join(sorted(registry_names - definitions)))

    def test_tool_names_are_canonical(self):
        for tool in self.registry:
            self.assertRegex(tool.name, r"^[a-z][a-z0-9_.]*$")


if __name__ == "__main__":
    unittest.main()
