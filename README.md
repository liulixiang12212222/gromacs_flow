# GROMACS 分子动力学工作流

这是一个基于 Python 和 GROMACS 的蛋白体系模拟工作流，提供蛋白–配体与蛋白复合物两种流程，并通过 `mdflow` 共享配置、路径、命令执行和阶段计划。

[English documentation](README.en.md)

## 安装

项目面向 Linux 环境。运行自动安装脚本后，会通过 `nvidia-smi` 检查是否能访问 NVIDIA GPU，并选择对应的 GROMACS 构建：

```bash
bash scripts/create_env.sh
```

脚本检测到可用 NVIDIA GPU 时，使用 `environment-gpu.yml` 安装 CUDA 版 GROMACS 并创建 `mdflow-gpu`；没有检测到时，使用 `environment-cpu.yml` 安装不带 CUDA 的 MPI CPU 构建并创建 `mdflow-cpu`。两个清单还包含 AmberTools、ACPYPE、Open Babel、MDAnalysis 等工作流依赖。

也可以手动创建指定环境：

```bash
conda env create -f environment-cpu.yml  # CPU
conda env create -f environment-gpu.yml  # NVIDIA CUDA GPU
conda activate mdflow-cpu               # 或 mdflow-gpu
python -m pip install -e ".[test]"
```

GPU 版仍可在 CPU 上运行。默认配置在 NVT、NPT 和生产阶段使用 `gpu: auto`：每个阶段在实际启动 `mdrun` 前检查 GPU 是否可见、GROMACS 是否启用了 CUDA；两项都满足时传入 GPU 参数，否则使用 CPU。能量最小化仍在 CPU 上运行。GPU 型号和驱动需与所选 CUDA 运行时兼容。需要固定策略时，可把阶段的 `gpu` 改为 `true` 或 `false`。

## 快速开始

先复制并修改对应配置中的结构路径、输出位置和模拟参数，再预览流程：

```bash
mdflow protein-ligand -c protein_ligand/config.yaml --dry-run
mdflow protein-protein -c protein_protein/config.yaml --dry-run
```

确认输入文件、力场、拓扑设置和每个模拟阶段符合你的体系后，去掉 `--dry-run` 才会执行流程：

```bash
mdflow protein-ligand -c protein_ligand/config.yaml
mdflow protein-protein -c protein_protein/config.yaml
```

也可以从各自目录使用兼容入口：

```bash
cd protein_ligand && python main.py -c config.yaml
cd protein_protein && python main.py -c config.yaml
```

`--dry-run` 只显示计划，不调用 GROMACS 或创建工作流输出目录。仓库内的两个 YAML 使用 `./input/complex.pdb` 占位路径，不能直接用于真实模拟。相对结构输入路径以配置文件所在目录解析；相对输出目录以配置中的工作目录解析。

## 工作流

- **蛋白–配体**：拆分复合物、生成受体和配体拓扑、合并拓扑、构建体系、加离子、能量最小化、NVT/NPT 平衡、生产模拟和轨迹后处理。
- **蛋白复合物**：预处理复合物、生成拓扑，然后执行相同的体系构建、模拟和后处理阶段。

主要工作流参数位于 `protein_ligand/config.yaml` 与 `protein_protein/config.yaml`。每个系统的结构、质子化状态、力场、约束、温度/压力耦合和运行长度都需要按研究目标检查；小规模测试通过不代表科学参数已经验证。

## 测试

```bash
python -m pytest
python -m compileall -q mdflow protein_ligand protein_protein
mdflow --help
```

测试使用模拟命令验证执行和工作流边界，不会运行完整分子动力学模拟。

## 目录

```text
mdflow/                 共享执行引擎与命令行入口
protein_ligand/         蛋白–配体流程与兼容工具
protein_protein/       蛋白复合物流程与兼容工具
tests/                  单元与工作流测试
```
