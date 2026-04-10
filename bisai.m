%% bisai.m
% 任务：读取 Python 调度结果，绘制 4 张论文风格图并自动导出 PNG(300dpi)
% 作者：白告-数维杯 Q1 后处理（学术级白底、柔和配色、弱化网格）

clc; clear; close all;

%% =========================
% 1) 输入输出路径（严格按要求）
% ==========================
in_csv  = 'D:\数模数维杯比赛\产物\q1_postprocess\data\q1_dispatch_result.csv';
out_dir = 'D:\数模数维杯比赛\产物\q1_postprocess\figures\';

% 备用电价数据路径（当调度结果中没有电价列时尝试读取）
price_csv_fallback = 'D:\数模数维杯比赛\2026年第十九届认证杯数学中国数学建模网络挑战赛第一阶段赛题\B_data\timeseries_15min.csv';

if ~exist(in_csv, 'file')
    error('输入文件不存在：%s', in_csv);
end
if ~exist(out_dir, 'dir')
    mkdir(out_dir);
end

%% =========================
% 2) 全局绘图风格（强制白底，避免暗色主题污染）
% ==========================
set(groot, 'defaultFigureColor', 'w');
set(groot, 'defaultAxesColor', 'w');
set(groot, 'defaultAxesFontName', 'Times New Roman');
set(groot, 'defaultAxesFontSize', 12);
set(groot, 'defaultTextFontName', 'Times New Roman');
set(groot, 'defaultTextFontSize', 12);
set(groot, 'defaultLineLineWidth', 1.6);

CN_FONT = 'SimSun';
LW = 1.8;

% 高级学术配色（莫兰迪/Tableau 柔和系，禁止高饱和纯色）
C_BLUE   = [0.12, 0.47, 0.71];
C_ORANGE = [1.00, 0.50, 0.05];
C_GREEN  = [0.17, 0.63, 0.17];
C_PURPLE = [0.58, 0.40, 0.74];
C_GRAY   = [0.70, 0.70, 0.70];
C_DARK   = [0.22, 0.22, 0.22];   % 总线/零轴
C_MID    = [0.48, 0.48, 0.48];   % 次要折线

%% =========================
% 3) 读取调度结果数据
% ==========================
T = readtable(in_csv, 'VariableNamingRule', 'preserve');
vars = T.Properties.VariableNames;

need_vars = {'timestamp','P_buy_kw','P_sell_kw','P_pv_use_kw','P_ess_ch_kw','P_ess_dis_kw','E_ess_kwh','EV_total_ch_kw','EV_total_dis_kw'};
for i = 1:numel(need_vars)
    if ~ismember(need_vars{i}, vars)
        error('缺少必要字段：%s', need_vars{i});
    end
end

t = datetime(T.timestamp, 'InputFormat', 'yyyy-MM-dd HH:mm:ss');
P_buy    = T.P_buy_kw;
P_sell   = T.P_sell_kw;
P_pv     = T.P_pv_use_kw;
P_ess_ch = T.P_ess_ch_kw;
P_ess_dis= T.P_ess_dis_kw;
E_ess    = T.E_ess_kwh;
P_ev_ch  = T.EV_total_ch_kw;
P_ev_dis = T.EV_total_dis_kw;

source_mat = [P_pv, P_buy, P_ess_dis, P_ev_dis];
sink_mat   = [P_sell, P_ess_ch, P_ev_ch];
source_total = sum(source_mat, 2);
sink_total   = sum(sink_mat, 2);

%% =========================
% 4) 电价数据准备（图3）
% ==========================
price_buy = [];
price_sell = [];

if ismember('grid_buy_price_cny_per_kwh', vars)
    price_buy = T.grid_buy_price_cny_per_kwh;
end
if ismember('grid_sell_price_cny_per_kwh', vars)
    price_sell = T.grid_sell_price_cny_per_kwh;
end

if isempty(price_buy) && exist(price_csv_fallback, 'file')
    Tf = readtable(price_csv_fallback, 'VariableNamingRule', 'preserve');
    fvars = Tf.Properties.VariableNames;
    if ismember('grid_buy_price_cny_per_kwh', fvars)
        price_buy = Tf.grid_buy_price_cny_per_kwh(1:min(height(T), height(Tf)));
    end
    if ismember('grid_sell_price_cny_per_kwh', fvars)
        price_sell = Tf.grid_sell_price_cny_per_kwh(1:min(height(T), height(Tf)));
    end
end

%% =========================
% 图1：微电网全局功率平衡图（源荷对比，area）
% ==========================
f1 = figure('Color', 'w', 'Position', [120, 120, 1200, 460]);

ax1 = axes('Parent', f1);
hold(ax1, 'on');

