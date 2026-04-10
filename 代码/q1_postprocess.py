import os
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt


# ==========================================
# 0. 路径与绘图风格设置
# ==========================================
SCRIPT_DIR = os.path.dirname(__file__)
SOLVER_OUTPUT_DIR = os.path.join(SCRIPT_DIR, "outputs")
PROJECT_ROOT_DIR = os.path.dirname(SCRIPT_DIR)

# 按 .cursorrules 强制规范：产物/[任务]_postprocess/data|figures|analysis
EXPORT_ROOT_DIR = os.path.join(PROJECT_ROOT_DIR, "产物", "q1_postprocess")
DATA_DIR_OUT = os.path.join(EXPORT_ROOT_DIR, "data")
FIG_DIR = os.path.join(EXPORT_ROOT_DIR, "figures")
ANALYSIS_DIR = os.path.join(EXPORT_ROOT_DIR, "analysis")
os.makedirs(DATA_DIR_OUT, exist_ok=True)
os.makedirs(FIG_DIR, exist_ok=True)
os.makedirs(ANALYSIS_DIR, exist_ok=True)

DATA_DIR = "D:/数模数维杯比赛/2026年第十九届认证杯数学中国数学建模网络挑战赛第一阶段赛题/B_data/"
DT_HOUR = 0.25
EV_EFF_CH = 0.95


def setup_matplotlib_chinese():
    """设置中文字体与论文风格参数，尽量避免中文乱码。"""
    plt.rcParams["font.sans-serif"] = [
        "Microsoft YaHei",
        "SimHei",
        "Noto Sans CJK SC",
        "Arial Unicode MS",
        "DejaVu Sans",
    ]
    plt.rcParams["axes.unicode_minus"] = False

    # 论文常用风格：清晰、低饱和、留白合理
    plt.rcParams["figure.dpi"] = 120
    plt.rcParams["savefig.dpi"] = 300
    plt.rcParams["font.size"] = 11
    plt.rcParams["axes.labelsize"] = 12
    plt.rcParams["axes.titlesize"] = 13
    plt.rcParams["legend.fontsize"] = 10
    plt.rcParams["xtick.labelsize"] = 10
    plt.rcParams["ytick.labelsize"] = 10
    plt.rcParams["axes.grid"] = True
    plt.rcParams["grid.alpha"] = 0.25
    plt.rcParams["grid.linestyle"] = "--"
    plt.rcParams["axes.spines.top"] = False
    plt.rcParams["axes.spines.right"] = False


def read_inputs():
    dispatch_path = os.path.join(SOLVER_OUTPUT_DIR, "q1_dispatch_result.csv")
    ev_short_path = os.path.join(SOLVER_OUTPUT_DIR, "q1_ev_shortage.csv")
    ts_path = os.path.join(DATA_DIR, "timeseries_15min.csv")
    ev_path = os.path.join(DATA_DIR, "ev_sessions.csv")

    for p in [dispatch_path, ev_short_path, ts_path, ev_path]:
        if not os.path.exists(p):
            raise FileNotFoundError(f"缺少必要文件: {p}")

    df_dispatch = pd.read_csv(dispatch_path)
    df_short = pd.read_csv(ev_short_path)
    df_ts = pd.read_csv(ts_path)
    df_ev = pd.read_csv(ev_path)

    df_dispatch["timestamp"] = pd.to_datetime(df_dispatch["timestamp"])
    df_ts["timestamp"] = pd.to_datetime(df_ts["timestamp"])
    return df_dispatch, df_short, df_ts, df_ev


