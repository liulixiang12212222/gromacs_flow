import logging
import subprocess
from pathlib import Path

from mdflow.commands import Command, CommandRunner

logger = logging.getLogger('MD_Simulation')


def deal_result(dirs: dict, gmx_cmd: str, total_time: float, config: dict, keep_chains: list = None, *, runner: CommandRunner | None = None) -> bool:
    """分子动力学结果后处理

    参数:
        total_time: 总模拟时间（ps），由 main 按 nsteps*dt 计算后传入
    """
    runner = runner or CommandRunner()
    logger.info("===== 后处理开始 =====")

    # ===== 基础参数 =====
    t_total = total_time
    skip = config.get('skip', 10)
    extra = config.get('trjconv_extra', [])

    logger.debug(f"总模拟时间: {t_total} ps")
    logger.debug(f"降采样间隔 skip: {skip}")
    logger.debug(f"额外 trjconv 参数: {extra}")

    # 统一读取配置
    cfg = {k: config.get(k, {}) for k in [
        'pbc', 'alignment', 'fitting', 'extract_last', 'save_pdb', 'make_ndx'
    ]}

    # ===== 输入文件 =====
    tpr = dirs['production'] / config.get('input_tpr', 'md.tpr')
    xtc = dirs['production'] / config.get('input_xtc', 'md.xtc')

    logger.info(f"输入 TPR: {tpr}")
    logger.info(f"输入 XTC: {xtc}")

    if not (tpr.exists() and xtc.exists()):
        logger.error("缺少 tpr 或 xtc 文件")
        return False

    # ===== 生成索引文件 =====
    ndx = None
    if cfg['make_ndx'].get('enabled', True):
        logger.info("生成索引文件")

        groups = list(cfg['make_ndx'].get('groups', []))

        # 自动添加链分组
        if keep_chains:
            chain_groups = [f'chain_{c}' for c in keep_chains]
            groups += [g for g in chain_groups if g not in groups]
            logger.debug(f"自动添加链分组: {chain_groups}")

        if groups:
            ndx = dirs['production'] / cfg['make_ndx'].get('output', 'index.ndx')
            logger.debug(f"索引分组: {groups}")

            if not _ndx(gmx_cmd, tpr, ndx, groups, cfg['make_ndx'].get('extra_args', []), runner=runner):
                return False
        else:
            logger.warning("未提供索引分组，跳过")

    # ===== 追加 PBSA 分组 (Receptor/Ligand/Complex) =====
    pbsa_cfg = config.get('pbsa', {})
    if ndx and pbsa_cfg.get('enabled', True):
        top_file = dirs['topology'] / "complex.top"
        _append_pbsa_groups(ndx, top_file, pbsa_cfg)

    # ===== GROMACS trjconv 调用封装 =====
    def _run(inp, out, args, sel=None, sel2=None, pdb=False):
        """统一执行 trjconv"""
        if not inp.exists():
            logger.error(f"输入文件不存在: {inp}")
            return False

        a = extra + args

        # 如果导出 PDB，补充必要参数
        if pdb:
            if '-pbc' not in a:
                a = ['-pbc', 'whole'] + a
            if '-conect' not in a:
                a.append('-conect')

        # 构造交互输入
        if sel and sel2:
            s = f"{sel}\n{sel2}\n0\n"
        elif sel:
            s = f"{sel}\n0\n"
        else:
            s = "0\n"

        logger.info(f"▶ 处理轨迹: {inp.name} -> {out.name}")
        logger.debug(f"参数: {a}")
        logger.debug(f"选择:\n{s.strip()}")

        return _gmx_trj(gmx_cmd, tpr, inp, out, ndx, a, s, runner=runner)

    # ===== PBC处理 =====
    if cfg['pbc'].get('enabled', True):
        logger.info("PBC处理")

        out = dirs['production'] / config.get('output_centered', 'md_centered.xtc')
        args = ['-pbc', cfg['pbc'].get('method', 'mol')]

        if cfg['pbc'].get('center', True):
            args.append('-center')

        if not _run(xtc, out, args, cfg['pbc'].get('select_group', 'Protein')):
            return False
        xtc = out

    # ===== 对齐 =====
    if cfg['alignment'].get('enabled', True):
        logger.info("结构对齐")

        out = dirs['production'] / config.get('output_aligned', 'md_aligned.xtc')

        if not _run(
                xtc, out,
                ['-fit', cfg['alignment'].get('method', 'rot+trans')],
                cfg['alignment'].get('reference_group', 'C-alpha'),
                cfg['fitting'].get('group', 'Protein')
        ):
            return False
        xtc = out

    # ===== 降采样 =====
    if cfg['fitting'].get('enabled', True):
        logger.info("降采样处理")

        out = dirs['production'] / config.get('output_fitted', 'md_fitted.xtc')

        # 降采样在此步进行, PBC + 对齐全量处理以保留精度
        if not _run(xtc, out, ['-skip', str(skip)], cfg['fitting'].get('group', 'Protein')):
            return False
        xtc = out

    # ===== 提取末尾轨迹 =====
    if cfg['extract_last'].get('enabled', True):
        logger.info("提取末尾轨迹")

        # steps = 要提取的 fitted.xtc 末 N 帧
        # 帧间隔自动从 fitted.xtc 读, 不依赖任何 config 字段
        n_frames = cfg['extract_last'].get('steps', 100)
        frame_dt_ps = _xtc_frame_dt_ps(gmx_cmd, xtc, runner=runner)
        if frame_dt_ps is None:
            logger.warning("无法读 fitted.xtc 帧间隔, 兜底 skip*10 ps/帧")
            frame_dt_ps = skip * 10
        window_ps = n_frames * frame_dt_ps
        t0 = max(0, t_total - window_ps)
        logger.info(f"末 {n_frames} 帧 × {frame_dt_ps:.2f} ps/帧 = {window_ps} ps (t0={t0})")

        if not _run(
                xtc,
                dirs['production'] / cfg['extract_last'].get('output', 'final.xtc'),
                ['-b', str(t0), '-e', str(t_total)],
                cfg['extract_last'].get('select_group', 'Protein')
        ):
            return False

    # ===== 导出PDB =====
    if cfg['save_pdb'].get('enabled', True):
        logger.info("导出PDB")

        t = t_total

        # 按链导出
        if cfg['save_pdb'].get('split_chains') and keep_chains:
            for c in keep_chains:
                logger.info(f"导出链: {c}")

                if not _run(
                        xtc,
                        dirs['production'] / f'chain_{c}.pdb',
                        ['-dump', str(t)],
                        f'chain_{c}',
                        pdb=True
                ):
                    logger.warning(f"链 {c} 导出失败")

        # 单文件导出
        else:
            out = dirs['production'] / cfg['save_pdb'].get('output', 'final.pdb')

            if not _run(
                    xtc, out,
                    ['-dump', str(t)],
                    cfg['save_pdb'].get('select_group', 'Protein'),
                    pdb=True
            ):
                return False

            # 修复链ID
            if cfg['save_pdb'].get('fix_chains', True):
                logger.info("修复链ID")
                # 链分段直接读 1_prepare/complex_clean.pdb: 加氢前原子数 + 用户原始链顺序
                # (避免依赖 complex.top 分子顺序, 也不依赖 tpr 残基数, 简单可靠)
                prep_pdb = dirs['prepare'] / "complex_clean.pdb"
                prep_pdb = prep_pdb if prep_pdb.exists() else (dirs['root'] / "1_prepare" / "complex_clean.pdb")
                (_fix_chain_keep if keep_chains else _fix_chain)(out, keep_chains, prep_pdb)

            # 拆分链
            if cfg['save_pdb'].get('split_chains') and not keep_chains:
                logger.info("拆分链文件")
                _split_chain(out, dirs['production'])

    logger.info("===== 后处理完成 =====")
    return True


