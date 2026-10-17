# 核响应独立参考续作与 SM 范围确认

日期：2026-09-14。继续现有第五轮工程；本文件是新增补充，不覆盖第五轮交付。

| 待确认项 | 本次实际核查与执行 | 实现 / 集成 / 验证 | 证据与剩余阻塞 |
|---|---|---|---|
| 模型是否包含 SM | 已有单一 CP-even singlet Dirac Higgs portal，真正检查 Higgs 和 DM 的规范表示、维数并连通到计数 | 固定 d5 编译器已实现；专用前向与联合拟合已集成；第五轮独立基准已验证声明范围 | `src/dm_discovery/sm_portal.py`；`benchmarks/round5_portal_final`；不是任意 SM 算符生成器 |
| 独立核计算程序能否在本机运行 | 获取并固定作者 dmscatter 源码，编译，执行 O1/O4 有限参考谱对照 | 本次已运行；仅参考工具；24 个独立参考点通过 | `benchmarks/nuclear_followup_20260914_verified/independent_rate_comparison.csv`；不能把 Si29 参考程序验证写成项目 Xe 核模型已经通过 |
| 是否有可重现的精度损失机制 | 同一核密度、同一内核，对照六位与十八位有效数字输出；六位输出可引入负方向，已修正参考副本的输出格式 | 参考副本已修；未改生产 evaluator；逐元素回舍入检查通过 | `logs/nuclear_followup_20260914/precision_export.patch`；不是恢复旧多项式系数的原始精度 |
| 旧 Xe129 相消失败是否消除 | 同一历史点再次得到负完整 O11 响应 | 失败仍存在；不得写成物理排除 | `response_model_comparison.csv`；换核模型后的正值不能证明旧输入已修复 |
| 能否给出相消区域物理误差界 | 新输入有两个核相互作用模型，可比较但无认证误差界 | 未实现；未集成；未验证 | GCN/JJ55 五位小数密度、程序 `dmepsilon=1e-5`、模型差异；`precision_inference_eligible=false` |

## 1. SM 实际包含到哪里

已经包含一个真实但有限的 SM 模型：

\[
\mathcal L=\mathcal L_{SM}+\bar\chi(i\!\not\!\partial-m_0)\chi
-\frac C\Lambda(\bar\chi\chi)(H^\dagger H).
\]

χ 是 SM 规范单态 Dirac 费米子，H 是 SM Higgs doublet。这是质量维数 **d5** 的固定不变收缩。实际调用链为：规范表示与对称性检查 → 电弱破缺后的 DM 质量及 χχh 耦合 → 树级 Higgs 交换 → SM Yukawa 夸克标量耦合 → c/b/t 的最低阶重夸克解耦、胶子迹反常 → 核子 SS → NR O1 → 核响应、反冲谱与预期计数。

这不是通过把 `L_SM` 写进字符串就宣称支持：`compile_portal` 实际计算质量、耦合和匹配，并调用既有物理前向链。专用 `portal-evaluate` 与 `joint-physical-fit` 已接入；旧有限语法搜索仍不是任意 SM 模型搜索。

例如第五轮留档点 m0=50 GeV、C=0.2、Λ=1000 GeV 给出 mχ=56.0516 GeV、yχh=0.0492、c1p=c1n≈3.5530×10⁻⁹ GeV⁻²；50000 kg·day 的合成探测器预期信号约 36.56 个事件。该结果是 synthetic_test，不是实验发现。

没有完整 d≤7 算符基、任意场生成器、通用 RG/NLO、完整 UV completion 或遗迹丰度/对撞机约束。Majorana 和标量暗物质也没有因此获得通用可计算支持。核子六种 d6 双线性模板与此 d5 SM 分支是不同能力；O11 编号不是质量维数。

## 2. 本次新增的独立参考

