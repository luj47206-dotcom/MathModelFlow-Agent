# MATLAB 完整代码模板

## 目录

1. 全局样式函数
2. 主绘图脚本结构
3. 建图与 CSV 读取
4. FIG/PNG 保存函数
5. charts_manifest 写入
6. 批处理执行

## 1. 全局样式函数

将以下函数保存为出图脚本同目录下的 `sci_plot_style.m`。基线和终稿复用同一文件。

```matlab
function cfg = sci_plot_style()
    candidates = ["Microsoft YaHei", "SimHei", "SimSun", ...
                  "Noto Sans CJK SC", "Noto Sans SC", "Arial Unicode MS"];
    available = string(listfonts);
    idx = find(ismember(candidates, available), 1);
    if isempty(idx)
        fontName = available(1);
        warning("未找到优先中文字体，暂用 %s；出图后必须人工检查中文。", fontName);
    else
        fontName = candidates(idx);
    end

    set(groot, ...
        'defaultFigureColor', 'white', ...
        'defaultAxesFontName', fontName, ...
        'defaultTextFontName', fontName, ...
        'defaultAxesFontSize', 14, ...
        'defaultAxesLabelFontSizeMultiplier', 16/14, ...
        'defaultAxesTitleFontSizeMultiplier', 18/14, ...
        'defaultAxesLineWidth', 0.8, ...
        'defaultLineLineWidth', 2, ...
        'defaultLegendFontSize', 14, ...
        'defaultAxesTickLabelInterpreter', 'tex', ...
        'defaultTextInterpreter', 'tex', ...
        'defaultLegendInterpreter', 'tex');

    cfg.fontName = fontName;
    cfg.dpi = 300;
    cfg.fontBase = 16;
    cfg.fontPanel = 18;
    cfg.fontAxis = 16;
    cfg.fontTick = 14;
    cfg.fontData = 14;
    cfg.fontLegend = 14;
    cfg.main = '#2F6B9A';
    cfg.mainLight = '#83A9C5';
    cfg.baseline = '#7A7A7A';
    cfg.positive = '#4E8B62';
    cfg.negative = '#B44A4A';
    cfg.neutral = '#9A9A9A';
    cfg.classic = {cfg.main, cfg.baseline, cfg.positive, cfg.negative};
end
```

不要设置 `defaultFigureVisible='off'`，不要调用 `restoredefaultpath`，不要修改用户 MATLAB 路径。

### 终稿画布与视觉辅助函数

在 `sci_plot_style.m` 内补充以下配置；读取任务的 `width_hint` 后使用 `cfg.figureSize.(widthHint)`，缺失时使用 `wide`。尺寸按竞赛论文单栏插图设计，而不是期刊双栏。

```matlab
    cfg.figureSize = struct( ...
        'half', [1 1 3.4 3.8], ...
        'wide', [1 1 5.4 4.2], ...
        'full', [1 1 6.8 4.8]);
```

将以下函数另存为绘图脚本同目录下的 `finish_competition_axes.m`：

```matlab
function finish_competition_axes(ax)
    box(ax, 'off');
    grid(ax, 'on');
    ax.GridAlpha = 0.12;
    ax.XGrid = 'off';
    ax.YGrid = 'on';
    ax.LineWidth = 0.8;
end
```

## 2. 主绘图脚本结构

