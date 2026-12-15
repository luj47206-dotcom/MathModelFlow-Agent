import fs from "node:fs/promises";
import path from "node:path";
import { spawnSync } from "node:child_process";
import { computeLayout, resolveDiagramProfile } from "./layout-engine.mjs";
import { loadArtifactTool, parseArgs, rel } from "./runtime.mjs";

const HERE = path.dirname(new URL(import.meta.url).pathname.replace(/^\/([A-Za-z]:)/, "$1"));
const SKILL = path.resolve(HERE, "..");
const toneFill = { blue: "EAF2FA", green: "EAF6F0", amber: "FDF0E7", rose: "EDF6FB", gray: "F3F4F5" };
const toneLine = { blue: "1B5EAC", green: "2E9161", amber: "E6711E", rose: "75ADD7", gray: "8F959B" };
const toneOrder = ["blue", "amber", "green", "rose"];
const roleTone = {
  input: "gray", shared: "gray", model: "blue", baseline: "blue",
  optimization: "amber", improvement: "amber", limitation: "amber",
  validation: "green", enhanced: "green", output: "green",
  state: "rose", constraint: "amber", decision: "amber",
  evidence: "green", option: "blue"
};

function diagramType(spec) {
  return spec.diagram_type;
}

function layoutProfile(spec) {
  return resolveDiagramProfile(spec).profile;
}

function textbox(slide, name, text, box, style = {}) {
  const shape = slide.shapes.add({
    name, geometry: "textbox",
    position: { left: box.x, top: box.y, width: box.w, height: box.h },
    fill: "none", line: { style: "solid", fill: "none", width: 0 }
  });
  shape.text = text;
  shape.text.style = {
    fontFamily: "Microsoft YaHei", fontSize: style.fontSize || 14,
    bold: Boolean(style.bold), color: style.color || "19324D",
    alignment: style.alignment || "left", verticalAlignment: style.verticalAlignment || "middle",
    autoFit: style.autoFit || "shrinkText", marginLeft: 4, marginRight: 4, marginTop: 2, marginBottom: 2
  };
  return shape;
}

function addPaperNode(slide, node, box, tone) {
  if (!box || box.w < 150 || box.h < 108) throw new Error(`${node.id}: 模块节点空间不足，不能保证 16pt 正文`);
  const geometry = ["start", "terminate"].includes(node.type) ? "roundRect" : "rect";
  const activeTone = node.type === "decision" ? "amber" : tone;
  const shape = slide.shapes.add({
    name: `NODE__${node.id}`, geometry,
    position: { left: box.x, top: box.y, width: box.w, height: box.h },
    fill: toneFill[activeTone],
    line: { style: "solid", fill: toneLine[activeTone], width: 1.25 }
  });
  const strip = slide.shapes.add({
    name: `NODE_STRIP__${node.id}`, geometry: "rect",
    position: { left: box.x, top: box.y, width: box.w, height: 6 },
    fill: toneLine[activeTone], line: { style: "solid", fill: toneLine[activeTone], width: 0 }
  });
  const title = textbox(slide, `NODE_TITLE__${node.id}`, node.label,
    { x: box.x + 14, y: box.y + 11, w: box.w - 28, h: 28 },
    { fontSize: 16, bold: true, color: "000000", alignment: "left", autoFit: "none" });
  const methodPrefix = node.type === "decision" ? "判断" : "方法";
  const methodValue = node.type === "decision" ? node.condition : node.method;
  const method = textbox(slide, `NODE_METHOD__${node.id}`, `${methodPrefix}｜${methodValue}`,
    { x: box.x + 14, y: box.y + 42, w: box.w - 28, h: 29 },
    { fontSize: 16, color: "000000", alignment: "left", autoFit: "none" });
  const product = textbox(slide, `NODE_PRODUCT__${node.id}`, `产物｜${node.product.join(" · ")}`,
    { x: box.x + 14, y: box.y + 72, w: box.w - 28, h: box.h - 80 },
    { fontSize: 16, color: "000000", alignment: "left", autoFit: "none" });
  return { anchor: shape, elements: [shape, strip, title, method, product] };
}

