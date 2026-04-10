# -*- coding: utf-8 -*-
"""
data_analysis.py — B 题原始数据可视化（论文「数据处理与分析」用图）

学术期刊级样式：whitegrid、despine、Times New Roman 刻度、中文标题防乱码。
"""

import os
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
import seaborn as sns
from scipy.stats import gaussian_kde

# =========================
# 路径配置
# =========================
TS_PATH = r"D:\数模数维杯比赛\2026年第十九届认证杯数学中国数学建模网络挑战赛第一阶段赛题\B_data\timeseries_15min.csv"
EV_PATH = r"D:\数模数维杯比赛\2026年第十九届认证杯数学中国数学建模网络挑战赛第一阶段赛题\B_data\ev_sessions.csv"
OUT_DIR = r"D:\数模数维杯比赛\产物\数据分析图表"

os.makedirs(OUT_DIR, exist_ok=True)

# =========================
# 全局 rc：分辨率与数学字体
# =========================
plt.rcParams["figure.dpi"] = 120
plt.rcParams["savefig.dpi"] = 300
plt.rcParams["axes.unicode_minus"] = False
plt.rcParams["mathtext.fontset"] = "stix"  # 接近 TNR 的公式数字

sns.set_theme(style="whitegrid")
# 避免 seaborn 把中文挤成 Arial：中文用 SimHei，刻度单独设为 Times New Roman
plt.rcParams["font.sans-serif"] = ["SimHei", "Microsoft YaHei", "SimSun", "DejaVu Sans"]
plt.rcParams["font.family"] = "sans-serif"

FS_TITLE = 16
FS_LABEL = 14
FS_TICK_LEGEND = 12


def apply_academic_axes(ax):
    """去上右边框 + 浅灰虚线网格"""
    sns.despine(ax=ax, top=True, right=True, offset=False, trim=False)
    ax.grid(True, linestyle="--", alpha=0.5, color="0.75")
    ax.set_axisbelow(True)


def set_cn_title_labels(ax, title, xlabel, ylabel):
    """标题与轴标签：中文 SimHei"""
    ax.set_title(title, fontfamily="SimHei", fontsize=FS_TITLE, pad=12)
    ax.set_xlabel(xlabel, fontfamily="SimHei", fontsize=FS_LABEL)
    ax.set_ylabel(ylabel, fontfamily="SimHei", fontsize=FS_LABEL)


def set_ticks_times_new_roman(ax, fontsize=FS_TICK_LEGEND):
    """刻度数字：Times New Roman"""
    ax.tick_params(axis="both", which="major", labelsize=fontsize)
    for lbl in ax.get_xticklabels() + ax.get_yticklabels():
        lbl.set_fontfamily("Times New Roman")


def format_time_axis(ax, rotation=30):
    """X 轴时间：月-日 时:分，倾斜"""
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%m-%d %H:%M"))
    ax.xaxis.set_major_locator(mdates.AutoDateLocator(minticks=6, maxticks=14))
    plt.setp(ax.get_xticklabels(), rotation=rotation, ha="right")


def style_legend(ax, loc="upper right", ncol=1):
    """图例：12pt，浅灰细边框，置于图内"""
    leg = ax.legend(
        loc=loc,
        ncol=ncol,
        frameon=True,
        fancybox=False,
        fontsize=FS_TICK_LEGEND,
        framealpha=1.0,
        edgecolor="0.75",
        facecolor="white",
    )
    if leg is not None:
        for t in leg.get_texts():
            t.set_fontfamily("SimHei")
            t.set_fontsize(FS_TICK_LEGEND)
        leg.get_frame().set_linewidth(0.8)


# =========================
# 读入数据
# =========================
df_ts = pd.read_csv(TS_PATH)
df_ev = pd.read_csv(EV_PATH)

df_ts["timestamp"] = pd.to_datetime(df_ts["timestamp"])

df_ev["arrival_time"] = pd.to_datetime(df_ev["arrival_time"])
df_ev["departure_time"] = pd.to_datetime(df_ev["departure_time"])
df_ev["arrival_hour"] = (
    df_ev["arrival_time"].dt.hour
    + df_ev["arrival_time"].dt.minute / 60.0
    + df_ev["arrival_time"].dt.second / 3600.0
)
df_ev["departure_hour"] = (
    df_ev["departure_time"].dt.hour
    + df_ev["departure_time"].dt.minute / 60.0
    + df_ev["departure_time"].dt.second / 3600.0
)

ts = df_ts["timestamp"]
pv = df_ts["pv_available_kw"].values.astype(float)
load = df_ts["total_native_load_kw"].values.astype(float)
price_buy = df_ts["grid_buy_price_cny_per_kwh"].values.astype(float)
price_sell = df_ts["grid_sell_price_cny_per_kwh"].values.astype(float)

