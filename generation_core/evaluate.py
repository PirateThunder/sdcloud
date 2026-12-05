import argparse
import hashlib
from pathlib import Path

from pipeline.evaluation import (
    compare_model_reports,
    compare_report_sets,
    export_annotation_tasks,
    inter_annotator_agreement,
    summarize_posthoc_strata,
)
from pipeline.io import read_json, write_json_atomic


def main() -> int:
    parser = argparse.ArgumentParser(description="Offline analysis of controlled LLM evaluations")
    subparsers = parser.add_subparsers(dest="command", required=True)

    compare = subparsers.add_parser("compare", help="Recompute paired ablation statistics")
    compare.add_argument("--report", type=Path, required=True)
    compare.add_argument("--bootstrap-samples", type=int, default=10_000)
    compare.add_argument("--seed", type=int, default=2026)
    compare.add_argument("--output", type=Path, required=True)

    model_compare = subparsers.add_parser(
        "compare-models", help="Compare two models on identical prompt/run/seed pairs"
    )
    model_compare.add_argument("--baseline", type=Path, required=True)
    model_compare.add_argument("--treatment", type=Path, required=True)
    model_compare.add_argument("--bootstrap-samples", type=int, default=10_000)
    model_compare.add_argument("--seed", type=int, default=2026)
    model_compare.add_argument("--output", type=Path, required=True)

    stratify = subparsers.add_parser(
        "stratify", help="Summarize frozen reports by an explicit post-hoc strata file"
    )
    stratify.add_argument("--report", action="append", dest="reports", required=True, metavar="LABEL=PATH")
    stratify.add_argument("--prompts", type=Path, required=True)
    stratify.add_argument("--strata", type=Path, required=True)
    stratify.add_argument("--output", type=Path, required=True)

    export = subparsers.add_parser("export", help="Export blind expert annotation tasks")
    export.add_argument("--report", type=Path, required=True)
    export.add_argument("--output-dir", type=Path, required=True)
    export.add_argument("--seed", type=int, default=2026)

    agreement = subparsers.add_parser("agreement", help="Calculate Cohen's kappa")
    agreement.add_argument("--first", type=Path, required=True)
    agreement.add_argument("--second", type=Path, required=True)
    agreement.add_argument("--include-no-model", action="store_true")
    agreement.add_argument("--output", type=Path, required=True)

    args = parser.parse_args()
    if args.command == "compare":
        report = read_json(args.report)
        if report.get("kind") != "llm_ablation":
            parser.error("compare requires an llm_ablation report")
        result = {
            "schema_version": "1.1",
            "kind": "paired_ablation_analysis",
            "inference": {
                "primary_pvalue": "cluster_permutation_holm_pvalue",
                "cluster_unit": "prompt_id",
                "case_level_mcnemar": "legacy_descriptive_only_not_cluster_independent",
            },
            "source_report": {
                "path": str(args.report),
                "sha256": hashlib.sha256(args.report.read_bytes()).hexdigest(),
            },
            "provider": report.get("provider"),
            "model": report.get("model"),
            "corpus_sha256": report.get("corpus_sha256"),
            "pipeline_sha256": report.get("pipeline_sha256"),
            "protocol_sha256": report.get("protocol_sha256"),
            "corpus_role": report.get("protocol", {}).get("corpus_role"),
            "comparisons": compare_report_sets(
                report["arms"],
                bootstrap_samples=args.bootstrap_samples,
                seed=args.seed,
            ),
        }
        write_json_atomic(args.output, result)
    elif args.command == "compare-models":
        result = compare_model_reports(
            read_json(args.baseline),
            read_json(args.treatment),
            bootstrap_samples=args.bootstrap_samples,
            seed=args.seed,
        )
        result["source_reports"] = {
            "baseline": {
                "path": str(args.baseline),
                "sha256": hashlib.sha256(args.baseline.read_bytes()).hexdigest(),
            },
            "treatment": {
                "path": str(args.treatment),
                "sha256": hashlib.sha256(args.treatment.read_bytes()).hexdigest(),
            },
        }
        write_json_atomic(args.output, result)
    elif args.command == "stratify":
        reports = {}
        sources = {}
        for specification in args.reports:
            label, separator, path_text = specification.partition("=")
            if not separator or not label or not path_text or label in reports:
                parser.error("stratify reports must use unique LABEL=PATH values")
            path = Path(path_text)
            reports[label] = read_json(path)
            sources[label] = {
                "path": str(path),
                "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            }
        stratification = read_json(args.strata)
        if stratification.get("kind") != "posthoc_stratification":
            parser.error("stratify requires a posthoc_stratification document")
        result = summarize_posthoc_strata(
            reports,
            read_json(args.prompts),
            stratification["prompt_strata"],
        )
        if result["corpus_sha256"] != stratification.get("corpus_sha256"):
            parser.error("strata corpus hash does not match the reports")
        result["stratification"] = {
            "path": str(args.strata),
            "sha256": hashlib.sha256(args.strata.read_bytes()).hexdigest(),
        }
        result["source_reports"] = sources
        write_json_atomic(args.output, result)
    elif args.command == "export":
        report = read_json(args.report)
        if report.get("kind") != "llm_ablation":
            parser.error("export requires an llm_ablation report")
        result = export_annotation_tasks(
            report["arms"],
            args.output_dir,
            seed=args.seed,
        )
    else:
        result = inter_annotator_agreement(
            args.first,
            args.second,
            include_no_model=args.include_no_model,
        )
        write_json_atomic(args.output, result)
    print(f"output={args.output if args.command != 'export' else args.output_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