来源为 [dmscatter 作者仓库](https://github.com/ogorton/dmscatter) 与 [作者论文 arXiv:2209.09187](https://arxiv.org/abs/2209.09187)。固定 commit：`d5c4046b4d4cd715af12f1251fac40b6e25b85d5`。源码 ZIP SHA256：`aebd619324d4ea1e8d8f38c1e9fff6e7a366c4ec6b404667ca8b0bc146449a88`。获取时间、URL、原件和哈希见 `data/nuclear_reference_20260914/manifest.json`。原件未修改。

本机 gfortran 15.2.0，串行 `-O2 -fno-fast-math`。保留原版六位输出二进制，并在独立 runtime 副本做两处**输出格式**修改：

- W 文件 `ES15.5E3` → `ES26.17E3`，即六位 → 十八位有效数字；副本名称 `export17` 的 17 指小数位数，计算内核仍是双精度。
- 修正 `parameters.f90` 打印耦合时的无效 Fortran format。初次运行确实因此失败，原始错误在 `benchmarks/nuclear_followup_20260914/runs/si29_7digits_O1_p/stderr.txt`；补丁仅改变 stdout 打印格式。

所有其他核计算源码保持原样。绕过上游 Python wrapper 的十位小数耦合输出和插值，使用直接 subprocess、完整精度输入及原始表格点。每次运行都有 stdin、control、密度文件、stdout、stderr、二进制和输入哈希。数据只作本地核理论参考，无实验输入或付费调用。

### 参考程序验证

用作者发布包 `test/data.tar.gz` 中标为 DMFormFactor v6 的表格，比较 Si29、mχ=150 GeV、p/n 分别耦合的 O1 和 O4，在 1、2、5、10、20、30 keV 的 24 个点。采用作者的七位小数核密度与 halo/归一化设置；另做五位小数密度对照。没有在本机执行 Mathematica，也未把这称为实验复现。

运行前容差：相对 10⁻³、绝对 10⁻⁹（作者表格单位 events/GeV，含其 ntscale=2500 设置）。

| 通道 | 最大相对误差 |
|---|---:|
| O1 proton | 1.32495×10⁻⁵ |
| O1 neutron | 1.32776×10⁻⁵ |
| O4 proton | 1.36715×10⁻⁵ |
| O4 neutron | 1.36715×10⁻⁵ |

24 点均通过。Xe129/Xe131、GCN/JJ55 的 q≈0 M 响应另与核子数求和规则 `(2J+1)/(16π) outer((A,2Z−A),(A,2Z−A))` 比较，预先容差 5×10⁻⁵，最大误差 7.39481×10⁻⁷。这是归一化检查，不能约束有限 q 的自旋响应模型误差。

有限成功套件共 **16 次参考程序执行、96 行直接计算输出、24 个七位密度独立参考谱点**；另有一次上述失败启动。288 行响应比较含重复耦合/算子组合，不是 288 个模型结构或拟合。新增拟合、toys、LLM 调用均为 0，global_pvalue=null。没有把参考程序执行次数当作项目全部物理调用次数。

## 3. 相消点与输出精度的结果

复用历史真实失败的 Xe129 点：q=0.04130288332901461 GeV，项目 E=7.105283757338552 keV，cp=−4.2620373056292684×10⁻⁷、cn=3.123124425006529×10⁻⁷ GeV⁻²。完整 O11 的 A0（GeV⁻⁴）：

| 核输入 / 输出格式 | A0 |
|---|---:|
| 旧归档多项式 | −6.55421765×10⁻²⁰ |
| GCN / 六位有效数字 | 2.15574126×10⁻¹⁹ |
| GCN / 十八位有效数字 | 2.69675448×10⁻¹⁹ |
| JJ55 / 六位有效数字 | 2.99065047×10⁻¹⁹ |
| JJ55 / 十八位有效数字 | 3.18827639×10⁻¹⁹ |

GCN 的六位输出相对高精度输出低约 **20.1%**，JJ55 低约 **6.2%**。高精度输出回舍入到六位，与原版 W 逐元素完全一致；这是同一内核的格式损失证据。该点 GCN 的 M 最小特征值从六位输出 −3.19363×10⁻⁵ 变为约 1.44×10⁻¹⁴。

仍须保留两项限制：

1. 十八位输出没有消灭一切浮点残差。本次 24 个 M 矩阵中 5 个最小特征值略负，最小约 −3.41×10⁻¹⁴；没有取绝对值、裁零或 PSD 投影。更接近零的相消方向仍应在矩阵元层直接求和，并验证舍入稳定性。
2. GCN/JJ55 与旧归档不是同一组核输入。普通 cp=cn 的所测 O1/O11 响应相对旧归档变化约 −1.37% 至 +0.0111%；O4 变化约 +18.2% 至 +126.3%。这只是所测点的模型差异范围，不是统计误差条，也不能证明其中某个模型就是正确答案。

因此，**旧归档相消失败尚未修复**。目前得到的是一个可执行、已做有限独立验证的参考路径，以及明确可重现的输出精度损失机制。生产后端仍保持可靠性拦截，不能把数值失败写成物理排除。尚缺同一底层核输入的可追溯精度恢复、矩阵元级相消计算及核模型误差预算。

## 4. 修改、验证和后续命令

新增获取脚本 `benchmarks/fetch_nuclear_reference.py`、离线基准 `benchmarks/nuclear_density_reference.py`、固定作者原件、隔离编译副本、有限比较产物和本报告。生产源码/版本没有变化；无需把参考副本的格式修正伪装成生产缓存修复。

已执行的核心命令：

```sh
# 在各 runtime 的 make 目录编译；详见 build*_manifest.json
make dmscatter FC=/opt/homebrew/bin/gfortran 'F90_CFLAGS=-O2 -fno-fast-math'

.venv/bin/python benchmarks/nuclear_density_reference.py --output benchmarks/nuclear_followup_20260914_verified
```

结果 `passed_declared_checks`：24 个七位密度谱点、16 个核子数归一化分量、4 组格式回舍入检查通过。当前核心仍为 `deterministic-evaluator-0.4.0`，source hash `7fd6aa98e2378f671328454fd8450639a285e2ba46ac7bb3533cfb7642b387a7`。第五轮 111 个冻结交付文件哈希全部保持不变；作者原始 ZIP 成员全部未变；新副本仅两处格式源码不同。见 `logs/nuclear_followup_20260914/integrity_verification.json`。

本次未修改核心，未重复跑已有 256 项核心回归来充当新的核物理验证；本次证据是上述实际参考比较。所有结果仍是 `synthetic_test`。

下一项最重要工作：对**同一密度输入**实现并验证矩阵元级带耦合求和，量化极端相消下的数值误差；随后再决定是否增加受限的生产后端与新的缓存版本。GCN/JJ55 模型差异须单独保留。

以下命令在当前本机依赖和二进制已就绪的项目中可直接重跑有限套件，保留已有产物：

```sh
cd '/Users/sunwenrong/Desktop/AI WIMP/dm_discovery'
.venv/bin/python benchmarks/nuclear_density_reference.py --output benchmarks/nuclear_density_reference_next
```

输出目录必须尚不存在；脚本拒绝覆盖历史结果。