def plot_figures(df_dispatch: pd.DataFrame, df_ts: pd.DataFrame):
    t = df_dispatch["timestamp"]

    # 图1：系统功率流时间序列
    fig, ax = plt.subplots(figsize=(12, 4.6))
    ax.plot(t, df_dispatch["P_buy_kw"], label="电网购电", color="#1f77b4", linewidth=1.6)
    ax.plot(t, df_dispatch["P_sell_kw"], label="电网售电", color="#2ca02c", linewidth=1.4)
    ax.plot(t, df_dispatch["P_pv_use_kw"], label="光伏消纳", color="#ff7f0e", linewidth=1.6)
    ax.plot(t, df_dispatch["P_ess_dis_kw"] - df_dispatch["P_ess_ch_kw"], label="储能净出力(放电-充电)", color="#d62728", linewidth=1.4)
    ax.plot(t, df_dispatch["EV_total_dis_kw"] - df_dispatch["EV_total_ch_kw"], label="EV净出力(放电-充电)", color="#9467bd", linewidth=1.3)
    ax.set_title("图1 系统功率流时序图")
    ax.set_xlabel("时间")
    ax.set_ylabel("功率 (kW)")
    ax.legend(loc="upper right", ncol=3, frameon=False)
    fig.tight_layout()
    fig.savefig(os.path.join(FIG_DIR, "fig1_power_flow_timeseries.png"), bbox_inches="tight")
    plt.close(fig)

    # 图2：负荷分解与供需平衡（堆叠面积 + 折线）
    fig, ax = plt.subplots(figsize=(12, 4.8))
    native_load = df_ts["total_native_load_kw"].values
    ev_net_charge = df_dispatch["EV_total_ch_kw"].values - df_dispatch["EV_total_dis_kw"].values
    ess_net_charge = df_dispatch["P_ess_ch_kw"].values - df_dispatch["P_ess_dis_kw"].values
    total_demand = native_load + ev_net_charge + ess_net_charge + df_dispatch["P_sell_kw"].values
    total_supply = df_dispatch["P_pv_use_kw"].values + df_dispatch["P_buy_kw"].values

    ax.stackplot(
        t,
        native_load,
        np.maximum(ev_net_charge, 0),
        np.maximum(ess_net_charge, 0),
        labels=["基础负荷", "EV净充电负荷", "储能净充电负荷"],
        colors=["#8da0cb", "#66c2a5", "#fc8d62"],
        alpha=0.75,
    )
    ax.plot(t, total_supply, label="供给侧总功率(光伏+购电)", color="#1b9e77", linewidth=2.0)
    ax.plot(t, total_demand, label="需求侧总功率(含售电)", color="#e7298a", linewidth=1.8, linestyle="--")
    ax.set_title("图2 供需平衡与负荷分解")
    ax.set_xlabel("时间")
    ax.set_ylabel("功率 (kW)")
    ax.legend(loc="upper right", ncol=2, frameon=False)
    fig.tight_layout()
    fig.savefig(os.path.join(FIG_DIR, "fig2_supply_demand_balance.png"), bbox_inches="tight")
    plt.close(fig)

    # 图3：储能状态与充放电行为（双轴）
    fig, ax1 = plt.subplots(figsize=(12, 4.8))
    ax1.plot(t, df_dispatch["E_ess_kwh"], label="储能电量 SOC(绝对值)", color="#1f78b4", linewidth=2.0)
    ax1.set_ylabel("储能电量 (kWh)", color="#1f78b4")
    ax1.tick_params(axis="y", labelcolor="#1f78b4")
    ax1.set_xlabel("时间")
    ax1.set_title("图3 储能电量与充放电功率")

    ax2 = ax1.twinx()
    ax2.bar(t, df_dispatch["P_ess_ch_kw"], width=0.01, alpha=0.35, color="#ff7f00", label="储能充电功率")
    ax2.bar(t, -df_dispatch["P_ess_dis_kw"], width=0.01, alpha=0.35, color="#e31a1c", label="储能放电功率(负值显示)")
    ax2.set_ylabel("储能功率 (kW)", color="#e31a1c")
    ax2.tick_params(axis="y", labelcolor="#e31a1c")

    h1, l1 = ax1.get_legend_handles_labels()
    h2, l2 = ax2.get_legend_handles_labels()
    ax1.legend(h1 + h2, l1 + l2, loc="upper right", frameon=False)
    fig.tight_layout()
    fig.savefig(os.path.join(FIG_DIR, "fig3_ess_soc_and_power.png"), bbox_inches="tight")
    plt.close(fig)

    # 图4：电价-购电关联散点图（带线性拟合）
    fig, ax = plt.subplots(figsize=(7.2, 5.4))
    x = df_ts["grid_buy_price_cny_per_kwh"].values
    y = df_dispatch["P_buy_kw"].values
    ax.scatter(x, y, s=20, alpha=0.55, color="#377eb8", edgecolors="none", label="15分钟时段样本")
    coef = np.polyfit(x, y, 1)
    x_line = np.linspace(x.min(), x.max(), 120)
    y_line = coef[0] * x_line + coef[1]
    corr = np.corrcoef(x, y)[0, 1]
    ax.plot(x_line, y_line, color="#e41a1c", linewidth=2.0, label=f"线性拟合: y={coef[0]:.2f}x+{coef[1]:.2f}")
    ax.set_title(f"图4 购电功率与购电电价关系 (Pearson r={corr:.3f})")
    ax.set_xlabel("购电电价 (CNY/kWh)")
    ax.set_ylabel("购电功率 (kW)")
    ax.legend(loc="upper left", frameon=False)
    fig.tight_layout()
    fig.savefig(os.path.join(FIG_DIR, "fig4_buy_power_vs_price.png"), bbox_inches="tight")
    plt.close(fig)