function renderSlide(presentation, spec, theme) {
  const slide = presentation.slides.add();
  slide.background.fill = theme.canvas.background.slice(1);

  const layout = computeLayout(spec);
  const semanticType = diagramType(spec);
  const regionMap = new Map((spec.regions || []).map((r) => [r.id, r]));
  for (const region of layout.regions || []) {
    const meta = regionMap.get(region.id);
    const regionIndex = (layout.regions || []).findIndex((item) => item.id === region.id);
    const tone = meta?.tone || toneOrder[regionIndex % toneOrder.length];
    slide.shapes.add({
      name: `REGION__${region.id}`, geometry: "rect",
      position: { left: region.x, top: region.y, width: region.w, height: region.h },
      fill: toneFill[tone], transparency: 82,
      line: {
        style: "dashed",
        fill: toneLine[tone],
        transparency: 4,
        width: 1.55
      }
    });
    slide.shapes.add({
      name: `REGION_TAB__${region.id}`, geometry: "rect",
      position: {
        left: region.x,
        top: region.y,
        width: Math.min(region.w, 142),
        height: 30
      },
      fill: toneLine[tone], line: { style: "solid", fill: toneLine[tone], width: 0 }
    });
    textbox(slide, `REGION_LABEL__${region.id}`, meta.label,
      { x: region.x + 12, y: region.y + 2, w: Math.min(region.w - 24, 118), h: 26 },
      { fontSize: 14, bold: true, color: "FFFFFF", autoFit: "none" });
  }

  const nodeShapes = new Map();
  const nodeElements = [];
  const boxMap = new Map(layout.boxes.map((b) => [b.id, b]));
  for (const node of spec.nodes) {
    const regionTone = regionMap.get(node.region)?.tone;
    const tone = node.tone || regionTone || roleTone[node.role] || toneOrder[index % toneOrder.length];
    const rendered = addPaperNode(slide, node, boxMap.get(node.id), tone);
    nodeShapes.set(node.id, rendered.anchor);
    nodeElements.push(...rendered.elements);
  }
  const labelBoxes = [];
  const intersects = (left, right, padding = 4) => !(
    left.x + left.w + padding <= right.x || right.x + right.w + padding <= left.x
    || left.y + left.h + padding <= right.y || right.y + right.h + padding <= left.y
  );
  for (const [i, edge] of spec.edges.entries()) {
    const source = nodeShapes.get(edge.from);
    const target = nodeShapes.get(edge.to);
    if (!source || !target) continue;
    const a = boxMap.get(edge.from); const b = boxMap.get(edge.to);
    const dx = (b.x + b.w / 2) - (a.x + a.w / 2);
    const dy = (b.y + b.h / 2) - (a.y + a.h / 2);
    const horizontal = Math.abs(dx) >= Math.abs(dy);
    let fromSide = edge.from_side || (horizontal ? (dx >= 0 ? "right" : "left") : (dy >= 0 ? "bottom" : "top"));
    let toSide = edge.to_side || (horizontal ? (dx >= 0 ? "left" : "right") : (dy >= 0 ? "top" : "bottom"));
    if (!edge.from_side && !edge.to_side) {
      const minX = Math.min(a.x + a.w / 2, b.x + b.w / 2);
      const maxX = Math.max(a.x + a.w / 2, b.x + b.w / 2);
      const minY = Math.min(a.y + a.h / 2, b.y + b.h / 2);
      const maxY = Math.max(a.y + a.h / 2, b.y + b.h / 2);
      const thirdPartyBlocks = layout.boxes.some((box) => {
        if ([edge.from, edge.to].includes(box.id)) return false;
        if (horizontal) return box.x < maxX && box.x + box.w > minX && box.y < a.y + a.h / 2 && box.y + box.h > a.y + a.h / 2;
        return box.y < maxY && box.y + box.h > minY && box.x < a.x + a.w / 2 && box.x + box.w > a.x + a.w / 2;
      });
      if (thirdPartyBlocks) {
        if (horizontal) {
          const routeSide = (a.y + a.h / 2) < 360 ? "top" : "bottom";
          fromSide = routeSide;
          toSide = routeSide;
        } else {
          const routeSide = (a.x + a.w / 2) < 640 ? "left" : "right";
          fromSide = routeSide;
          toSide = routeSide;
        }
      }
    }
    const relationColor = ["improves_to", "constrains", "conflicts", "trades_off", "loop"].includes(edge.relation) ? toneLine.amber
      : ["evaluates", "merges", "observes", "supports", "selects", "terminate"].includes(edge.relation) ? toneLine.green
        : ["provides", "depends_on", "abstracts_to", "determines", "drives"].includes(edge.relation) ? toneLine.blue
          : "8F959B";
    const straightSemantic = ["problem_dependency", "mechanism_map", "comparison", "algorithm_flow"].includes(semanticType)
      && !spec.regions?.length
      && !["feedback", "feeds_back", "loop"].includes(edge.relation);
    const line = slide.shapes.connect(source, target, {
      name: `EDGE__${i}__${edge.from}__${edge.to}`,
      kind: straightSemantic ? "straight" : "elbow", fromSide, toSide,
      line: {
        style: edge.style === "dashed" || ["feedback", "feeds_back", "loop", "fallback"].includes(edge.relation) ? "dashed" : "solid",
        fill: relationColor, width: edge.relation ? 1.55 : 1.35
      },
      tail: { type: "arrow", width: "med", length: "med" }
    });
    line.bringToFront();
    if (edge.label) {
      const compactBranchLabel = edge.label.length <= 2;
      const labelW = compactBranchLabel
        ? 28
        : Math.min(128, Math.max(64, edge.label.length * 15 + 20));
      const labelH = 28;
      const sameBottomRoute = fromSide === "bottom" && toSide === "bottom";
      const baseX = (a.x + a.w / 2 + b.x + b.w / 2) / 2 - labelW / 2;
      const baseY = sameBottomRoute
        ? Math.max(a.y + a.h, b.y + b.h) + 4
        : (a.y + a.h / 2 + b.y + b.h / 2) / 2 - labelH / 2;
      const candidates = [];
      for (const radius of [24, 48, 72, 96, 124]) {
        candidates.push(
          { x: baseX, y: baseY - radius }, { x: baseX, y: baseY + radius },
          { x: baseX - radius, y: baseY }, { x: baseX + radius, y: baseY },
          { x: baseX - radius, y: baseY - radius }, { x: baseX + radius, y: baseY - radius },
          { x: baseX - radius, y: baseY + radius }, { x: baseX + radius, y: baseY + radius }
        );
      }
      const occupied = [...layout.boxes, ...labelBoxes];
      const placed = candidates.find((candidate) => {
        const box = { ...candidate, w: labelW, h: labelH };
        return box.x >= 4 && box.y >= 4 && box.x + box.w <= 1276 && box.y + box.h <= 716
          && !occupied.some((other) => intersects(box, other));
      }) || { x: baseX, y: baseY };
      const labelX = placed.x;
      const labelY = placed.y;
      labelBoxes.push({ x: labelX, y: labelY, w: labelW, h: labelH });
      slide.shapes.add({
        name: `EDGE_LABEL_BG__${i}`, geometry: "rect",
        position: { left: labelX, top: labelY, width: labelW, height: labelH },
        fill: "FFFFFF", transparency: 4,
        line: { style: "solid", fill: "FFFFFF", width: 0 }
      });
      textbox(slide, `EDGE_LABEL__${i}`, edge.label,
        { x: labelX, y: labelY, w: labelW, h: labelH },
        { fontSize: 14, color: "707780", alignment: "center", autoFit: "none" });
    }
    void line;
  }
  for (const element of nodeElements) element.bringToFront();
  return { slide, layout };
}

