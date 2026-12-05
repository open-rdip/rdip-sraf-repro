#!/usr/bin/env bash
#SBATCH --job-name=sraf-n10
#SBATCH --output=logs/n10-%A_%a.out
#SBATCH --error=logs/n10-%A_%a.out
#SBATCH --partition=ASL-gpu,ASL-solar,ASL-lunar
#SBATCH --gres=gpu:1
#SBATCH --cpus-per-task=8
#SBATCH --mem=48G
#SBATCH --time=13:00:00
#SBATCH --array=1-13%1
#
# Badged-contrast reproduction campaign (Section 6.3 of the journal extension).
#
# ENVELOPE, as declared in the paper: one GPU per study with 24 GB of device
# memory, and twelve GPU-hours per targeted claim. --time is 13h, which is the
# 12h ceiling plus an hour for clone, environment build and data staging, so
# Slurm never kills a run before the declared limit is reached.
#
# PARTITIONS: all three GPU partitions are listed so Slurm takes whichever has a
# free card; each partition is one machine with OverSubscribe=NO.
#
# ARRAY THROTTLE: the envelope is one GPU per study, so %1 runs the 13 strictly
# in sequence. For two at a time, submit with --gres=gpu:2 --array=1-13%2; note
# the cluster drops the wall limit from 3 days to 1 day once a job asks for 3-4
# GPUs, which is why this stays at one.
#
# WHY AN ARRAY RATHER THAN asl-run SEGMENTS: each task asks for 13h, well under
# the 3-day single-GPU cap, so no segmented requeue is needed. Use asl-run only
# if a single study has to exceed 3 days, which the 12-hour ceiling forbids.
#
# 13 studies x 13h is 169h worst case, but the corpus evidence is that failures
# are cheap (median 57s) and only successes are expensive, so the realistic
# wall-clock is far below that.
#
# Do NOT set --account: ASL has no accounting database and any account value
# fails the job with InvalidAccount. `unset SBATCH_ACCOUNT` if your shell sets one.
# --mem and --time are explicit because DefMemPerNode=UNLIMITED; a job that omits
# --mem asks for the whole node and pends behind the lab.
#
# Submit:
#   sbatch result_repro/run_n10.sbatch
# Smoke test the first study only:
#   sbatch --array=1 result_repro/run_n10.sbatch
# Re-run one study after fixing its manifest row:
#   sbatch --array=7 result_repro/run_n10.sbatch
set -uo pipefail   # no -e: one bad study must not abort the array

REPO_ROOT="${SLURM_SUBMIT_DIR:-$HOME/rdip-sraf-repro}"
CONDA_PY="$HOME/envs/sraf/bin/python"
MANIFEST="$REPO_ROOT/result_repro/manifest_n10.yaml"
IDX="${SLURM_ARRAY_TASK_ID:-1}"
STUDY=$(printf "n10_%02d" "$IDX")
SCRATCH="${SRAF_SCRATCH_DIR:-/tmp}/n10-${SLURM_JOB_ID:-local}"
RUN_TIMEOUT=43200      # 12 GPU-hours, the declared per-claim ceiling
SETUP_TIMEOUT=3600
mkdir -p "$REPO_ROOT/logs" "$SCRATCH"
trap 'rm -rf "$SCRATCH"' EXIT

echo "==> $STUDY   ceiling ${RUN_TIMEOUT}s (12 GPU-hours)   $(date -Is)"
nvidia-smi --query-gpu=name,memory.total --format=csv,noheader 2>/dev/null || echo "    (no nvidia-smi)"

# --- preflight: refuse to start on an incomplete manifest row -----------------
"$CONDA_PY" - "$MANIFEST" "$STUDY" <<'PY' || exit 1
import sys, yaml
man = yaml.safe_load(open(sys.argv[1])) or []
e = next((m for m in man if m["study_id"] == sys.argv[2]), None)
if e is None:
    print(f"    {sys.argv[2]} is not in the manifest"); sys.exit(1)
missing = []
if not (e.get("repo_url") or "").strip():
    missing.append("repo_url (mark `confirmed`=ORIGINAL in validation/n10_repos.csv)")
if not (e.get("claimed") or []):
    missing.append("claimed (add rows to validation/n10_claims.csv)")
if missing:
    print("    BLOCKED, incomplete manifest row:")
    for m in missing: print("      -", m)
    print("    then: python3 scripts/n10_build_manifest.py")
    sys.exit(1)
print("    repo:", e["repo_url"], "| claims:", len(e["claimed"]))
PY

# --- run one study under the declared envelope --------------------------------
cd "$REPO_ROOT"
"$CONDA_PY" -m result_repro.run_all \
    --manifest "$MANIFEST" \
    --study "$STUDY" \
    --scratch "$SCRATCH" \
    --run-timeout "$RUN_TIMEOUT" \
    --setup-timeout "$SETUP_TIMEOUT" \
    --disk-cap 40
rc=$?
echo "==> $STUDY finished rc=$rc  $(date -Is)"
echo "    A run that stopped at the ceiling is a RESOURCE EXCLUSION, not a"
echo "    reproduction failure. scripts/n10_campaign_summary.py separates them."
exit 0   # never fail the array task: the outcome is the record, not the exit code
