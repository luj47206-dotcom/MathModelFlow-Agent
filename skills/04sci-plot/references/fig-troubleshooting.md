# FIG 故障排查

## FIG 双击后不可见

最常见根因是 FIG 文件内部保存了 `Visible='off'`。

### 检查全局默认值

不要在 `sci_plot_style.m` 中设置：

```matlab
set(groot, 'defaultFigureVisible', 'off')
```

批量执行时只在创建单个 figure 时设置 `'Visible','off'`。

### 保存前临时切换

```matlab
wasVisible = fig.Visible;
fig.Visible = 'on';
savefig(fig, figPath);
fig.Visible = wasVisible;
```

### 修复已有 FIG

```matlab
set(groot, 'defaultFigureVisible', 'remove');
f = openfig('path/to/file.fig');
f.Visible = 'on';
savefig(f, 'path/to/file.fig');
close(f);
```

## FIG 无法重新打开

使用：

```matlab
f = openfig(path, 'invisible');
disp(f.Visible);
f.Visible = 'on';
drawnow;
close(f);
```

若 `openfig` 报错，重新运行原始绘图脚本生成 FIG，不要把 PNG 反向转换为 FIG。

## PNG 正常但 FIG 样式错误

确认：

- 保存 FIG 和 PNG 使用同一个 figure；
- `savefig` 在 `exportgraphics` 前执行；
- 保存后没有再次修改 figure；
- 字体在当前 MATLAB 环境中存在。

## 中文乱码

```matlab
available = string(listfonts);
disp(available);
```

从实际存在的字体中选择。不要硬编码字体文件路径。包含中文的标签使用 `tex` 或 `none`，不要强制使用 `latex`。

## 图片裁切或留白过大

- 使用 `tiledlayout(...,'TileSpacing','compact','Padding','compact')`；
- 减少不必要的 `sgtitle`；
- 调整 figure 尺寸而不是盲目缩小字号；
- 导出后实际读取 PNG 检查边界。

## 验收命令

```matlab
f = openfig(path, 'invisible');
assert(isvalid(f));
f.Visible = 'on';
drawnow;
close(f);
```

通过标准：FIG 可打开、切换为可见后显示完整、与同名 PNG 内容一致。