# ================= 工具函数 =================

def _xtc_frame_dt_ps(gmx, xtc, *, runner: CommandRunner | None = None):
    """用 gmx check 读 XTC 帧间隔 (ps). 返回 None 表示失败.

    gmx check 把 Item 表输出到 stderr, 末尾 "Step" 行最后一列是帧间隔 (ps)。
    """
    runner = runner or CommandRunner()
    try:
        result = runner.run(Command([gmx, "check", "-f", str(xtc)], stdin="", timeout=30))
        # gmx check 表在 stderr
        for line in (result.stderr or "").splitlines() + (result.stdout or "").splitlines():
            s = line.strip()
            if s.startswith("Step") and "Timestep" not in s:
                parts = s.split()
                if len(parts) >= 3:
                    try:
                        return float(parts[-1])
                    except ValueError:
                        continue
    except Exception as e:
        logger.debug(f"_xtc_frame_dt_ps 失败: {e}")
    return None


def _ndx(gmx, tpr, out, groups, extra, *, runner: CommandRunner | None = None):
    """生成 index.ndx"""
    runner = runner or CommandRunner()
    cmd = [gmx, "make_ndx", "-f", str(tpr), "-o", str(out)] + extra
    inp = "\n".join(groups) + "\nq\n"

    logger.debug(f"执行命令: {' '.join(cmd)}")
    logger.debug(f"输入:\n{inp}")

    try:
        runner.run(Command(cmd, stdin=inp))
        logger.info(f"索引文件生成成功: {out}")
        return True
    except subprocess.CalledProcessError as e:
        logger.error(f"生成索引失败:\n{e.stderr}")
        return False


