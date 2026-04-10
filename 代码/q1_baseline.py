# -*- coding: utf-8 -*-
"""
q1_baseline.py — B题第一问「非协同基准模型（Baseline）」逐时段仿真

规则概要：
1. EV：在园且未达目标电量则恒以最大充电功率充电（无序充电），不参与 V2B。
2. 固定储能：每日 0:00–6:00 恒以最大功率充电（受 SOC 上限约束）；14:00–17:00 恒以最大功率放电（受 SOC 下限约束）；其余时段待机。
3. 功率平衡：建筑负荷不调节；先确定 ESS/EV 功率，再用「光伏 + 储能放电 + 购电 = 负荷 + 储能充电 + EV 充电 + 售电」分解购售电与弃光。

输出：与 q1_solver.py 主结果列对齐，并增加 P_curtail_kw 便于对比分析。
"""

import os
import pandas as pd
import numpy as np

# ==========================================
# 1. 读取数据（与 q1_solver.py 一致）
# ==========================================
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
data_dir = "D:/数模数维杯比赛/2026年第十九届认证杯数学中国数学建模网络挑战赛第一阶段赛题/B_data/"

required_files = ["timeseries_15min.csv", "ev_sessions.csv", "asset_parameters.csv"]
for f in required_files:
    fpath = os.path.join(data_dir, f)
    if not os.path.exists(fpath):
        raise FileNotFoundError(f"缺少数据文件: {fpath}")

print("正在读取数据...")
df_ts = pd.read_csv(os.path.join(data_dir, "timeseries_15min.csv"))
df_ev = pd.read_csv(os.path.join(data_dir, "ev_sessions.csv"))
df_assets = pd.read_csv(os.path.join(data_dir, "asset_parameters.csv"), index_col="parameter")

T = len(df_ts)
dt = 0.25  # 15 min = 0.25 h

P_pv_max = df_ts["pv_available_kw"].values.astype(float)
P_load_native = df_ts["total_native_load_kw"].values.astype(float)
price_buy = df_ts["grid_buy_price_cny_per_kwh"].values.astype(float)
price_sell = df_ts["grid_sell_price_cny_per_kwh"].values.astype(float)
grid_import_limit = df_ts["grid_import_limit_kw"].values.astype(float)
grid_export_limit = df_ts["grid_export_limit_kw"].values.astype(float)

ESS_INIT = float(df_assets.loc["stationary_battery_initial_energy_kwh", "value"])
ESS_E_MIN = float(df_assets.loc["stationary_battery_min_energy_kwh", "value"])
ESS_E_MAX = float(df_assets.loc["stationary_battery_max_energy_kwh", "value"])
ESS_MAX_CH = float(df_assets.loc["stationary_battery_max_charge_power_kw", "value"])
ESS_MAX_DIS = float(df_assets.loc["stationary_battery_max_discharge_power_kw", "value"])
ESS_EFF_CH = float(df_assets.loc["stationary_battery_charge_efficiency", "value"])
ESS_EFF_DIS = float(df_assets.loc["stationary_battery_discharge_efficiency", "value"])

# EV 与优化模型一致的单程效率（充电侧）
EV_EFF_CH = 0.95

time_to_idx = {str(x): i for i, x in enumerate(df_ts["timestamp"])}

ev_list = []
for _, row in df_ev.iterrows():
    arr_time = str(row["arrival_time"])
    dep_time = str(row["departure_time"])
    if arr_time not in time_to_idx or dep_time not in time_to_idx:
        continue
    t_start = time_to_idx[arr_time]
    t_end = time_to_idx[dep_time]
    if t_end <= t_start:
        continue
    cap = float(row["battery_capacity_kwh"])
    e_init = max(0.0, min(float(row["initial_energy_kwh"]), cap))
    e_target = max(0.0, min(float(row["required_energy_at_departure_kwh"]), cap))
    ev_list.append({
        "id": row["session_id"],
        "t_start": t_start,
        "t_end": t_end,
        "cap": cap,
        "e_init": e_init,
        "e_target": e_target,
        "p_ch_max": float(row["max_charge_power_kw"]),
    })

print(f"成功解析 {len(ev_list)} 辆电动车的有效会话。")

# 时间戳解析为 datetime，用于判断日内时段
ts_dt = pd.to_datetime(df_ts["timestamp"])


def ess_window_charge(hour: float) -> bool:
    """每日 0:00–6:00 谷充（左闭右开）。"""
    return 0.0 <= hour < 6.0


def ess_window_discharge(hour: float) -> bool:
    """每日 14:00–17:00 峰放（左闭右开）。"""
    return 14.0 <= hour < 17.0


# ==========================================
# 2. 状态初始化
# ==========================================
# 每辆车当前电量：仅在会话窗口内有效；到站时刻设为 e_init
ev_e = {str(ev["id"]): 0.0 for ev in ev_list}
E_ess = float(ESS_INIT)

records = []
total_cost = 0.0
deficit_steps = 0  # 购电打满仍不足的时段数（诊断用）

