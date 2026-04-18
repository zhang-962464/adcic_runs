#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
from dataclasses import asdict, dataclass, replace
from datetime import datetime
from pathlib import Path


@dataclass
class SchemeConfig:
    key: str
    label: str
    shoreline_edge_km: float
    port_edge_km: float | None


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Run the full West Pacific port-refinement comparison workflow: "
            "mesh generation, bathy interpolation, mesh QC, tide-only ADCIRC, "
            "and Saola HK peak storm ADCIRC."
        )
    )
    parser.add_argument(
        "--root",
        type=Path,
        default=Path("/beegfs/home/zhangxianghao/work/adcirc_runs"),
    )
    parser.add_argument(
        "--adcirc-bin-dir",
        type=Path,
        default=Path("/beegfs/home/zhangxianghao/apprepo/adcirc/app/bin"),
    )
    parser.add_argument(
        "--oceanmesh-python",
        type=Path,
        default=Path(
            "/beegfs/home/zhangxianghao/apprepo/miniconda3/23.9.0/app/envs/oceanmesh_py311/bin/python"
        ),
    )
    parser.add_argument("--nproc", type=int, default=64)
    parser.add_argument("--max-edge-km", type=float, default=60.0)
    parser.add_argument("--port-transition-km", type=float, default=10.0)
    parser.add_argument(
        "--port-refine-mode",
        choices=["point", "polygon_matlab"],
        default="point",
    )
    parser.add_argument("--port-grade", type=float, default=None)
    parser.add_argument("--shoreline-minimum-area-mult", type=float, default=4.0)
    parser.add_argument("--distance-coarsen", type=float, default=2.0)
    parser.add_argument(
        "--disable-feature-sizing",
        action="store_true",
        default=True,
        help="Use only distance-based sizing for overnight compare runs.",
    )
    parser.add_argument("--mesh-max-iter", type=int, default=50)
    parser.add_argument("--mesh-laplacian-iters", type=int, default=8)
    parser.add_argument("--lon-min", type=float, default=99.0)
    parser.add_argument("--lon-max", type=float, default=143.0)
    parser.add_argument("--lat-min", type=float, default=4.5)
    parser.add_argument("--lat-max", type=float, default=44.0)
    parser.add_argument("--date-tag", default=datetime.now().strftime("%Y%m%d"))
    parser.add_argument(
        "--scheme-key",
        action="append",
        default=None,
        help=(
            "Run only the named scheme key. May be provided multiple times. "
            "Valid keys: port1km_shore2km, shore1km, shore2km."
        ),
    )
    parser.add_argument("--scheme-key-override", default=None)
    parser.add_argument("--scheme-label-override", default=None)
    parser.add_argument("--shoreline-edge-km-override", type=float, default=None)
    parser.add_argument("--port-edge-km-override", type=float, default=None)
    parser.add_argument(
        "--report-path",
        type=Path,
        default=None,
        help="Default: docs/port_refine_compare_<date>.md under --root",
    )
    return parser.parse_args()


def run_cmd(cmd: list[str], cwd: Path, log_path: Path | None = None) -> subprocess.CompletedProcess[str]:
    if log_path is not None:
        log_path.parent.mkdir(parents=True, exist_ok=True)
        with log_path.open("w") as log_file:
            log_file.write("$ " + " ".join(cmd) + "\n\n")
            log_file.flush()
            proc = subprocess.run(
                cmd,
                cwd=cwd,
                check=False,
                text=True,
                stdout=log_file,
                stderr=subprocess.STDOUT,
            )
        return subprocess.CompletedProcess(cmd, proc.returncode, "", "")

    return subprocess.run(
        cmd,
        cwd=cwd,
        check=False,
        text=True,
        capture_output=True,
    )


def ensure_clean_dir(path: Path) -> None:
    path.mkdir(parents=True, exist_ok=True)