async function main() {
  const args = parseArgs(process.argv);
  if (!args["project-root"] || !["planning", "outcome"].includes(args.mode)) {
    throw new Error("用法: node scripts/build.mjs --project-root <项目目录> --mode planning|outcome");
  }
  const root = path.resolve(args["project-root"]);
  const sourceDir = path.join(root, "Mind", "source", args.mode);
  const outputDir = path.join(root, "Mind", args.mode);
  const specFiles = (await fs.readdir(sourceDir)).filter((f) => f.endsWith(".mind.json")).sort();
  if (!specFiles.length) throw new Error(`未找到语义源: ${sourceDir}`);
  const specs = await Promise.all(specFiles.map(async (f) => JSON.parse(await fs.readFile(path.join(sourceDir, f), "utf8"))));
  const contractCheck = spawnSync("python", [
    path.join(HERE, "validate_mind_contracts.py"), root, args.mode, "--spec-only"
  ], { stdio: "inherit" });
  if (contractCheck.error) throw contractCheck.error;
  if (contractCheck.status !== 0) throw new Error("思路图语义契约校验失败，已停止生成。");
  const theme = JSON.parse(await fs.readFile(path.join(SKILL, "assets", "paper-theme.json"), "utf8"));
  const { Presentation, PresentationFile } = await loadArtifactTool();
  const presentation = Presentation.create({ slideSize: { width: 1280, height: 720 } });
  const rendered = specs.map((spec) => renderSlide(presentation, spec, theme));
  await fs.mkdir(outputDir, { recursive: true });
  for (let i = 0; i < rendered.length; i += 1) {
    const layoutPath = path.join(outputDir, `${specs[i].diagram_id}.layout.json`);
    await fs.writeFile(layoutPath, await (await rendered[i].slide.export({ format: "layout" })).text(), "utf8");
  }
  const visualCheck = spawnSync(process.execPath, [
    path.join(HERE, "validate-rendered-layout.mjs"), "--project-root", root, "--mode", args.mode
  ], { stdio: "inherit" });
  if (visualCheck.error) throw visualCheck.error;
  if (visualCheck.status !== 0) throw new Error("思路图视觉硬验收失败，未导出最终 PPTX/PNG。");
  const deckPath = path.join(outputDir, `${args.mode}_mind_diagrams.pptx`);
  await (await PresentationFile.exportPptx(presentation)).save(deckPath);
  await fs.rm(`${deckPath}.inspect.ndjson`, { force: true });
  const exportResult = spawnSync("powershell.exe", [
    "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", path.join(HERE, "export-png.ps1"),
    "-Deck", deckPath, "-OutputDirectory", outputDir, "-Stems", specs.map((spec) => spec.diagram_id).join("|")
  ], { stdio: "inherit" });
  if (exportResult.status !== 0) throw new Error("PowerPoint PNG 导出失败。");
  const diagrams = [];
  const editBaseline = { schema_version: "1.0", mode: args.mode, slides: [] };
  for (let i = 0; i < rendered.length; i += 1) {
    const { slide, layout } = rendered[i];
    const spec = specs[i];
    const pngPath = path.join(outputDir, `${spec.diagram_id}.png`);
    diagrams.push({
      diagram_id: spec.diagram_id, diagram_type: diagramType(spec), layout: layoutProfile(spec),
      ...(spec.visual_profile ? { visual_profile: spec.visual_profile } : {}),
      ...(spec.evolution_mode ? { evolution_mode: spec.evolution_mode } : {}),
      ...(spec.evolution_subject ? { evolution_subject: spec.evolution_subject } : {}),
      ...(spec.mechanism_mode ? { mechanism_mode: spec.mechanism_mode } : {}),
      ...(spec.algorithm_mode ? { algorithm_mode: spec.algorithm_mode } : {}),
      ...(spec.comparison_mode ? { comparison_mode: spec.comparison_mode } : {}),
      caption: spec.title,
      source_json: rel(root, path.join(sourceDir, specFiles[i])), slide: i + 1,
      png: rel(root, pngPath), width: 2560, height: 1440,
      node_count: spec.nodes.length, region_count: layout.regions?.length || 0
    });
    editBaseline.slides.push({
      diagram_id: spec.diagram_id,
      nodes: spec.nodes.map((node) => ({
        id: node.id,
        label: node.label,
        detail: `${node.type === "decision" ? "判断" : "方法"}｜${node.type === "decision" ? node.condition : node.method}`,
        output: `产物｜${node.product.join(" · ")}`,
        frame: boxMapValue(layout.boxes, node.id)
      }))
    });
  }
  await fs.writeFile(path.join(outputDir, "edit_baseline.json"), `${JSON.stringify(editBaseline, null, 2)}\n`, "utf8");
  const manifest = {
    schema_version: "2.1", generated_at: new Date().toISOString(), engine: "artifact-tool-pptx",
    mode: args.mode, deck: rel(root, deckPath), manual_edit_state: "generated", audit_report: null,
    visual_qa: rel(root, path.join(outputDir, "visual_qa.json")), diagrams
  };
  const manifestPath = path.join(outputDir, "mind_manifest.json");
  await fs.writeFile(manifestPath, `${JSON.stringify(manifest, null, 2)}\n`, "utf8");
  console.log(JSON.stringify({ deck: deckPath, manifest: manifestPath, slides: specs.length }, null, 2));
}

function boxMapValue(boxes, id) {
  const box = boxes.find((item) => item.id === id);
  return { left: box.x, top: box.y, width: box.w, height: box.h };
}

main().catch((error) => { console.error(error.stack || error.message); process.exitCode = 1; });