# ==========================================
# 3. 主循环：逐时段仿真
# ==========================================
for t in range(T):
    hour = ts_dt.iloc[t].hour + ts_dt.iloc[t].minute / 60.0

    # ----- 3.1 固定储能：定时充放 -----
    P_ess_ch = 0.0
    P_ess_dis = 0.0
    if ess_window_charge(hour):
        # 距离上限还能充入的等效功率上限（AC 侧充电功率）
        room_kwh = ESS_E_MAX - E_ess
        if room_kwh > 1e-9:
            p_cap = room_kwh / (ESS_EFF_CH * dt)
            P_ess_ch = min(ESS_MAX_CH, max(0.0, p_cap))
    elif ess_window_discharge(hour):
        room_dis_kwh = E_ess - ESS_E_MIN
        if room_dis_kwh > 1e-9:
            # dE = -(P_dis/ESS_EFF_DIS)*dt  =>  P_dis_max = room_dis_kwh*ESS_EFF_DIS/dt
            p_cap = room_dis_kwh * ESS_EFF_DIS / dt
            P_ess_dis = min(ESS_MAX_DIS, max(0.0, p_cap))

    # ----- 3.2 EV：无序充电（满功率直至目标，无 V2B）-----
    P_ev_by_id = {}
    ev_total_ch = 0.0
    for ev in ev_list:
        vid = str(ev["id"])
        if not (ev["t_start"] <= t < ev["t_end"]):
            P_ev_by_id[vid] = 0.0
            continue
        # 到站首步对齐初始电量
        if t == ev["t_start"]:
            ev_e[vid] = ev["e_init"]
        e_now = ev_e[vid]
        tgt = ev["e_target"]
        if e_now >= tgt - 1e-9:
            P_ev_by_id[vid] = 0.0
            continue
        # 本步最多充入能量（kWh）= p * EV_EFF_CH * dt，且不超过目标
        max_p = ev["p_ch_max"]
        p_to_target = (tgt - e_now) / (EV_EFF_CH * dt) if (tgt - e_now) > 1e-9 else 0.0
        p_ev = min(max_p, max(0.0, p_to_target))
        P_ev_by_id[vid] = p_ev
        ev_total_ch += p_ev

    # ----- 3.3 园区净需求（相对本地发电+储能放电）-----
    demand = float(P_load_native[t] + P_ess_ch + ev_total_ch)
    supply_local = float(P_pv_max[t] + P_ess_dis)
    gap = demand - supply_local  # >0 需购电；<=0 可售电/弃光

    P_buy = 0.0
    P_sell = 0.0
    P_curtail = 0.0

    if gap > 1e-9:
        # 缺额：本地光伏与储能放电已全部计入 supply_local，先全额消纳光伏，再购电
        P_pv_use = float(P_pv_max[t])
        P_buy_need = gap
        P_buy = min(P_buy_need, float(grid_import_limit[t]))
        if P_buy < P_buy_need - 1e-6:
            deficit_steps += 1
        P_curtail = 0.0
    else:
        # 盈余：可外送功率 = 光伏+储能放电-负荷侧需求；受上网限额约束，剩余弃光
        # 恒有 P_pv_use + P_ess_dis = demand + P_sell 且 P_pv_use + P_curtail = P_pv_max
        surplus = float(P_pv_max[t]) + P_ess_dis - demand
        P_buy = 0.0
        P_sell = min(max(0.0, surplus), float(grid_export_limit[t]))
        P_curtail = max(0.0, surplus - P_sell)
        P_pv_use = float(P_pv_max[t]) - P_curtail

    # 本步电费（购正、售负）
    total_cost += price_buy[t] * P_buy * dt - price_sell[t] * P_sell * dt

    # ----- 3.4 更新 SOC（用本步实际功率）-----
    E_ess = E_ess + (P_ess_ch * ESS_EFF_CH - P_ess_dis / ESS_EFF_DIS) * dt
    E_ess = float(np.clip(E_ess, ESS_E_MIN, ESS_E_MAX))

    for ev in ev_list:
        vid = str(ev["id"])
        if ev["t_start"] <= t < ev["t_end"]:
            if t == ev["t_start"]:
                ev_e[vid] = ev["e_init"]
            p = P_ev_by_id.get(vid, 0.0)
            ev_e[vid] = ev_e[vid] + p * EV_EFF_CH * dt
            ev_e[vid] = float(np.clip(ev_e[vid], 0.0, ev["cap"]))

    records.append({
        "timestamp": df_ts.loc[t, "timestamp"],
        "P_buy_kw": P_buy,
        "P_sell_kw": P_sell,
        "P_pv_use_kw": P_pv_use,
        "P_curtail_kw": P_curtail,
        "P_ess_ch_kw": P_ess_ch,
        "P_ess_dis_kw": P_ess_dis,
        "E_ess_kwh": E_ess,
        "EV_total_ch_kw": ev_total_ch,
        "EV_total_dis_kw": 0.0,
    })

# ==========================================
# 4. 导出结果
# ==========================================
# 精确指定到 q1_baseline 文件夹
out_dir = r"D:\数模数维杯比赛\产物\q1_baseline"
os.makedirs(out_dir, exist_ok=True)
out_csv = os.path.join(out_dir, "q1_baseline_result.csv")


df_out = pd.DataFrame(records)
# 列顺序：与 solver 一致字段在前，额外列在后
base_cols = [
    "timestamp", "P_buy_kw", "P_sell_kw", "P_pv_use_kw",
    "P_ess_ch_kw", "P_ess_dis_kw", "E_ess_kwh",
    "EV_total_ch_kw", "EV_total_dis_kw",
]
extra = [c for c in df_out.columns if c not in base_cols]
df_out = df_out[base_cols + extra]
df_out.to_csv(out_csv, index=False, encoding="utf-8-sig")

print(f"7 天 Baseline 总运行成本（电费，CNY）: {total_cost:.4f}")
print(f"结果已保存: {out_csv}")
if deficit_steps > 0:
    print(f"警告：有 {deficit_steps} 个时段购电达到进线上限后仍可能存在功率缺额（规则模型未切负荷）。")
print(df_out.head().to_string(index=False))
