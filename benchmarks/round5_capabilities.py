"""Render the inspected capability record; statuses are scoped, never a done flag."""
from pathlib import Path
import csv,json
ROOT=Path(__file__).resolve().parents[1]
rows=[]
def row(name,implementation,integration,validation,level,scope,source,evidence,blocker,priority):
    rows.append(dict(capability=name,implementation_status=implementation,integration_status=integration,
      validation_status=validation,evidence_level=level,supported_scope=scope,source_location=source,
      test_and_runtime_evidence=evidence,remaining_blocker=blocker,priority=priority))
core='src/dm_discovery/'
p1='benchmarks/round5_physics_verified/benchmark_comparison.csv'
sm='portal_evaluations/synthetic_test/20260914T131155Z-ee2a7727/result.json'
joint='joint_physics_runs/synthetic_test/20260914T131155Z-5a0c6a41'
old='logs/round5/historical_entity_audit.json'
row('NR operator selection','present','main_pipeline','verified_in_scope','contract + independent implementation',
 'O1/O4/O6/O10/O11; <=2 terms, supported backend required; not field generation',core+'schemas.py; '+core+'grammar.py',
 'tests/test_pipeline.py; '+p1+'; '+old,'No general operator enumeration; restricted kinematics', 'maintenance')
row('Six nucleon Lagrangian templates','present','main_pipeline','verified_in_scope','independent complex amplitude + analytic LO',
 'Dirac SS/VV/AA/SP/PS/PP d6; real GeV^-2 p/n coefficients; at most two terms, SS+VV rejected',core+'matching.py:compile_model',
 'tests/test_pipeline.py:test_matching_complex_amplitudes_not_just_squared; '+p1+'; '+old,
 'Not quark/EW invariants or arbitrary symbolic generation; higher NR orders omitted','maintenance')
row('Arbitrary field/representation/symmetry generator','absent','not_integrated','unsupported','source audit',
 'Only fixed nucleon fields and new fixed chi/H contraction are accepted',core+'schemas.py; '+core+'sm_portal.py',
 'tests/test_round5_connections.py:test_portal_representation_and_unvalidated_copy_rejected','Need invariant enumeration, Lorentz/gauge contraction basis and matching','P3-extension')
row('Dirac fermion actual calculation','present','main_pipeline','verified_in_scope','exact spinors vs independent Pauli/Dirac trace',
 'spin1/2 Dirac bilinears -> LO NR -> supported rates/counts; fixed CP-even portal also runs',core+'matching.py:exact_bilinear_amplitude; '+core+'sm_portal.py',
 p1+'; benchmarks/round5_portal_final/benchmark_comparison.csv; '+sm,'No generic fermionic BSM model space','maintenance')
row('Majorana DM','partial','not_integrated','unsupported','schema + explicit rejection',
 'Schema enum only; VV rejected by schema, all Majorana physics rejected by validate_physics',core+'schemas.py; '+core+'physics.py:validate_physics',
 'tests/test_physics.py; source rejection path','No Majorana amplitude normalization/matching/rate support','P3-extension')
row('Scalar DM','absent','not_integrated','unsupported','schema rejection',
 'dm_spin fixed .5; SM Higgs being scalar does not implement scalar DM',core+'schemas.py; '+core+'sm_portal.py',
 'docs/model_schema.json; docs/higgs_portal_schema.json','Need scalar amplitudes and NR response mapping','P3-extension')
row('Two dark states','partial','main_pipeline','verified_in_scope','analytic two-body phase space',
 'Phenomenological constant off-diagonal O1 transition in Helm, |delta|<=100keV and |delta|/m<=1e-3; excited fraction explicit',core+'physics.py:recoil_endpoints,vmin,validate_physics',
 'tests/test_physics.py:test_inelastic_phase_space_and_endpoints; tests/test_physics.py:test_threshold_exothermic_and_transverse',
 'No two-state field Lagrangian/mass matrix/mixing; no general inelastic operator matching','P3-extension')
row('Fixed SM-invariant d5 Higgs portal','present','main_pipeline','verified_in_scope','representation/dimension checks + independent analytic forward comparison',
 'chi Dirac(1,1,0), H(1,2,1/2), real C, CP-even chi_bar chi Hdagger H; new portal-evaluate CLI',core+'sm_portal.py; '+core+'cli.py',
 'tests/test_round5_connections.py; benchmarks/round5_portal_final; '+sm,
 'One fixed template only; tree EW/LO QCD/isospin-symmetric one-body assumptions; no full uncertainty budget','P3-completed-in-scope')
row('Explicit mediator renormalizable branch d<=4','absent','not_integrated','unsupported','source audit',
 'Target only; SM Higgs exchange in a nonrenormalizable d5 portal is not this branch',core+'schemas.py; '+core+'sm_portal.py',
 'docs/PHYSICS.md','Need explicit new mediator potential, masses/mixing and amplitudes','P3-extension')