def build_ev_feasibility_table(df_short: pd.DataFrame, df_ts: pd.DataFrame, df_ev: pd.DataFrame):
    """
    构建 EV 不可满足性证明表：
    - 先按理论充电上限判断是否物理不可满足
    - 再结合优化结果 shortage 给出实际缺口
    """
    ts_to_idx = {str(t): i for i, t in enumerate(df_ts["timestamp"])}

    rows = []
    for r in df_ev.itertuples(index=False):
        sid = str(r.session_id)
        arr = str(r.arrival_time)
        dep = str(r.departure_time)
        cap = float(r.battery_capacity_kwh)
        e_init = max(0.0, min(float(r.initial_energy_kwh), cap))
        e_target = max(0.0, min(float(r.required_energy_at_departure_kwh), cap))
        pmax = float(r.max_charge_power_kw)

        reason_list = []
        if arr not in ts_to_idx:
            reason_list.append("到站时刻不在时序索引")
        if dep not in ts_to_idx:
            reason_list.append("离站时刻不在时序索引")

        if arr in ts_to_idx and dep in ts_to_idx:
            t_start, t_end = ts_to_idx[arr], ts_to_idx[dep]
        else:
            t_start, t_end = np.nan, np.nan

        if pd.notna(t_start) and pd.notna(t_end):
            duration_steps = int(t_end - t_start)
            duration_hour = duration_steps * DT_HOUR
            if duration_steps <= 0:
                reason_list.append("停放时长非正")
        else:
            duration_steps = np.nan
            duration_hour = np.nan

        required_gain = max(0.0, e_target - e_init)
        if pd.notna(duration_hour):
            max_chargeable = duration_hour * pmax * EV_EFF_CH
            theoretical_gap = required_gain - max_chargeable
        else:
            max_chargeable = np.nan
            theoretical_gap = np.nan

        if pd.notna(theoretical_gap) and theoretical_gap > 1e-8:
            reason_list.append("停放时长与充电功率上限导致理论不可达")

        if not reason_list:
            reason = "可满足或仅受系统调度影响"
        else:
            reason = "；".join(reason_list)

        rows.append({
            "session_id": sid,
            "arrival_time": arr,
            "departure_time": dep,
            "duration_steps_15min": duration_steps,
            "duration_hour": duration_hour,
            "battery_capacity_kwh": cap,
            "e_init_kwh_clipped": e_init,
            "e_target_kwh_clipped": e_target,
            "required_energy_gain_kwh": required_gain,
            "max_charge_power_kw": pmax,
            "theoretical_max_chargeable_kwh": max_chargeable,
            "theoretical_gap_kwh": theoretical_gap,
            "v2b_allowed": int(r.v2b_allowed),
            "infeasible_reason": reason,
        })

    df_proof = pd.DataFrame(rows)

    # 合并优化求解后的实际缺口
    df_m = df_short[["session_id", "shortage_kwh"]].copy()
    df_proof = df_proof.merge(df_m, on="session_id", how="left")
    df_proof["shortage_kwh"] = df_proof["shortage_kwh"].fillna(0.0)

    df_proof["is_theoretically_infeasible"] = (df_proof["theoretical_gap_kwh"] > 1e-8).astype(int)
    df_proof["is_optimization_shortage"] = (df_proof["shortage_kwh"] > 1e-8).astype(int)
    df_proof["proof_category"] = np.select(
        [
            (df_proof["is_theoretically_infeasible"] == 1),
            (df_proof["is_theoretically_infeasible"] == 0) & (df_proof["is_optimization_shortage"] == 1),
        ],
        [
            "A-物理不可满足(时长/功率限制)",
            "B-理论可满足但调度后仍有缺口",
        ],
        default="C-满足或无缺口",
    )

    # 论文展示更友好的排序：先列出有问题会话
    df_proof = df_proof.sort_values(
        by=["is_optimization_shortage", "is_theoretically_infeasible", "theoretical_gap_kwh", "shortage_kwh"],
        ascending=[False, False, False, False],
    ).reset_index(drop=True)

    out_all = os.path.join(ANALYSIS_DIR, "q1_ev_feasibility_proof.csv")
    df_proof.to_csv(out_all, index=False, encoding="utf-8-sig")

    # 另导出“有问题会话”子表，便于论文直接贴
    df_issue = df_proof[(df_proof["is_theoretically_infeasible"] == 1) | (df_proof["is_optimization_shortage"] == 1)].copy()
    out_issue = os.path.join(ANALYSIS_DIR, "q1_ev_feasibility_issue_only.csv")
    df_issue.to_csv(out_issue, index=False, encoding="utf-8-sig")

    # 同步保存求解阶段的两个关键表到“表格”分类目录，便于集中管理
    out_dispatch_copy = os.path.join(DATA_DIR_OUT, "q1_dispatch_result.csv")
    out_shortage_copy = os.path.join(DATA_DIR_OUT, "q1_ev_shortage.csv")
    df_dispatch_copy = pd.read_csv(os.path.join(SOLVER_OUTPUT_DIR, "q1_dispatch_result.csv"))
    df_short_copy = pd.read_csv(os.path.join(SOLVER_OUTPUT_DIR, "q1_ev_shortage.csv"))
    df_dispatch_copy.to_csv(out_dispatch_copy, index=False, encoding="utf-8-sig")
    df_short_copy.to_csv(out_shortage_copy, index=False, encoding="utf-8-sig")
    return out_all, out_issue, len(df_issue)


