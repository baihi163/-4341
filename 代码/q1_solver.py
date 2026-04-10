import pandas as pd
import numpy as np
import pulp
import os

# ==========================================
# 1. 读取数据 (请确保 CSV 文件和本脚本在同一个文件夹，或修改路径)
# ==========================================
# 这里使用 B_data 的绝对路径，避免因运行目录变化导致找不到文件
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

# ==========================================
# 2. 数据预处理与时间对齐
# ==========================================
T = len(df_ts)  # 总时间步数 (应该是 672)
dt = 0.25       # 15分钟 = 0.25小时

# 提取时间序列数据
P_pv_max = df_ts['pv_available_kw'].values
P_load_native = df_ts['total_native_load_kw'].values
price_buy = df_ts['grid_buy_price_cny_per_kwh'].values
price_sell = df_ts['grid_sell_price_cny_per_kwh'].values
grid_import_limit = df_ts['grid_import_limit_kw'].values
grid_export_limit = df_ts['grid_export_limit_kw'].values

# 提取固定储能参数 (根据你的截图推测字段名，如果报错请对照 CSV 修改)
ESS_CAP = float(df_assets.loc['stationary_battery_energy_capacity_kwh', 'value'])
ESS_INIT = float(df_assets.loc['stationary_battery_initial_energy_kwh', 'value'])
ESS_E_MIN = float(df_assets.loc['stationary_battery_min_energy_kwh', 'value'])
ESS_E_MAX = float(df_assets.loc['stationary_battery_max_energy_kwh', 'value'])
ESS_MAX_CH = float(df_assets.loc['stationary_battery_max_charge_power_kw', 'value'])
ESS_MAX_DIS = float(df_assets.loc['stationary_battery_max_discharge_power_kw', 'value'])
ESS_EFF_CH = float(df_assets.loc['stationary_battery_charge_efficiency', 'value'])
ESS_EFF_DIS = float(df_assets.loc['stationary_battery_discharge_efficiency', 'value'])

# 处理 EV 数据：将时间字符串转换为模型的时间索引 t (0 到 T-1)
# 创建时间戳到索引的映射字典
time_to_idx = {str(t): i for i, t in enumerate(df_ts['timestamp'])}

ev_list = []
for index, row in df_ev.iterrows():
    # 找到车辆到达和离开对应的时间索引
    arr_time = str(row['arrival_time'])
    dep_time = str(row['departure_time'])
    
    if arr_time in time_to_idx and dep_time in time_to_idx:
        t_start = time_to_idx[arr_time]
        t_end = time_to_idx[dep_time]
        if t_end <= t_start:
            continue

        cap = float(row['battery_capacity_kwh'])
        e_init = max(0.0, min(float(row['initial_energy_kwh']), cap))
        e_target = max(0.0, min(float(row['required_energy_at_departure_kwh']), cap))

        ev_list.append({
            'id': row['session_id'],
            't_start': t_start,
            't_end': t_end,
            'cap': cap,
            'e_init': e_init,
            'e_target': e_target,
            'p_ch_max': float(row['max_charge_power_kw']),
            'p_dis_max': float(row['max_discharge_power_kw']),
            'v2b': int(row['v2b_allowed'])
        })

print(f"成功解析 {len(ev_list)} 辆电动车的有效会话。")

# ==========================================
# 3. 构建 MILP 优化模型
# ==========================================
print("正在构建优化模型...")
model = pulp.LpProblem("Microgrid_Q1_Deterministic", pulp.LpMinimize)

# --- 定义决策变量 ---
# 1. 电网交互
P_buy = pulp.LpVariable.dicts("P_buy", range(T), lowBound=0)
P_sell = pulp.LpVariable.dicts("P_sell", range(T), lowBound=0)

# 2. 固定储能
P_ess_ch = pulp.LpVariable.dicts("P_ess_ch", range(T), lowBound=0, upBound=ESS_MAX_CH)
P_ess_dis = pulp.LpVariable.dicts("P_ess_dis", range(T), lowBound=0, upBound=ESS_MAX_DIS)
E_ess = pulp.LpVariable.dicts("E_ess", range(T), lowBound=ESS_E_MIN, upBound=ESS_E_MAX)

# 3. 光伏消纳与弃光
P_pv_use = pulp.LpVariable.dicts("P_pv_use", range(T), lowBound=0)

# 4. 电动车 (EV) 变量：每辆车在每个停放时段的充放电功率和电量
P_ev_ch = {}
P_ev_dis = {}
E_ev = {}
EV_shortage = {}

for ev in ev_list:
    vid = ev['id']
    EV_shortage[vid] = pulp.LpVariable(f"EV_shortage_{vid}", lowBound=0)
    for t in range(ev['t_start'], ev['t_end']):
        P_ev_ch[vid, t] = pulp.LpVariable(f"EV_ch_{vid}_{t}", lowBound=0, upBound=ev['p_ch_max'])
        if ev['v2b'] == 1:
            P_ev_dis[vid, t] = pulp.LpVariable(f"EV_dis_{vid}_{t}", lowBound=0, upBound=ev['p_dis_max'])
        else:
            P_ev_dis[vid, t] = pulp.LpVariable(f"EV_dis_{vid}_{t}", lowBound=0, upBound=0) # 不允许放电
            
    for t in range(ev['t_start'], ev['t_end'] + 1):
        E_ev[vid, t] = pulp.LpVariable(f"EV_E_{vid}_{t}", lowBound=0, upBound=ev['cap'])

