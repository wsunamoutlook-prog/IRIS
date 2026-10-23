# 三自旋 C/P/L：20 轮本地检查 — 2026-10-23

本轮保持源码、数据、背景、halo 和 unitarity 不变。使用新 seed=20261023、空 memory；历史卡只在独立对照目录中使用。主搜索为当前有限抽样策略 + mock 传输 + DE，不是一次真实 LLM 推理质量实验。

## 结果与预算

- 完成 20 个提案尝试；7 个构造被接纳；2 个候选得到至少一个有效评分。
- DE 点结果：`{'unsupported_physics': 224, 'scored': 52, 'numerical_unresolved': 24}`。构造阶段未支持的尝试另计，不能算作 DE 点或物理排除。
- 主搜索每个可构造候选最多 50 点（population=10，4 generations，4 workers，deferred）。全体点均无法评分时 DE 可以提前终止；不把此终止当作物理最优。
- 抽样统计：`{"active_direction_counts": {"fermion": [6, 4, 4, 2, 6, 6, 3, 5, 4, 5, 4, 5, 3, 5, 3, 3], "scalar": [6, 5, 3, 1], "vector": [1, 0, 1, 1, 0, 1, 1, 2, 0, 1, 0, 1, 2, 2, 1, 0, 2, 0, 0, 2, 1, 2, 0, 1, 1, 0, 2, 1, 1, 2, 0, 1, 1, 1, 0, 2]}, "admitted": 7, "all_zero_proposals": 1, "attempts": 20, "construction_failures": {"exchange_support_incomplete": 3, "loop_requires_tree_closure": 10}, "definition": "Attempt quota before all gates. Finite registered coverage only; failed masks retained. Accepted/scored distributions are not uniform or physical spin probabilities.", "families": {"fermion": 8, "scalar": 10, "vector": 2}, "phases": {"quota_uniform": 4, "reward_adaptive": 12, "warmup_uniform": 4}, "scored_training_rows": 2, "sectors": {"C": 1, "CL": 5, "CP": 4, "CPL": 2, "L": 5, "P": 2, "PL": 1}, "uniform_attempts": 8, "version": "three-spin-cpl-1"}`。

| 对象 | q | reward | m [GeV] | delta [keV] |
|---|---:|---:|---:|---:|
| 20 轮内最好：round 18 | 8.487034977 | 6.712034977 | 417.50816 | -935.94758 |
| 该结构追加最多 200 DE 点 | 8.636877852 | 6.861877852 | 588.69833 | -886.25121 |

追加优化只改变同一个候选的连续参数，不能算作第 21 个独立理论。q 为带信号和无信号的 profile log-likelihood 差的两倍；reward=q−0.05×结构代价。

## 全部 20 次尝试

| 轮次 | 自旋族 | C/P/L | 分支 | 开启方向/自由参数 | DE 点 | 有效评分点 | q | reward |
|---:|---|---|---|---|---:|---:|---:|---:|
| 1 | scalar | P | elastic | 2/— | 0 | 0 | — | — |
| 2 | scalar | L | exo | 1/— | 0 | 0 | — | — |
| 3 | fermion | L | exo | 10/— | 0 | 0 | — | — |
| 4 | scalar | CPL | exo | 1/11 | 50 | 29 | 7.121071 | 6.671071 |
| 5 | scalar | L | elastic | 2/— | 0 | 0 | — | — |
| 6 | scalar | CP | exo | 0/0 | 0 | 0 | — | — |
| 7 | scalar | CL | endo | 2/— | 0 | 0 | — | — |
| 8 | fermion | L | endo | 5/— | 0 | 0 | — | — |
| 9 | fermion | CL | exo | 8/— | 0 | 0 | — | — |
| 10 | vector | L | elastic | 18/— | 0 | 0 | — | — |
| 11 | vector | C | endo | 16/44 | 50 | 0 | — | — |
| 12 | scalar | CP | exo | 1/9 | 50 | 0 | — | — |
| 13 | scalar | CL | elastic | 2/— | 0 | 0 | — | — |
| 14 | fermion | CL | elastic | 6/— | 0 | 0 | — | — |
| 15 | fermion | CP | endo | 7/44 | 50 | 0 | — | — |
| 16 | scalar | CPL | exo | 3/29 | 50 | 0 | — | — |
| 17 | fermion | P | endo | 12/— | 0 | 0 | — | — |
| 18 | fermion | CP | exo | 9/37 | 50 | 23 | 8.487035 | 6.712035 |
| 19 | fermion | PL | exo | 11/— | 0 | 0 | — | — |
| 20 | scalar | CL | endo | 1/— | 0 | 0 | — | — |

## 独立于搜索的历史对照

