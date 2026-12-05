import argparse
import asyncio
import os
import sys
import time
from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path

from pydantic import ValidationError

from pipeline.artifacts import write_model_artifacts
from pipeline.exceptions import EngineError
from pipeline.generation import generate_model
from pipeline.io import read_json, write_json_atomic
from pipeline.llm import capture_llm_calls, create_llm, summarize_llm_calls
from pipeline.schemas import GenerationRequest
from version import VERSION


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Generate a system dynamics model")
    parser.add_argument("--input", type=Path, required=True, help="GenerationRequest JSON")
    parser.add_argument("--workdir", type=Path, default=Path("work/latest"))
    parser.add_argument("--output", type=Path, default=Path("out/model.json"))
    parser.add_argument("--manifest", type=Path)
    parser.add_argument("--provider", default=os.environ.get("LLM_PROVIDER", "openrouter"))
    parser.add_argument(
        "--fixture",
        type=Path,
        default=os.environ.get("LLM_FIXTURE_PATH"),
        help="JSON responses for the fixture provider",
    )
    return parser.parse_args()


async def main() -> int:
    args = parse_args()
    started = time.monotonic()
    llm = None
    calls = []
    try:
        request = GenerationRequest.model_validate(read_json(args.input))
        llm = create_llm(args.provider, args.fixture)
        with capture_llm_calls() as calls:
            document = await generate_model(request, llm, workdir=args.workdir)
        usage = summarize_llm_calls(calls)
        files = write_model_artifacts(document, args.output)
        manifest = {
            "schema_version": "2.0",
            "kind": "generate",
            "status": "done",
            "generator_version": VERSION,
            "provider": args.provider,
            "llm_routing": (
                asdict(llm.last_decision)
                if getattr(llm, "last_decision", None) is not None
                else None
            ),
            "model_hash": document.model_hash(),
            "validation": document.validation.model_dump(mode="json"),
            "usage": usage,
            "created_at": datetime.now(UTC).isoformat(),
            "duration_seconds": round(time.monotonic() - started, 3),
            "files": files,
        }
        write_json_atomic(args.manifest or args.output.parent / "manifest.json", manifest)
        args.workdir.mkdir(parents=True, exist_ok=True)
        write_json_atomic(args.workdir / "llm_usage.json", usage)
        print(f"model written to {args.output}")
        return 0
    except (EngineError, ValidationError, OSError, ValueError) as exc:
        usage = summarize_llm_calls(calls)
        manifest_path = args.manifest or args.output.parent / "manifest.json"
        error_manifest = {
            "schema_version": "2.0",
            "kind": "generate",
            "status": "error",
            "generator_version": VERSION,
            "provider": args.provider,
            "created_at": datetime.now(UTC).isoformat(),
            "duration_seconds": round(time.monotonic() - started, 3),
            "error": str(exc)[:2000],
            "usage": usage,
            "files": [],
        }
        write_json_atomic(manifest_path, error_manifest)
        args.workdir.mkdir(parents=True, exist_ok=True)
        write_json_atomic(args.workdir / "llm_usage.json", usage)
        print(f"generation failed: {exc}", file=sys.stderr)
        return 1
    finally:
        if llm is not None:
            await llm.close()


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
