#!/usr/bin/env python3
"""Validate semantic mind specs and a mode-specific manifest."""
from __future__ import annotations

import json
import sys
from pathlib import Path
from jsonschema import Draft202012Validator, FormatChecker


def reachable_from(start: str, edges: list[dict]) -> set[str]:
    seen = {start}
    changed = True
    while changed:
        changed = False
        for edge in edges:
            if edge.get("from") in seen and edge.get("to") not in seen:
                seen.add(edge.get("to"))
                changed = True
    return seen


def validate_modules(spec_path: Path, spec: dict, errors: list[str]) -> None:
    prefix = spec_path.name
    if spec.get("visual_profile") != "paper_modules_v1":
        errors.append(f"{prefix}: schema 2.1 requires visual_profile=paper_modules_v1")
    if spec.get("layout") != {"profile": "auto"}:
        errors.append(f"{prefix}: layout must be exactly {{'profile': 'auto'}}")
    regions = spec.get("regions") or []
    if not 2 <= len(regions) <= 6:
        errors.append(f"{prefix}: paper_modules_v1 requires 2-6 research modules")
    region_ids = [region.get("id") for region in regions]
    if len(region_ids) != len(set(region_ids)):
        errors.append(f"{prefix}: duplicate region id")
    for region in regions:
        if region.get("style") != "dashed":
            errors.append(f"{prefix}: region {region.get('id')} must explicitly use dashed style")
    used_regions: set[str] = set()
    for node in spec.get("nodes", []):
        node_id = node.get("id")
        region = node.get("region")
        if not region:
            errors.append(f"{prefix}: node {node_id} must belong to a research module")
        elif region not in region_ids:
            errors.append(f"{prefix}: node {node_id} references unknown region {region}")
        else:
            used_regions.add(region)
        if not node.get("method"):
            errors.append(f"{prefix}: node {node_id} requires method")
        if not node.get("product"):
            errors.append(f"{prefix}: node {node_id} requires product")
        if node.get("type") == "decision" and not node.get("condition"):
            errors.append(f"{prefix}: decision {node_id} requires condition")
    empty_regions = sorted(set(region_ids) - used_regions)
    if empty_regions:
        errors.append(f"{prefix}: empty research modules: {', '.join(empty_regions)}")
    if not spec.get("relation_pattern"):
        errors.append(f"{prefix}: schema 2.1 requires relation_pattern")
    if spec.get("relation_pattern") != "linear" and not any(
        edge.get("relation") in {"branch", "merges", "feedback", "feeds_back", "loop", "compares", "selects"}
        for edge in spec.get("edges", [])
    ):
        errors.append(f"{prefix}: non-linear relation_pattern requires branch/merge/feedback/comparison semantics")


