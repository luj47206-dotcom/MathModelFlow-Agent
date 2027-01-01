# MATLAB 专题图表数据准备与导出模板

适用于桑基图、热图、密度散点图、双向堆叠图、风玫瑰图及误差带等专题图表。它只提供稳定的输入检查与交付骨架；在“绘图主体”处填入与数据契约匹配的函数，不复制来源不明的原始示例代码。

## 最小模板

~~~matlab
% 0. 只在本图所需目录中加入路径，避免递归 addpath 覆盖同名函数。
addpath('path_to_required_function');

% 1. 准备数据，并在这里声明其语义和单位。
% data: {{矩阵、表或点坐标}}
% rowLabels / colLabels: {{与数据严格同序的标签}}
assert(~isempty(data), '输入数据为空。');
if isnumeric(data)
    assert(all(isfinite(data(:))), ...
           '数值输入含 NaN 或 Inf；请先按规则处理缺失值。');
elseif istable(data)
    assert(height(data) > 0 && width(data) > 0, '输入表没有有效行列。');
else
    error('data 必须是数值数组或 table；请先完成数据整理。');
end

% 2. 固定图幅和输出位置；同组比较图共享这些参数。
outDir = 'figures';
if ~exist(outDir, 'dir'); mkdir(outDir); end
figName = 'figure_name';
fig = figure('Color', 'w', 'Units', 'centimeters', ...
             'Position', [0, 0, 16, 11]);
ax = axes(fig);
hold(ax, 'on');

% 3. 绘图主体：替换为契约匹配的函数调用。
% 例：imagesc(ax, data); colorbar(ax);
% 例：scatter(ax, x, y, sizeValue, colorValue, 'filled');
% 例：barh(ax, category, positivePart, 'stacked');

% 4. 统一标签、图例和视觉范围。
xlabel(ax, 'X（单位）');
ylabel(ax, 'Y（单位）');
title(ax, '图形标题');
set(ax, 'FontName', 'Arial', 'FontSize', 10, ...
        'LineWidth', 1, 'TickDir', 'out', 'Box', 'off');
grid(ax, 'on');

% 5. 同时交付论文成品与可编辑版本。
exportgraphics(fig, fullfile(outDir, [figName, '.png']), ...
               'Resolution', 300);
savefig(fig, fullfile(outDir, [figName, '.fig']));
close(fig);
~~~

## 图形特有的补充检查

- 桑基图：检查每层类别列是否完整；若有样本退出，显式保留终点类别。
- 热图：检查行列标签数与矩阵维度完全相同；相关矩阵须说明对角线、符号和颜色范围。
- 气泡图：大小必须是非负量；若同时表达正负和大小，用颜色表达符号、面积表达绝对值。
- 密度散点图：记录分箱数、核带宽或邻域半径；不要把密度颜色误解释成因变量。
- 双向堆叠图：左右使用同一零基线、同一类别顺序和可比较的量纲。
- 误差带：注明误差是标准差、标准误、置信区间还是情景范围。

## 交付验收

- [ ] 图题、坐标轴、单位、图例和颜色含义完整。
- [ ] 与同组图比较时颜色、坐标范围和类别顺序保持一致。
- [ ] 重新打开 FIG 后检查文字、图层和图例仍可编辑。
- [ ] PNG 分辨率为 300 dpi，且没有截断标签。
- [ ] 绘图脚本、输入数据版本和成品文件一一对应。

## 关联

- [MATLAB专题图表的任务匹配-数据契约-可复现交付](../40-%E7%BB%84%E4%BB%B6%E5%BA%93/47-%E5%86%99%E4%BD%9C%E6%A1%86%E6%9E%B6/MATLAB%E4%B8%93%E9%A2%98%E5%9B%BE%E8%A1%A8%E7%9A%84%E4%BB%BB%E5%8A%A1%E5%8C%B9%E9%85%8D-%E6%95%B0%E6%8D%AE%E5%A5%91%E7%BA%A6-%E5%8F%AF%E5%A4%8D%E7%8E%B0%E4%BA%A4%E4%BB%98.md)