row('SM-invariant complete EFT d<=7','partial','not_integrated','unsupported','dimension audit',
 'Only one SM d5 invariant; old nucleon contact dimension6. Post-EW mq-weighted dimension7 terms are not SM d7 coverage',core+'sm_portal.py:compile_portal; '+core+'matching.py',
 'docs/PHYSICS.md; tests/test_round5_connections.py:test_portal_fields_dimension_mass_and_heavy_quark_matching',
 'No generic d6/d7 SM operator basis; O10/O11 labels have no mass-dimension meaning','P3-extension')
row('Amplitude computation method','present','main_pipeline','verified_in_scope','analytic templates validated by exact numerical spinors',
 'Production evaluates fixed analytic matching factors; exact spinor functions executed in benchmarks/tests, not symbolic CAS at every point',core+'matching.py; '+core+'sm_portal.py:portal_amplitude',
 p1+'; benchmarks/round5_portal_final/benchmark_comparison.csv','No FeynRules/FeynCalc or arbitrary Lagrangian amplitude generator','maintenance')
row('SM quark/gluon and heavy thresholds','present','main_pipeline','verified_in_scope','LO trace anomaly and published scalar SI formula',
 'Portal tree h exchange; mq qbar q; c,b,t -> -alpha_s G2/(12pi) each; fN=light+2/9 fTG',core+'sm_portal.py:compile_portal',
 'benchmarks/round5_portal_final; '+sm,'Only this CP-even scalar channel at LO, fixed light central inputs; no scale-dependent thresholds/NLO','P3-completed-in-scope')
row('Generic electroweak/hadronic RG','absent','not_integrated','unsupported','source audit',
 'DirectDM remains isolated compatibility probe; portal uses retained-LO mass-weighted scalar invariance only',core+'backend_audit.py; '+core+'sm_portal.py',
 'docs/PHYSICS.md; benchmarks/directdm_probe.json; benchmarks/directdm_legacy_probe.json','No integrated RG solver, anomalous-dimension evolution, general hadronic matching','P3-extension')
row('DirectDM limited vector-charge probe','present','standalone','verified_in_scope','three analytic quark vector-charge checks in isolated legacy environment',
 'DirectDM2.2.2: up/down vector inputs reproduce c1p=2Cu+Cd and c1n=Cu+2Cd; modern-environment ODE-warning attempt preserved',
 'benchmarks/probe_directdm_legacy.py; benchmarks/probe_directdm.py','benchmarks/directdm_legacy_probe.json; benchmarks/directdm_probe.json',
 'Not proof of RG/threshold accuracy and not connected to production ModelSpec','maintenance')
row('Helm natural Xe O1','present','main_pipeline','verified_in_scope','independent absolute rate + count quadrature',
 '9 natural isotopes with atom/mass fractions; elastic O1 and special O1 transitions; finite synthetic grid .05..38keV with per-point q/contact guard',core+'physics.py:recoil_rate',
 p1+'; tests/test_physics.py','Helm phenomenology; not high-energy LZ nuclear/detector certification','P1-completed-in-scope')
row('Helm natural Xe O11/O1+O11','present','main_pipeline','verified_in_scope','independent Pauli trace and rate',
 'Elastic spin1/2 DM; O11 couples scalar nucleon density; O1/O11 unpolarized interference is exactly zero',core+'physics.py:coherent_squared,recoil_rate',
 p1+'; tests/test_physics.py:test_o11_spin_trace_and_zero_cross_interference','Does not independently validate nuclear-spin O4/O6/O10','P1-completed-in-scope')
row('Archive Xe129/Xe131 five NR operators','present','main_pipeline','verified_in_scope','adapter/publisher comparison + charge limit + internal numerical checks',
 'Pure isotope, elastic, 0<E<=38keV, q<=min(qmax,.1Lambda,.1mchi); O1/O4/O6/O10/O11 <=2 terms',core+'nuclear_backend.py; '+core+'response_worker.py',
 'tests/test_pipeline.py; logs/round5/archive_forward.log; '+old,
 'No independent nuclear many-body validation; rounded inputs have unresolved precision/cancellation issues','P1')
row('Archive natural Xe mixture/high energy','absent','not_integrated','blocked','release inventory + domain rejection',
 'Cannot sum complete natural Xe using this backend; Xe124/126 missing; high energy and excitation unsupported',core+'schemas.py:ScanConfig; '+core+'nuclear_backend.py:prepare_archive',
 'benchmarks/nuclear_precision_audit.json; tests/test_pipeline.py:test_archive_domain_and_no_silent_fallback',
 'Need full isotope/energy responses and experimental-domain benchmark; missing contributions cannot be zeroed','P1/P2')