def main() -> int:
    if len(sys.argv) not in {3, 4} or sys.argv[2] not in {"planning", "outcome"} or (
        len(sys.argv) == 4 and sys.argv[3] != "--spec-only"
    ):
        print("Usage: validate_mind_contracts.py <project-root> planning|outcome [--spec-only]")
        return 2
    root = Path(sys.argv[1]).resolve()
    mode = sys.argv[2]
    spec_only = len(sys.argv) == 4
    skill = Path(__file__).resolve().parent.parent
    spec_schema = json.loads((skill / "references" / "mind-spec.schema.json").read_text(encoding="utf-8"))
    manifest_schema = json.loads((skill / "references" / "mind-manifest.schema.json").read_text(encoding="utf-8"))
    source_dir = root / "Mind" / "source" / mode
    manifest_path = root / "Mind" / mode / "mind_manifest.json"
    errors: list[str] = []
    specs: dict[str, dict] = {}
    for spec_path in sorted(source_dir.glob("*.mind.json")):
        spec = json.loads(spec_path.read_text(encoding="utf-8"))
        for error in Draft202012Validator(spec_schema).iter_errors(spec):
            errors.append(f"{spec_path.name}: {error.message}")
        validate_modules(spec_path, spec, errors)
        if spec.get("mode") != mode:
            errors.append(f"{spec_path.name}: mode must be {mode}")
        node_ids = [n.get("id") for n in spec.get("nodes", [])]
        if len(node_ids) != len(set(node_ids)):
            errors.append(f"{spec_path.name}: duplicate node id")
        for edge in spec.get("edges", []):
            if edge.get("from") not in node_ids or edge.get("to") not in node_ids:
                errors.append(f"{spec_path.name}: edge endpoint is missing")
        diagram_type = spec.get("diagram_type")
        if diagram_type == "problem_dependency":
            if any(not node.get("method") for node in spec.get("nodes", [])):
                errors.append(f"{spec_path.name}: problem_dependency nodes must define method")
            if not any(edge.get("label") and edge.get("relation") for edge in spec.get("edges", [])):
                errors.append(f"{spec_path.name}: problem_dependency requires at least one labeled semantic edge")
        if diagram_type == "solution_evolution":
            roles = [node.get("role") for node in spec.get("nodes", [])]
            if not spec.get("evolution_mode"):
                errors.append(f"{spec_path.name}: solution_evolution requires evolution_mode")
            if not spec.get("evolution_subject"):
                errors.append(f"{spec_path.name}: solution_evolution requires evolution_subject")
            if not any(role in {"baseline", "model"} for role in roles):
                errors.append(f"{spec_path.name}: solution_evolution requires a baseline/model node")
            if not any(role in {"enhanced", "improvement", "optimization"} for role in roles):
                errors.append(f"{spec_path.name}: solution_evolution requires an enhanced/improvement node")
            if roles.count("output") != 1:
                errors.append(f"{spec_path.name}: solution_evolution requires exactly one output node")
        if diagram_type == "mechanism_map":
            node_types = [node.get("type") for node in spec.get("nodes", [])]
            if not spec.get("mechanism_mode"):
                errors.append(f"{spec_path.name}: mechanism_map requires mechanism_mode")
            if not any(node_type in {"reality", "input"} for node_type in node_types):
                errors.append(f"{spec_path.name}: mechanism_map requires a reality/input node")
            if not any(node_type in {"mechanism", "variable", "parameter", "equation", "model"} for node_type in node_types):
                errors.append(f"{spec_path.name}: mechanism_map requires a mathematical mechanism/model node")
            if not any(node_type in {"observable", "output"} for node_type in node_types):
                errors.append(f"{spec_path.name}: mechanism_map requires an observable/output node")
            semantic_relations = {"abstracts_to", "determines", "drives", "constrains", "observes", "feeds_back"}
            if not any(edge.get("relation") in semantic_relations for edge in spec.get("edges", [])):
                errors.append(f"{spec_path.name}: mechanism_map requires mechanism relations")
        if diagram_type == "algorithm_flow":
            nodes = spec.get("nodes", [])
            edges = spec.get("edges", [])
            starts = [node for node in nodes if node.get("type") == "start"]
            endings = [node for node in nodes if node.get("type") in {"output", "terminate"}]
            if not spec.get("algorithm_mode"):
                errors.append(f"{spec_path.name}: algorithm_flow requires algorithm_mode")
            if len(starts) != 1:
                errors.append(f"{spec_path.name}: algorithm_flow requires exactly one start node")
            if not endings:
                errors.append(f"{spec_path.name}: algorithm_flow requires an output/terminate node")
            if starts:
                reachable = reachable_from(starts[0].get("id"), edges)
                unreachable = [node.get("id") for node in nodes if node.get("id") not in reachable]
                if unreachable:
                    errors.append(f"{spec_path.name}: unreachable algorithm nodes: {', '.join(unreachable)}")
            outgoing: dict[str, list[dict]] = {}
            for edge in edges:
                outgoing.setdefault(edge.get("from"), []).append(edge)
            for node in nodes:
                if node.get("type") == "decision":
                    branches = outgoing.get(node.get("id"), [])
                    if len(branches) < 2 or any(not edge.get("label") for edge in branches):
                        errors.append(f"{spec_path.name}: decision {node.get('id')} requires at least two labeled branches")
            if spec.get("algorithm_mode") == "iterative_optimization" and not any(edge.get("relation") == "loop" for edge in edges):
                errors.append(f"{spec_path.name}: iterative_optimization requires a loop edge")
        if diagram_type == "comparison":
            nodes = spec.get("nodes", [])
            if not spec.get("comparison_mode"):
                errors.append(f"{spec_path.name}: comparison requires comparison_mode")
            if sum(node.get("type") == "common_basis" for node in nodes) < 1:
                errors.append(f"{spec_path.name}: comparison requires a common_basis node")
            options = [node for node in nodes if node.get("type") == "option"]
            if len(options) < 2:
                errors.append(f"{spec_path.name}: comparison requires at least two option nodes")
            if sum(node.get("type") == "output" for node in nodes) != 1:
                errors.append(f"{spec_path.name}: comparison requires exactly one output node")
            if spec.get("comparison_mode") == "parallel_evidence":
                groups = {node.get("group") or node.get("id") for node in options}
                evidence_groups = {node.get("group") for node in nodes if node.get("type") == "evidence"}
                missing_groups = sorted(group for group in groups if group not in evidence_groups)
                if missing_groups:
                    errors.append(f"{spec_path.name}: options without evidence: {', '.join(missing_groups)}")
        specs[spec.get("diagram_id", spec_path.stem)] = spec
    if not specs:
        errors.append(f"no .mind.json files in {source_dir}")
    if spec_only:
        manifest_path = None
    elif manifest_path.is_file():
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        for error in Draft202012Validator(manifest_schema, format_checker=FormatChecker()).iter_errors(manifest):
            errors.append(f"mind_manifest.json: {error.message}")
        for item in manifest.get("diagrams", []):
            if item.get("diagram_id") not in specs:
                errors.append(f"manifest has unknown diagram: {item.get('diagram_id')}")
            for field in ("source_json", "png"):
                if not (root / item[field]).is_file():
                    errors.append(f"missing {field}: {item[field]}")
        if not (root / manifest.get("deck", "__missing__")).is_file():
            errors.append(f"missing deck: {manifest.get('deck')}")
        visual_qa_path = root / manifest.get("visual_qa", "__missing__")
        if not visual_qa_path.is_file():
            errors.append(f"missing visual QA: {manifest.get('visual_qa')}")
        else:
            visual_qa = json.loads(visual_qa_path.read_text(encoding="utf-8"))
            if visual_qa.get("passed") is not True:
                errors.append("visual QA did not pass")
    elif not spec_only:
        errors.append(f"missing manifest: {manifest_path}")
    for error in errors:
        print(f"ERROR: {error}")
    if errors:
        return 1
    print(f"MIND_CONTRACTS_PASS mode={mode} diagrams={len(specs)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
