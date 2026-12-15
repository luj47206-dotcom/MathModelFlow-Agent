# 编译排错

## LaTeX 命令

```powershell
Set-Location write
xelatex -interaction=nonstopmode main.tex
xelatex -interaction=nonstopmode main.tex
```

必须编译两遍以解析目录、公式、图表和交叉引用。

## 常见错误

### File not found

- 检查 `\includegraphics` 相对路径；
- `sections/` 中的路径通常需要 `../../`；
- 确认大小写、扩展名和模式 baseline/outcome；
- 不通过字符串替换修补旧 `.tex`，重新生成正确路径。

### Misplaced \noalign

- 检查 `\toprule`、`\midrule`、`\bottomrule` 位置；
- 确认所有 `p{}` 列带 `>{\centering\arraybackslash}`；
- 确认表格行末 `\\` 完整；
- `longtable` 不得嵌套在 `table` 中。

### Overfull \hbox

- 表格按列数重新计算列宽总和；
- 缩短不可断开的长文本或路径；
- 优先调整列宽和表结构，不先缩小全局字号；
- 检查公式是否应改为 `aligned`。

### Undefined control sequence

- 核对缺失宏包；
- 检查 Markdown 语法是否误入 LaTeX；
- 检查反斜杠和特殊字符转义。

### Undefined references

- 编译两遍；
- 检查 label 是否唯一；
- 检查 `\ref` 指向实际 label；
- 删除陈旧辅助文件后重新编译仅在确认不会破坏用户文件时进行。

### Unicode character / 字体缺失

- 使用 XeLaTeX；
- 确认中文文档类和系统字体；
- 避免把不可见控制字符复制进源码。

## 摘要超过一页

1. 删除冗余修饰词；
2. 合并相邻短句；
3. 精简数值描述但保留每问结构；
4. 重编译并检查 `abstract:end` 页码；
5. 最多自动压缩 5 次，仍超页则记录人工处理。

不要通过缩小到不可读字号解决摘要超页。

## PDF 视觉问题

编译成功不代表验收成功。若出现裁切、空白页、表格越界、公式越界或字体缺字，回到对应源文件修复后重新编译和渲染。