col_source = [C_BLUE; C_ORANGE; C_GREEN; C_PURPLE];
% 需求侧三块：浅灰 + 略降饱和的紫/橙，仍属柔和色系
col_sink = [C_GRAY; 0.78*C_PURPLE + 0.22*[1,1,1]; 0.82*C_ORANGE + 0.18*[1,1,1]];

h_src = area(ax1, t, source_mat, 'LineStyle', 'none');
for k = 1:numel(h_src)
    h_src(k).FaceColor = col_source(k, :);
    h_src(k).FaceAlpha = 0.6;
    h_src(k).EdgeColor = 'none';
end

h_snk = area(ax1, t, -sink_mat, 'LineStyle', 'none');
for k = 1:numel(h_snk)
    h_snk(k).FaceColor = col_sink(k, :);
    h_snk(k).FaceAlpha = 0.6;
    h_snk(k).EdgeColor = 'none';
end

plot(ax1, t, source_total, '-', 'Color', C_DARK, 'LineWidth', LW, 'DisplayName', '供给侧总功率');
plot(ax1, t, -sink_total, '--', 'Color', C_MID, 'LineWidth', LW, 'DisplayName', '需求侧总功率(负向)');
yline(ax1, 0, ':', 'Color', C_DARK, 'LineWidth', 1.2);

title(ax1, '图1 微电网全局功率平衡图（源荷平衡）', 'FontName', CN_FONT, 'FontSize', 12);
xlabel(ax1, '时间', 'FontName', CN_FONT, 'FontSize', 12);
ylabel(ax1, '功率 (kW)', 'FontName', CN_FONT, 'FontSize', 12);

apply_paper_axes(ax1);
lgd1 = legend(ax1, ...
    {'光伏消纳','电网买电','储能放电','EV放电','电网售电(负向)','储能充电(负向)','EV充电(负向)','供给侧总功率','需求侧总功率(负向)'}, ...
    'Location', 'eastoutside');
apply_paper_legend(lgd1);
set(lgd1, 'FontName', CN_FONT, 'FontSize', 11);

exportgraphics(f1, fullfile(out_dir, 'fig1_power_balance.png'), 'Resolution', 300);

%% =========================
% 图2：固定储能运行状态图（双Y轴：bar + 折线）
% ==========================
f2 = figure('Color', 'w', 'Position', [140, 140, 1200, 460]);
ax2 = axes('Parent', f2);
hold(ax2, 'on');

yyaxis(ax2, 'left');
b = bar(ax2, t, [P_ess_ch, -P_ess_dis], 1.0, 'grouped');
b(1).FaceColor = C_ORANGE;
b(2).FaceColor = C_PURPLE;
b(1).FaceAlpha = 0.8;
b(2).FaceAlpha = 0.8;
b(1).EdgeColor = 'k';
b(2).EdgeColor = 'k';
b(1).LineWidth = 0.35;
b(2).LineWidth = 0.35;
ylabel(ax2, '充放电功率 (kW)', 'FontName', CN_FONT, 'FontSize', 12);

yyaxis(ax2, 'right');
plot(ax2, t, E_ess, '-', 'Color', C_BLUE, 'LineWidth', LW, 'Marker', 'none', 'DisplayName', '储能电量');
ylabel(ax2, '储能电量 E\_ess\_kwh (kWh)', 'FontName', CN_FONT, 'FontSize', 12);

title(ax2, '图2 固定储能 SOC 与充放电功率变化图', 'FontName', CN_FONT, 'FontSize', 12);
xlabel(ax2, '时间', 'FontName', CN_FONT, 'FontSize', 12);

apply_paper_axes_yy(ax2);
lgd2 = legend(ax2, {'储能充电功率','储能放电功率(负向)','储能电量'}, 'Location', 'eastoutside');
apply_paper_legend(lgd2);
set(lgd2, 'FontName', CN_FONT, 'FontSize', 11);

exportgraphics(f2, fullfile(out_dir, 'fig2_ess_state_dual_axis.png'), 'Resolution', 300);

%% =========================
% 图3：电网交互与电价关系图（双Y轴）
% ==========================
f3 = figure('Color', 'w', 'Position', [160, 160, 1200, 460]);
ax3 = axes('Parent', f3);
hold(ax3, 'on');

yyaxis(ax3, 'left');
has_price = ~isempty(price_buy);
if has_price
    n = min(length(price_buy), length(t));
    plot(ax3, t(1:n), price_buy(1:n), '-', 'Color', C_DARK, 'LineWidth', LW, 'DisplayName', '购电电价');
    hold(ax3, 'on');
    if ~isempty(price_sell)
        ns = min(length(price_sell), length(t));
        plot(ax3, t(1:ns), price_sell(1:ns), '--', 'Color', C_GRAY, 'LineWidth', LW, 'DisplayName', '售电电价');
    end
    ylabel(ax3, '电价 (CNY/kWh)', 'FontName', CN_FONT, 'FontSize', 12);
