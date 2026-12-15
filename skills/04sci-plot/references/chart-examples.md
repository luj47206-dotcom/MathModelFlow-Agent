# 常见竞赛图型示例

## 目录

1. 预测与置信区间
2. 多指标雷达图
3. 聚类散点图
4. 残差诊断四图
5. 敏感性与稳定性多子图
6. 图型选择参数
7. 竞赛终稿图选择与复合图设计

## 1. 预测与置信区间

```matlab
fill(ax, [forecastTime; flipud(forecastTime)], ...
    [lowerBound; flipud(upperBound)], cfg.main, ...
    'FaceAlpha', 0.20, 'EdgeColor', 'none', ...
    'DisplayName', '95%置信区间');
plot(ax, historyTime, historyValue, '-', ...
    'Color', cfg.baseline, 'LineWidth', 2, ...
    'DisplayName', '历史数据');
plot(ax, forecastTime, forecastValue, '--', ...
    'Color', cfg.main, 'LineWidth', 2, ...
    'DisplayName', '预测值');
xline(ax, splitPoint, ':', '预测起点', ...
    'Color', cfg.neutral, 'LineWidth', 1.5);
```

## 2. 多指标雷达图

```matlab
theta = linspace(0, 2*pi, numel(values)+1);
rho = [values(:); values(1)];
pax = polaraxes(fig);
polarplot(pax, theta, rho, 'o-', ...
    'LineWidth', 2, 'Color', cfg.main);
pax.ThetaTick = rad2deg(theta(1:end-1));
pax.ThetaTickLabel = indicatorNames;
```

仅用于指标已统一方向并完成无量纲化的场景。类别较多时改用分组柱状图。

## 3. 聚类散点图

```matlab
labels = unique(clusterLabel, 'stable');
for i = 1:numel(labels)
    mask = clusterLabel == labels(i);
    scatter(ax, reduced(mask,1), reduced(mask,2), 60, ...
        cfg.classic{mod(i-1, numel(cfg.classic))+1}, 'filled', ...
        'MarkerFaceAlpha', 0.7, ...
        'DisplayName', sprintf('第%d类', i));
end
xlabel(ax, '主成分1', 'FontSize', cfg.fontAxis);
ylabel(ax, '主成分2', 'FontSize', cfg.fontAxis);
```

降维仅用于展示，必须在报告中保留原空间的聚类评价指标。

## 4. 残差诊断四图

使用 2×2 `tiledlayout`，依次生成：

1. 残差与拟合值；
2. Q-Q 图；
3. 标准化残差直方图；
4. 残差 ACF。

优先使用基础 MATLAB 运算。只有确认 Toolbox 可用时才调用 `qqplot` 或 `autocorr`。

## 5. 敏感性与稳定性多子图

```matlab
tl = tiledlayout(fig, rows, cols, ...
    'TileSpacing', 'compact', 'Padding', 'compact');
for idx = 1:numel(resultSeries)
    ax = nexttile(tl);
    plot(ax, parameterValue, resultSeries{idx}, 'o-', ...
        'LineWidth', 2, 'MarkerSize', 8, ...
        'Color', cfg.classic{mod(idx-1, numel(cfg.classic))+1});
    text(ax, -0.10, 1.06, sprintf('(%c)', char(96+idx)), ...
        'Units', 'normalized', 'FontSize', cfg.fontPanel, ...
        'FontWeight', 'bold', 'VerticalAlignment', 'top');
    finish_competition_axes(ax);
    for k = 1:numel(parameterValue)
        text(ax, parameterValue(k), resultSeries{idx}(k), ...
            sprintf('%.3f', resultSeries{idx}(k)), ...
            'FontSize', cfg.fontData, ...
            'HorizontalAlignment', 'center', ...
            'VerticalAlignment', 'bottom');
    end
end
```

## 6. 图型选择参数

| 图型 | 推荐尺寸 | 核心设置 |
|------|----------|----------|
| 折线/时序 | `wide` | 线宽 2，标记 5，白底弱网格 |
| 柱状/对比 | `wide` | 小样本叠加原始点，误差线说明不确定性 |
| 热力图/相关矩阵 | 9×7 inch | `imagesc + text`，相关系数色轴 `[-1,1]` |
| 箱线/分布 | 10×6 inch | 优先 `boxchart` |
| 散点/回归 | 7×6 inch | 散点面积 50，透明度 0.6 |
| 3D 图 | 12×9 inch | `view(-55,25)`，坐标范围贴合数据 |
| 甘特/横道 | 14×4 inch | `rectangle` 或 `patch` |

同一变量或类别跨图必须保持相同颜色语义。

## 7. 竞赛终稿图选择与复合图设计

先写 `core_claim`，再确定图型。优先让评委在数秒内看懂结论；不为“丰富”而增加面板。

| 论证角色 | 首选图型 | 避免方式 |
|------|------|------|
| 总体格局 | 排序柱状图、趋势线、组成图 | 用饼图重复柱状图信息 |
| 关键差异 | 分组对比、差值图、热图 | 只更换配色或坐标轴重复原数据 |
| 变量关系 | 散点回归、气泡图、相关矩阵 | 把相关系数再次画成同维度柱状图 |
| 可信度验证 | 预测对比、残差、交叉验证 | 把训练集拟合图当作验证图 |
| 稳健性 | 参数敏感性线图、热图、区间图 | 在每道题主结果图中机械附加敏感性图 |

复合图按需要采用“总体格局 -> 关键差异 -> 关系或验证”的顺序。每个 panel 应回答 `panel_plan` 中不同的问题；若遮住其中一个 panel 后结论完全不受影响，则删除或替换该 panel。

终稿检查时将 PNG 按 `width_hint` 缩放到预计插入尺寸，并查看灰度版本。类别若仅靠红绿区分，补充线型、点型或明度差异。