# =========================
# 图1：光伏与负荷（填充 + 粗线）
# =========================
COLOR_PV = "#FF9F1C"
COLOR_LOAD = "#2EC4B6"

fig1, ax1 = plt.subplots(figsize=(14, 5.2))
ax1.fill_between(ts, 0, pv, color=COLOR_PV, alpha=0.2, linewidth=0, step=None)
ax1.plot(ts, pv, color=COLOR_PV, linewidth=2, label="光伏可用功率 (pv_available_kw)", zorder=3)
ax1.plot(ts, load, color=COLOR_LOAD, linewidth=2, label="建筑基础负荷 (total_native_load_kw)", zorder=4)

set_cn_title_labels(ax1, "图1  7 天光伏与基础负荷功率对比", "时间（7 天）", "功率 (kW)")
format_time_axis(ax1, rotation=30)
apply_academic_axes(ax1)
set_ticks_times_new_roman(ax1)
style_legend(ax1, loc="upper right")

fig1.tight_layout()
fig1.savefig(os.path.join(OUT_DIR, "fig1_pv_vs_native_load.png"), bbox_inches="tight", facecolor="white")
plt.close(fig1)

# =========================
# 图2：电价阶梯 + 购电价浅红填充
# =========================
COLOR_BUY = "#E71D36"
COLOR_SELL = "#2CA02C"

fig2, ax2 = plt.subplots(figsize=(14, 5.2))
ax2.fill_between(
    ts,
    0,
    price_buy,
    step="post",
    alpha=0.1,
    color=COLOR_BUY,
    linewidth=0,
    zorder=1,
)
ax2.step(
    ts,
    price_buy,
    where="post",
    color=COLOR_BUY,
    linewidth=2,
    label="购电电价 (grid_buy_price_cny_per_kwh)",
    zorder=3,
)
ax2.step(
    ts,
    price_sell,
    where="post",
    color=COLOR_SELL,
    linewidth=2,
    label="售电电价 (grid_sell_price_cny_per_kwh)",
    zorder=3,
)

set_cn_title_labels(ax2, "图2  7 天分时购/售电价（阶梯图）", "时间（7 天）", "电价 (CNY/kWh)")
format_time_axis(ax2, rotation=30)
apply_academic_axes(ax2)
set_ticks_times_new_roman(ax2)
style_legend(ax2, loc="upper right")

fig2.tight_layout()
fig2.savefig(os.path.join(OUT_DIR, "fig2_grid_price_step.png"), bbox_inches="tight", facecolor="white")
plt.close(fig2)

# =========================
# 图3：莫兰迪色直方图 + KDE（密度与直方图统一为 density）
# =========================
MORANDI_BLUE = "#8FA8C8"
MORANDI_PINK = "#D4A5A5"

fig3, ax3 = plt.subplots(figsize=(11, 5.2))
bins = np.linspace(0, 24, 25)

ax3.hist(
    df_ev["arrival_hour"],
    bins=bins,
    density=True,
    color=MORANDI_BLUE,
    alpha=0.6,
    edgecolor="white",
    linewidth=0.8,
    label="到达时间分布",
)
ax3.hist(
    df_ev["departure_hour"],
    bins=bins,
    density=True,
    color=MORANDI_PINK,
    alpha=0.6,
    edgecolor="white",
    linewidth=0.8,
    label="离开时间分布",
)

# 平滑 KDE（与直方图同为 probability density，可同轴叠加）
xs = np.linspace(0.01, 23.99, 400)
try:
    kde_a = gaussian_kde(df_ev["arrival_hour"].values, bw_method="scott")
    kde_d = gaussian_kde(df_ev["departure_hour"].values, bw_method="scott")
    ax3.plot(xs, kde_a(xs), color=MORANDI_BLUE, linewidth=2.2, linestyle="-", label="到达 KDE", zorder=5)
    ax3.plot(xs, kde_d(xs), color=MORANDI_PINK, linewidth=2.2, linestyle="-", label="离开 KDE", zorder=5)
except np.linalg.LinAlgError:
    pass

set_cn_title_labels(
    ax3,
    "图3  电动汽车到达与离开时间分布（直方图 + KDE）",
    "时刻（小时，日内 0–24）",
    "概率密度",
)
ax3.set_xlim(0, 24)
ax3.set_xticks(np.arange(0, 25, 2))
apply_academic_axes(ax3)
set_ticks_times_new_roman(ax3)
style_legend(ax3, loc="upper right", ncol=2)

fig3.tight_layout()
fig3.savefig(os.path.join(OUT_DIR, "fig3_ev_arrival_departure_hist.png"), bbox_inches="tight", facecolor="white")
plt.close(fig3)

print("已生成 3 张图（300 dpi PNG，学术样式）：")
for name in (
    "fig1_pv_vs_native_load.png",
    "fig2_grid_price_step.png",
    "fig3_ev_arrival_departure_hist.png",
):
    print(" ", os.path.join(OUT_DIR, name))