else
    plot(ax3, t, nan(size(t)), 'LineWidth', LW, 'DisplayName', '电价(无数据)');
    ylabel(ax3, '电价 (无可用数据)', 'FontName', CN_FONT, 'FontSize', 12);
end

yyaxis(ax3, 'right');
plot(ax3, t, P_buy, '-', 'Color', C_BLUE, 'LineWidth', LW, 'DisplayName', '买电功率');
hold(ax3, 'on');
plot(ax3, t, P_sell, '-', 'Color', C_GREEN, 'LineWidth', LW, 'DisplayName', '卖电功率');
ylabel(ax3, '电网交互功率 (kW)', 'FontName', CN_FONT, 'FontSize', 12);

title(ax3, '图3 电网交互与电价关系图', 'FontName', CN_FONT, 'FontSize', 12);
xlabel(ax3, '时间', 'FontName', CN_FONT, 'FontSize', 12);

apply_paper_axes_yy(ax3);

if has_price && ~isempty(price_sell)
    lgd3 = legend(ax3, {'购电电价','售电电价','买电功率','卖电功率'}, 'Location', 'eastoutside');
elseif has_price
    lgd3 = legend(ax3, {'购电电价','买电功率','卖电功率'}, 'Location', 'eastoutside');
else
    lgd3 = legend(ax3, {'买电功率','卖电功率'}, 'Location', 'eastoutside');
end
apply_paper_legend(lgd3);
set(lgd3, 'FontName', CN_FONT, 'FontSize', 11);

exportgraphics(f3, fullfile(out_dir, 'fig3_grid_price_relation.png'), 'Resolution', 300);

%% =========================
% 图4：电动汽车（EV）总充放电功率变化图
% ==========================
f4 = figure('Color', 'w', 'Position', [180, 180, 1200, 460]);
ax4 = axes('Parent', f4);
hold(ax4, 'on');

plot(ax4, t, P_ev_ch,  '-', 'Color', C_ORANGE, 'LineWidth', LW, 'DisplayName', 'EV总充电功率');
plot(ax4, t, P_ev_dis, '-', 'Color', C_PURPLE, 'LineWidth', LW, 'DisplayName', 'EV总放电功率');
plot(ax4, t, P_ev_dis - P_ev_ch, '--', 'Color', C_BLUE, 'LineWidth', LW, 'DisplayName', 'EV净出力(放电-充电)');

title(ax4, '图4 电动汽车（EV）总充放电功率变化图', 'FontName', CN_FONT, 'FontSize', 12);
xlabel(ax4, '时间', 'FontName', CN_FONT, 'FontSize', 12);
ylabel(ax4, '功率 (kW)', 'FontName', CN_FONT, 'FontSize', 12);

apply_paper_axes(ax4);
lgd4 = legend(ax4, 'Location', 'eastoutside');
apply_paper_legend(lgd4);
set(lgd4, 'FontName', CN_FONT, 'FontSize', 11);

exportgraphics(f4, fullfile(out_dir, 'fig4_ev_dispatch.png'), 'Resolution', 300);

disp('全部图表导出完成：');
disp(out_dir);

%% ========================= 本地函数 =========================
function apply_paper_axes(ax)
    if isempty(ax) || ~isvalid(ax)
        return;
    end
    set(ax, 'Color', 'w', 'XColor', 'k', 'YColor', 'k', ...
        'GridColor', [0.5, 0.5, 0.5], 'GridAlpha', 0.3);
    grid(ax, 'on');
    box(ax, 'on');
end

function apply_paper_axes_yy(ax)
    % 双 Y 轴：白底、黑刻度、弱化网格；左右 Y 轴刻度均为黑色
    if isempty(ax) || ~isvalid(ax)
        return;
    end
    set(ax, 'Color', 'w', 'XColor', 'k', ...
        'GridColor', [0.5, 0.5, 0.5], 'GridAlpha', 0.3);
    grid(ax, 'on');
    box(ax, 'on');
    if numel(ax.YAxis) >= 1
        ax.YAxis(1).Color = 'k';
    end
    if numel(ax.YAxis) >= 2
        ax.YAxis(2).Color = 'k';
    end
    set(ax, 'YColor', 'k');
end

function apply_paper_legend(lgd)
    if isempty(lgd) || ~isvalid(lgd)
        return;
    end
    % 白底、黑框、不透明（取消透明）
    set(lgd, 'Color', 'w', 'EdgeColor', 'k', 'Box', 'on');
    try
        lgd.Color = [1 1 1];
    catch
    end
end
