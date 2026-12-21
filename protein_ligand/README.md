#  Molecular Dynamics Simulation (Protein–Ligand)

##  简介

分子动力学模拟（Molecular Dynamics, MD）是一种通过数值积分牛顿运动方程，研究分子体系随时间演化的方法。

本项目基于 **GROMACS + ACPYPE + OpenBabel**，实现了**蛋白-配体体系的一站式自动化模拟流程**，包括：

* 结构拆分（Protein / Ligand）
* 拓扑生成（protein + ligand）
* 拓扑合并
* 溶剂化与加离子
* 能量最小化（EM）
* 平衡（NVT / NPT）
* 生产模拟（MD）
* 轨迹后处理

---

##  Table of Contents
- [Molecular Dynamics Simulation (Protein–Ligand)](#molecular-dynamics-simulation-proteinligand)
  - [简介](#简介)
  - [Table of Contents](#table-of-contents)
  - [环境配置](#环境配置)
    - [环境依赖](#环境依赖)
  - [快速开始](#快速开始)
  - [配置文件说明](#配置文件说明)
    - [全局参数](#全局参数)
    - [受体拓扑（Protein）](#受体拓扑protein)
    - [配体拓扑（Ligand）](#配体拓扑ligand)
    - [拓扑合并](#拓扑合并)
    - [模拟阶段](#模拟阶段)
    - [系统构建](#系统构建)
    - [后处理](#后处理)
  - [工作流](#工作流)
  - [输出结果](#输出结果)
  - [依赖项](#依赖项)
  - [注意点（很重要）](#注意点很重要)
    - [常见坑](#常见坑)
    - [强烈建议](#强烈建议)
  - [引用](#引用)


---

## 环境配置

```bash
# 创建环境
conda env create -f ../environment-cpu.yml
conda activate mdflow-cpu

# 激活环境
conda activate MD
```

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

---

## 快速开始

```bash
python main.py -c config.yaml
```

---

## 配置文件说明

配置文件：`config.yaml`

###  全局参数

```yaml
global:
  complex_structure: "complex.pdb"
  output_dir: "gromacs_simulation"
  gmx_cmd: "gmx_mpi"
```

---

###  受体拓扑（Protein）

```yaml
receptor_topology:
  enabled: true
  forcefield: "amber03"
  water_model: "spce"

  pdb2gmx:
    ignh: true
    his: '0'
    termini: '0'
    missing: "auto"
    ss: true
    merge: "all"
    vsite: "none"
```

---

###  配体拓扑（Ligand）

```yaml
ligand_topology:
  enabled: true

  openbabel:
    add_hydrogens: true
    extra_args: ["-p", "gas"]

  acpype:
    forcefield: "gaff2"
    charge_method: "bcc"
```

 注意：

* `ligand_molname = LIG` **不要修改**
* ACPYPE 生成文件可能需要人工检查

---

###  拓扑合并

```yaml
combine_topology:
  enabled: true
  ligand_molname: "LIG"
```

---

###  模拟阶段

```yaml
simulation_stages:
  minimization: ...
  nvt: ...
  npt: ...
  production: ...
```

---

###  系统构建

```yaml
setup_system:
  enabled: true

  editconf:
    box_type: "triclinic"
    distance: 1.0

  water:
    model: "spce"
```

---

###  后处理

```yaml
post_processing:
  enabled: true

  pbc:
    method: "mol"

  alignment:
    method: "rot+trans"

  fitting:
    group: "Protein_LIG"
```

---

##  工作流

```text
complex.pdb
   ↓
[1] 拆分 Protein / Ligand
   ↓
[2] 拓扑生成
   ↓
[3] 拓扑合并
   ↓
[4] 建盒 + 加水 + 加离子
   ↓
[5] 能量最小化 (EM)
   ↓
[6] NVT
   ↓
[7] NPT
   ↓
[8] Production MD
   ↓
[9] 后处理
```

---

## 输出结果

```bash
gromacs_simulation/
├── 1_prepare/
├── 2_topology/
├── 3_em/
├── 4_nvt/
├── 5_npt/
├── 6_production/
└── mdp/
```

重点文件：

| 文件                    | 说明   |
| --------------------- | ---- |
| `complex.top`         | 合并拓扑 |
| `md.xtc`              | 轨迹   |
| `md.tpr`              | 输入   |
| `final_structure.pdb` | 最终结构 |

---

## 依赖项

* GROMACS 2024+
* Python 3.11
* OpenBabel 3.1
* ACPYPE
* AmberTools
* MDAnalysis

---

## 注意点（很重要）

### 常见坑

*  `ligand.itp` 报错
  → 多半是 ACPYPE 参数问题（电荷 / 力场）

*  `dihedral atomtypes` 错误
  → forcefield 不匹配（GAFF vs CHARMM）

*  盒子总是立方体
  → `editconf` 参数未生效（命令覆盖问题）

---

###  强烈建议

* 新手只改：

  * 路径
  * 力场
  * 模拟时间
* 其余参数保持默认

---

## 引用
* GROMACS: A message-passing parallel molecular dynamics implementation H.J.C. Berendsen, D. van der Spoel and R. van Drunen Comp. Phys. Comm. 91, 43-56 (1995) DOI: https://doi.org/10.1016/0010-4655(95)00042-E
 
* GROMACS 4: Algorithms for highly efficient, load-balanced, and scalable molecular simulation B. Hess and C. Kutzner and D. van der Spoel and E. Lindahl J. Chem. Theory Comput. 4 (2008) pp. 435-447 DOI: https://doi.org/10.1021/ct700301q

* GROMACS 4.5: a high-throughput and highly parallel open source molecular simulation toolkit Sander Pronk, Szilárd Páll, Roland Schulz, Per Larsson, Pär Bjelkmar, Rossen Apostolov, Michael R. Shirts, Jeremy C. Smith, Peter M. Kasson, David van der Spoel, Berk Hess, Erik Lindahl. Bioinformatics 29 (2013) pp. 845-54 DOI: https://doi.org/10.1093/bioinformatics/btt055

* Tackling Exascale Software Challenges in Molecular Dynamics Simulations with GROMACS
  Szilárd Páll, Mark J. Abraham, Carsten Kutzner, Berk Hess, Erik Lindahl In S. Markidis & E. Laure (Eds.), Solving Software Challenges for Exascale, Lecture Notes for Computer Science, 8759 (2015) pp. 3–27 DOI: https://doi.org/10.1007/978-3-319-15976-8_1

* GROMACS: High performance molecular simulations through multi-level parallelism from laptops to supercomputers M. J. Abraham, T. Murtola, R. Schulz, S. Páll, J. C. Smith, B. Hess, E. Lindahl, SoftwareX, 1, (2015), 19-25 DOI: https://doi.org/10.1016/j.softx.2015.06.001