```matlab
function plot_all()
    clear; clc; close all;
    cfg = sci_plot_style();

    items = struct([]);
    items(end+1) = plot_F1_1(cfg);
    % 按 F0、F1、F2……FS 的顺序继续调用。

    % 按输出目录分别构造并写入 charts_manifest.json。
end

function item = plot_F1_1(cfg)
    csvPath = fullfile('solve', 'q1', 'baseline', ...
        'T1_1_predictions_baseline.csv');
    T = readtable(csvPath, 'VariableNamingRule', 'preserve', ...
        'TextType', 'string');

    outputDir = fullfile('plot', 'baseline', 'q1');
    fig = figure('Units', 'inches', 'Position', cfg.figureSize.wide, ...
        'Color', 'white', 'Visible', 'off');
    ax = axes(fig);
    hold(ax, 'on'); finish_competition_axes(ax);
    ax.FontName = cfg.fontName;
    ax.FontSize = cfg.fontTick;

    plot(ax, T.('x'), T.('actual'), 'o-', ...
        'Color', cfg.baseline, 'DisplayName', '实际值');
    plot(ax, T.('x'), T.('predicted'), 's--', ...
        'Color', cfg.main, 'DisplayName', '预测值');
    xlabel(ax, '样本', 'FontSize', cfg.fontAxis);
    ylabel(ax, '数值', 'FontSize', cfg.fontAxis);
    legend(ax, 'Location', 'best', 'Box', 'off');

    baseName = "F1_1_实际值与基线预测一致性_baseline";
    [figPath, pngPath, pdfPath] = save_chart_pair(fig, outputDir, baseName, cfg.dpi, false);

    item.chart_id = 'F1_1';
    item.file = char(baseName + ".png");
    item.type = 'line';
    item.caption = '实际值与基线预测值在测试样本上的一致性比较';
    item.argument_role = '说明基线预测偏差及趋势一致性';
    item.core_claim = '基线预测能跟随总体趋势，但在峰值附近存在系统性偏差。';
    item.evidence_role = 'validation';
    item.naming = struct('subject', '实际值与基线预测值', ...
        'relation', '在测试样本上的一致性比较', ...
        'core_metric', '预测值', ...
        'caption', item.caption, ...
        'file_slug', '实际值与基线预测一致性');
    item.data_source = 'T1_1_predictions_baseline.csv';
    item.width_hint = 'wide';
    item.fig_path = figPath;
    item.png_path = pngPath;
    item.pdf_path = pdfPath;
end
```

## 3. 多子图模板

```matlab
fig = figure('Units', 'inches', 'Position', [1 1 cols*5 rows*4], ...
    'Color', 'white', 'Visible', 'off');
tl = tiledlayout(fig, rows, cols, ...
    'TileSpacing', 'compact', 'Padding', 'compact');
ax = nexttile(tl);
```

只允许必要的 `(a)`、`(b)` 分区标签，不要把论文图题写进图片。

## 4. FIG/PNG 保存函数

```matlab
function [figPath, pngPath, pdfPath] = save_chart_pair(fig, outputDir, baseName, dpi, vectorExport)
    if ~isfolder(outputDir)
        mkdir(outputDir);
    end
    figPath = fullfile(outputDir, baseName + ".fig");
    pngPath = fullfile(outputDir, baseName + ".png");
    pdfPath = "";
    drawnow;

    wasVisible = fig.Visible;
    fig.Visible = 'on';
    savefig(fig, figPath);
    exportgraphics(fig, pngPath, 'Resolution', dpi, ...
        'BackgroundColor', 'white');
    if vectorExport
        pdfPath = fullfile(outputDir, baseName + ".pdf");
        exportgraphics(fig, pdfPath, 'ContentType', 'vector', ...
            'BackgroundColor', 'white');
    end
    fig.Visible = wasVisible;
    close(fig);
end
```

保存 FIG 前临时设为可见，避免 FIG 内部保留 `Visible='off'`。

调用时从任务读取 `vector_export`；缺失时传入 `false`。PDF 是关键终稿图的额外排版交付，不替代 PNG，也不改变 manifest 的 `file` 字段。

## 5. charts_manifest 写入

```matlab
manifest.question = 1;
manifest.mode = 'baseline';
manifest.schema_version = '1.1';
manifest.generated_at = char(datetime('now', ...
    'Format', "yyyy-MM-dd'T'HH:mm:ss"));
manifest.charts = items;

tableItem.table_id = 'T1_1';
tableItem.file = 'T1_1_predictions_baseline.csv';
tableItem.caption = '基线方案预测结果';
tableItem.columns = {'x', 'actual', 'predicted'};
manifest.tables = tableItem;

jsonText = jsonencode(manifest, PrettyPrint=true);
manifestPath = fullfile(outputDir, 'charts_manifest.json');
fid = fopen(manifestPath, 'w', 'n', 'UTF-8');
assert(fid ~= -1, '无法创建 manifest：%s', manifestPath);
cleanup = onCleanup(@() fclose(fid));
fprintf(fid, '%s', jsonText);
clear cleanup;
```

`file` 和 `data_source` 只写文件名，不写目录；FIG 不进入 `file` 字段。

## 6. 批处理执行

```powershell
matlab -batch "run('plot_all.m')"
```

脚本必须完整、独立、无交互执行。错误必须返回非零退出码，不要用空 `catch` 吞掉异常。