| 对照 | 状态 | q | 与原记录差 |
|---|---|---:|---:|
| s0 | scored | 8.873707345 | 0 |
| s0_real | scored | 8.882547138 | — |
| s05 | scored | 8.873707285 | 0 |
| s05_real | scored | 8.882547002 | — |
| s1 | scored | 8.873707265 | 0 |
| s1_real | scored | 8.882546957 | — |
| live_r68 | scored | 8.081311173 | 0 |
| s0_policy_real | scored | 8.882547138 | — |
| s05_policy_real | scored | 8.882547002 | — |
| s0_real_delta_-20 | scored | 5.040376270 | — |
| s0_real_delta_-10 | scored | 6.749621649 | — |
| s0_real_delta_10 | unsupported_physics | — | — |
| s0_real_delta_20 | unsupported_physics | — | — |

这些对照带有历史信息，不能算作本轮随机发现。原生 vector I–P 对照仍可由 evaluator 计算；这里没有声称它已被新的有限多项式 dyad grammar 精确覆盖。

## 失败类别

| DE 点原因 | 次数 |
|---|---:|
| No exact recoil support inside the frozen 1..700 keV response; outside-window migration is not modeled | 74 |
| s-dependent scalar F requires intrinsic higher-velocity nuclear currents | 63 |
| s-dependent coefficients need velocity/internal-nuclear matching; no threshold substitution | 40 |
| Unresolved partial waves | 10 |
| Partial-wave integral or angular reconstruction unresolved | 7 |
| Scalar-pair self-energy quadrature unresolved | 4 |
| Large mass splitting or outgoing speed requires extended matching/rate validation; not a physical exclusion | 3 |
| Scalar partial-wave quadrature/reconstruction/inverse channel unresolved | 3 |
| Off-grid/transition contact match unresolved: 0.00117695 | 2 |
| Outside verified five-current match: residual=0.907721, extrapolation=1.75227e-11 | 2 |
| Off-grid/transition contact match unresolved: 0.00131924 | 2 |
| Off-grid/transition contact match unresolved: 6.23615e-05 | 1 |
| Combined leading-NR remainder 0.369035 exceeds predeclared .10; cancellation/higher orders need explicit matching | 1 |
| Combined leading-NR remainder 1.25237 exceeds predeclared .10; cancellation/higher orders need explicit matching | 1 |
| Outside verified five-current match: residual=0.908243, extrapolation=1.76258e-11 | 1 |
| Self-energy expansion exceeds the declared perturbative domain | 1 |
| Off-grid/transition contact match unresolved: 0.000587007 | 1 |
| Off-grid/transition contact match unresolved: 0.00125788 | 1 |
| Off-grid/transition contact match unresolved: 0.000154094 | 1 |
| Off-grid/transition contact match unresolved: 7.46187e-05 | 1 |
| Off-grid/transition contact match unresolved: 6.15462e-05 | 1 |
| Outside verified five-current match: residual=0.916528, extrapolation=7.94916e-12 | 1 |
| Off-grid/transition contact match unresolved: 0.000158518 | 1 |
| Off-grid/transition contact match unresolved: 0.000171783 | 1 |
| Off-grid/transition contact match unresolved: 0.000574624 | 1 |
| Off-grid/transition contact match unresolved: 4.15246e-05 | 1 |
| Outside verified five-current match: residual=0.906456, extrapolation=1.72236e-11 | 1 |
| Off-grid/transition contact match unresolved: 0.00066887 | 1 |
| Combined leading-NR remainder 0.295529 exceeds predeclared .10; cancellation/higher orders need explicit matching | 1 |
| Off-grid/transition contact match unresolved: 0.000471624 | 1 |
| Combined leading-NR remainder 0.495783 exceeds predeclared .10; cancellation/higher orders need explicit matching | 1 |
| Off-grid/transition contact match unresolved: 3.36755e-05 | 1 |
| Off-grid/transition contact match unresolved: 0.000197047 | 1 |
| Off-grid/transition contact match unresolved: 0.000395654 | 1 |
| Off-grid/transition contact match unresolved: 0.000375639 | 1 |
| Off-grid/transition contact match unresolved: 0.000977873 | 1 |
| Off-grid/transition contact match unresolved: 0.000669129 | 1 |
| Off-grid/transition contact match unresolved: 0.000140747 | 1 |
| Off-grid/transition contact match unresolved: 0.000851429 | 1 |
| Off-grid/transition contact match unresolved: 0.000463636 | 1 |
| Off-grid/transition contact match unresolved: 7.15317e-05 | 1 |
| Combined leading-NR remainder 0.135885 exceeds predeclared .10; cancellation/higher orders need explicit matching | 1 |
| Off-grid/transition contact match unresolved: 0.000785073 | 1 |
| Off-grid/transition contact match unresolved: 0.000609866 | 1 |
| Off-grid/transition contact match unresolved: 0.000612913 | 1 |
| Off-grid/transition contact match unresolved: 0.000335328 | 1 |
| Off-grid/transition contact match unresolved: 5.49087e-05 | 1 |
| Combined leading-NR remainder 0.301079 exceeds predeclared .10; cancellation/higher orders need explicit matching | 1 |
| Off-grid/transition contact match unresolved: 0.000171345 | 1 |

构造失败：`{"exchange_support_incomplete": 3, "loop_requires_tree_closure": 10}`。这些是当前实现/覆盖限制，q 和 reward 均为空，不能当作排除。

## 最佳卡与完整账目

