# -*- coding: utf-8 -*-
"""
EV 聚合与数据深度处理：将多车会话聚合为时段上的
  agg_P_ev_ch_max_kw / agg_P_ev_dis_max_kw / agg_E_ev_min_kwh / agg_E_ev_max_kwh
供后续优化模型直接读取，避免在约束里逐车循环。

数据列名与 B_data/ev_sessions.csv 一致。
"""

from __future__ import annotations

import os
import numpy as np
import pandas as pd

# ==========================================
# 1. 路径配置
# ==========================================
DATA_DIR = r"D:\数模数维杯比赛\2026年第十九届认证杯数学中国数学建模网络挑战赛第一阶段赛题\B_data"
OUT_DIR = r"D:\数模数维杯比赛\产物\数据处理结果"
os.makedirs(OUT_DIR, exist_ok=True)

DT_H = 0.25  # 15 min
ETA_CH = 0.95
ETA_DIS = 0.95  # 预留：若后续扩展 V2B 放电效率可复用


def _resolve_index_loc(index: pd.DatetimeIndex, ts: pd.Timestamp) -> int | None:
    """将时间戳解析为 DatetimeIndex 中的整数位置；不存在则返回 None。"""
    try:
        loc = index.get_loc(ts)
    except KeyError:
        return None
    if isinstance(loc, slice):
        return loc.start
    if isinstance(loc, np.ndarray):
        return int(loc.flat[0]) if loc.size else None
    return int(loc)


def forward_e_max_curve(n: int, e_init: float, e_cap: float, p_ch: float, dt_h: float, eta: float) -> np.ndarray:
    """单车在站 n 个时段内、恒以最大充电功率能达到的能量上界曲线（kWh）。"""
    if n <= 0:
        return np.array([], dtype=float)
    inc = p_ch * dt_h * eta
    out = np.empty(n, dtype=float)
    e = float(e_init)
    for i in range(n):
        e = min(e_cap, e + inc)
        out[i] = e
    return out


def backward_e_min_curve(n: int, e_target: float, p_ch: float, dt_h: float, eta: float) -> np.ndarray:
    """
    反向迭代：为保证离站时可达 e_target，各时段开始时刻所需的 SOC 下界（仅考虑充电、无 V2B 放电）。
    """
    if n <= 0:
        return np.array([], dtype=float)
    dec = p_ch * dt_h * eta
    out = np.zeros(n, dtype=float)
    cur = float(e_target)
    for t in range(n - 1, -1, -1):
        out[t] = cur
        cur = max(0.0, cur - dec)
    return out


def main() -> None:
    # ==========================================
    # 2. 读取数据与时间对齐
    # ==========================================
    print("正在读取并对齐数据...")
    df_ts = pd.read_csv(os.path.join(DATA_DIR, "timeseries_15min.csv"))
    df_ev = pd.read_csv(os.path.join(DATA_DIR, "ev_sessions.csv"))

    df_ts["timestamp"] = pd.to_datetime(df_ts["timestamp"])
    df_ts = df_ts.sort_values("timestamp").drop_duplicates(subset=["timestamp"], keep="first")
    df_ts.set_index("timestamp", inplace=True)

    T = len(df_ts)
    idx = df_ts.index

    # EV：对齐到 15 min 网格（到站向上、离站向下，与离散优化步一致）
    df_ev = df_ev.copy()
    df_ev["arrival_time"] = pd.to_datetime(df_ev["arrival_time"]).dt.ceil("15min")
    df_ev["departure_time"] = pd.to_datetime(df_ev["departure_time"]).dt.floor("15min")

    # ==========================================
    # 3. 关键时段探查（可选）
    # ==========================================
    print("\n--- 关键洞察探查 ---")
    try:
        e1 = df_ts.loc["2025-07-16 11:00":"2025-07-16 14:00", "pv_available_kw"]
        print(f"7月16日午间光伏平均出力: {e1.mean():.2f} kW")
    except Exception:
        print("（跳过）7月16日光伏片段读取失败。")

    try:
        e2_load = df_ts.loc["2025-07-17 13:00":"2025-07-17 16:00", "total_native_load_kw"]
        e2_grid = df_ts.loc["2025-07-17 13:00":"2025-07-17 16:00", "grid_import_limit_kw"]
        print(
            f"7月17日午后平均负荷: {e2_load.mean():.2f} kW, "
            f"平均电网进线限额: {e2_grid.mean():.2f} kW"
        )
    except Exception:
        print("（跳过）7月17日负荷/限额片段读取失败。")

    # ==========================================
    # 4. EV 聚合
    # ==========================================
    print("\n正在计算 EV 聚合边界与反向迭代 SOC 下界...")

    agg_P_ch_max = np.zeros(T, dtype=float)
    agg_P_dis_max = np.zeros(T, dtype=float)
    agg_E_min = np.zeros(T, dtype=float)
    agg_E_max = np.zeros(T, dtype=float)

    skipped = 0
    for _, row in df_ev.iterrows():
        start_idx = _resolve_index_loc(idx, row["arrival_time"])
        end_idx = _resolve_index_loc(idx, row["departure_time"])
        if start_idx is None or end_idx is None:
            skipped += 1
            continue
        if start_idx >= end_idx:
            skipped += 1
            continue

        stay = end_idx - start_idx
        p_ch = float(row["max_charge_power_kw"])
        p_dis = float(row["max_discharge_power_kw"]) if int(row["v2b_allowed"]) == 1 else 0.0
        e_cap = float(row["battery_capacity_kwh"])
        e_init = float(np.clip(row["initial_energy_kwh"], 0.0, e_cap))
        e_target = float(np.clip(row["required_energy_at_departure_kwh"], 0.0, e_cap))

        agg_P_ch_max[start_idx:end_idx] += p_ch
        agg_P_dis_max[start_idx:end_idx] += p_dis

        e_max_c = forward_e_max_curve(stay, e_init, e_cap, p_ch, DT_H, ETA_CH)
        e_min_c = backward_e_min_curve(stay, e_target, p_ch, DT_H, ETA_CH)
        # 到站时刻实际电量不低于初始值
        e_min_c[0] = max(e_min_c[0], e_init)

        agg_E_max[start_idx:end_idx] += e_max_c
        agg_E_min[start_idx:end_idx] += e_min_c

    if skipped:
        print(f"提示：跳过 {skipped} 条无法对齐时间轴或停留无效的会话。")

    # ==========================================
    # 5. 导出
    # ==========================================
    df_processed = pd.DataFrame(
        {
            "timestamp": idx,
            "agg_P_ev_ch_max_kw": agg_P_ch_max,
            "agg_P_ev_dis_max_kw": agg_P_dis_max,
            "agg_E_ev_min_kwh": agg_E_min,
            "agg_E_ev_max_kwh": agg_E_max,
        }
    )
    df_final = df_ts.reset_index().merge(df_processed, on="timestamp", how="left")

    out_file = os.path.join(OUT_DIR, "processed_ev_aggregation.csv")
    df_final.to_csv(out_file, index=False, encoding="utf-8-sig")

    print(f"\n数据处理完成！聚合结果已导出至:\n  {out_file}")
    print("后续 MILP 可直接读取该表中的聚合列，减少逐车约束规模。")


if __name__ == "__main__":
    main()
