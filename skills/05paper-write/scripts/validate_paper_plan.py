#!/usr/bin/env python3
"""Validate the canonical paper plan and its resolved assets.

Includes:
  - Schema validation
  - Asset existence checks
  - Shared_assets reference quality hints
  - Schema field drift detection (claims new fields vs schema declared)
"""
from __future__ import annotations
import json, sys
from pathlib import Path
from jsonschema import Draft202012Validator


def check_shared_asset_id_hints(prep: dict, ids: set) -> list[str]:
    """Heuristic: if shared_assets values look like file paths, suggest asset IDs."""
    hints = []
    for asset_ref in prep.get('shared_assets', []):
        if asset_ref not in ids:
            if '/' in asset_ref or '\\' in asset_ref or '.' in asset_ref:
                hints.append(
                    f'  shared_assets entry "{asset_ref}" looks like a file path.\n'
                    f'  shared_assets must contain asset_id values (e.g. "T0_1"), not file paths.\n'
                    f'  Check the "assets" array for the matching asset_id.'
                )
            else:
                hints.append(
                    f'  shared_assets entry "{asset_ref}" not found in assets[].asset_id.\n'
                    f'  Available asset_ids: {sorted(ids)}'
                )
    return hints


def check_claim_schema_drift(plan: dict, schema: dict) -> list[str]:
    """Detect fields in claims that exist in the data but not in the schema."""
    warnings = []
    claim_props = (
        schema.get('properties', {})
        .get('claims', {})
        .get('items', {})
        .get('properties', {})
    )
    declared_fields = set(claim_props.keys())

    for i, claim in enumerate(plan.get('claims', [])):
        extra_fields = set(claim.keys()) - declared_fields
        if extra_fields:
            warnings.append(
                f'  Claim {claim.get("claim_id", f"#{i}")} has field(s) {extra_fields} '
                f'not declared in schema claims.items.properties.\n'
                f'  Declared fields: {sorted(declared_fields)}.\n'
                f'  Either add these fields to the schema or remove them from the claim.'
            )
            break  # one warning per run is enough

    return warnings


def main() -> int:
    if len(sys.argv) != 3:
        print('Usage: validate_paper_plan.py <project-root> <paper_plan.json>')
        return 2

    root, plan_path = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()
    schema_path = (
        Path(__file__).resolve().parents[2]
        / '_references' / 'paper-contracts' / 'paper_plan.schema.json'
    )

    plan = json.loads(plan_path.read_text(encoding='utf-8'))
    schema = json.loads(schema_path.read_text(encoding='utf-8'))

    errors = [f'schema: {e.message}' for e in Draft202012Validator(schema).iter_errors(plan)]

    # --- Schema drift detection (NEW) ---
    drift_warnings = check_claim_schema_drift(plan, schema)
    for w in drift_warnings:
        print(f'WARNING: {w}')

    if errors:
        print('\n'.join(f'ERROR: {e}' for e in errors))
        return 1

    prep, mode = plan['preparation'], plan['metadata']['mode']
    strategy = prep.get('strategy')
    chapter_enabled = prep.get('chapter_enabled', False)
    shared_assets = prep.get('shared_assets') or []
    question_interfaces = prep.get('question_interfaces') or []

    if strategy == 'none' and chapter_enabled:
        errors.append('none strategy must not create 模型的准备 (chapter_enabled=false)')
    if strategy in {'data', 'hybrid'} and not shared_assets:
        errors.append('data/hybrid strategy requires shared_assets')
    if (
        strategy in {'parent_model', 'hybrid'}
        and not question_interfaces
    ):
        errors.append('parent_model/hybrid strategy requires question_interfaces')

    # --- v2.0: solve_scope 一致性检查 ---
    meta = plan['metadata']
    solution_basis = meta.get('solution_basis', 'full_main')
    solve_scope = meta.get('solve_scope', 'full_domain_independent')
    optimality = meta.get('optimality_classification', 'multi_start_best')
    global_opt = meta.get('global_optimum_proven', False)

    if solution_basis == 'baseline_refined':
        for claim in plan.get('claims', []):
            if claim.get('claim_type') != 'overall_gain':
                errors.append(
                    f"Claim {claim['claim_id']}: solution_basis=baseline_refined "
                    f"requires claim_type=overall_gain, got {claim['claim_type']}"
                )
    if solution_basis == 'baseline_only':
        for chapter in plan.get('chapters', []):
            if chapter['chapter_id'].startswith('P2'):
                for asset_id in chapter.get('assets', []):
                    asset = next((a for a in plan['assets'] if a['asset_id'] == asset_id), None)
                    if asset and asset.get('scope') == 'outcome':
                        errors.append(
                            f"Chapter {chapter['chapter_id']}: baseline_only mode "
                            f"must not reference outcome asset {asset_id}"
                        )
    if global_opt and optimality != 'global_optimum':
        errors.append(
            f"global_optimum_proven=true requires optimality_classification=global_optimum, "
            f"got {optimality}"
        )
    if solve_scope == 'baseline_only' and solution_basis != 'baseline_only':
        errors.append(f"solve_scope=baseline_only requires solution_basis=baseline_only")
    if solution_basis == 'baseline_only' and optimality != 'not_applicable':
        errors.append(
            f"solution_basis=baseline_only requires optimality_classification=not_applicable, "
            f"got {optimality}"
        )

    ids = {item['asset_id'] for item in plan['assets']}
    missing_shared = [
        asset_id for asset_id in (prep.get('shared_assets') or []) if asset_id not in ids
    ]
    if missing_shared:
        errors.append(
            f'preparation references unknown shared assets: {", ".join(missing_shared)}'
        )
        # --- Shared_assets quality hints (NEW) ---
        hints = check_shared_asset_id_hints(prep, ids)
        for h in hints:
            print(f'HINT: {h}')

    chapter_ids = [chapter['chapter_id'] for chapter in plan['chapters']]
    expected = (
        ['P1']
        + [f'P2_Q{index}' for index in range(1, plan['metadata']['question_count'] + 1)]
        + ['P3']
    )
    if chapter_ids != expected:
        errors.append(f'chapters must be ordered as {expected}')

    for asset in plan['assets']:
        if not (root / asset['path']).is_file():
            errors.append(f'missing asset: {asset["path"]}')
        if mode == 'baseline' and asset['scope'] == 'outcome':
            errors.append(
                f'baseline plan cannot bind outcome asset: {asset["asset_id"]}'
            )

    for chapter in plan['chapters']:
        for asset_id in chapter['assets']:
            if asset_id not in ids:
                errors.append(
                    f'{chapter["chapter_id"]} references unknown asset: {asset_id}'
                )

    claimed_assets = {
        asset_id for claim in plan['claims'] for asset_id in claim['evidence']
    }
    for asset in plan['assets']:
        if 'chart_id' in asset and asset['asset_id'] not in claimed_assets:
            errors.append(
                f'chart asset must support at least one claim: {asset["asset_id"]}'
            )

    for error in errors:
        print(f'ERROR: {error}')

    if errors:
        return 1

    print('PAPER_PLAN_PASS')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