对该 fermion 候选，程序使用以下完整归一化：

$$F_a^N=R\left[G\,P_a^N(x)+\sum_j r_{ja}^N D_j(t)\right],\qquad x=-t/\Lambda_{\rm ref}^2.$$

这里 G=1e-08 GeV^-2，Lambda_ref=0.25 GeV，profile 振幅倍率 R=244.8478664。标量交换 D_j=1/(M_j^2−t)，其 residue 在 A1/A2/A5/A6 上分别是 (g_chi,S g_N,S, g_chi,S g_N,P, g_chi,P g_N,S, g_chi,P g_N,P)。已注册 loop 则使用同一卡指定的固定阶 D_j。未列出的 contact 多项式为零；pole contribution 要另外相加，不能漏掉或再乘一次 G。

| A（1-based） | P_proton(x,y) | P_neutron(x,y) |
|---|---|---|
| A1 | (0.438379886) | (-1.86951296) |
| A4 | (-3.34530419) + (-1.18179479) x^1 | (-1.19143181) |
| A5 | (0.310580363) x^1 | (2.10479538) + (-1.93985474) x^1 |
| A6 | (-1.30955646) | (-1.55223088) + (-3.57570995) x^1 |
| A7 | (-1.95674466) + (2.42212141) x^1 + (1.526323) x^2 | (-3.45793178) |
| A8 | (-2.76639017) | (1.15215644) x^1 |
| A9 | (2.63253829) | (-3.67853481) |
| A11 | (3.27937793) | (1.39572698) |
| A14 | (-0.143538905) | (-1.16598781) x^1 |

| 交换 | M [GeV] | g_chi (S,P) | g_p (S,P) | g_n (S,P) |
|---|---:|---|---|---|
| scalar | 8.965634346 | [-0.0004296274039712117, 0.0] | [-0.000383614979174018, 0.0] | [-8.442781546169265e-05, 0.0] |
| scalar | 2.019997376 | [0.0, -0.0008393457248446042] | [-0.00023240935964204557, 0.0] | [9.314222415596451e-05, 0.0] |
| scalar | 27.36962856 | [0.0, 0.0003052531920342756] | [0.0, -3.879097632027806e-05] | [0.0, 0.00030375650382814714] |

下面保留完整卡，以上展示数字只为阅读，复算请使用 JSON 的原始精度。

