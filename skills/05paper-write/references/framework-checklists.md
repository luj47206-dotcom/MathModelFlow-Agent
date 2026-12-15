# Framework 模式与检查表

## 模式判断

```text
outcome manifest 全部存在，且 solve/test/outcome manifest 存在 → 终稿模式
否则 baseline manifest 全部存在 → 初稿模式
否则 → 诊断并停止：
  1. 逐个检查 Q1--QN 的 baseline/ 和 outcome/ 目录是否存在 charts_manifest.json
  2. 列出已存在的 manifest（标注模式）和缺失的 manifest（标注路径）
  3. 报告："以上 N 个目录缺少 charts_manifest.json，请完成对应出图后再启动 05"
  4. 不继续执行
```

子题数量从 `select/02_选题路线与决策.md` 或 `paper_plan.json` 的 `metadata.question_count` 读取。

## 初稿与终稿差异

| 阶段 | 初稿 | 终稿 |
|------|------|------|
| P1 | baseline 图表和数值 | outcome 图表和完整数值 |
| P2 | `scope=baseline/shared` 资产与主方案标记待第二轮 | `scope=outcome/shared` 资产、基线对比和实际检验 |
| P3 | 检验计划 | 实际检验和声明边界 |

## 终稿扩写约束

- 保留初稿已审核的章节结构、变量、公式和建模逻辑；
- 只补参数依据、缺失推导、基线对比、主方案数值和实际检验；
- 新增符号必须同步更新 P1 符号表；
- 初稿公式编号保持不变，新增公式从最大编号继续；
- 禁止复制段落改数字、临时换模型或删除已审核内容。

## P1 检查

- [ ] 叙事线覆盖所有问题；
- [ ] 摘要字段来自实际上游结果；
- [ ] 假设条数与写法符合 `../../_references/writing/paper-writing/writing-rules.md` §8.5；
- [ ] 符号表符合 `../../_references/writing/paper-writing/writing-rules.md` §8.3（三列三线表）；
- [ ] “模型的准备”生成条件正确；
- [ ] `paper_preparation` 与 `paper_plan.preparation` 一致；`none` 时无“模型的准备”；
- [ ] data/hybrid 使用真实 shared 数据资产，parent_model/hybrid 具有真实跨问接口；
- [ ] Vault 状态和结构启示已继承。

## P2 单问检查

- [ ] N.1--N.9 完整；
- [ ] 先说明动机和问题转化，再给公式；
- [ ] 每个公式满足三段式（`../../_references/writing/paper-writing/writing-rules.md` §2.1）；
- [ ] 关键参数有来源和候选值比较；
- [ ] 图表满足闭环（`../../_references/writing/paper-writing/writing-rules.md` §3.1）；
- [ ] 核心数值可追溯到 CSV；
- [ ] N.9 明确继承和新增内容；
- [ ] 没有修改已冻结的 P1。

## P3 检查

- [ ] 优点 3 条且有证据；
- [ ] 局限 2 条且有具体改进；
- [ ] 图表总清单覆盖全部正文引用；
- [ ] 跨章继承关系有效，无循环引用；
- [ ] 符号、公式标签和叙事线一致；
- [ ] 终稿 baseline/outcome 路径完整；
- [ ] 声明强度不超过证据强度（`../../_references/writing/paper-writing/writing-rules.md` §4.2/§4.4）。

## 拼接检查

按 `p1 → p2_Q1 → ... → p2_QN → p3` 拼接。确认无重复标题、缺章、占位符、路径冲突或未关闭的 Markdown 代码块。

`01_论文写作方案.md` 是 `paper_plan.json` 合同的人工审阅投影，正文权威来源为 `write/sections/*.tex`。禁止单独手改投影文件使其与合同或正文不一致。
