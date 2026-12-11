import ast
import asyncio
import importlib.util
import os
import re
import sys

import pytest

SCRIPT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts", "judge_blueprints.py")


def _load():
    spec = importlib.util.spec_from_file_location("judge_blueprints_under_test", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_script_imports_only_the_llm_modules_it_needs_and_names_no_removed_provider():
    with open(SCRIPT, encoding="utf-8") as handle:
        source = handle.read()
    imported = {node.module for node in ast.walk(ast.parse(source))
                if isinstance(node, ast.ImportFrom) and (node.module or "").startswith("app.llm")}
    assert imported <= {"app.llm.client", "app.llm.decisions"}
    assert not re.search(r"groq|gemini|cloudflare|generativelanguage", source, re.I)


def test_default_model_is_the_deepseek_flash_model():
    module = _load()
    assert [module.DEFAULT_MODEL] == ["deepseek/deepseek-v4.1-flash-1017"]


def test_free_keys_flag_is_refused(monkeypatch):
    module = _load()
    monkeypatch.setattr(sys, "argv", ["judge_blueprints.py", "--free-keys"])
    with pytest.raises(SystemExit):
        asyncio.run(module.main())
