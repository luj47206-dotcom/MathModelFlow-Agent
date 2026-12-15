# LaTeX 框架速查

> 本文是 LaTeX 代码示例速查，仅供写作时参考。规则定义（公式环境、标签、三线表、符号表列数等）以 `paper-writing/writing-rules.md` §8 为准。

## 模板宏包说明（已在模板中引入，不要重复 \usepackage）

| 宏包 | 用途 |
|------|------|
| `ctexart` | 中文支持，`\heiti`黑体、`\zihao{4}`四号字 |
| `geometry` | 页面边距（2.5cm四边） |
| `amsmath / amssymb` | 数学公式环境与符号 |
| `graphicx` | 插图 `\includegraphics` |
| `booktabs` | 三线表 `\toprule \midrule \bottomrule` |
| `float` | `[H]` 强制浮动体位置 |
| `titlesec` | 标题格式（已在模板中配置，不要覆盖） |
| `caption` | 图表标题格式（已配置） |
| `listings` | 代码块（仅附录使用） |

---

## 章节标题

```latex
\section{问题的重述}          % 一级标题，中文数字自动编号
\subsection{问题背景}         % 二级标题，数字编号 1.1
\subsubsection{具体内容}      % 三级标题（尽量少用）
```

模板已配置：一级标题居中黑体四号加粗，二/三级标题黑体小四加粗。

---

## 数学公式

```latex
% 行内公式
$x_i$、$\alpha$、$\sum_{i=1}^n$

% 独立编号公式
\begin{equation}
  f(x) = ax^2 + bx + c
  \label{eq:example}
\end{equation}

% 多行对齐公式（无编号）
\begin{align*}
  \min \quad & \sum_{i} c_i x_i \\
  \text{s.t.} \quad & \sum_{j} a_{ij} x_j \leq b_i, \quad \forall i
\end{align*}
```

---

## 图

```latex
\begin{figure}[H]
  \centering
  \includegraphics[width=0.7\textwidth]{图片文件名.png}
  \caption{图题说明文字}
  \label{fig:example}
\end{figure}
```

**注意**：
- 图片文件放在与 .tex 同目录或子目录，路径不含中文
- `width=0.7\textwidth` 为标准宽度，可调为 `0.6` 或 `\textwidth`
- `\caption` 在 `\includegraphics` 之后（图题在图下方）

---

## 表（三线表）

```latex
\begin{table}[H]
  \centering
  \caption{表题说明文字}       % 表题在表上方
  \label{tab:example}
  \begin{tabular}{ccc}         % c=居中, l=左对齐, r=右对齐
    \toprule
    列1 & 列2 & 列3 \\
    \midrule
    数据1 & 数据2 & 数据3 \\
    数据4 & 数据5 & 数据6 \\
    \bottomrule
  \end{tabular}
\end{table}
```

**已有设置**：`\renewcommand{\arraystretch}{0.8}`（行高0.8），`captionsetup[table]{position=top}`（表题在上）。

---

## 列表

```latex
% 有序列表（假设/步骤）
\begin{enumerate}
  \item 第一条；
  \item 第二条；
\end{enumerate}

% 无序列表
\begin{itemize}
  \item 内容一
  \item 内容二
\end{itemize}
```

---

## 符号说明表标准写法

使用三列 `longtable`（符号 | 符号说明 | 单位），禁止用 `table` 浮动体包裹：

```latex
\begin{longtable}{>{\centering\arraybackslash}p{0.18\textwidth}
                  >{\centering\arraybackslash}p{0.54\textwidth}
                  >{\centering\arraybackslash}p{0.20\textwidth}}
\toprule
符号 & 符号说明 & 单位 \\
\midrule
\endfirsthead
\toprule
符号 & 符号说明 & 单位 \\
\midrule
\endhead
\bottomrule
\endfoot
$x_{ij}$   & 第 $i$ 个对象的第 $j$ 个指标 & 无量纲 \\
$\alpha$   & 权重系数 & — \\
\bottomrule
\end{longtable}
```

---

## 加粗文字（问题分析节专用）

```latex
\textbf{对问题一的分析：}正文内容……
```

---

## 交叉引用

```latex
如图~\ref{fig:example}所示，……
由公式~\eqref{eq:example}可得，……
见表~\ref{tab:symbols}，……
```

---

## 框架文件中的 TODO 注释规范

```latex
% TODO: 此处写[具体内容说明]
% TODO: \includegraphics[width=0.7\textwidth]{图名.png}
% 来源：analysis/02_求解规格.md 每问 §12"输出接口"
% [待 analysis 完成后细化]
```

所有 `% TODO:` 在正式写作时替换为实际内容后删除注释。