def copy_required(src_dir: Path, dst_dir: Path, filenames: list[str]) -> None:
    ensure_clean_dir(dst_dir)
    for name in filenames:
        src = src_dir / name
        if not src.exists():
            raise FileNotFoundError(src)
        shutil.copy2(src, dst_dir / name)


def sync_fort13_node_count(fort13_path: Path, fort14_path: Path) -> None:
    fort13_lines = fort13_path.read_text().splitlines()
    if len(fort13_lines) < 2:
        raise ValueError(f"fort.13 is too short to rewrite node count: {fort13_path}")
    fort14_lines = fort14_path.read_text().splitlines()
    if len(fort14_lines) < 2:
        raise ValueError(f"fort.14 is too short to read node count: {fort14_path}")
    parts = fort14_lines[1].split()
    if len(parts) < 2:
        raise ValueError(f"Unable to parse node count from fort.14: {fort14_path}")
    fort13_lines[1] = parts[1]
    fort13_path.write_text("\n".join(fort13_lines) + "\n")


def parse_qc_summary(summary_path: Path) -> dict[str, str]:
    lines = summary_path.read_text().splitlines()
    picked: dict[str, str] = {}
    for line in lines:
        if "Open boundaries:" in line:
            picked["open_boundaries"] = line.split("`")[1]
        elif "Land boundaries:" in line:
            picked["land_boundaries"] = line.split("`")[1]
        elif "Exterior edges not covered by any boundary chain:" in line:
            picked["uncovered_exterior_edges"] = line.split("`")[1]
        elif "Boundary edges not on exterior:" in line:
            picked["boundary_edges_not_exterior"] = line.split("`")[1]
    return picked


def summarize_run(case_dir: Path) -> dict[str, object]:
    padcirc = case_dir / "padcirc.log"
    stderr = case_dir / "full_stderr.log"
    result: dict[str, object] = {
        "case_dir": str(case_dir),
        "padcirc_exists": padcirc.exists(),
        "stderr_exists": stderr.exists(),
        "status": "not_started",
        "last_percent": None,
        "warn_elev": 0,
        "error_elev": 0,
        "mpi_status_0": False,
    }
    if not padcirc.exists():
        return result

    lines = padcirc.read_text(errors="ignore").splitlines()
    for line in reversed(lines):
        if "% COMPLETE" in line:
            try:
                token = line.split("% COMPLETE")[0].split()[-1]
                result["last_percent"] = float(token)
            except Exception:
                pass
            break

    text = "\n".join(lines)
    result["warn_elev"] = text.count("WarnElev")
    result["error_elev"] = text.count("ErrorElev")
    result["mpi_status_0"] = "MPI terminated with Status =            0" in text
    if result["mpi_status_0"]:
        result["status"] = "completed"
    elif result["error_elev"] > 0:
        result["status"] = "failed_error_elev"
    elif result["last_percent"] is not None:
        result["status"] = "incomplete"
    else:
        result["status"] = "started"
    return result


def write_report(report_path: Path, states: list[dict[str, object]]) -> None:
    report_path.parent.mkdir(parents=True, exist_ok=True)
    lines = [
        "# West Pacific Port Refinement Compare",
        "",
        f"- Updated: `{datetime.now().isoformat(timespec='seconds')}`",
        "",
    ]
    for state in states:
        lines.append(f"## {state['scheme']['label']}")
        lines.append("")
        lines.append(f"- Scheme key: `{state['scheme']['key']}`")
        lines.append(
            f"- Mesh sizing: shoreline `{state['scheme']['shoreline_edge_km']} km`, "
            + (
                f"port `{state['scheme']['port_edge_km']} km` within `{state['mesh'].get('port_transition_km', 'n/a')} km`"
                if state['scheme']['port_edge_km'] is not None
                else "no port refinement"
            )
        )
        lines.append(f"- Mesh dir: `{state['mesh_dir']}`")
        if "mesh" in state:
            lines.append(
                f"- Mesh counts: `{state['mesh'].get('num_points')}` nodes, `{state['mesh'].get('num_cells')}` elements"
            )
            lines.append(
                f"- Boundary degrees: `{state['mesh'].get('boundary_degree_counts')}`"
            )
        if "qc" in state:
            lines.append(f"- QC summary: `{state['qc']}`")
        if "tide" in state:
            lines.append(f"- Tide run: `{state['tide']}`")
        if "storm" in state:
            lines.append(f"- Storm run: `{state['storm']}`")
        if state.get("error"):
            lines.append(f"- Error: `{state['error']}`")
        lines.append("")
    report_path.write_text("\n".join(lines))


