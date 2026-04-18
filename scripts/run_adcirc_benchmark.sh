#!/usr/bin/env bash
set -euo pipefail

# Usage:
#   ./scripts/run_adcirc_benchmark.sh <CASE_DIR> <NPROC> [ADCIRC_BIN_DIR]
#
# The script times adcprep step 1, adcprep step 2, and padcirc separately.

CASE_DIR="${1:?Usage: $0 <CASE_DIR> <NPROC> [ADCIRC_BIN_DIR]}"
NPROC="${2:?Usage: $0 <CASE_DIR> <NPROC> [ADCIRC_BIN_DIR]}"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
ADCIRC_BIN_DIR="${3:-$REPO_ROOT/tools/adcirc56_local_gnu/bin}"

if [[ ! -d "$CASE_DIR" ]]; then
  echo "ERROR: case directory does not exist: $CASE_DIR" >&2
  exit 1
fi

if [[ ! -x "$ADCIRC_BIN_DIR/adcprep" ]]; then
  echo "ERROR: adcprep not found or not executable: $ADCIRC_BIN_DIR/adcprep" >&2
  exit 1
fi

if [[ ! -x "$ADCIRC_BIN_DIR/padcirc" ]]; then
  echo "ERROR: padcirc not found or not executable: $ADCIRC_BIN_DIR/padcirc" >&2
  exit 1
fi

if [[ "$NPROC" == "1" ]] && [[ ! -x "$ADCIRC_BIN_DIR/adcirc" ]]; then
  echo "ERROR: adcirc not found or not executable: $ADCIRC_BIN_DIR/adcirc" >&2
  exit 1
fi

calc_elapsed() {
  local start="$1"
  local end="$2"
  awk -v s="$start" -v e="$end" 'BEGIN { printf "%.3f", e - s }'
}

record_timing() {
  local label="$1"
  local elapsed="$2"
  local rc="$3"
  printf "%s\t%s\t%s\n" "$label" "$elapsed" "$rc" >> timing_summary.tsv
}

run_adcprep_step() {
  local step="$1"
  local log_file="$2"
  local input_text
  local start_time
  local end_time
  local elapsed
  local rc

  case "$step" in
    1)
      input_text="$(printf "%s\n%s\nfort.14\n%s\n" "$NPROC" "$step" "$NPROC")"
      ;;
    2)
      input_text="$(printf "%s\n%s\n" "$NPROC" "$step")"
      ;;
    *)
      echo "ERROR: unsupported adcprep step: $step" >&2
      exit 2
      ;;
  esac

  start_time="$(date +%s.%N)"
  set +e
  printf "%s" "$input_text" | "$ADCIRC_BIN_DIR/adcprep" 2>&1 | tee "$log_file"
  rc=$?
  set -e
  end_time="$(date +%s.%N)"

  elapsed="$(calc_elapsed "$start_time" "$end_time")"
  record_timing "adcprep_step${step}" "$elapsed" "$rc"

  if [[ $rc -eq 0 ]]; then
    return 0
  fi

  if grep -q "ADCPREP COMPLETED" "$log_file"; then
    echo "WARNING: adcprep step ${step} exited with code ${rc}, but completion marker was found in ${log_file}." >&2
    return 0
  fi

  echo "ERROR: adcprep step ${step} failed with exit code ${rc}. See ${log_file}." >&2
  return "$rc"
}

