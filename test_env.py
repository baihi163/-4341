# -*- coding: utf-8 -*-
"""
测试代码：
1. 用 pandas 随机生成 100 个学生的数学和物理成绩（0-100）
2. 绘制两门成绩关系散点图（含中文标题和坐标轴标签）
3. 计算并输出两门成绩的相关系数（皮尔逊）
"""

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

# =========================
# 1) 随机生成数据
# =========================
np.random.seed(42)  # 固定随机种子，保证结果可复现
n_students = 100

df = pd.DataFrame({
    "数学成绩": np.random.randint(0, 101, size=n_students),
    "物理成绩": np.random.randint(0, 101, size=n_students)
})

# =========================
# 2) 计算相关系数
# =========================
corr = df["数学成绩"].corr(df["物理成绩"])  # 默认皮尔逊相关系数
print(f"数学与物理成绩的相关系数（Pearson）: {corr:.4f}")

# =========================
# 3) 绘制散点图
# =========================
plt.rcParams["font.sans-serif"] = ["SimHei"]      # 支持中文显示
plt.rcParams["axes.unicode_minus"] = False        # 正常显示负号

plt.figure(figsize=(8, 6))
plt.scatter(df["数学成绩"], df["物理成绩"], alpha=0.75, edgecolors="k")
plt.title("100名学生数学与物理成绩散点图")
plt.xlabel("数学成绩")
plt.ylabel("物理成绩")
plt.grid(alpha=0.3)
plt.tight_layout()
plt.show()