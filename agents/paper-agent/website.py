"""Website entrypoint; the local run.py CLI remains available."""
import json
import os
from functools import partial
from pathlib import Path
from shutil import copyfile
from tempfile import TemporaryDirectory

from math_paper import is_math_run, run_math_pipeline
from run import run_pipeline, write_json
from writing_test import generate_codex, generate_openrouter


def website_generator(env):
    provider = env.get("AGENT_PROVIDER")
    if provider == "openrouter":
        return partial(generate_openrouter, env=env)
    if provider == "codex":
        return partial(generate_codex, model=env.get("AGENT_MODEL") or env.get("CODEX_MODEL"), env=env)
    raise ValueError(f"Unsupported paper agent provider: {provider!r}")


def run_job(env, generate=None):
    if not env.get("AGENT_DATASETS_DIR"):
        raise ValueError("Select a dataset containing a complete harness or math research swarm run.")
    root = Path(env["AGENT_DATASETS_DIR"]).resolve(strict=True)
    inputs = json.loads(Path(env["AGENT_INPUT_PATH"]).read_text())
    relative = Path(inputs["run_folder"])
    folder = (root / relative).resolve()
    if relative.is_absolute() or root not in folder.parents or not folder.is_dir():
        raise ValueError("Choose a run directory inside the mounted datasets.")
    if generate is None:
        generate = website_generator(env)
    total_tokens = 0
    def generate_with_usage(prompt):
        nonlocal total_tokens
        response, metadata = generate(prompt)
        count = (metadata.get("usage") or {}).get("total_tokens")
        if env.get("AGENT_USAGE_FILE") and isinstance(count, int):
            total_tokens += count
            write_json(Path(env["AGENT_USAGE_FILE"]), {"tokens": total_tokens})
        return response, metadata

    output = Path(env["AGENT_OUTPUT_DIR"])
    print('{"progress": 0.05}', flush=True)
    with TemporaryDirectory() as scratch:
        review = inputs.get("llm_review") is True
        if is_math_run(folder):
            result = run_math_pipeline(folder, Path(scratch), generate_with_usage, llm_review=review)
        else:
            result = run_pipeline(folder, Path(scratch), generate_with_usage, llm_review=review)
        for filename in ("paper.md", "outline.md", "run.json"):
            copyfile(result / filename, output / filename)
    print('{"progress": 1.0}', flush=True)


if __name__ == "__main__":
    run_job(os.environ)
