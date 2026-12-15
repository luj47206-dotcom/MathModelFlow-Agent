#!/usr/bin/env node
import fs from "node:fs/promises";
import os from "node:os";
import path from "node:path";
import { spawnSync } from "node:child_process";
import { fileURLToPath } from "node:url";

const here = path.dirname(fileURLToPath(import.meta.url));
const root = await fs.mkdtemp(path.join(os.tmpdir(), "mind-plot-modules-"));
const source = path.join(root, "Mind", "source", "planning");
await fs.mkdir(source, { recursive: true });

const region = (id, label, tone) => ({ id, label, tone, style: "dashed" });
const node = (id, label, type, role, regionId, method, product) => ({
  id, label, type, role, region: regionId, method, product: [product]
});
const base = (diagram_id, title, diagram_type, relation_pattern, regions, nodes, edges, extra = {}) => ({
  schema_version: "2.1", diagram_id, mode: "planning", title, diagram_type,
  visual_profile: "paper_modules_v1", relation_pattern, layout: { profile: "auto" },
  regions, nodes, edges, ...extra
});

const specs = [
  base("V21_2", "两模块总览", "overview", "linear",
    [region("r1", "现实输入", "gray"), region("r2", "模型输出", "green")],
    [
      node("a", "识别现实问题", "input", "input", "r1", "提炼目标与边界", "问题画像"),
      node("b", "形成数学结论", "output", "output", "r2", "统一求解与复核", "论文结论")
    ],
    [{ from: "a", to: "b", label: "数学抽象", relation: "abstracts_to" }]
  ),
  base("V21_3", "三模块问题依赖", "problem_dependency", "branch_merge",
    [region("r1", "共同输入", "gray"), region("r2", "并行问题", "blue"), region("r3", "结果汇合", "green")],
    [
      node("shared", "整理共享数据", "input", "shared", "r1", "统一字段口径", "共享数据"),
      node("q1", "识别关键机制", "problem", "model", "r2", "变量关系分析", "机制结论"),
      node("q2", "建立优化模型", "problem", "optimization", "r2", "构造目标约束", "候选方案"),
      node("final", "汇合问题证据", "output", "output", "r3", "统一复核边界", "综合结论")
    ],
    [
      { from: "shared", to: "q1", label: "共享变量", relation: "branch" },
      { from: "shared", to: "q2", label: "共享约束", relation: "branch" },
      { from: "q1", to: "final", label: "机制证据", relation: "merges" },
      { from: "q2", to: "final", label: "方案证据", relation: "merges" }
    ]
  ),
  base("V21_4", "四模块方案演化", "solution_evolution", "parallel_merge",
    [region("r1", "基线", "gray"), region("r2", "并行增强", "blue"), region("r3", "统一评价", "amber"), region("r4", "最终选择", "green")],
    [
      node("baseline", "建立透明基线", "model", "baseline", "r1", "简化模型求解", "比较参照"),
      node("enhanced", "引入增强机制", "improvement", "enhanced", "r2", "补充关键因素", "增强方案"),
      node("evaluate", "同口径评价", "evaluation", "validation", "r3", "比较精度与代价", "评价证据"),
      node("final", "选择最终方案", "output", "output", "r4", "综合证据决策", "唯一方案")
    ],
    [
      { from: "baseline", to: "enhanced", label: "暴露不足", relation: "branch" },
      { from: "baseline", to: "evaluate", relation: "merges" },
      { from: "enhanced", to: "evaluate", relation: "merges" },
      { from: "evaluate", to: "final", label: "综合选择", relation: "selects" }
    ],
    { evolution_mode: "upgrade_chain", evolution_subject: "model" }
  ),
  base("V21_5", "五模块机理抽象", "mechanism_map", "branch_merge",
    [region("r1", "现实对象", "gray"), region("r2", "指标构造", "blue"), region("r3", "核心模型", "amber"), region("r4", "结果评价", "green"), region("r5", "策略输出", "green")],
    [
      node("reality", "刻画现实系统", "reality", "input", "r1", "识别对象与作用", "现实问题"),
      node("metric", "构造评价指标", "variable", "state", "r2", "定义变量与参数", "指标体系"),
      node("model", "建立核心模型", "model", "model", "r3", "连接机制与约束", "数学方程"),
      node("evaluation", "解释模型响应", "observable", "validation", "r4", "对照可观测证据", "评价结果"),
      node("strategy", "形成决策策略", "output", "output", "r5", "映射结果与行动", "策略建议")
    ],
    [
      { from: "reality", to: "metric", label: "指标抽象", relation: "abstracts_to" },
      { from: "metric", to: "model", label: "变量关系", relation: "determines" },
      { from: "model", to: "evaluation", label: "模型响应", relation: "observes" },
      { from: "evaluation", to: "strategy", label: "证据转化", relation: "selects" },
      { from: "evaluation", to: "model", label: "误差反馈", relation: "feeds_back", style: "dashed" }
    ],
    { mechanism_mode: "causal_layered" }
  ),
  base("V21_6", "六模块迭代算法", "algorithm_flow", "feedback_loop",
    [
      region("r1", "输入", "gray"), region("r2", "初始化", "blue"), region("r3", "候选生成", "blue"),
      region("r4", "判断", "amber"), region("r5", "更新", "amber"), region("r6", "交付", "green")
    ],
    [
      node("start", "读取求解规格", "start", "input", "r1", "校验输入契约", "求解任务"),
      node("init", "初始化搜索状态", "initialize", "state", "r2", "生成可行初解", "初始状态"),
      node("candidate", "产生候选解", "process", "optimization", "r3", "执行搜索扰动", "候选集合"),
      { ...node("decision", "是否满足终止条件", "decision", "decision", "r4", "预算与收敛判定", "终止标记"), condition: "预算或收敛阈值" },
      node("update", "更新搜索状态", "update", "optimization", "r5", "保留精英并调邻域", "新搜索状态"),
      node("result", "输出最优结果", "output", "output", "r6", "登记复核字段", "最优解")
    ],
    [
      { from: "start", to: "init", relation: "sequence" },
      { from: "init", to: "candidate", relation: "sequence" },
      { from: "candidate", to: "decision", relation: "sequence" },
      { from: "decision", to: "result", label: "是", relation: "terminate" },
      { from: "decision", to: "update", label: "否", relation: "branch" },
      { from: "update", to: "candidate", label: "继续迭代", relation: "loop", style: "dashed" }
    ],
    { algorithm_mode: "iterative_optimization" }
  ),
  base("V21_C", "四模块同口径比较", "comparison", "parallel_merge",
    [region("r1", "共同口径", "gray"), region("r2", "并行方案", "blue"), region("r3", "方案证据", "amber"), region("r4", "唯一结论", "green")],
    [
      node("basis", "冻结评价口径", "common_basis", "shared", "r1", "统一目标数据约束", "比较基准"),
      { ...node("a", "方案 A", "option", "option", "r2", "透明基线方法", "方案A"), group: "a" },
      { ...node("b", "方案 B", "option", "option", "r2", "增强求解方法", "方案B"), group: "b" },
      { ...node("ae", "形成证据 A", "evidence", "evidence", "r3", "复算指标与边界", "证据A"), group: "a" },
      { ...node("be", "形成证据 B", "evidence", "evidence", "r3", "复算指标与边界", "证据B"), group: "b" },
      node("final", "形成唯一结论", "output", "output", "r4", "综合精度与代价", "推荐方案")
    ],
    [
      { from: "basis", to: "a", label: "统一口径", relation: "branch" },
      { from: "basis", to: "b", label: "统一口径", relation: "branch" },
      { from: "a", to: "ae", relation: "supports" },
      { from: "b", to: "be", relation: "supports" },
      { from: "ae", to: "final", relation: "merges" },
      { from: "be", to: "final", relation: "merges" }
    ],
    { comparison_mode: "parallel_evidence" }
  )
];

for (const spec of specs) {
  await fs.writeFile(path.join(source, `${spec.diagram_id}.mind.json`), `${JSON.stringify(spec, null, 2)}\n`, "utf8");
}
const build = spawnSync(process.execPath, [path.join(here, "build.mjs"), "--project-root", root, "--mode", "planning"], { stdio: "inherit" });
if (build.error) throw build.error;
if (build.status !== 0) process.exit(build.status ?? 1);
const qa = JSON.parse(await fs.readFile(path.join(root, "Mind", "planning", "visual_qa.json"), "utf8"));
if (!qa.passed || qa.diagrams.length !== specs.length) throw new Error("Schema 2.1 视觉验收未覆盖全部正例");
console.log(`MIND_MODULE_SMOKE_PASS diagrams=${specs.length} ${root}`);
