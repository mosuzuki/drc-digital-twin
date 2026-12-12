# Data assimilation laboratory · DA-1

[Interactive lab](https://mosuzuki.github.io/drc-digital-twin/archive-assimilation.html) · [10-second example](https://mosuzuki.github.io/drc-digital-twin/media/assimilation.mp4) · [Frozen scores](../data/assimilation/scores.json) · [Code](../scripts/da)

**Research question.** If only some sites report noisy values, how well can we recover all sites, and when do the intervals become misleading? This synthetic, dimensionless physics experiment is isolated from surveillance, population data and outbreak inference. No disease-specific assumptions or production research parameters changed. Review date 2026-12-12. This is a targeted methods review, without a systematic search or pooled ranking.

## Read the experiment

1. Select the standard network and play. The six time–site diagrams share a cursor. The side panel redraws the current 40-site profile at each step. Compare the background with the update. A single update can worsen realized error.
2. Click an odd site, e.g. 9. Its noisy measurements appear on the line plot for evaluation only. They are absent from the input field. The synthetic truth is available to the evaluator across the entire ring.
3. Switch from 20 to 10 sensors. Return to 20, double the noise, then keep exactly those measurements and tell the estimators the noise SD is only 1.5. Compare the width and coverage of nominal 90% intervals alongside error.
4. Switch estimator to change all fields and the shaded band. The comparison method adds its mean to the site trace and spatial profile. A smoother can use later information and must be evaluated separately from online estimators.

## Methods and evidence

For state x and data y, the predictive distribution integrates the previous posterior against a transition kernel. Filtering multiplies that prior by the current likelihood and normalizes. Smoothing targets p(x_t | y_1:T) with T greater than t. A simulator, an observation operator and a noise model have separate roles. A learned simulator alone does not identify the posterior.

| Approach and sources | Mathematical object and data | Evaluation, resources and reuse limits |
|---|---|---|
| [Classical overview, Carrassi et al.](https://doi.org/10.1002/wcc.535) · [DAPPER](https://github.com/nansencenter/DAPPER) · [NCAR DART](https://github.com/NCAR/DART) | Linear Gaussian Kalman analysis adjusts the prior by gain times innovation. EnKF uses sample cross-covariances. Needs dynamics, sensors and error covariances, no training archive. | CPU ensembles here. Check innovation bias, interval reliability, finite-rank and inflation effects. DAPPER MIT supports rapid method comparison. DART Apache-2.0 provides compiled observation and parallel model interfaces. Both executed. |
| [Particle filters](https://doi.org/10.1002/qj.3551) | Sequential importance weights approximate a non-Gaussian posterior. Resampling and regularization change empirical diversity. | Monitor effective sample size and coverage. Particle requirements can rise sharply with informative dimensions. CPU baseline here is deliberately small. |
| [Variational and Bayesian smoothing](https://doi.org/10.1002/wcc.535) | 3D-Var minimizes prior and observation misfit. Strong-constraint 4D-Var optimizes over a trajectory under the dynamics, weak constraint adds model error. A MAP solution alone gives no ensemble. EnKS updates earlier ensembles with later data. | Gradients, repeated integrations, checkpointing or adjoints for 4D-Var. EnKS stores ensembles. Validate by lag and distinguish retrospective from causal use. Only EnKS run here. |
| [Score-based DA, NeurIPS 2023](https://arxiv.org/abs/2306.10574) · [official code](https://github.com/francois-rozet/sda/tree/c10dacb7025295fd6d9f8f65b28f9a9e02d71315) | Learn a time-dependent score or noise predictor on simulated data. Condition sampling on measurements. A guided prior and a directly conditional network are distinct designs. | Repeated neural evaluations per draw. We ran a small conditional variant with the MIT modules. No replication of the paper's full architecture, trajectory guidance or published skill. |
| [Kilometer-scale station assimilation, JAMES 2025](https://doi.org/10.1029/2024MS004505) · [station benchmark, 2026 preprint](https://arxiv.org/abs/2610.00728) | A diffusion prior learned from HRRR wind and precipitation analyses is constrained by sparse observations. The later benchmark holds dataset, network design and observation operator fixed across generative choices and compares with 3D-Var at 11,849 stations. | The former reports training on 16 A100s in under 8 h. An analysis can share errors or inputs with validation stations. Spatial and temporal holdouts and independent measurements matter. Neither trained here. |
| [FlowDA, 2026 preprint](https://arxiv.org/abs/2602.06800) · [separate FlowDAS code](https://github.com/umjiayx/FlowDAS) | Flow matching fits a velocity along probability paths, then transports samples by integration. FlowDA uses ERA5-derived observations and background fields. FlowDAS offers stochastic interpolant examples including Lorenz-63. | Compare latency at fixed draws, single updates and cycling errors. FlowDA reports 8 H200s in stage I and tests 15-day cycling. Synthetic masks cannot establish real sensor performance. These projects are distinct and were not executed. |
| [Guided flow-field reconstruction, Physics of Fluids 2026](https://pubs.aip.org/aip/pof/article/38/1/015112/3376992/Guiding-diffusion-models-to-reconstruct-flow) · [preprint](https://arxiv.org/abs/2510.19971) | Sparse physical field measurements guide reverse diffusion. Training examples must cover the relevant flow regimes. | Check held-out fields, spectra, physical constraints and reverse-step cost. Snapshot fidelity does not establish reliable sequential updates. |
| [GAP, npj Climate and Atmospheric Science 2026](https://www.nature.com/articles/s41612-026-01585-4) | A climatological generative distribution trained on reanalysis is constrained by observations, forecasts or forcings. Connects assimilation, prediction and climate tasks. | Tests include 5% synthetic perfect observations. Require noisy, biased sensor trials, long-run drift and ensemble calibration before transfer. No local checkpoint evaluated. |
| [Aardvark, Nature 2025](https://www.nature.com/articles/s41586-025-08897-0) · [sample inference and weights](https://github.com/anna-allen/aardvark-weather-public) · [GenCast](https://www.nature.com/articles/s41586-024-08252-9) · [code](https://github.com/google-deepmind/graphcast) | Observation encoder, processor and decoder versus a probabilistic transition model initialized from gridded states. GenCast supplies an example of learned probabilistic evolution. | Evaluate initialization and lead-time scores separately. Pretrained weather networks depend on particular channels, grids and hardware. Forecast skill alone cannot validate state inference. |
| [EO-WM, 2026 preprint](https://arxiv.org/abs/2606.27277) | Probabilistic world model conditioned on weather and incomplete Earth observations. A latent representation can support alternative future trajectories. | Evaluate vegetation response amplitude and direction alongside image scores. Unmeasured causes confound interpretation. A roll-out under changed inputs lacks causal identification by default. |
| [Co-Scientist, Nature 2026](https://www.nature.com/articles/s41586-026-10644-y) | Agent-assisted hypothesis generation and critique. Requires curated evidence, model access and explicit scientific checks. | Use for candidate protocols and failure analysis. Hypothesis ranking provides no independent validation. Freeze splits, run deterministic tests, record rejected variants and require researcher review before adoption. |

Public links above identify candidate code or research. Only DAPPER, DART and SDA were installed for this study. No external weights were redistributed. Check separate licences for checkpoints, training data and software before reuse.


## Replications and paired twin

* **DAPPER 1.9.0**. [Unmodified bocquet2010_m40 experiment](https://github.com/nansencenter/DAPPER/blob/b238f0881e5001705bb08c15f44baad3f7f021b8/dapper/mods/Lorenz96/bocquet2010_m40.py), EnKF_N with N=24, rotation, inflation 1.01, seed 42, time 64, burn-in 20. DAPPER reported time-averaged spatial analysis RMS 0.60 ±0.02. The configuration gives approximately 0.58 as guidance. This is a single-seed numerical check, distinct from the pooled per-run RMSE below.
* **[DART](https://github.com/NCAR/DART/tree/f27b7921d6b0455ed4438abb3c63d262aaa01f16/models/lorenz_63/work)**. Built the serial Lorenz-63 perfect_model_obs and filter with GNU Fortran 14.2, NetCDF-C 4.9.3 and NetCDF-Fortran 4.5.4, using the supplied namelist and sequence. The 20-member mean over 200 matched times and 3 components had pooled RMSE 1.10849 before and 0.81027 after. The 600-observation obs_seq.final SHA-256 was 0a0fde193a3ef2696f5c70f4e727d7ce9e0cacb1e6fc781b4d011f3c11c46b1b in two runs. Different dynamics preclude ranking against Lorenz-96.
* **DA-1 comparison**. DAPPER's periodic 40-variable Lorenz-96, forcing 8, step 0.05, deterministic RK4 and initial covariance 0.001 I. Apply noisy identity measurements at sites 0,2,…,38 or 0,4,…,36. Every step, errors are independent zero-mean Gaussian. Fixed missing sensors only. Truth seeds 701–703, noise seed +1000, DAPPER initialization +2000 and conditional draws +3000. Pair truth and noise across each network. No assimilation or tuning with odd-site validation readings. The score window is steps 401–520 inclusive. EnKS also sees up to step 524. The web displays seed 701 only.
* **Information and budgets**. DAPPER square-root EnKF and EnKS use 32 members, inflation 1.04 and the correct dynamics. EnKS uses four additional steps. The bootstrap particle filter has 256 particles, resampling threshold 0.2 and regularization 1.2. It receives substantially fewer particles than in the upstream tuning notes. The 1.9.0 stats adapter captures forecasts, analysis before particle resampling, or smoothed ensembles via a private method. Recheck that hook on upgrades.
* **Conditional diffusion pilot**. Independent Lorenz-96 trajectories 101–112, steps 401–1280, provide 10,536 within-trajectory windows of length three. Scalar standardization on training data only. Generate noise, network and current-sensor dropout during training. Fit a 295,432-parameter SDA ScoreNet with denoising loss, AdamW 0.001, 3,000 updates of 128 samples, seed 407. VPSDE cosine schedule, eta 0.08, 24 reverse steps, 32 draws. Inputs include mask, assumed SD and two prior measurement sets, plus the current set only for the update. No future observations. Paired random draws reduce Monte Carlo differences. This is short-window conditional inference, without the filters' historical state or known equations at inference. An ablation with matched information and computational budget is still needed.

### Frozen results

Arithmetic means of three per-trajectory scores under the 20-sensor SD 1.5 condition. Each trajectory contributes 4,800 truth comparisons and 2,400 held-out readings. These are correlated samples. Three independent test trajectories cannot establish general superiority.

|Estimator|Prior RMSE|RMSE|MAE|CRPS|90% coverage|Width|Blind truth RMSE|Held-out noisy RMSE|Wall s|
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
|EnKF|0.627|0.573|0.415|0.300|91.2%|1.925|0.622|1.620|0.183|
|EnKS +4|0.627|0.438|0.325|0.234|86.9%|1.305|0.463|1.573|0.225|
|Particle|5.294|5.296|4.235|4.084|7.7%|0.965|5.687|5.882|0.515|
|Diffusion pilot|2.788|2.680|1.986|1.411|90.3%|8.278|3.512|3.806|2.381|

Empirical CRPS is the weighted expected absolute difference from truth minus half the expected absolute distance between independent draws from that same discrete ensemble. Coverage and width use inverse empirical CDFs at 5% and 95%, with particle weights. Coverage is marginal across sites and times. It cannot establish conditional calibration. Noisy held-out RMSE compares the state mean with unused measurements, so includes measurement noise. No future forecast skill is claimed.

* Halving sensor density raised EnKF RMSE to 1.880 and lowered coverage to 78.9%. Doubling noise SD instead gave RMSE 1.573 and coverage 84.3%. Keeping these noisy data and assuming half their actual SD yielded RMSE 1.543 but coverage only 53.6%. Point error alone misses that failure.
* The smoother has lower error and uses future data. The particle result is consistent with severely inadequate diversity. The diffusion pilot attains near nominal coverage using broad intervals. None of these findings implies a general ranking of method classes.
* Linux x86-64 CPU, Python 3.12, one Torch and one OpenBLAS thread. Timing excludes environment startup, data creation and scoring. DAPPER times include 524 steps and recording, diffusion includes before and after sampling for 120 steps. Separate 18.37 s training. Process high-water RSS reached 150.3 MiB in the classical runs and 497.5 MiB for diffusion. These are cumulative process peaks, not per-method allocations or isolated speed trials.

## Reproduce

Use two fresh environments to isolate numerical libraries. Run from repository root. Training and the full unrounded ensembles remain local, around 160 MiB per run. Each scenario is distributed as a separate zlib/base64 display bundle. Build expands these to static JSON. Stored integers represent hundredths. A single case holds truth, observations at the listed sites, held-out values at odd sites and mean, prior, lower and upper fields. Never score from display precision.

```bash
python3.12 -m venv /tmp/classic
python3.12 -m venv /tmp/score
/tmp/classic/bin/pip install -r scripts/da/classical.lock
/tmp/score/bin/pip install --index-url https://download.pytorch.org/whl/cpu torch==2.9.1+cpu
/tmp/score/bin/pip install -r scripts/da/pilot.lock
export OPENBLAS_NUM_THREADS=1
/tmp/classic/bin/python scripts/da/twin.py /tmp/da-run
/tmp/score/bin/python scripts/da/diffusion.py /tmp/da-run
/tmp/classic/bin/python scripts/da/score.py /tmp/da-run /tmp/da-export
/tmp/classic/bin/python scripts/da/verify.py data/assimilation /tmp/da-export
python -m unittest discover -s tests -v
python scripts/build.py
```

For the separate DART check, install gfortran, make, libnetcdf-dev, libnetcdff-dev and netcdf-bin. Use a disposable checkout because the standard run replaces generated outputs. Set NETCDF to the installation prefix if different from /usr.

```bash
git clone https://github.com/NCAR/DART /tmp/dart-test
git -C /tmp/dart-test checkout f27b7921d6b0455ed4438abb3c63d262aaa01f16
bash scripts/da/dart.sh /tmp/dart-test
```

Two complete local runs, including training, matched all prior, draw and weight digests, scores and display bundles. Timing and RSS are excluded. Bit equality across different numerical stacks is not guaranteed. The verifier includes an analytic two-point CRPS check. Ordinary CI checks data pairing, holdouts, score bounds and rounded-field agreement without downloading ML software. Browser CI checks all five routes, atlas handoff, playback, changing profiles, estimators and masks, direct access, mobile layout and archive functionality. It does not retrain models.

## Next tests before transfer

Pre-register more independent seeds, regional blackouts and time-dependent missingness, correlated and biased errors, misspecified dynamics and matched observation histories. Compare effective sample size, rank histograms, conditional coverage, spatial covariance, spectra, and multistep out-of-sample scores. Add a separate development split before any tuning. Reserve a fresh locked test set for confirmation. Assess flow matching and variational baselines under the same budget. Never transfer this synthetic likelihood or its reported accuracy to public-health data. Any later applied study needs an independently reviewed observation process and validation plan.
