# 非协同基准模型（Baseline）策略与数学表达

与全局协同优化的思路不同，非协同基准模型采用**基于规则的前向仿真（Rule-based Forward Simulation）**方法。在该模型中，各子系统（电动汽车、固定储能、建筑负荷）均按照预设的静态规则独立运行，最后通过园区微电网的母线进行功率汇总与电网交互结算。

具体各子系统的运行策略及数学表达如下：

## 1. 电动汽车（EV）无序充电策略

电动汽车采用“即插即充、充满即止”的单向充电模式，不参与 V2B 反向放电。
对于第 $$i$$ 辆车在 $$t$$ 时刻的充电功率 $$P_{ev\_ch,i,t}$$，其逻辑为：当车辆处于停放状态（$$t_{in,i} \le t < t_{out,i}$$）且当前电量 $$E_{ev,i,t-1}$$ 未达到目标电量 $$E_{target,i}$$ 时，以最大允许功率进行充电。

数学表达为：
$$ P_{ev\_ch,i,t} = \begin{cases} \min \left( P_{ev\_max}, \frac{E_{target,i} - E_{ev,i,t-1}}{\eta_{ev\_ch} \Delta t} \right), & \text{if } t \in [t_{in,i}, t_{out,i}) \text{ and } E_{ev,i,t-1} < E_{target,i} \\ 0, & \text{otherwise} \end{cases} $$

同时，放电功率恒为零：
$$ P_{ev\_dis,i,t} = 0 $$

## 2. 固定储能（ESS）静态定时策略

固定储能系统采用基于分时电价的静态定时充放电策略，不响应实时光伏与负荷。设 $$T_{valley}$$ 为电价谷时段（如 0:00-6:00），$$T_{peak}$$ 为电价峰时段（如 14:00-17:00）。

*   **充电策略（谷时段）**：
    $$ P_{ess\_ch,t} = \begin{cases} \min \left( P_{ess\_max}, \frac{E_{ess\_max} - E_{ess,t-1}}{\eta_{ess\_ch} \Delta t} \right), & \text{if } t \in T_{valley} \\ 0, & \text{otherwise} \end{cases} $$

*   **放电策略（峰时段）**：
    $$ P_{ess\_dis,t} = \begin{cases} \min \left( P_{ess\_max}, \frac{(E_{ess,t-1} - E_{ess\_min}) \eta_{ess\_dis}}{\Delta t} \right), & \text{if } t \in T_{peak} \\ 0, & \text{otherwise} \end{cases} $$

## 3. 建筑负荷刚性策略

建筑负荷不具备需求响应能力，不进行任何时序上的平移或削减。其调整量恒为零：
$$ P_{adj,t} = 0 $$

实际运行负荷即为基础预测负荷：
$$ P_{load,t} = P_{load\_base,t} $$

## 4. 系统功率平衡与电网交互结算

在确定了上述各子系统的运行功率后，计算园区在 $$t$$ 时刻的**净负荷需求（Net Load）** $$P_{net,t}$$：
$$ P_{net,t} = P_{load,t} + P_{ess\_ch,t} + \sum_{i} P_{ev\_ch,i,t} - P_{pv,t} - P_{ess\_dis,t} $$

根据净负荷的正负状态，决定与外部主网的交互行为：

*   **情形一：供不应求（$$P_{net,t} > 0$$）**
    园区需要向电网购电以补足缺额，此时不售电，也不弃光：
    $$ P_{buy,t} = P_{net,t} $$
    $$ P_{sell,t} = 0 $$
    $$ P_{curtail,t} = 0 $$

*   **情形二：供大于求（$$P_{net,t} \le 0$$）**
    园区存在多余电量（主要来自光伏），优先向主网售电。受并网线路最大容量 $$P_{grid\_max}$$ 限制，超出部分只能作为弃光处理：
    $$ P_{buy,t} = 0 $$
    $$ P_{sell,t} = \min(|P_{net,t}|, P_{grid\_max}) $$
    $$ P_{curtail,t} = |P_{net,t}| - P_{sell,t} $$

## 5. 总运行成本计算

在完成整个调度周期 $$T$$ 的逐时段仿真后，统计该非协同基准策略下的总运行成本 $$C_{baseline}$$：
$$ C_{baseline} = \sum_{t=1}^{T} \left( c_{buy,t} P_{buy,t} - c_{sell,t} P_{sell,t} \right) \Delta t $$

该成本将作为后续评估协同调度模型经济效益提升的基准值。