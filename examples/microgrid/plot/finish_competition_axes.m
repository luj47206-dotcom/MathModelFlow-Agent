function finish_competition_axes(ax)
    box(ax, 'off');
    grid(ax, 'on');
    ax.GridAlpha = 0.12;
    ax.XGrid = 'off';
    ax.YGrid = 'on';
    ax.LineWidth = 0.8;
end