# --- 目标函数 ---
# 最小化运行成本：购电费 - 售电费
cost = pulp.lpSum([price_buy[t] * P_buy[t] * dt - price_sell[t] * P_sell[t] * dt for t in range(T)])
# 为保证模型稳健求解：若个别 EV 目标在物理上无法满足，则允许少量缺口并施加高惩罚
shortage_penalty_cny_per_kwh = 50.0
shortage_cost = shortage_penalty_cny_per_kwh * pulp.lpSum([EV_shortage[ev['id']] for ev in ev_list])
model += cost + shortage_cost

# --- 约束条件 ---
for t in range(T):
    # 1. 电网功率限制
    model += P_buy[t] <= grid_import_limit[t]
    model += P_sell[t] <= grid_export_limit[t]
    
    # 2. 光伏出力限制 (使用的光伏不能超过可用的光伏)
    model += P_pv_use[t] <= P_pv_max[t]
    
    # 3. 固定储能电量连续性
    if t == 0:
        model += E_ess[t] == ESS_INIT + (P_ess_ch[t] * ESS_EFF_CH - P_ess_dis[t] / ESS_EFF_DIS) * dt
    else:
        model += E_ess[t] == E_ess[t-1] + (P_ess_ch[t] * ESS_EFF_CH - P_ess_dis[t] / ESS_EFF_DIS) * dt

    # 4. 汇总当前时刻所有在园区的 EV 的充放电功率
    current_ev_ch = pulp.lpSum([P_ev_ch[ev['id'], t] for ev in ev_list if ev['t_start'] <= t < ev['t_end']])
    current_ev_dis = pulp.lpSum([P_ev_dis[ev['id'], t] for ev in ev_list if ev['t_start'] <= t < ev['t_end']])
    
    # 5. 全局功率平衡约束 (最核心！)
    # 供给侧：光伏使用 + 买电 + 储能放电 + EV放电
    # 需求侧：基础负荷 + 卖电 + 储能充电 + EV充电
    # (注：可调负荷暂未加入，跑通后再加)
    model += P_pv_use[t] + P_buy[t] + P_ess_dis[t] + current_ev_dis == \
             P_load_native[t] + P_sell[t] + P_ess_ch[t] + current_ev_ch

# 6. EV 电池电量连续性与目标电量约束
for ev in ev_list:
    vid = ev['id']
    t_start = ev['t_start']
    t_end = ev['t_end']
    
    # 初始电量
    model += E_ev[vid, t_start] == ev['e_init']
    
    # 过程电量连续性 (假设EV充放电效率也是0.95)
    for t in range(t_start, t_end):
        model += E_ev[vid, t+1] == E_ev[vid, t] + (P_ev_ch[vid, t] * 0.95 - P_ev_dis[vid, t] / 0.95) * dt
        
    # 离站目标电量约束 (必须满足员工需求！)
    model += E_ev[vid, t_end] + EV_shortage[vid] >= ev['e_target']

print("模型构建完毕，准备求解...")

# ==========================================
# 4. 求解模型
# ==========================================
solver = pulp.PULP_CBC_CMD(msg=1, timeLimit=300)
model.solve(solver)
status_str = pulp.LpStatus[model.status]
print(f"求解状态: {status_str}")

if status_str not in ("Optimal", "Feasible"):
    raise RuntimeError("模型未找到可行解，请检查参数/约束设置。")

# ==========================================
# 5. 结果整理与导出
# ==========================================
obj = pulp.value(model.objective)
print(f"目标函数值（总运行成本，CNY）: {obj:.4f}")
total_shortage = sum(pulp.value(EV_shortage[ev['id']]) for ev in ev_list)
print(f"EV 总缺口电量（kWh）: {total_shortage:.4f}")

records = []
for t in range(T):
    current_ev_ch_val = sum(
        pulp.value(P_ev_ch[ev['id'], t]) for ev in ev_list if ev['t_start'] <= t < ev['t_end']
    )
    current_ev_dis_val = sum(
        pulp.value(P_ev_dis[ev['id'], t]) for ev in ev_list if ev['t_start'] <= t < ev['t_end']
    )
    records.append({
        "timestamp": df_ts.loc[t, "timestamp"],
        "P_buy_kw": pulp.value(P_buy[t]),
        "P_sell_kw": pulp.value(P_sell[t]),
        "P_pv_use_kw": pulp.value(P_pv_use[t]),
        "P_ess_ch_kw": pulp.value(P_ess_ch[t]),
        "P_ess_dis_kw": pulp.value(P_ess_dis[t]),
        "E_ess_kwh": pulp.value(E_ess[t]),
        "EV_total_ch_kw": current_ev_ch_val,
        "EV_total_dis_kw": current_ev_dis_val,
    })

df_result = pd.DataFrame(records)
out_dir = os.path.join(os.path.dirname(__file__), "outputs")
os.makedirs(out_dir, exist_ok=True)
out_file = os.path.join(out_dir, "q1_dispatch_result.csv")
df_result.to_csv(out_file, index=False, encoding="utf-8-sig")

ev_shortage_records = []
for ev in ev_list:
    vid = ev['id']
    ev_shortage_records.append({
        "session_id": vid,
        "t_start": ev['t_start'],
        "t_end": ev['t_end'],
        "e_init_kwh": ev['e_init'],
        "e_target_kwh": ev['e_target'],
        "shortage_kwh": pulp.value(EV_shortage[vid]),
    })
df_ev_short = pd.DataFrame(ev_shortage_records)
out_ev_short = os.path.join(out_dir, "q1_ev_shortage.csv")
df_ev_short.to_csv(out_ev_short, index=False, encoding="utf-8-sig")

print(f"结果已保存: {out_file}")
print(f"EV 缺口明细已保存: {out_ev_short}")
print("前5行结果预览：")
print(df_result.head().to_string(index=False))
