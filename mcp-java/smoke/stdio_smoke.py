#!/usr/bin/env python3
"""Stdio smoke test for the Java MCP bridge.

Builds the distribution, starts the bridge over stdio, performs the MCP
initialize / tools/list / tools/call handshake, and asserts that all
expected tools are registered and return envelope-shaped responses.
"""
import json
import os
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EXPECTED = {
    "mordecai_health",
    "mordecai_toolchain_detect",
    "mordecai_android_project_detect",
    "android_gradle_test",
    "android_gradle_build",
    "android_apk_inspect",
    "mordecai_bridge_info",
}


def send(proc, obj):
    proc.stdin.write((json.dumps(obj) + "\n").encode())
    proc.stdin.flush()


def read_one(proc, timeout=20):
    deadline = time.time() + timeout
    while time.time() < deadline:
        line = proc.stdout.readline()
        if line:
            line = line.strip()
            if line:
                return json.loads(line)
        time.sleep(0.05)
    raise TimeoutError("no JSON response from bridge")


def main():
    env = dict(os.environ)
    env["GRADLE_USER_HOME"] = env.get("GRADLE_USER_HOME",
        os.path.join(os.path.expanduser("~"), ".gradle"))
    env["JAVA_HOME"] = env.get("JAVA_HOME",
        "/data/user/0/com.androidharness.app/files/linux/lib/jvm/java-17-openjdk")
    gradle = os.path.join(ROOT, "gradlew")
    subprocess.run([gradle, "installDist", "--console=plain"],
                   cwd=ROOT, check=True, env=env, stdout=subprocess.PIPE,
                   stderr=subprocess.STDOUT)

    binary = os.path.join(ROOT, "build", "install", "mcp-java", "bin", "mcp-java")
    if not os.path.isfile(binary):
        binary = None

    if binary:
        proc = subprocess.Popen([binary], stdin=subprocess.PIPE,
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                env=env)
    else:
        proc = subprocess.Popen([gradle, "run", "--console=plain", "-q"],
                                stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                stderr=subprocess.PIPE, cwd=ROOT, env=env)

    try:
        send(proc, {
            "jsonrpc": "2.0", "id": 1, "method": "initialize",
            "params": {
                "protocolVersion": "2024-11-05",
                "capabilities": {},
                "clientInfo": {"name": "smoke", "version": "1.0"},
            },
        })
        init = read_one(proc)
        assert init.get("result", {}).get("serverInfo", {}).get("name") == "mordecai-java-mcp", init

        send(proc, {"jsonrpc": "2.0", "method": "notifications/initialized",
                    "params": {}})
        send(proc, {"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}})
        tools_resp = read_one(proc)
        tools = tools_resp.get("result", {}).get("tools", [])
        names = {t.get("name") for t in tools}
        missing = EXPECTED - names
        assert not missing, f"missing tools: {sorted(missing)}"

        # Call bridge info to verify envelope shape.
        send(proc, {"jsonrpc": "2.0", "id": 3, "method": "tools/call",
                    "params": {"name": "mordecai_bridge_info", "arguments": {}}})
        call = read_one(proc)
        content = call.get("result", {}).get("content", [])
        assert content, call
        text = content[0].get("text", "")
        payload = json.loads(text)
        assert payload.get("status") == "verified", payload
        assert payload.get("name") == "mordecai-java-mcp", payload
        print(f"SMOKE OK: {len(names)} tools registered")
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            proc.kill()


if __name__ == "__main__":
    main()