def main() -> None:
    args = parse_args()
    root = args.root
    report_path = args.report_path or root / "docs" / f"port_refine_compare_{args.date_tag}.md"

    mesh_base_dir = root / "data" / "test_mesh" / f"port_refine_compare_{args.date_tag}"
    tide_template_dir = root / "westpac_v27_baseline_auto2_tide2d_20260418"
    storm_template_dir = root / "westpac_v27_baseline_auto2_saola_hkpeak_2p5d_20260418"

    schemes = [
        SchemeConfig(
            key="port1km_shore2km",
            label="Port 1 km + Shoreline 2 km",
            shoreline_edge_km=2.0,
            port_edge_km=1.0,
        ),
        SchemeConfig(
            key="shore1km",
            label="Shoreline 1 km",
            shoreline_edge_km=1.0,
            port_edge_km=None,
        ),
        SchemeConfig(
            key="shore2km",
            label="Shoreline 2 km",
            shoreline_edge_km=2.0,
            port_edge_km=None,
        ),
    ]

    if args.scheme_key:
        wanted = set(args.scheme_key)
        schemes = [scheme for scheme in schemes if scheme.key in wanted]
        if not schemes:
            raise SystemExit(
                "No schemes selected. Valid keys: port1km_shore2km, shore1km, shore2km."
            )

    if any(
        value is not None
        for value in (
            args.scheme_key_override,
            args.scheme_label_override,
            args.shoreline_edge_km_override,
            args.port_edge_km_override,
        )
    ):
        if len(schemes) != 1:
            raise SystemExit("Scheme override options require exactly one selected scheme.")
        scheme = schemes[0]
        schemes = [
            replace(
                scheme,
                key=args.scheme_key_override or scheme.key,
                label=args.scheme_label_override or scheme.label,
                shoreline_edge_km=(
                    scheme.shoreline_edge_km
                    if args.shoreline_edge_km_override is None
                    else args.shoreline_edge_km_override
                ),
                port_edge_km=(
                    scheme.port_edge_km
                    if args.port_edge_km_override is None
                    else args.port_edge_km_override
                ),
            )
        ]

    states: list[dict[str, object]] = []

    for scheme in schemes:
        state: dict[str, object] = {"scheme": asdict(scheme)}
        states.append(state)
        mesh_dir = mesh_base_dir / scheme.key
        state["mesh_dir"] = str(mesh_dir)
        ensure_clean_dir(mesh_dir)

        try:
            mesh_log = mesh_dir / "generate.log"
            mesh_cmd = [
                str(args.oceanmesh_python),
                str(root / "scripts" / "generate_westpac_port_mesh.py"),
                "--outdir",
                str(mesh_dir),
                "--scheme-label",
                scheme.key.upper(),
                "--shoreline-edge-km",
                str(scheme.shoreline_edge_km),
                "--max-edge-km",
                str(args.max_edge_km),
                "--port-transition-km",
                str(args.port_transition_km),
                "--port-refine-mode",
                args.port_refine_mode,
                "--distance-coarsen",
                str(args.distance_coarsen),
                "--max-iter",
                str(args.mesh_max_iter),
                "--laplacian-iters",
                str(args.mesh_laplacian_iters),
                "--shoreline-minimum-area-mult",
                str(args.shoreline_minimum_area_mult),
                "--lon-min",
                str(args.lon_min),
                "--lon-max",
                str(args.lon_max),
                "--lat-min",
                str(args.lat_min),
                "--lat-max",
                str(args.lat_max),
            ]
            if args.port_grade is not None:
                mesh_cmd.extend(["--port-grade", str(args.port_grade)])
            if args.disable_feature_sizing:
                mesh_cmd.append("--disable-feature-sizing")
            if scheme.port_edge_km is not None:
                mesh_cmd.extend(["--port-edge-km", str(scheme.port_edge_km)])
            result = run_cmd(mesh_cmd, cwd=root, log_path=mesh_log)
            if result.returncode != 0:
                raise RuntimeError(f"mesh generation failed: {mesh_log}")
            state["mesh"] = json.loads((mesh_dir / "summary.json").read_text())

            fort14_bathy = mesh_dir / "fort.14"
            interp_log = mesh_dir / "interpolate_bathy.log"
            result = run_cmd(
                [
                    "python",
                    str(root / "scripts" / "interpolate_fort14_bathy_from_srtm15.py"),
                    "--input-fort14",
                    str(mesh_dir / "fort.14.zero_bathy"),
                    "--output-fort14",
                    str(fort14_bathy),
                    "--dem",
                    str(root / "data" / "SRTM15+.nc"),
                    "--min-open-boundary-depth",
                    "50",
                ],
                cwd=root,
                log_path=interp_log,
            )
            if result.returncode != 0:
                raise RuntimeError(f"bathymetry interpolation failed: {interp_log}")

            qc_dir = mesh_dir / "mesh_check"
            qc_log = mesh_dir / "mesh_qc.log"
            result = run_cmd(
                [
                    "python",
                    str(root / "scripts" / "check_fort14_mesh.py"),
                    "--fort14",
                    str(fort14_bathy),
                    "--output-dir",
                    str(qc_dir),
                    "--top-n",
                    "20",
                ],
                cwd=root,
                log_path=qc_log,
            )
            if result.returncode != 0:
                raise RuntimeError(f"mesh QC failed: {qc_log}")
            state["qc"] = parse_qc_summary(qc_dir / "summary.md")

            tide_case = root / f"westpac_v27_{scheme.key}_tide2d_{args.date_tag}"
            copy_required(tide_template_dir, tide_case, ["fort.13", "run_adcirc.sh"])
            shutil.copy2(fort14_bathy, tide_case / "fort.14")
            sync_fort13_node_count(tide_case / "fort.13", tide_case / "fort.14")

            tide_csv = tide_case / "hamtide_boundary.csv"
            result = run_cmd(
                [
                    "python",
                    str(root / "scripts" / "extract_hamtide_boundary.py"),
                    "--fort14",
                    str(tide_case / "fort.14"),
                    "--hamtide-dir",
                    str(root / "data" / "hamtide" / "raw"),
                    "--output-csv",
                    str(tide_csv),
                ],
                cwd=root,
                log_path=tide_case / "extract_hamtide_boundary.log",
            )
            if result.returncode != 0:
                raise RuntimeError("HAMTIDE extraction failed for tide case")

            result = run_cmd(
                [
                    "python",
                    str(root / "scripts" / "build_tidal_fort15.py"),
                    "--template-fort15",
                    str(tide_template_dir / "fort.15"),
                    "--tidal-csv",
                    str(tide_csv),
                    "--output-fort15",
                    str(tide_case / "fort.15"),
                    "--start-datetime",
                    "2020-01-01T00:00:00Z",
                    "--tide-fac-exe",
                    str(root / "scripts" / "tide_fac.exe"),
                    "--runday",
                    "2",
                ],
                cwd=root,
                log_path=tide_case / "build_tidal_fort15.log",
            )
            if result.returncode != 0:
                raise RuntimeError("fort.15 build failed for tide case")

            result = run_cmd(
                ["bash", "-n", str(tide_case / "run_adcirc.sh")],
                cwd=root,
                log_path=tide_case / "bash_n.log",
            )
            if result.returncode != 0:
                raise RuntimeError("bash -n failed for tide case")

            result = run_cmd(
                [str(tide_case / "run_adcirc.sh"), str(args.nproc), str(args.adcirc_bin_dir)],
                cwd=tide_case,
                log_path=tide_case / "driver_run.log",
            )
            state["tide"] = summarize_run(tide_case)
            if result.returncode != 0 or state["tide"]["status"] != "completed":
                raise RuntimeError("tide case did not complete successfully")

            storm_case = root / f"westpac_v27_{scheme.key}_saola_hkpeak_2p5d_{args.date_tag}"
            copy_required(
                storm_template_dir,
                storm_case,
                ["fort.13", "run_adcirc.sh", "fort.22", "fort.22.raw_besttrack"],
            )
            shutil.copy2(fort14_bathy, storm_case / "fort.14")
            sync_fort13_node_count(storm_case / "fort.13", storm_case / "fort.14")
            shutil.copy2(storm_template_dir / "NWS_19_fort.22", storm_case / "NWS_19_fort.22")

            storm_csv = storm_case / "hamtide_boundary.csv"
            result = run_cmd(
                [
                    "python",
                    str(root / "scripts" / "extract_hamtide_boundary.py"),
                    "--fort14",
                    str(storm_case / "fort.14"),
                    "--hamtide-dir",
                    str(root / "data" / "hamtide" / "raw"),
                    "--output-csv",
                    str(storm_csv),
                ],
                cwd=root,
                log_path=storm_case / "extract_hamtide_boundary.log",
            )
            if result.returncode != 0:
                raise RuntimeError("HAMTIDE extraction failed for storm case")

            result = run_cmd(
                [
                    "python",
                    str(root / "scripts" / "build_tidal_fort15.py"),
                    "--template-fort15",
                    str(storm_template_dir / "fort.15"),
                    "--tidal-csv",
                    str(storm_csv),
                    "--output-fort15",
                    str(storm_case / "fort.15"),
                    "--start-datetime",
                    "2023-08-30T00:00:00Z",
                    "--tide-fac-exe",
                    str(root / "scripts" / "tide_fac.exe"),
                    "--runday",
                    "2.5",
                ],
                cwd=root,
                log_path=storm_case / "build_tidal_fort15.log",
            )
            if result.returncode != 0:
                raise RuntimeError("fort.15 build failed for storm case")

            result = run_cmd(
                ["bash", "-n", str(storm_case / "run_adcirc.sh")],
                cwd=root,
                log_path=storm_case / "bash_n.log",
            )
            if result.returncode != 0:
                raise RuntimeError("bash -n failed for storm case")

            result = run_cmd(
                [str(storm_case / "run_adcirc.sh"), str(args.nproc), str(args.adcirc_bin_dir)],
                cwd=storm_case,
                log_path=storm_case / "driver_run.log",
            )
            state["storm"] = summarize_run(storm_case)
            if result.returncode != 0 or state["storm"]["status"] != "completed":
                raise RuntimeError("storm case did not complete successfully")

        except Exception as exc:
            state["error"] = str(exc)
            if "tide" not in state:
                tide_case = root / f"westpac_v27_{scheme.key}_tide2d_{args.date_tag}"
                if tide_case.exists():
                    state["tide"] = summarize_run(tide_case)
            if "storm" not in state:
                storm_case = root / f"westpac_v27_{scheme.key}_saola_hkpeak_2p5d_{args.date_tag}"
                if storm_case.exists():
                    state["storm"] = summarize_run(storm_case)
        finally:
            write_report(report_path, states)


if __name__ == "__main__":
    main()