def _append_pbsa_groups(ndx_path, top_file, pbsa_cfg):
    """向 index.ndx 追加 gmx_MMPBSA 分组: Receptor / Ligand / Complex

    原子索引 = tpr 全系统原子号 (蛋白分子在最前, 与 Protein-only xtc 的原子一一对应)。
    每链原子数从 complex.top 的 [ molecules ] 顺序 + chain itp 解析。

    自动判别 Receptor / Ligand (无需正确配置 pbsa_cfg):
      - 两条 114 残基的链 = CD8α dimer = Receptor
      - 其余链 (binder / miniprotein) = Ligand
      - 兜底: 若没有恰好两条 114 链, 用 pbsa_cfg.get('receptor_chains') /
              pbsa_cfg.get('ligand_chains');再兜底全部蛋白链当 Receptor.

    防重复: 若 index.ndx 已含 [ Receptor ] / [ Ligand ] / [ Complex ] 段,
    先移除旧段再追加 (避免多组同名分段).
    """
    # 防重复: 先扫一遍 ndx, 移除已有的 [Receptor] [Ligand] [Complex] 段
    _strip_existing_pbsa_groups(ndx_path)

    counts = _get_chain_atom_counts(top_file)
    if not counts:
        logger.warning("无法解析链原子数，跳过 PBSA 分组")
        return

    chain_res_counts = _get_chain_residue_counts(top_file)  # [{'idx':0,'chain':'A','nres':114}, ...]
    n = len(counts)

    # 自动判别: 两条 114 残基链 = CD8α dimer = Receptor
    auto_rec, auto_lig = [], []
    for i, info in enumerate(chain_res_counts):
        if info.get('nres', 0) == 0:  # 排除 SOL/NA/CL 等非蛋白
            continue
        if info.get('nres') == 114:
            auto_rec.append(i)
        else:
            auto_lig.append(i)

    if len(auto_rec) == 2 and len(auto_lig) >= 1:
        rec, lig = auto_rec, auto_lig
        logger.info(f"自动判别: 链 {[chain_res_counts[i]['chain'] for i in rec]} = CD8α dimer (Receptor); "
                    f"链 {[chain_res_counts[i]['chain'] for i in lig]} = Ligand (binder)")
    else:
        rec = [i for i in pbsa_cfg.get('receptor_chains', list(range(min(2, n)))) if i < n]
        lig = [i for i in pbsa_cfg.get('ligand_chains', [i for i in range(n) if i not in rec]) if i < n]
        logger.warning(f"自动判别失败 (找到 {len(auto_rec)} 条 114 链), "
                       f"回退到 pbsa_cfg: receptor={rec}, ligand={lig}")

    if not rec:
        logger.warning("receptor_chains 无有效索引，跳过 PBSA 分组")
        return

    total = sum(counts)

    def atom_range(idxs):
        start = sum(counts[:idxs[0]]) + 1
        end = sum(counts[:idxs[-1] + 1])
        return range(start, end + 1)

    groups = {'Receptor': atom_range(rec)}
    if lig:
        groups['Ligand'] = atom_range(lig)
    groups['Complex'] = range(1, total + 1)

    with open(ndx_path, 'a') as f:
        for name, rng in groups.items():
            f.write(f"\n[ {name} ]\n")
            atoms = list(rng)
            for i in range(0, len(atoms), 15):
                f.write(" ".join(str(a) for a in atoms[i:i + 15]) + "\n")

    logger.info(f"已追加 PBSA 分组: {list(groups)} (每分子原子数 {counts})")


