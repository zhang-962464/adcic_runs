#!/usr/bin/env bash
set -euo pipefail

DEST_DIR="${1:-/beegfs/home/zhangxianghao/work/adcirc_runs/data/hamtide/raw}"
BASE_URL="ftp://ftp-icdc.cen.uni-hamburg.de/hamtide"

mkdir -p "${DEST_DIR}"

constituents=(
  "m2"
  "s2"
  "n2"
  "k2"
  "k1"
  "o1"
  "p1"
  "q1"
  "2n"
)

for constituent in "${constituents[@]}"; do
  file_name="${constituent}.hamtide11a.nc"
  url="${BASE_URL}/${file_name}"
  out_path="${DEST_DIR}/${file_name}"
  echo "[INFO] Downloading ${url}"
  curl --fail --location --continue-at - --output "${out_path}" "${url}"
done

echo "[INFO] HAMTIDE download complete: ${DEST_DIR}"