run_padcirc() {
  local log_file="$1"
  local start_time
  local end_time
  local elapsed
  local rc
  local launcher
  local mpi_type
  local -a cmd

  launcher="${ADCIRC_MPI_LAUNCHER:-mpirun}"
  mpi_type="${ADCIRC_SRUN_MPI_TYPE:-pmix_v5}"

  start_time="$(date +%s.%N)"
  set +e
  case "$launcher" in
    mpirun)
      mpirun -np "$NPROC" "$ADCIRC_BIN_DIR/padcirc" 2>&1 | tee "$log_file"
      rc=$?
      ;;
    srun_taskset_localid)
      cmd=(srun --mpi="$mpi_type" -n "$NPROC")
      if [[ -n "${ADCIRC_SRUN_NTASKS_PER_NODE:-}" ]]; then
        cmd+=(--ntasks-per-node "${ADCIRC_SRUN_NTASKS_PER_NODE}")
      fi
      if [[ -n "${ADCIRC_SRUN_NODELIST:-}" ]]; then
        cmd+=(-w "${ADCIRC_SRUN_NODELIST}")
      fi
      "${cmd[@]}" bash -lc "exec taskset -c \${SLURM_LOCALID} \"$ADCIRC_BIN_DIR/padcirc\"" 2>&1 | tee "$log_file"
      rc=$?
      ;;
    *)
      echo "ERROR: unsupported ADCIRC_MPI_LAUNCHER: $launcher" >&2
      return 2
      ;;
  esac
  set -e
  end_time="$(date +%s.%N)"

  elapsed="$(calc_elapsed "$start_time" "$end_time")"
  record_timing "padcirc" "$elapsed" "$rc"

  if [[ $rc -ne 0 ]]; then
    echo "ERROR: padcirc failed with exit code ${rc}. See ${log_file}." >&2
    return "$rc"
  fi
}

run_serial_adcirc() {
  local log_file="$1"
  local start_time
  local end_time
  local elapsed
  local rc

  start_time="$(date +%s.%N)"
  set +e
  "$ADCIRC_BIN_DIR/adcirc" 2>&1 | tee "$log_file"
  rc=$?
  set -e
  end_time="$(date +%s.%N)"

  elapsed="$(calc_elapsed "$start_time" "$end_time")"
  record_timing "adcirc_serial" "$elapsed" "$rc"

  if [[ $rc -ne 0 ]]; then
    echo "ERROR: adcirc failed with exit code ${rc}. See ${log_file}." >&2
    return "$rc"
  fi
}

main() {
  local start_time
  local end_time
  local elapsed

  cd "$CASE_DIR"
  rm -f timing_summary.tsv benchmark_env.txt

  printf "step\telapsed_seconds\texit_code\n" > timing_summary.tsv
  {
    printf "case_dir=%s\n" "$CASE_DIR"
    printf "nproc=%s\n" "$NPROC"
    printf "adcirc_bin_dir=%s\n" "$ADCIRC_BIN_DIR"
    printf "mpi_launcher=%s\n" "${ADCIRC_MPI_LAUNCHER:-mpirun}"
    printf "srun_mpi_type=%s\n" "${ADCIRC_SRUN_MPI_TYPE:-pmix_v5}"
    printf "srun_ntasks_per_node=%s\n" "${ADCIRC_SRUN_NTASKS_PER_NODE:-}"
    printf "srun_nodelist=%s\n" "${ADCIRC_SRUN_NODELIST:-}"
    printf "hostname=%s\n" "$(hostname)"
    printf "started_at=%s\n" "$(date --iso-8601=seconds)"
  } > benchmark_env.txt

  start_time="$(date +%s.%N)"
  if [[ "$NPROC" == "1" ]]; then
    record_timing "adcprep_step1_skipped" "0.000" "0"
    record_timing "adcprep_step2_skipped" "0.000" "0"
    run_serial_adcirc adcirc.log
  else
    run_adcprep_step 1 adcprep_step1.log
    [[ -s partmesh.txt ]] || { echo "ERROR: partmesh.txt not generated after adcprep step 1." >&2; exit 1; }

    run_adcprep_step 2 adcprep_step2.log
    [[ -f PE0000/fort.14 ]] || { echo "ERROR: PE0000/fort.14 not generated after adcprep step 2." >&2; exit 1; }

    run_padcirc padcirc.log
  fi
  end_time="$(date +%s.%N)"

  elapsed="$(calc_elapsed "$start_time" "$end_time")"
  record_timing "total" "$elapsed" "0"
  printf "finished_at=%s\n" "$(date --iso-8601=seconds)" >> benchmark_env.txt

  echo "Benchmark finished. See $CASE_DIR/timing_summary.tsv and $CASE_DIR/padcirc.log"
}

main "$@"
