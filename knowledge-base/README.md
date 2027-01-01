# 数学建模知识库

参赛队分析赛题时，可以先根据要做的决策找方法，再逐项核对需要的数据和模型假设。知识库提供 19 类题型、61 张方法卡、432 张组件卡和 2,868 条关联。卡片是 Markdown 文档，检索程序使用 Python 标准库，支持离线运行。

[浏览全部卡片](../skills/_references/vault/knowledge/README.md) · [下载独立包](https://github.com/luj47206-dotcom/MathModelFlow-Agent/releases/download/v0.3.0/knowledge-base.zip) · [使用指南](../skills/_references/vault/vault-knowledge-guide.md) · [检索用例](check_examples.py)

## 第一次检索

独立包解压后，进入含有 `vault_search.py` 的目录，执行以下命令。也可以直接进入仓库中的 `skills/_references/vault`。

```shell
python vault_search.py --root @bundled --check
python vault_search.py --root @bundled "如何检验光伏预报误差对下游购电调度费用的影响" --round 1 --track constraint_driven --focus "预测误差向下游调度传导，需要比较有无更新预报的账单变化"
```

希望在 Agent 中使用时，在启动客户端的环境中设置 `VAULT_ROOT=@bundled`，然后运行 `00doctor`。独立包可以用 Markdown 编辑器阅读，用 Obsidian 打开 `knowledge` 目录也可以浏览。关注方法本身时，直接阅读[建模检查清单](../skills/_references/vault/knowledge/10-建模流程/建模检查清单.md)。

## 微网案例怎样使用检索结果

上面的查询在本版检索中，第一条候选是[预测误差传导驱动的下游调度鲁棒评估](../skills/_references/vault/knowledge/40-组件库/48-模型评价/预测误差传导驱动的下游调度鲁棒评估.md)。它提示读者检查预测偏差对实际调度费用的影响。可以按以下顺序审查这张卡。

1. 先控制改购权限。让 C、D 两种策略都能调整购电量，仅改变是否接收日内光伏预报。
2. 逐日比较预报误差和购电费用。在 303 个误差下降的计划日中，有 111 天电费上升。
3. 检查费用来源。7 月 6 日两种策略都没有紧急补购，差额来自改购成本。再把新预报统一调低 5%，考察收益是否反转。

此处使用当前通用版做检索演示。原案例在早期个人库中记录了 435 张组件卡，采用决策和修改理由可在[知识库参考与继承](../examples/microgrid/analysis/03_知识库参考与继承.md)中查阅。[查看该案例的求解与检验结果](../examples/microgrid/README.md)

## 如何理解排序和评级

检索程序用字符级 TF-IDF 计算文本相关性，结合领域概念、方法与题型关联、条件冲突和用途调整排名。命中结果默认最多列出三条，读者应逐张核对输入条件和失效边界。未找到合适候选时可返回空列表。只有参赛队确认后，才把采用方式写入求解规格。

组件索引中有 **6 张已验证、65 张限定使用、361 张待核验**。已验证的适用条件见各卡的核验说明。排名只表示相关程度，星级与核验状态请分别查看。

## 检索回归检查

在仓库根目录运行 `python knowledge-base/check_examples.py`，或在解压后的独立包运行 `python check_examples.py`。脚本检查 5 条领域查询的预期卡片是否出现在前三位、2 条无关查询是否返回空列表，以及所有候选是否仍待人工复核。这 7 条开发样例用于检查版本变化，独立标注测试集的召回率和跨题型泛化能力仍待评估。

如发现组件条件不完整，请在 [Issues](https://github.com/luj47206-dotcom/MathModelFlow-Agent/issues) 中注明卡片路径、适用情形、反例和可核对的依据。提交材料前请清除个人信息和赛事附件。

[许可与署名](../NOTICE.md) · [返回首页](../README.md)
