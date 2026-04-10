# -*- coding: utf-8 -*-
"""
data_analysis.py — B 题原始数据可视化（论文「数据处理与分析」用图）

读取 timeseries_15min.csv 与 ev_sessions.csv，输出 3 张 300 dpi PNG 至指定目录。
"""

import os
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
import numpy as np

# =========================
# 路径配置
# =========================
TS_PATH = r"D:\数模数维杯比赛\2026年第十九届认证杯数学中国数学建模网络挑战赛第一阶段赛题\B_data\timeseries_15min.csv"
EV_PATH = r"D:\数模数维杯比赛\2026年第十九届认证杯数学中国数学建模网络挑战赛第一阶段赛题\B_data\ev_sessions.csv"
OUT_DIR = r"D:\数模数维杯比赛\产物\数据分析图表"

os.makedirs(OUT_DIR, exist_ok=True)

# =========================
# 中文字体与绘图风格
# =========================
plt.rcParams["font.family"] = "sans-serif"
plt.rcParams["font.sans-serif"] = ["SimHei", "Microsoft YaHei", "SimSun", "DejaVu Sans"]
plt.rcParams["axes.unicode_minus"] = False
plt.rcParams["figure.dpi"] = 120
plt.rcParams["savefig.dpi"] = 300
plt.rcParams["axes.titlesize"] = 14
plt.rcParams["axes.labelsize"] = 12
plt.rcParams["legend.fontsize"] = 10

# 仅用 seaborn 网格风格，勿覆盖为 Arial，否则中文会缺字
sns.set_theme(style="whitegrid")
sns.set_palette("deep")
# set_theme 可能改写默认字体，再次锁定中文字体
plt.rcParams["font.sans-serif"] = ["SimHei", "Microsoft YaHei", "SimSun", "DejaVu Sans"]
plt.rcParams["font.family"] = "sans-serif"


def set_cn_text(ax):
    """标题与坐标轴标签强制使用黑体，避免被主题改成西文字体。"""
    ax.title.set_fontfamily("SimHei")
    ax.xaxis.label.set_fontfamily("SimHei")
    ax.yaxis.label.set_fontfamily("SimHei")
    leg = ax.get_legend()
    if leg is not None:
        for t in leg.get_texts():
            t.set_fontfamily("SimHei")

# =========================
# 读入数据
# =========================
df_ts = pd.read_csv(TS_PATH)
df_ev = pd.read_csv(EV_PATH)

df_ts["timestamp"] = pd.to_datetime(df_ts["timestamp"])

# EV 到达/离开时刻 → 日内小时（0–24，含分秒为小数，便于直方图更平滑）
df_ev["arrival_time"] = pd.to_datetime(df_ev["arrival_time"])
df_ev["departure_time"] = pd.to_datetime(df_ev["departure_time"])
df_ev["arrival_hour"] = df_ev["arrival_time"].dt.hour + df_ev["arrival_time"].dt.minute / 60.0 + df_ev["arrival_time"].dt.second / 3600.0
df_ev["departure_hour"] = df_ev["departure_time"].dt.hour + df_ev["departure_time"].dt.minute / 60.0 + df_ev["departure_time"].dt.second / 3600.0

# =========================
# 图1：7 天光伏与基础负荷对比
# =========================
fig1, ax1 = plt.subplots(figsize=(14, 5))
ax1.plot(
    df_ts["timestamp"],
    df_ts["pv_available_kw"],
    color="#e67e22",
    linewidth=1.2,
    label="光伏可用功率 (pv_available_kw)",
    alpha=0.95,
)
ax1.plot(
    df_ts["timestamp"],
    df_ts["total_native_load_kw"],
    color="#2980b9",
    linewidth=1.2,
    label="建筑基础负荷 (total_native_load_kw)",
    alpha=0.95,
)
ax1.set_xlabel("时间（7 天）")
ax1.set_ylabel("功率 (kW)")
ax1.set_title("图1  7 天光伏与基础负荷功率对比")
ax1.legend(loc="upper right", frameon=True)
ax1.grid(True, alpha=0.35)
plt.xticks(rotation=20)
set_cn_text(ax1)
fig1.tight_layout()
fig1.savefig(os.path.join(OUT_DIR, "fig1_pv_vs_native_load.png"), bbox_inches="tight")
plt.close(fig1)

# =========================
# 图2：分时电价阶梯图
# =========================
fig2, ax2 = plt.subplots(figsize=(14, 5))
t = df_ts["timestamp"].values
ax2.step(
    t,
    df_ts["grid_buy_price_cny_per_kwh"].values,
    where="post",
    color="#c0392b",
    linewidth=1.5,
    label="购电电价 (grid_buy_price_cny_per_kwh)",
)
ax2.step(
    t,
    df_ts["grid_sell_price_cny_per_kwh"].values,
    where="post",
    color="#27ae60",
    linewidth=1.5,
    label="售电电价 (grid_sell_price_cny_per_kwh)",
)
ax2.set_xlabel("时间（7 天）")
ax2.set_ylabel("电价 (CNY/kWh)")
ax2.set_title("图2  7 天分时购/售电价（阶梯图）")
ax2.legend(loc="upper right", frameon=True)
ax2.grid(True, alpha=0.35)
plt.xticks(rotation=20)
set_cn_text(ax2)
fig2.tight_layout()
fig2.savefig(os.path.join(OUT_DIR, "fig2_grid_price_step.png"), bbox_inches="tight")
plt.close(fig2)

# =========================
# 图3：EV 到达/离开时刻分布（日内小时）
# =========================
fig3, ax3 = plt.subplots(figsize=(10, 5))
bins = np.linspace(0, 24, 25)  # 每小时一档，覆盖 0–24 h
ax3.hist(
    df_ev["arrival_hour"],
    bins=bins,
    color="#3498db",
    alpha=0.55,
    edgecolor="white",
    linewidth=0.6,
    label="到达时间分布",
)
ax3.hist(
    df_ev["departure_hour"],
    bins=bins,
    color="#9b59b6",
    alpha=0.45,
    edgecolor="white",
    linewidth=0.6,
    label="离开时间分布",
)
ax3.set_xlabel("时刻（小时，日内 0–24）")
ax3.set_ylabel("频数（会话数）")
ax3.set_title("图3  电动汽车到达与离开时间分布直方图")
ax3.legend(loc="upper right", frameon=True)
ax3.set_xlim(0, 24)
ax3.set_xticks(np.arange(0, 25, 2))
ax3.grid(True, axis="y", alpha=0.35)
set_cn_text(ax3)
fig3.tight_layout()
fig3.savefig(os.path.join(OUT_DIR, "fig3_ev_arrival_departure_hist.png"), bbox_inches="tight")
plt.close(fig3)

print("已生成 3 张图（300 dpi PNG）：")
for name in (
    "fig1_pv_vs_native_load.png",
    "fig2_grid_price_step.png",
    "fig3_ev_arrival_departure_hist.png",
):
    print(" ", os.path.join(OUT_DIR, name))
