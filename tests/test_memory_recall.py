import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import time
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from bridge_core import agents


def load_memory(tmp_path):
    source = Path(__file__).resolve().parents[1] / "bridge_core" / "memory_3tier.py"
    module_path = tmp_path / "bridge_core" / source.name
    module_path.parent.mkdir(exist_ok=True)
    module_path.write_bytes(source.read_bytes())
    spec = importlib.util.spec_from_file_location("test_memory_3tier", module_path)
    memory = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(memory)
    memory._save_bg = memory._save
    return memory


def test_recall_recency_supports_timestamp_and_legacy_ts(tmp_path, monkeypatch):
    monkeypatch.setitem(sys.modules, "chromadb", None)
    memory = load_memory(tmp_path)
    now = time.time()
    older = {"task": "sort lists", "ts": now - 8 * 86400}
    newer = {"task": "sort lists", "timestamp": now}
    memory._mem["recall"]["recent_tasks"] = [older, newer]
    assert memory.recall_search("sort") == [newer, older]


def test_chroma_indexes_new_and_existing_tasks(tmp_path, monkeypatch):
    chromadb = pytest.importorskip("chromadb")
    from chromadb.api.types import EmbeddingFunction

    class FixtureEmbedding(EmbeddingFunction):
        def __init__(self):
            pass

        @staticmethod
        def name():
            return "fixture-recall"

        def get_config(self):
            return {}

        def __call__(self, input):
            return [
                [1.0, 0.0] if "bicycle" in text or "cycling" in text else [0.0, 1.0]
                for text in input
            ]

    client = chromadb.PersistentClient(path=str(tmp_path / "test_chroma"))
    collection = client.get_or_create_collection(
        "m4st_archival",
        embedding_function=FixtureEmbedding(),
        metadata={"hnsw:space": "cosine"},
    )

    class TestClient:
        def get_or_create_collection(self, name, metadata):
            assert name == collection.name
            return collection

    monkeypatch.setattr(chromadb, "PersistentClient", lambda path: TestClient())
    old = {"task": "Repair bicycle", "result": "Fixed the chain", "ts": time.time()}
    (tmp_path / "memory_3tier.json").write_text(
        json.dumps({"recall": {"recent_tasks": [old]}}), encoding="utf-8"
    )
    memory = load_memory(tmp_path)
    memory.recall_add_task("Bake bread", "Made sourdough", ["timer"])
    memory.archival_save_project("Garden", "Planted tomatoes")
    assert collection.count() == 3
    assert memory.recall_search("cycling", max_results=1) == [old]
    assert memory.recall_search("sourdough", max_results=1)[0]["tools"] == ["timer"]
    assert memory.t_memory_search("cycling").startswith("Recent:\n  • Repair bicycle")
    assert "Repair bicycle" not in memory.archival_search("cycling")

    reloaded = load_memory(tmp_path)
    assert collection.count() == 3
    assert reloaded.recall_search("cycling", max_results=1) == [old]


def test_mcp_recall_over_stdio(tmp_path):
    pytest.importorskip("chromadb")
    server = Path(__file__).resolve().parents[1] / "mcp_servers" / "memory_mcp.py"
    launcher = """
import runpy
import sys
import chromadb
from chromadb.api.types import EmbeddingFunction

class FixtureEmbedding(EmbeddingFunction):
    def __init__(self):
        pass

    @staticmethod
    def name():
        return "fixture-memory-mcp"

    def __call__(self, input):
        return [[1.0, 0.0] if "bicycle" in text or "cycling" in text else [0.0, 1.0]
                for text in input]

client = chromadb.PersistentClient(path=sys.argv[2])

class Client:
    def get_or_create_collection(self, name, metadata):
        return client.get_or_create_collection(name, metadata=metadata,
                                               embedding_function=FixtureEmbedding())

chromadb.PersistentClient = lambda path: Client()
runpy.run_path(sys.argv[1], run_name="__main__")
"""
    (tmp_path / "memory_3tier.json").write_text(
        json.dumps({"recall": {"recent_tasks": [{"task": "Bake bread", "ts": time.time()}]}}),
        encoding="utf-8",
    )
    calls = [
        ("memory_store", {"key": "task", "value": "Repair bicycle"}),
        ("memory_search", {"tier": "recall", "query": "cycling", "n": 1}),
        ("memory_search", {"tier": "recall", "query": "bread", "n": 1}),
        ("memory_search", {"query": "cycling"}),
        ("memory_clear", {"tier": "recall"}),
        ("memory_search", {"tier": "recall", "query": "cycling"}),
    ]
    requests = [
        {"jsonrpc": "2.0", "id": 0, "method": "initialize", "params": {}},
        *(
            {"jsonrpc": "2.0", "id": index, "method": "tools/call",
             "params": {"name": name, "arguments": args}}
            for index, (name, args) in enumerate(calls, 1)
        ),
    ]
    process = subprocess.run(
        [sys.executable, "-c", launcher, str(server), str(tmp_path / "test_chroma")],
        input="".join(json.dumps(request) + "\n" for request in requests),
        encoding="utf-8",
        env={**os.environ, "MAST_CONFIG": str(tmp_path), "PYTHONIOENCODING": "utf-8"},
        capture_output=True,
        check=True,
        timeout=30,
    )
    responses = {response["id"]: response for response in map(json.loads, process.stdout.splitlines())}
    assert responses[0]["result"]["serverInfo"]["name"] == "memory"
    texts = [responses[index]["result"]["content"][0]["text"] for index in range(1, 7)]
    assert texts == [
        "stored [recall] task", '["Repair bicycle"]', '["Bake bread"]',
        "no results found", "cleared recall", "no results found",
    ]


@pytest.mark.parametrize(
    ("output", "score"),
    [
        ('{"overall": 8, "feedback": "Good"}', 8),
        ("unavailable", None),
        ('{"overall": }', None),
        ('{"overall": 11}', None),
        ('{"overall": true}', None),
    ],
)
def test_self_eval_requires_valid_score(monkeypatch, output, score):
    monkeypatch.setattr(agents, "_brain", lambda *args, **kwargs: output)
    assert agents.self_eval("Describe a flower", "A rose")["overall"] == score


@pytest.mark.parametrize(
    ("steps", "model_replies"),
    [
        ([], []),
        ([{"tool": "unknown", "args": {}}], ["Claimed to create a file"]),
    ],
)
def test_agent_cannot_record_model_only_completion(monkeypatch, steps, model_replies):
    call_tool = Mock()
    remember_task = Mock()
    monkeypatch.setitem(sys.modules, "tools", SimpleNamespace(ALL_TOOLS={}, call_tool=call_tool))
    monkeypatch.setitem(sys.modules, "memory", SimpleNamespace(remember_task=remember_task))
    replies = iter([json.dumps({"steps": steps}), *model_replies, "DONE file exists"])
    monkeypatch.setattr(agents, "_brain", lambda *args, **kwargs: next(replies))

    result = agents.plan_execute_verify("Create an example file", max_iterations=1)

    assert "unverified" in result
    call_tool.assert_not_called()
    remember_task.assert_not_called()