def _strip_existing_pbsa_groups(ndx_path):
    """移除 ndx 文件里已有的 [ Receptor ] [ Ligand ] [ Complex ] 段 (防重复追加).

    只处理 PBSA 专用分组 (Receptor / Ligand / Complex), 不动其他标准分组.
    """
    if not ndx_path.exists():
        return
    text = ndx_path.read_text(encoding='utf-8', errors='ignore')
    # 找每个 [ Receptor ] [ Ligand ] [ Complex ] 段并删除 (到下一个 [ 或文件尾)
    pbsa_names = ['Receptor', 'Ligand', 'Complex']
    new_lines = []
    skip = False
    for line in text.splitlines(keepends=True):
        stripped = line.strip()
        # 段标题行: [ Receptor ] [ Ligand ] [ Complex ]
        if any(stripped == f"[ {n} ]" for n in pbsa_names):
            skip = True
            continue
        if skip:
            # 下一个段标题出现 = 上一段结束
            if stripped.startswith("[ ") and stripped.endswith(" ]"):
                skip = False
                new_lines.append(line)
            # 否则继续跳过
            continue
        new_lines.append(line)

    ndx_path.write_text("".join(new_lines), encoding='utf-8')


def _get_chain_residue_counts(top_file):
    """从 complex.top 解析每个分子的残基数 (按 [ molecules ] 顺序).

    返回 [{'idx':0, 'chain':'A', 'nres':114, 'name':'Protein_chain_A'}, ...]
    """
    top = Path(top_file)
    if not top.exists():
        return []
    text = top.read_text(encoding='utf-8', errors='ignore')

    # 解析 #include 的 chain itp -> moleculetype 名 -> 残基数
    itp_res_counts = {}
    for line in text.splitlines():
        s = line.strip()
        if s.startswith('#include') and '.itp' in s and 'amber' not in s:
            itp = top.parent / s.split('"')[1]
            if itp.exists():
                mt, n_res = _parse_itp_residue_count(itp)
                if mt:
                    itp_res_counts[mt] = n_res

    # 解析 [ molecules ] 段
    info = []
    in_mol = False
    idx = 0
    for line in text.splitlines():
        s = line.strip()
        if s.startswith('['):
            in_mol = s.startswith('[ molecules ]')
            continue
        if in_mol and s and not s.startswith(';'):
            parts = s.split()
            name = parts[0]
            nres = itp_res_counts.get(name, 0)
            chain = name.split('_')[-1] if '_' in name else name
            info.append({'idx': idx, 'name': name, 'chain': chain, 'nres': nres})
            idx += 1
    return info


def _parse_itp_residue_count(itp_path):
    """返回 itp 内 (moleculetype 名, 残基数)."""
    name = None
    in_mt = False
    res_nums = set()
    text = itp_path.read_text(encoding='utf-8', errors='ignore')
    for line in text.splitlines():
        s = line.strip()
        if s.startswith('['):
            sec = s.strip('[]').split()[0]
            in_mt = sec == 'moleculetype'
            continue
        if not s or s.startswith(';'):
            continue
        if in_mt and name is None:
            name = s.split()[0]
            in_mt = False
    # 残基数: 用 [ atoms ] 段第 3 列 (residue sequence number)
    in_atoms = False
    for line in text.splitlines():
        s = line.strip()
        if s.startswith('['):
            in_atoms = s.strip('[]').split()[0] == 'atoms'
            continue
        if in_atoms and s and s[0].isdigit():
            parts = s.split()
            if len(parts) >= 3:
                try:
                    res_nums.add(int(parts[2]))
                except (ValueError, IndexError):
                    pass
    return name, len(res_nums)


def _gmx_trj(gmx, tpr, inp, out, ndx, args, inp_str, *, runner: CommandRunner | None = None):
    """执行 trjconv"""
    runner = runner or CommandRunner()
    cmd = [gmx, "trjconv", "-s", str(tpr), "-f", str(inp), "-o", str(out)]

    if ndx and ndx.exists():
        cmd += ["-n", str(ndx)]

    cmd += args

    logger.debug(f"执行命令: {' '.join(cmd)}")

    try:
        runner.run(Command(cmd, stdin=inp_str))
        return True
    except subprocess.CalledProcessError as e:
        logger.error("trjconv 执行失败")
        logger.error(e.stderr)
        return False


def _fix_chain(p, *_):
    """修复空链ID"""
    logger.debug(f"修复链ID: {p}")

    with open(p) as f:
        lines = f.readlines()

    with open(p, 'w') as f:
        for l in lines:
            if l.startswith(('ATOM', 'HETATM')) and len(l) > 21 and l[21] == ' ':
                l = f"{l[:21]}A{l[22:]}"
            f.write(l)