```json
{
  "status": "scored",
  "reward": 6.861877852040243,
  "q": 8.636877852040243,
  "family": "fermion",
  "spin": 0.5,
  "card": {
    "name": "cpl_fermion_r18",
    "mass_GeV": 588.6983343630037,
    "delta_keV": -886.2512110357916,
    "species": "Dirac",
    "reference_GeV": 0.25,
    "coefficient_GeV_minus2": 1e-08,
    "blocks": [
      {
        "direction": 0,
        "contact": null,
        "proton": {
          "op": "constant",
          "value": 0.4383798863904538,
          "power": null,
          "args": []
        },
        "neutron": {
          "op": "constant",
          "value": -1.8695129599840987,
          "power": null,
          "args": []
        }
      },
      {
        "direction": 3,
        "contact": null,
        "proton": {
          "op": "add",
          "value": null,
          "power": null,
          "args": [
            {
              "op": "constant",
              "value": -3.345304191366343,
              "power": null,
              "args": []
            },
            {
              "op": "multiply",
              "value": null,
              "power": null,
              "args": [
                {
                  "op": "constant",
                  "value": -1.1817947870597347,
                  "power": null,
                  "args": []
                },
                {
                  "op": "power",
                  "value": null,
                  "power": 1,
                  "args": [
                    {
                      "op": "x",
                      "value": null,
                      "power": null,
                      "args": []
                    }
                  ]
                }
              ]
            }
          ]
        },
        "neutron": {
          "op": "constant",
          "value": -1.1914318087498952,
          "power": null,
          "args": []
        }
      },
      {
        "direction": 4,
        "contact": null,
        "proton": {
          "op": "multiply",
          "value": null,
          "power": null,
          "args": [
            {
              "op": "constant",
              "value": 0.3105803630809838,
              "power": null,
              "args": []
            },
            {
              "op": "power",
              "value": null,
              "power": 1,
              "args": [
                {
                  "op": "x",
                  "value": null,
                  "power": null,
                  "args": []
                }
              ]
            }
          ]
        },
        "neutron": {
          "op": "add",
          "value": null,
          "power": null,
          "args": [
            {
              "op": "constant",
              "value": 2.1047953789260543,
              "power": null,
              "args": []
            },
            {
              "op": "multiply",
              "value": null,
              "power": null,
              "args": [
                {
                  "op": "constant",
                  "value": -1.939854735452926,
                  "power": null,
                  "args": []
                },
                {
                  "op": "power",
                  "value": null,
                  "power": 1,
                  "args": [
                    {
                      "op": "x",
                      "value": null,
                      "power": null,
                      "args": []
                    }
                  ]
                }
              ]
            }
          ]
        }
      },
      {
        "direction": 5,
        "contact": null,
        "proton": {
          "op": "constant",
          "value": -1.309556462242476,
          "power": null,
          "args": []
        },
        "neutron": {
          "op": "add",
          "value": null,
          "power": null,
          "args": [
            {
              "op": "constant",
              "value": -1.5522308837663732,
              "power": null,
              "args": []
            },
            {
              "op": "multiply",
              "value": null,
              "power": null,
              "args": [
                {
                  "op": "constant",
                  "value": -3.575709952573669,
                  "power": null,
                  "args": []
                },
                {
                  "op": "power",
                  "value": null,
                  "power": 1,
                  "args": [
                    {
                      "op": "x",
                      "value": null,
                      "power": null,
                      "args": []
                    }
                  ]
                }
              ]
            }
          ]
        }
      },
      {
        "direction": 6,
        "contact": null,
        "proton": {
          "op": "add",
          "value": null,
          "power": null,
          "args": [
            {
              "op": "constant",
              "value": -1.9567446612461206,
              "power": null,
              "args": []
            },
            {
              "op": "multiply",
              "value": null,
              "power": null,
              "args": [
                {
                  "op": "constant",
                  "value": 2.422121408590095,
                  "power": null,
                  "args": []
                },
                {
                  "op": "power",
                  "value": null,
                  "power": 1,
                  "args": [
                    {
                      "op": "x",
                      "value": null,
                      "power": null,
                      "args": []
                    }
                  ]
                }
              ]
            },
            {
              "op": "multiply",
              "value": null,
              "power": null,
              "args": [
                {
                  "op": "constant",
                  "value": 1.5263230012879028,
                  "power": null,
                  "args": []
                },
                {
                  "op": "power",
                  "value": null,
                  "power": 2,
                  "args": [
                    {
                      "op": "x",
                      "value": null,
                      "power": null,
                      "args": []
                    }
                  ]
                }
              ]
            }
          ]
        },
        "neutron": {
          "op": "constant",
          "value": -3.4579317786517905,
          "power": null,
          "args": []
        }
      },
      {
        "direction": 7,
        "contact": null,
        "proton": {
          "op": "constant",
          "value": -2.766390167259012,
          "power": null,
          "args": []
        },
        "neutron": {
          "op": "multiply",
          "value": null,
          "power": null,
          "args": [
            {
              "op": "constant",
              "value": 1.1521564371851962,
              "power": null,
              "args": []
            },
            {
              "op": "power",
              "value": null,
              "power": 1,
              "args": [
                {
                  "op": "x",
                  "value": null,
                  "power": null,
                  "args": []
                }
              ]
            }
          ]
        }
      },
      {
        "direction": 8,
        "contact": null,
        "proton": {
          "op": "constant",
          "value": 2.632538292427294,
          "power": null,
          "args": []
        },
        "neutron": {
          "op": "constant",
          "value": -3.6785348067014976,
          "power": null,
          "args": []
        }
      },
      {
        "direction": 10,
        "contact": null,
        "proton": {
          "op": "constant",
          "value": 3.2793779288317104,
          "power": null,
          "args": []
        },
        "neutron": {
          "op": "constant",
          "value": 1.3957269794478728,
          "power": null,
          "args": []
        }
      },
      {
        "direction": 13,
        "contact": null,
        "proton": {
          "op": "constant",
          "value": -0.14353890464192132,
          "power": null,
          "args": []
        },
        "neutron": {
          "op": "multiply",
          "value": null,
          "power": null,
          "args": [
            {
              "op": "constant",
              "value": -1.1659878086680981,
              "power": null,
              "args": []
            },
            {
              "op": "power",
              "value": null,
              "power": 1,
              "args": [
                {
                  "op": "x",
                  "value": null,
                  "power": null,
                  "args": []
                }
              ]
            }
          ]
        }
      }
    ],
    "exchanges": [
      {
        "kind": "scalar",
        "mass_GeV": 8.965634346444089,
        "chi": [
          -0.0004296274039712117,
          0.0
        ],
        "proton": [
          -0.000383614979174018,
          0.0
        ],
        "neutron": [
          -8.442781546169265e-05,
          0.0
        ],
        "intermediate_GeV": null,
        "second_intermediate_GeV": null,
        "kappa_GeV": null
      },
      {
        "kind": "scalar",
        "mass_GeV": 2.0199973761770065,
        "chi": [
          0.0,
          -0.0008393457248446042
        ],
        "proton": [
          -0.00023240935964204557,
          0.0
        ],
        "neutron": [
          9.314222415596451e-05,
          0.0
        ],
        "intermediate_GeV": null,
        "second_intermediate_GeV": null,
        "kappa_GeV": null
      },
      {
        "kind": "scalar",
        "mass_GeV": 27.369628564472652,
        "chi": [
          0.0,
          0.0003052531920342756
        ],
        "proton": [
          0.0,
          -3.879097632027806e-05
        ],
        "neutron": [
          0.0,
          0.00030375650382814714
        ],
        "intermediate_GeV": null,
        "second_intermediate_GeV": null,
        "kappa_GeV": null
      }
    ],
    "halo": {
      "scenario": "SHM",
      "rho_GeV_cm3": 0.3,
      "v0_kms": 220.0,
      "vesc_kms": 544.0,
      "vlab_kms": 232.0
    },
    "population": {
      "mode": "conditional",
      "incoming_mass_fraction": 1.0,
      "total_mass_fraction": 1.0,
      "initial_excited_number_fraction": 0.5,
      "age_seconds": 0.0,
      "lifetime_seconds": null,
      "decay_model": "specified_lifetime"
    },
    "max_degree": 2
  },
  "selected_signal_count": 0.9710769117843593,
  "amplitude_scale": 244.8478664001181,
  "population": {
    "mode": "conditional",
    "incoming_mass_fraction": 1.0,
    "log_incoming_mass_fraction": 0.0,
    "status": "conditional_assumption",
    "fixed_particle_normalization": false,
    "relic_density_predicted": false
  },
  "normalization": "profiled_amplitude",
  "profile_limit_active": false,
  "unitarity_summary": {
    "status": "passed_tested_hard_gate",
    "measured_norm": 1.0801310909277514e-05,
    "limit": 0.5,
    "margin": 0.4999891986890907,
    "witness": {
      "nucleon": "proton",
      "kinetic_GeV": 0.5,
      "sqrt_s_GeV": 590.1372531173437,
      "J": 1.0,
      "bound": 4.4114376278152055e-08,
      "Jmax": 8,
      "quadrature_order": 128,
      "quadrature": 7.65214761388818e-15,
      "hermiticity": 1.5973080339522565e-16,
      "reconstruction": 4.597477643250116e-10,
      "forward_reconstruction": 4.597477612336732e-10,
      "reverse_reconstruction": 4.597477643250116e-10,
      "channel_dimension": 8
    },
    "policy_hash": "7a85333f6168e0fd58123e691fcddbff6db069b685e98bc8f85adf0e4fe26cb5",
    "channels": {
      "scope": "minimal_nucleon_tree",
      "separate_charge_sectors": [
        "proton",
        "neutron"
      ],
      "dark_states": 2,
      "included": [
        "chi_1 N -> chi_2 N",
        "chi_2 N -> chi_1 N"
      ],
      "diagonal_tree_amplitudes": "explicitly_zero_by_run_hypothesis",
      "omitted": "additional elastic interactions, other species, hadronic production, crossed high-energy channels, radiation",
      "loop_diagonal_zero_assumed": false,
      "full_s_matrix_certificate": false
    },
    "continuous_energy_certificate": false,
    "full_s_matrix_certificate": false
  },
  "normalization_cap": {
    "selected_count": 2080849655.1751907,
    "profile_upper": 100.0,
    "active": false,
    "maximum_amplitude_scale": 11334173.622842954,
    "meaning": "Hard feasible interval, not a penalty or repair of fixed-particle normalization"
  },
  "fitted_partial_wave": 1.0801310909277514e-05,
  "fit_feedback_summary": {
    "q": 8.636877852040243,
    "q_bins": 8.611133464668372,
    "q_aux": 0.02574438737199536,
    "reconstruction_error": 1.2434497875801753e-13,
    "auxiliary_nll": 1.6261859038674196,
    "auxiliary_nll_null": 1.6390580975534172,
    "samples": [
      {
        "name": "science",
        "layout": "S1c_log10S2c",
        "shape": [
          17,
          56
        ],
        "totals": {
          "nll": 361.53122616397167,
          "nll_null": 365.8469291248792,
          "delta_q": 8.63140592181505,
          "observed": 1710,
          "expected": 1714.7385197708052,
          "expected_null": 1714.5978176106557
        }
      },
      {
        "name": "prompt",
        "layout": "S1c_log10S2c",
        "shape": [
          17,
          56
        ],
        "totals": {
          "nll": 101.83725119397272,
          "nll_null": 101.83138274498735,
          "delta_q": -0.0117368979707516,
          "observed": 66,
          "expected": 66.03627693071043,
          "expected_null": 66.03634536289437
        }
      },
      {
        "name": "delayed",
        "layout": "S1c_log10S2c",
        "shape": [
          17,
          56
        ],
        "totals": {
          "nll": 98.4655423175886,
          "nll_null": 98.46175075657415,
          "delta_q": -0.007583122028891713,
          "observed": 55,
          "expected": 50.49101689335019,
          "expected_null": 50.48689596997046
        }
      },
      {
        "name": "AC_UDT",
        "layout": "indexed_control",
        "shape": [
          1
        ],
        "totals": {
          "nll": 1.732191214886226,
          "nll_null": 1.73180140915575,
          "delta_q": -0.0007796114609518456,
          "observed": 3,
          "expected": 1.9613862941591154,
          "expected_null": 1.9621228282340133
        }
      },
      {
        "name": "MSSI_disjoint",
        "layout": "indexed_control",
        "shape": [
          12
        ],
        "totals": {
          "nll": 12.696033010638551,
          "nll_null": 12.695946597795507,
          "delta_q": -0.00017282568608731862,
          "observed": 25,
          "expected": 24.96374530179119,
          "expected_null": 24.969082866269105
        }
      }
    ],
    "worst_residuals": [
      {
        "sample": "delayed",
        "bin": 34,
        "observed": 4.0,
        "expected": 0.5690048197200701,
        "residual": 2.956229951044809,
        "delta_q": -0.005027621103282698,
        "nll": 6.002524147595581,
        "ix": 0,
        "iy": 34,
        "S1c_edges": [
          3.0,
          20.0
        ],
        "log10S2c_edges": [
          3.6,
          3.625
        ]
      },
      {
        "sample": "prompt",
        "bin": 19,
        "observed": 1.0,
        "expected": 0.01134065335291943,
        "residual": 2.6422346681546784,
        "delta_q": 0.018696630071850073,
        "nll": 4.490702020799231,
        "ix": 0,
        "iy": 19,
        "S1c_edges": [
          3.0,
          20.0
        ],
        "log10S2c_edges": [
          3.225,
          3.25
        ]
      },
      {
        "sample": "delayed",
        "bin": 324,
        "observed": 1.0,
        "expected": 0.01172416250789411,
        "residual": 2.6297633192388017,
        "delta_q": 0.013293434678998572,
        "nll": 4.457827557606939,
        "ix": 5,
        "iy": 44,
        "S1c_edges": [
          100.0,
          125.0
        ],
        "log10S2c_edges": [
          3.8500000000000005,
          3.875
        ]
      },
      {
        "sample": "science",
        "bin": 330,
        "observed": 9.0,
        "expected": 18.60922243419143,
        "residual": -2.4784382346690177,
        "delta_q": -0.03245630775473529,
        "nll": 5.098134325590133,
        "ix": 5,
        "iy": 50,
        "S1c_edges": [
          100.0,
          125.0
        ],
        "log10S2c_edges": [
          4.0,
          4.025
        ]
      },
      {
        "sample": "science",
        "bin": 204,
        "observed": 2.0,
        "expected": 0.18754261726001717,
        "residual": 2.4171616880425075,
        "delta_q": 0.027399496256432343,
        "nll": 4.228188132510306,
        "ix": 3,
        "iy": 36,
        "S1c_edges": [
          60.0,
          80.0
        ],
        "log10S2c_edges": [
          3.6500000000000004,
          3.6750000000000003
        ]
      },
      {
        "sample": "delayed",
        "bin": 332,
        "observed": 4.0,
        "expected": 0.9736876989902727,
        "residual": 2.29151644150204,
        "delta_q": 0.001305244373003056,
        "nll": 4.258400186705469,
        "ix": 5,
        "iy": 52,
        "S1c_edges": [
          100.0,
          125.0
        ],
        "log10S2c_edges": [
          4.050000000000001,
          4.075
        ]
      },
      {
        "sample": "science",
        "bin": 61,
        "observed": 1.0,
        "expected": 0.03288360770990572,
        "residual": 2.212539083942235,
        "delta_q": -0.0007261964890483696,
        "nll": 3.4476645989859724,
        "ix": 1,
        "iy": 5,
        "S1c_edges": [
          20.0,
          40.0
        ],
        "log10S2c_edges": [
          2.875,
          2.9
        ]
      },
      {
        "sample": "science",
        "bin": 888,
        "observed": 1.0,
        "expected": 0.034822909772961874,
        "residual": 2.187374084041162,
        "delta_q": 8.627720449896643,
        "nll": 3.392302691767457,
        "ix": 15,
        "iy": 48,
        "S1c_edges": [
          500.0,
          550.0
        ],
        "log10S2c_edges": [
          3.95,
          3.9750000000000005
        ]
      }
    ],
    "largest_gains": [
      {
        "sample": "science",
        "bin": 888,
        "observed": 1.0,
        "expected": 0.034822909772961874,
        "residual": 2.187374084041162,
        "delta_q": 8.627720449896643,
        "nll": 3.392302691767457,
        "ix": 15,
        "iy": 48,
        "S1c_edges": [
          500.0,
          550.0
        ],
        "log10S2c_edges": [
          3.95,
          3.9750000000000005
        ]
      },
      {
        "sample": "science",
        "bin": 895,
        "observed": 0.0,
        "expected": 0.07445131958243734,
        "residual": -0.3858790473255508,
        "delta_q": 1.126970895986473,
        "nll": 0.07445131958243734,
        "ix": 15,
        "iy": 55,
        "S1c_edges": [
          500.0,
          550.0
        ],
        "log10S2c_edges": [
          4.125,
          4.15
        ]
      },
      {
        "sample": "science",
        "bin": 894,
        "observed": 0.0,
        "expected": 0.028420945201714086,
        "residual": -0.23841537367256369,
        "delta_q": 0.4694173861962608,
        "nll": 0.028420945201714086,
        "ix": 15,
        "iy": 54,
        "S1c_edges": [
          500.0,
          550.0
        ],
        "log10S2c_edges": [
          4.1000000000000005,
          4.125
        ]
      },
      {
        "sample": "science",
        "bin": 893,
        "observed": 0.0,
        "expected": 0.025652260838234294,
        "residual": -0.22650501468282902,
        "delta_q": 0.15446477984696047,
        "nll": 0.025652260838234294,
        "ix": 15,
        "iy": 53,
        "S1c_edges": [
          500.0,
          550.0
        ],
        "log10S2c_edges": [
          4.075,
          4.1000000000000005
        ]
      },
      {
        "sample": "science",
        "bin": 223,
        "observed": 3.0,
        "expected": 7.880660301638053,
        "residual": -1.991613457823773,
        "delta_q": 0.03606123243313064,
        "nll": 3.4791846859161084,
        "ix": 3,
        "iy": 55,
        "S1c_edges": [
          60.0,
          80.0
        ],
        "log10S2c_edges": [
          4.125,
          4.15
        ]
      },
      {
        "sample": "delayed",
        "bin": 895,
        "observed": 0.0,
        "expected": 0.002186101472165031,
        "residual": -0.06612263564264556,
        "delta_q": 0.03318443454404544,
        "nll": 0.002186101472165031,
        "ix": 15,
        "iy": 55,
        "S1c_edges": [
          500.0,
          550.0
        ],
        "log10S2c_edges": [
          4.125,
          4.15
        ]
      },
      {
        "sample": "science",
        "bin": 213,
        "observed": 20.0,
        "expected": 14.31507956956398,
        "residual": 1.4166545806646615,
        "delta_q": 0.030123685521445953,
        "nll": 3.424426090132754,
        "ix": 3,
        "iy": 45,
        "S1c_edges": [
          60.0,
          80.0
        ],
        "log10S2c_edges": [
          3.875,
          3.9000000000000004
        ]
      },
      {
        "sample": "science",
        "bin": 222,
        "observed": 7.0,
        "expected": 11.735298699832526,
        "residual": -1.4956341558488826,
        "delta_q": 0.029788050144119893,
        "nll": 3.022251081749122,
        "ix": 3,
        "iy": 54,
        "S1c_edges": [
          60.0,
          80.0
        ],
        "log10S2c_edges": [
          4.1000000000000005,
          4.125
        ]
      }
    ],
    "largest_losses": [
      {
        "sample": "science",
        "bin": 890,
        "observed": 0.0,
        "expected": 0.15063689303859418,
        "residual": -0.5488841280973502,
        "delta_q": -0.2921551281953653,
        "nll": 0.15063689303859418,
        "ix": 15,
        "iy": 50,
        "S1c_edges": [
          500.0,
          550.0
        ],
        "log10S2c_edges": [
          4.0,
          4.025
        ]
      },
      {
        "sample": "science",
        "bin": 891,
        "observed": 0.0,
        "expected": 0.13211046198558027,
        "residual": -0.5140242445363453,
        "delta_q": -0.23718410849438762,
        "nll": 0.13211046198558027,
        "ix": 15,
        "iy": 51,
        "S1c_edges": [
          500.0,
          550.0
        ],
        "log10S2c_edges": [
          4.025,
          4.050000000000001
        ]
      },
      {
        "sample": "science",
        "bin": 889,
        "observed": 0.0,
        "expected": 0.09662996532078864,
        "residual": -0.4396133876960269,
        "delta_q": -0.19032590830581145,
        "nll": 0.09662996532078864,
        "ix": 15,
        "iy": 49,
        "S1c_edges": [
          500.0,
          550.0
        ],
        "log10S2c_edges": [
          3.9750000000000005,
          4.0
        ]
      },
      {
        "sample": "science",
        "bin": 834,
        "observed": 0.0,
        "expected": 0.09094492957390969,
        "residual": -0.4264854735484192,
        "delta_q": -0.18186576025841783,
        "nll": 0.09094492957390969,
        "ix": 14,
        "iy": 50,
        "S1c_edges": [
          450.0,
          500.0
        ],
        "log10S2c_edges": [
          4.0,
          4.025
        ]
      },
      {
        "sample": "science",
        "bin": 835,
        "observed": 0.0,
        "expected": 0.07257774788449892,
        "residual": -0.38099277653125896,
        "delta_q": -0.14511797672695628,
        "nll": 0.07257774788449892,
        "ix": 14,
        "iy": 51,
        "S1c_edges": [
          450.0,
          500.0
        ],
        "log10S2c_edges": [
          4.025,
          4.050000000000001
        ]
      },
      {
        "sample": "science",
        "bin": 833,
        "observed": 0.0,
        "expected": 0.06421043803825964,
        "residual": -0.35835858588363595,
        "delta_q": -0.12840115065650506,
        "nll": 0.06421043803825964,
        "ix": 14,
        "iy": 49,
        "S1c_edges": [
          450.0,
          500.0
        ],
        "log10S2c_edges": [
          3.9750000000000005,
          4.0
        ]
      },
      {
        "sample": "science",
        "bin": 946,
        "observed": 0.0,
        "expected": 0.041184682940102406,
        "residual": -0.28700063742125176,
        "delta_q": -0.08161762433582567,
        "nll": 0.041184682940102406,
        "ix": 16,
        "iy": 50,
        "S1c_edges": [
          550.0,
          600.0
        ],
        "log10S2c_edges": [
          4.0,
          4.025
        ]
      },
      {
        "sample": "science",
        "bin": 947,
        "observed": 0.0,
        "expected": 0.04141149990136988,
        "residual": -0.28778985354376163,
        "delta_q": -0.08051735860285257,
        "nll": 0.04141149990136988,
        "ix": 16,
        "iy": 51,
        "S1c_edges": [
          550.0,
          600.0
        ],
        "log10S2c_edges": [
          4.025,
          4.050000000000001
        ]
      }
    ]
  },
  "fit_feedback_ref": {
    "path": "work/physics/d473c7ddbf60582910c95ce536894051fcf1412f4b9b2127f30fce01d16334ea.json",
    "hash": "3a9dbf7b59ab04f957fbf51259f9f95d2d60bc7b89031d287ace678f6e4a7f73"
  },
  "complexity": {
    "version": "evaluated-structural-cost-2",
    "score": 35.5,
    "components": {
      "covariants": 9,
      "polynomial_slots": 23,
      "exchange_blocks": 3,
      "mass_scale": 1,
      "normalization_scale": 1,
      "transition_splitting": 1
    },
    "coordinate_dependent": true,
    "optimizer_subset_dependent": false,
    "seed_dependent": false,
    "definition": "evaluated nonzero native covariants + 0.5 real polynomial slots + 4 exchanges + mass + normalization + nonzero splitting; fixed and optimized slots charged alike; not AIC/BIC",
    "equivalence_scope": "exact polynomial algebra and identical-covariant grouping; not a general on-shell/basis quotient"
  }
}
```