row('Independent p/n and interference','present','main_pipeline','verified_in_scope','complex amplitude sign + quadratic response tests + actual fit records',
 'Signed p/n in low-energy NR/nucleon fit; p/n interference, O4/O6 cross term; other supported vanishing cross terms treated explicitly',core+'search.py:parameter_model; '+core+'nuclear_backend.py:amplitude_squared',
 'tests/test_pipeline.py:test_AA_PP_relative_sign_interference; '+old,
 'Not available as independent freedoms in the SM portal; cancellation precision restricts scientific ranking','P1')
row('Cancellation numerical failure handling','present','main_pipeline','verified_in_scope','historical failure + 80-digit arithmetic + nearby cases',
 'Negative complete O11 response rejected; no abs/clipping/PSD; failure is not exclusion or zero likelihood',core+'nuclear_backend.py:rate; '+core+'search.py',
 'benchmarks/round5_physics_verified/cancellation_diagnostic.json; tests/test_pipeline.py:test_invalid_parameter_response_is_recorded_not_zero_signal',
 'Underlying archived coefficient precision is unresolved; failure coverage remains','P1')
row('Positive-small nuclear precision bound','partial','main_pipeline','blocked','directed all-grid-positive counterexample + reliability propagation',
 'Entire stored grid positive but min cancellation ratio2.20e-8; accuracy_unverified and precision_inference_eligible=false saved',core+'nuclear_backend.py:reliability; '+core+'pipeline.py; '+core+'search.py',
 'logs/round5/cancellation_forward/result.json; tests/test_round5_connections.py:test_positive_archive_cancellation_is_not_precision_certification',
 'No justified coefficient-error bound or independent high-precision nuclear response; cannot claim robust precision ranking','P1')
row('Halo units and extreme-value stability','present','main_pipeline','verified_in_scope','analytic limits + independent angular/quadrature reference',
 'v/c internal, eta inverse dimensionless velocity, final events/kg/day/keV; explicit halo domain',core+'physics.py:eta,speed_pdf',
 'tests/test_halo_stability.py; benchmarks/round5_physics_verified; historical 378-point diagnostic retained',
 'Finite checks do not certify continuous entire parameter domain; halo fixed in current fits','maintenance')
row('LZ real observations/backgrounds','partial','not_integrated','blocked','official paper metadata + bounded access logs',
 'Paper/supplement and aggregate sample counts known; no downloaded event/count likelihood payload',core+'audit.py; data/acquisition_round5_network/manifest.json',
 'DATA_AUDIT.md; data/acquisition_round5_summary.json','HEPData403/DOI404; release contents/title/authors/attachments unverified; PDFs and auxiliary inputs unknown','P2')
row('LZ detector/response/likelihood','absent','not_integrated','blocked','four-gate audit',
 'No official NEST migration, shared-veto nuisance or modified high-q response plugged into evaluator',core+'pipeline.py:validate_dataset; '+core+'cli.py',
 'data/acquisition_round5_summary.json; docs/DATA_HANDOFF_CHECKLIST.md','Need sufficient actual signal/response/statistical representation and fixed-model numerical comparison','P2')
row('XENON1T public fixed SI50 benchmark','present','standalone','verified_in_scope','public experimental approximate limit comparison',
 'Full official template over .875..70.125keV, 80 binwise profiles, migration+efficiency and published Neyman envelope',
 'benchmarks/round5_xenon_fixed.py; data/acquisition_round5_xenon',
 'benchmarks/round5_xenon_final/summary.json; benchmarks/round5_xenon_final/limit_comparison.csv',
 'approximate_recast only; not full event likelihood or generic physical-engine validation; no joint external constraint','P2-completed-in-scope')
row('Single-sample strict deterministic chain','present','main_pipeline','verified_in_scope','contract + actual six-stage artifacts',
 'Validated synthetic dataset -> physical signal -> Gaussian migration -> Poisson profile -> coverage; no experimental fallback',core+'pipeline.py; '+core+'data_contract.py',
 'tests/test_contract_round4.py; '+old+'; '+sm,'Detector/background fixtures remain synthetic','maintenance')
row('Unbinned statistical component','present','standalone','verified_in_scope','independent normalized-PDF/intensity equivalence',
 'Both extended likelihood interfaces exist; main physical fits use binned data',core+'likelihoods.py',
 'tests/test_contract_round4.py:test_extended_pdf_known_normalized_mixture_and_legacy_equivalence','No real event dataset or physical unbinned search integration','P2-extension')