def _fix_chain_keep(p, keep, prep_pdb=None):
    """按 prep PDB 的链残基数 + 输出 PDB 的残基边界分配链ID

    pdb2gmx 加氢会改变链的原子数比例 (侧链 H 数不同), 但**残基顺序不变**。
    所以: 用 prep PDB 算每链的残基数 (不变), 在输出 PDB 里按累计残基数切分。
    """
    with open(p) as f:
        lines = f.readlines()

    # 每链残基数 (prep PDB, 加氢前后不变)
    res_counts = None
    if prep_pdb and Path(prep_pdb).exists():
        per_chain = {}
        for line in Path(prep_pdb).read_text().splitlines():
            if line.startswith(('ATOM', 'HETATM')):
                c = line[21]
                if c == ' ':
                    c = 'A'
                key = (c, line[22:26].strip(), line[26])  # chain, resnum, icode
                per_chain[key] = per_chain.get(key, 0) + 1
        # 计数每个 chain 的唯一残基数
        chain_res = {}
        for (c, _, _) in per_chain:
            chain_res[c] = chain_res.get(c, 0) + 1
        res_counts = [chain_res.get(c, 0) for c in keep]

    # 兜底: 输出 PDB 残基数均分
    if not res_counts or sum(res_counts) == 0:
        n_res = len({(l[21], l[22:26]) for l in lines if l.startswith(('ATOM','HETATM'))})
        base = n_res // len(keep)
        res_counts = [base] * (len(keep) - 1) + [base + n_res % len(keep)]

    # 累计残基阈值
    cum, total = [], 0
    for c in res_counts:
        total += c
        cum.append(total)

    out, seen = [], 0  # seen = 已遇到的不同残基数
    last_key = None
    chain = keep[-1]
    for l in lines:
        if l.startswith(('ATOM', 'HETATM')):
            key = (l[21], l[22:26])
            if key != last_key:
                seen += 1
                last_key = key
                # 选链: 第一个尚未超过阈值的链
                for idx, c in enumerate(cum):
                    if seen <= c:
                        chain = keep[idx]
                        break
            l = f"{l[:21]}{chain}{l[22:]}"
        out.append(l)

    with open(p, 'w') as f:
        f.writelines(out)


def _get_chain_atom_counts(top_file):
    """从 complex.top 解析各分子原子数（按 [ molecules ] 顺序）"""
    top = Path(top_file)
    if not top.exists():
        return None

    text = top.read_text(encoding='utf-8', errors='ignore')

    # 解析 include 的 chain itp: moleculetype 名 -> 原子数
    itp_atoms = {}
    for line in text.splitlines():
        s = line.strip()
        if s.startswith('#include') and '.itp' in s and 'amber' not in s:
            itp = top.parent / s.split('"')[1]
            if itp.exists():
                mt, n = _parse_itp_atoms(itp)
                if mt:
                    itp_atoms[mt] = n

    # 解析 [ molecules ] 段分子顺序
    order, in_mol = [], False
    for line in text.splitlines():
        s = line.strip()
        if s.startswith('['):
            in_mol = s.startswith('[ molecules ]')
            continue
        if in_mol and s and not s.startswith(';'):
            order.append(s.split()[0])

    return [itp_atoms[m] for m in order if m in itp_atoms]


def _parse_itp_atoms(itp_path):
    """返回 itp 内 (moleculetype 名, 原子数)"""
    name, n = None, 0
    in_mt, in_atoms = False, False
    for line in itp_path.read_text(encoding='utf-8', errors='ignore').splitlines():
        s = line.strip()
        if s.startswith('['):
            sec = s.strip('[]').split()[0]
            in_mt = sec == 'moleculetype'
            in_atoms = sec == 'atoms'
            continue
        if not s or s.startswith(';'):
            continue
        if in_mt and name is None:
            name = s.split()[0]
            in_mt = False
        elif in_atoms and s[0].isdigit():
            n += 1
    return name, n


def _split_chain(p, d):
    """按链拆分PDB"""
    logger.debug(f"拆分链: {p}")

    chains = {}
    with open(p) as f:
        for l in f:
            if l.startswith(('ATOM', 'HETATM')):
                chains.setdefault(l[21], []).append(l)

    for c, lines in chains.items():
        out = d / f'chain_{c}.pdb'
        with open(out, 'w') as f:
            f.write(f"TITLE {c}\n")
            f.writelines(lines)
            f.write("END\n")

        logger.info(f"已保存链 {c}: {out}")