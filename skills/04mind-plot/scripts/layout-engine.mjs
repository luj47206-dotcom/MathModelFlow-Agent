const BODY = { x: 48, y: 38, w: 1184, h: 644 };

export function resolveDiagramProfile(spec) {
  switch (spec.diagram_type) {
    case "overview":
      return { diagramType: "overview", profile: "overview_modules" };
    case "problem_dependency":
      return { diagramType: "problem_dependency", profile: "dependency_modules" };
    case "solution_evolution":
      return {
        diagramType: "solution_evolution",
        profile: spec.evolution_mode === "parallel_compare" ? "evolution_parallel" : "evolution_upgrade"
      };
    case "mechanism_map":
      return {
        diagramType: "mechanism_map",
        profile: spec.mechanism_mode === "causal_layered" ? "mechanism_causal" : "mechanism_abstraction"
      };
    case "algorithm_flow":
      return {
        diagramType: "algorithm_flow",
        profile: spec.algorithm_mode === "iterative_optimization"
          ? "algorithm_iterative"
          : spec.algorithm_mode === "branching_decision" ? "algorithm_branching" : "algorithm_linear"
      };
    case "comparison":
      return {
        diagramType: "comparison",
        profile: spec.comparison_mode === "criteria_matrix"
          ? "comparison_criteria"
          : spec.comparison_mode === "tradeoff_decision" ? "comparison_tradeoff" : "comparison_parallel"
      };
    default:
      throw new Error(`${spec.diagram_id}: 不支持的 diagram_type=${spec.diagram_type}`);
  }
}

function moduleFrames(regionIds) {
  const gap = 24;
  const x = BODY.x;
  const y = BODY.y + 10;
  const w = BODY.w;
  const h = BODY.h - 20;
  const count = regionIds.length;
  if (count === 2) {
    const colW = (w - gap) / 2;
    return regionIds.map((id, index) => ({ id, x: x + index * (colW + gap), y, w: colW, h }));
  }
  if (count === 3) {
    const topH = 286;
    const colW = (w - gap) / 2;
    return [
      { id: regionIds[0], x, y, w: colW, h: topH },
      { id: regionIds[1], x: x + colW + gap, y, w: colW, h: topH },
      { id: regionIds[2], x: x + 150, y: y + topH + gap, w: w - 300, h: h - topH - gap }
    ];
  }
  if (count === 4) {
    const colW = (w - gap) / 2;
    const rowH = (h - gap) / 2;
    return regionIds.map((id, index) => ({
      id,
      x: x + (index % 2) * (colW + gap),
      y: y + Math.floor(index / 2) * (rowH + gap),
      w: colW,
      h: rowH
    }));
  }
  const columns = count === 5 ? [2, 3] : [3, 3];
  const rowH = (h - gap) / 2;
  const frames = [];
  let cursor = 0;
  for (let row = 0; row < 2; row += 1) {
    const cols = columns[row];
    const colW = (w - gap * (cols - 1)) / cols;
    for (let col = 0; col < cols && cursor < count; col += 1, cursor += 1) {
      frames.push({
        id: regionIds[cursor],
        x: x + col * (colW + gap),
        y: y + row * (rowH + gap),
        w: colW,
        h: rowH
      });
    }
  }
  return frames;
}

function placeMembers(spec, region) {
  const members = spec.nodes.filter((node) => node.region === region.id);
  const contentTop = region.y + 48;
  const contentH = region.h - 62;
  const horizontal = members.length === 1 || (members.length === 2 && region.w >= 520);
  if (horizontal) {
    const gap = 18;
    const nodeW = Math.min(280, (region.w - 40 - gap * Math.max(0, members.length - 1)) / members.length);
    const totalW = members.length * nodeW + gap * Math.max(0, members.length - 1);
    const x0 = region.x + (region.w - totalW) / 2;
    const nodeH = Math.min(126, contentH);
    const nodeY = contentTop + (contentH - nodeH) / 2;
    return members.map((node, index) => ({
      id: node.id,
      x: x0 + index * (nodeW + gap),
      y: nodeY,
      w: nodeW,
      h: nodeH
    }));
  }
  const gap = 14;
  const nodeH = Math.min(126, (contentH - gap * Math.max(0, members.length - 1)) / members.length);
  const totalH = members.length * nodeH + gap * Math.max(0, members.length - 1);
  const y0 = contentTop + (contentH - totalH) / 2;
  return members.map((node, index) => ({
    id: node.id,
    x: region.x + 20,
    y: y0 + index * (nodeH + gap),
    w: region.w - 40,
    h: nodeH
  }));
}

export function computeLayout(spec) {
  if (spec.schema_version !== "2.1") {
    throw new Error(`${spec.diagram_id}: 仅支持 schema_version=2.1`);
  }
  if (spec.visual_profile !== "paper_modules_v1") {
    throw new Error(`${spec.diagram_id}: 仅支持 visual_profile=paper_modules_v1`);
  }
  if (spec.layout?.profile !== "auto") {
    throw new Error(`${spec.diagram_id}: layout.profile 仅允许 auto`);
  }
  if (!Array.isArray(spec.regions) || spec.regions.length < 2 || spec.regions.length > 6) {
    throw new Error(`${spec.diagram_id}: 必须包含 2–6 个研究模块`);
  }
  if (spec.nodes.some((node) => !node.region)) {
    throw new Error(`${spec.diagram_id}: 不允许未分配模块的节点`);
  }
  resolveDiagramProfile(spec);
  const regions = moduleFrames(spec.regions.map((region) => region.id));
  return { regions, boxes: regions.flatMap((region) => placeMembers(spec, region)) };
}