row('Shared-nuisance joint statistical component','present','standalone','verified_in_scope','analytic and independent probability references',
 'Multiple Poisson samples, shared backgrounds and one correlated Gaussian auxiliary; reused by new physical path',core+'joint_likelihood.py; '+core+'joint_runner.py',
 'tests/test_joint_likelihood.py; docs/JOINT_LIKELIHOOD.md','Standalone fixed-template runner still has physics_calls=0; see separate new physical fit row','maintenance')
row('Joint continuous physical fit','present','main_pipeline','verified_in_scope','actual SM->rates->two selections->profile->continuous C optimization',
 'Dedicated joint-physical-fit CLI, one d5 portal, C[0,.8], m0/halo/hadronic fixed; 17 physics/251 statistical evaluations',core+'joint_physics.py; '+core+'cli.py',
 joint+'/attempts/0001.json; tests/test_round5_connections.py; logs/round5/joint_physical_run.log',
 'synthetic only; no general grammar integration, confidence interval, shape nuisance or global calibration','P4-completed-in-scope')
row('Joint likelihood in old scan/agent grammar','absent','not_integrated','unsupported','call-chain audit',
 'Old scan/agent still call single-sample pipeline; new joint path handles one real physical model',core+'search.py; '+core+'cli.py',
 'docs/DETERMINISTIC_PIPELINE.md; '+joint+'/manifest.json','Need structured analysis choice/physical mapping and new calibration for general joint grammar search','P4-extension')
row('Exclusive samples and signal leakage','present','main_pipeline','verified_in_scope','one-source event assignment + exposure conservation',
 'Energy-dependent complementary science/control selection, unique events, nonzero predicted control signal',core+'joint_physics.py:selection_kernels,generate_dataset',
 'tests/test_round5_connections.py:test_exclusive_selection_and_counts_preserve_exposure_once; '+joint+'/dataset.json',
 'Synthetic sample relationship does not prove real LZ sample independence','P4-completed-in-scope')
row('TheoryValidity coverage item','present','main_pipeline','verified_in_scope','declared domain checks only',
 'Checks limited physics applicability; pass is not SM completeness or all theory/external constraints',core+'constraints.py; '+core+'physics.py:validate_physics',
 sm,'No unitarity/vacuum/relic/collider full-model validation','maintenance')
for name,status in [('DirectDetection','blocked'),('RelicDensity','unsupported'),('SolarCapture_IceCube','unsupported'),('IndirectDetection','unsupported'),('Collider','unsupported')]:
    row(name+' external constraint','absent','not_integrated',status,'explicit coverage status',
      'Returns missing_data or unsupported, never an invented pass',core+'constraints.py',sm,
      'Need compatible full model, experiment inputs and validated applicability; XENON benchmark is not a universal constraint plug-in','P4-extension')
row('LLM adaptive proposal/scoring/memory loop','absent','not_integrated','unsupported','provider and memory call-chain audit',
 'LangGraph runs fixed random grammar; recorded memory does not change subsequent proposals; 0 real LLM calls and $0',core+'grammar.py; '+core+'search.py; '+core+'schemas.py:ScanConfig',
 old+'; '+joint+'/manifest.json','No provider/budget authorization or implemented adaptive policy; mock not passed off as real AI','P4-deferred')
row('Persistence/budget/source gate','present','main_pipeline','verified_in_scope','fault injection + actual best-point resume',
 'Durable reservation before physics, recorded best points, source/config/data identity and final recheck; best_point_resume',core+'storage.py; '+core+'search.py; '+core+'joint_physics.py',
 'tests/test_persistence_round4.py; tests/test_round5_connections.py:test_continuous_upstream_fit_and_resume_keep_relations; logs/round5/joint_completed_resume.log',
 'Not exact optimizer population/state recovery; cross-environment bitwise identity not claimed','maintenance')
row('Full strategy calibration','partial','main_pipeline','blocked','old protocol small-toy engineering check',
 'Historical round4 6-toy and round3 20-toy protocols separate; new SM/joint uncalibrated, global_pvalue=null',core+'calibration.py; '+core+'joint_physics.py:run_joint_physics',
 old+'; '+joint+'/manifest.json','New model/proposal/resume/search strategy requires its own full calibration; no discovery p-value','P4-extension')
row('Historical quantities/entity mapping','present','standalone','verified_in_scope','actual run/fit/artifact mapping',
 '237 baseline tests; 39 candidates/36 completed fits +105 calibration fits =141 artifacts; 2631 calls; expanded15 declarations->8 NR operator structures',
 'benchmarks/round5_inventory.py',old,'141 files are fit artifacts, not independent physics validations; no percentage estimate','maintenance')
with (ROOT/'capability_matrix.csv').open('w',newline='') as f:
    w=csv.DictWriter(f,fieldnames=rows[0]);w.writeheader();w.writerows(rows)
print(json.dumps({'rows':len(rows),'output':'capability_matrix.csv'}))
