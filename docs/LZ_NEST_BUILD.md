# LZ 2026 paper-tuned NEST mean-yield reference

This isolated benchmark uses the paper-linked `v2.4.5beta` commit
`19bc9bc063c62961d2f190beec2db16a9e279aa1`, not a moving branch.
The original ZIP and API response are in `data/lz_round9_nest_20260914`.
GCEM v1.13.1 is pinned to `a20b0fc0206ff7d99a96fe4afdfe8205b01c8220`.
Original source files are compared byte-for-byte against both ZIPs on each run.

From the project directory, build without network access or global installation:

```sh
/opt/homebrew/bin/cmake \
  -S data/lz_round9_nest_20260914/original/nest-19bc9bc063c62961d2f190beec2db16a9e279aa1 \
  -B .runtime/nest-lz-round9-20260914/build \
  -DCMAKE_POLICY_VERSION_MINIMUM=3.5 \
  -DFETCHCONTENT_SOURCE_DIR_GCEM="$PWD/data/lz_round9_gcem_20260914/original/gcem-a20b0fc0206ff7d99a96fe4afdfe8205b01c8220" \
  -DFETCHCONTENT_FULLY_DISCONNECTED=ON \
  -DG4=OFF -DBUILD_ROOT=OFF -DBUILD_EXAMPLES=OFF -DBUILD_GARFIELD=OFF \
  -DCMAKE_EXPORT_NO_PACKAGE_REGISTRY=ON \
  -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_FLAGS=-fno-fast-math
/opt/homebrew/bin/cmake --build .runtime/nest-lz-round9-20260914/build --target NESTCore -j 2
.venv/bin/python benchmarks/lz_nest_response.py --output benchmarks/lz_nest_next
```

Output directories must not already exist. Initial CMake compatibility failure,
corrected configuration, build logs, compiler command and binary hashes are saved.
CMake reports version 0.0.0 without Git metadata; the archived commit identifies
the source. Compiler used: AppleClang 14.0.3, C++17, no fast-math.

`nest_lz_means.cpp` passes the 12 NR parameters through `GetYieldNR`, replacing
`p` by the paper's Eq. (5) separately at each energy. It passes 10 ER parameters
through `GetYieldBetaGR` and overrides `RecombOmegaER` with the 8-parameter Eq. (4).
The original library is not edited. The pinned tag's default routines do not
contain these complete paper modifications; the adapter is part of the calculation.
The `LZ_WS2024.hh` header is an older calibration configuration and is not a
verified 2026 detector file. We use its OldW choice and natural-Xe molar mass,
not its old gains, maps or selection as if they were the new release.

The declared mean-yield benchmark is NR 0.5–300 keV and ER 1–300 keV, density
2.90/2.95 g/cm³, field 97 V/cm, explicit isotope A and OldW=true. These density
choices are conditional. Mean corrected observables use paper gains g1=.110
and g2=34.5. ER sigma_p evaluated at NR Nq is only a function-value check: it is
**not an NR fluctuation model**. No GetQuanta/GetS1/GetS2 event simulation runs.

The original 0.5-keV ER probe produced negative raw photons; NEST clipped them.
That failed run is retained as `benchmarks/lz_round9_nest_means_v2_20260914`.
The adapter now rejects ER below 1 keV. This guard is a local tested scope,
not a measured experimental threshold or a statement that every higher point
is calibrated. The independent formula comparison establishes implementation
agreement, not agreement with actual LZ calibration data or a full detector PDF.