def build_artifact_catalog():
    """
    生成成果清单：
    - 图片清单表（含来源数据、来源脚本）
    - 表格清单表（含来源数据、来源脚本）
    同时导出 CSV 与 Excel（两张 sheet），便于论文整理。
    """
    image_rows = [
        {
            "编号": "Fig1",
            "名称": "系统功率流时序图",
            "文件路径": os.path.join(FIG_DIR, "fig1_power_flow_timeseries.png"),
            "来源数据": "q1_dispatch_result.csv + timeseries_15min.csv",
            "来源脚本": "q1_postprocess.py::plot_figures",
            "说明": "展示购售电、光伏、储能和EV净出力随时间变化",
        },
        {
            "编号": "Fig2",
            "名称": "供需平衡与负荷分解",
            "文件路径": os.path.join(FIG_DIR, "fig2_supply_demand_balance.png"),
            "来源数据": "q1_dispatch_result.csv + timeseries_15min.csv",
            "来源脚本": "q1_postprocess.py::plot_figures",
            "说明": "展示基础负荷/EV/储能负荷分解与供需对比",
        },
        {
            "编号": "Fig3",
            "名称": "储能电量与充放电功率",
            "文件路径": os.path.join(FIG_DIR, "fig3_ess_soc_and_power.png"),
            "来源数据": "q1_dispatch_result.csv",
            "来源脚本": "q1_postprocess.py::plot_figures",
            "说明": "双轴展示SOC与充放电功率",
        },
        {
            "编号": "Fig4",
            "名称": "购电功率与购电电价关系",
            "文件路径": os.path.join(FIG_DIR, "fig4_buy_power_vs_price.png"),
            "来源数据": "q1_dispatch_result.csv + timeseries_15min.csv",
            "来源脚本": "q1_postprocess.py::plot_figures",
            "说明": "散点+线性拟合并标注相关系数",
        },
    ]

    table_rows = [
        {
            "编号": "Tab1",
            "名称": "调度结果明细表",
            "文件路径": os.path.join(DATA_DIR_OUT, "q1_dispatch_result.csv"),
            "来源数据": "timeseries_15min.csv + ev_sessions.csv + asset_parameters.csv",
            "来源脚本": "q1_solver.py",
            "说明": "15分钟粒度的购售电、储能、EV聚合功率及储能电量",
        },
        {
            "编号": "Tab2",
            "名称": "EV缺口结果表",
            "文件路径": os.path.join(DATA_DIR_OUT, "q1_ev_shortage.csv"),
            "来源数据": "q1_solver.py 优化求解结果",
            "来源脚本": "q1_solver.py",
            "说明": "每个EV会话的最终未满足电量缺口",
        },
        {
            "编号": "Tab3",
            "名称": "EV可满足性证明表(全量)",
            "文件路径": os.path.join(ANALYSIS_DIR, "q1_ev_feasibility_proof.csv"),
            "来源数据": "ev_sessions.csv + timeseries_15min.csv + q1_ev_shortage.csv",
            "来源脚本": "q1_postprocess.py::build_ev_feasibility_table",
            "说明": "理论可达性、实际缺口、原因分类的完整证明表",
        },
        {
            "编号": "Tab4",
            "名称": "EV问题会话证明子表",
            "文件路径": os.path.join(ANALYSIS_DIR, "q1_ev_feasibility_issue_only.csv"),
            "来源数据": "q1_ev_feasibility_proof.csv(筛选)",
            "来源脚本": "q1_postprocess.py::build_ev_feasibility_table",
            "说明": "仅保留有缺口或理论不可达会话，便于论文直接引用",
        },
    ]

    df_img = pd.DataFrame(image_rows)
    df_tab = pd.DataFrame(table_rows)

    out_img_csv = os.path.join(ANALYSIS_DIR, "q1_figure_catalog.csv")
    out_tab_csv = os.path.join(ANALYSIS_DIR, "q1_table_catalog.csv")
    out_xlsx = os.path.join(ANALYSIS_DIR, "q1_artifact_catalog.xlsx")

    df_img.to_csv(out_img_csv, index=False, encoding="utf-8-sig")
    df_tab.to_csv(out_tab_csv, index=False, encoding="utf-8-sig")
    with pd.ExcelWriter(out_xlsx) as writer:
        df_img.to_excel(writer, index=False, sheet_name="图片清单")
        df_tab.to_excel(writer, index=False, sheet_name="表格清单")

    return out_img_csv, out_tab_csv, out_xlsx


def main():
    setup_matplotlib_chinese()
    df_dispatch, df_short, df_ts, df_ev = read_inputs()
    plot_figures(df_dispatch, df_ts)
    out_all, out_issue, n_issue = build_ev_feasibility_table(df_short, df_ts, df_ev)
    out_img_csv, out_tab_csv, out_xlsx = build_artifact_catalog()

    print("图片已输出至:", FIG_DIR)
    print("数据表已输出至:", DATA_DIR_OUT)
    print("分析表已输出至:", ANALYSIS_DIR)
    print("EV 可满足性证明表:", out_all)
    print("EV 问题会话子表:", out_issue)
    print(f"问题会话数量: {n_issue}")
    print("图片清单表:", out_img_csv)
    print("表格清单表:", out_tab_csv)
    print("图表总清单(Excel):", out_xlsx)


if __name__ == "__main__":
    main()