主搜索：
```json
{
  "assistant_calls": 0,
  "completed": 680,
  "converged_profiles": 53,
  "mock_calls": 20,
  "optimizer_evaluations": 4037,
  "provider_failures": 0,
  "real_api_calls": 0,
  "received_api_responses": 0,
  "reported_tokens": {
    "input_tokens": 0,
    "output_tokens": 0,
    "total_tokens": 0
  },
  "reserved": {
    "de": 300,
    "physics": 300,
    "profile": 60,
    "provider": 20
  },
  "reserved_api_calls": 0,
  "reserved_output_tokens": 0,
  "reserved_profile_evaluations": 300000,
  "successful_api_responses": 0,
  "toys": 0,
  "transport_attempts": 0,
  "unresolved": 0,
  "usage_incomplete": false
}
```
历史诊断：
```json
{
  "reserved": {
    "provider": 0,
    "de": 0,
    "physics": 13,
    "profile": 18
  },
  "completed": 31,
  "unresolved": 0,
  "mock_calls": 0,
  "assistant_calls": 0,
  "reserved_api_calls": 0,
  "successful_api_responses": 0,
  "received_api_responses": 0,
  "transport_attempts": 0,
  "provider_failures": 0,
  "real_api_calls": 0,
  "usage_incomplete": false,
  "reported_tokens": {
    "input_tokens": 0,
    "output_tokens": 0,
    "total_tokens": 0
  },
  "reserved_output_tokens": 0,
  "reserved_profile_evaluations": 90000,
  "optimizer_evaluations": 923,
  "converged_profiles": 12,
  "toys": 0
}
```
追加优化：
```json
{
  "reserved": {
    "provider": 0,
    "de": 200,
    "physics": 200,
    "profile": 161
  },
  "completed": 561,
  "unresolved": 0,
  "mock_calls": 0,
  "assistant_calls": 0,
  "reserved_api_calls": 0,
  "successful_api_responses": 0,
  "received_api_responses": 0,
  "transport_attempts": 0,
  "provider_failures": 0,
  "real_api_calls": 0,
  "usage_incomplete": false,
  "reported_tokens": {
    "input_tokens": 0,
    "output_tokens": 0,
    "total_tokens": 0
  },
  "reserved_output_tokens": 0,
  "reserved_profile_evaluations": 805000,
  "optimizer_evaluations": 9444,
  "converged_profiles": 130,
  "toys": 0
}
```

## 可重复执行与结论边界

检查脚本支持 `screen`、`resume_screen`、`controls`、`refine`、`audit`、`audit_refine` 模式；重新搜索不可覆盖现有目录。报告生成命令：`.venv/bin/python benchmarks/three_spin_cpl20_report_20261023.py`。

源码 `2401d6d0166113650c24c71c121e29f3287f344db064573f9cfbeb43ff08106c`；evaluator `deterministic-evaluator-0.23.1`。
数据 `7a59d16e50a64c24278c0e408ab5174a55b9c7e81a5903e5ae9c1e4580b3685e`；背景 `bd75c5955c60dd88396f02c56bc99796d818665c9963a9aaa6979fe0d4de2e3d`。
`approximate_recast`，`global_pvalue=null`。没有新的实验背景验证、搜索校准显著性、自旋测量或 UV 粒子身份结论。
完整输入契约见 protocol.json / screen/contract.json，完成后续跑一致性见 completed_resume_check.json。
