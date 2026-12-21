# Protein Molecular Dynamics Simulation

##  项目简介
本项目提供一套**蛋白 / 蛋白-配体复合物分子动力学（MD）自动化流程**，基于 GROMACS 实现，从结构预处理到轨迹后处理全流程自动执行。

支持功能包括：

- 蛋白 / 蛋白-配体体系
- 自动拓扑生成（受体 + 配体）
- 自动构建溶剂盒 & 加离子
- 标准 MD 流程（EM → NVT → NPT → MD）
- 轨迹后处理（PBC / 对齐 / 拟合 / 提取结构）

适用于：
- 药物设计
- 蛋白结构研究
- 分子相互作用分析

---

##  项目结构

```bash
.
├── main.py
├── config.yaml
├── tools/
├── gromacs_simulation/
└── README.md
```
## 环境配置
环境配置使用的protein ligand的环境
```shell
# 创建环境
conda env create -f ../environment-cpu.yml
conda activate mdflow-cpu

# 激活环境
conda activate MD
```

### 环境依赖
### 环境依赖
- **Python**: 3.11
- **AmberTools**: >= 23.3
- **GROMACS**: >= 2024.2
- **MDAnalysis**: >= 2.10.0
- **NumPy**: >= 1.26.4
- **SciPy**: >= 1.14.1
- **Pandas**: >= 1.5.3
- **Open Babel**: >= 3.1.1
- **CUDA**: 11.8 (GPU 加速)
- **OpenMPI**: >= 5.0.5 (并行计算)
- **Packmol**: >= 21.1.1
- 
## 使用方法
### 运行
```shell
python main.py
```

## 配置文件说明（核心）
全局参数
```yaml
global:
  complex_structure: "input.pdb"
  output_dir: "gromacs_simulation"
  gmx_cmd: "gmx_mpi"
```
拓扑信息
```yaml
protein_complex_topology:
  forcefield: "amber03"
  water_model: "spce"
```
模拟阶段
```yaml
simulation_stages:
  minimization:
  nvt:
  npt:
  production:
```
系统构建
```yaml
setup_system:
  editconf:
    box_type: "triclinic"
    distance: 1.0
```
后处理
```yaml
post_processing:
  skip: 10
  alignment:
    method: "rot+trans"
  fitting:
    group: "Protein"
```
## 使用建议（非常重要）
 新手只修改以下内容：
* 输入结构路径
* 力场（forcefield）
* GROMACS 命令（gmx_cmd）
 其他参数建议保持默认，否则可能：
* 模拟不稳定
* 能量爆炸
* 轨迹异常
## 环境依赖
| 软件         | 版本      |
| ---------- | ------- |
| GROMACS    | 2024.2  |
| Python     | 3.11    |
| OpenBabel  | 3.1.1   |
| ACPYPE     | 2023.10 |
| AmberTools | 23.3    |

Python库：
* MDAnalysis
* scikit-learn
  
### 输出结果
```bash
gromacs_simulation/
├── 1_prepare/       # 结构预处理
├── 2_topology/      # 拓扑文件
├── 3_em/            # 能量最小化
├── 4_nvt/           # NVT
├── 5_npt/           # NPT
├── 6_production/    # 生产模拟
└── mdp/             # 参数文件
```

关键输出：
* md.xtc → 轨迹
* md.tpr → 输入结构
* md.log → 日志
* final_structure.pdb → 最终结构
* md_aligned.xtc → 对齐轨迹

## 常见问题
**为什么盒子总是立方体？**

GROMACS 在某些情况下会自动调整盒子类型，可能忽略 triclinic 设置。

**为什么模拟不报错但结果异常？**

可能原因：
* 水模型不匹配
* 力场冲突

## 引用
* GROMACS: A message-passing parallel molecular dynamics implementation H.J.C. Berendsen, D. van der Spoel and R. van Drunen Comp. Phys. Comm. 91, 43-56 (1995) DOI: https://doi.org/10.1016/0010-4655(95)00042-E
 
* GROMACS 4: Algorithms for highly efficient, load-balanced, and scalable molecular simulation B. Hess and C. Kutzner and D. van der Spoel and E. Lindahl J. Chem. Theory Comput. 4 (2008) pp. 435-447 DOI: https://doi.org/10.1021/ct700301q

* GROMACS 4.5: a high-throughput and highly parallel open source molecular simulation toolkit Sander Pronk, Szilárd Páll, Roland Schulz, Per Larsson, Pär Bjelkmar, Rossen Apostolov, Michael R. Shirts, Jeremy C. Smith, Peter M. Kasson, David van der Spoel, Berk Hess, Erik Lindahl. Bioinformatics 29 (2013) pp. 845-54 DOI: https://doi.org/10.1093/bioinformatics/btt055

* Tackling Exascale Software Challenges in Molecular Dynamics Simulations with GROMACS
  Szilárd Páll, Mark J. Abraham, Carsten Kutzner, Berk Hess, Erik Lindahl In S. Markidis & E. Laure (Eds.), Solving Software Challenges for Exascale, Lecture Notes for Computer Science, 8759 (2015) pp. 3–27 DOI: https://doi.org/10.1007/978-3-319-15976-8_1

* GROMACS: High performance molecular simulations through multi-level parallelism from laptops to supercomputers M. J. Abraham, T. Murtola, R. Schulz, S. Páll, J. C. Smith, B. Hess, E. Lindahl, SoftwareX, 1, (2015), 19-25 DOI: https://doi.org/10.1016/j.softx.2015.06.001