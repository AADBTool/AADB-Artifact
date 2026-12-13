#!/usr/bin/env python3
"""Build all benchmarks and generate the comparison plot.

This script runs the benchmark helper from ``Sources`` so the existing build logic
can collect the AADB/baseline results, then uses the plotting script to produce
the normalized compilation graph.
"""

from __future__ import annotations

import argparse
import csv
import math
import os
import re
import subprocess
import sys
from pathlib import Path


ROOT_DIR = Path(__file__).resolve().parent
SOURCES_DIR = ROOT_DIR / "Sources"
GRAPH_DIR = ROOT_DIR / "Graphing Scripts"
VENV_BIN_DIR = ROOT_DIR / "build" / "bin"

HELPER_SCRIPT = SOURCES_DIR / "make_all_x86.py"
DATABASE_SUMMARY_SCRIPT = SOURCES_DIR / "generate_database_summary.py"
COMPILATION_CSV = SOURCES_DIR / "benchmark_icelake_svf_quaried_last_x86_no_ll.csv"
COMPILATION_PLOT = GRAPH_DIR / "plot_compilation_bar.py"
COMPILATION_NORMALIZED_CSV = GRAPH_DIR / "compilation_time_norm.csv"
ALIASES_PLOT = GRAPH_DIR / "static_number.py"
EXTRACT_TABLE_FROM_CSV = GRAPH_DIR / "extract_static_sv_lp_licm.py"
DEFAULT_COMPILATION_OUTPUT = ROOT_DIR / "aadb_compilation_normalized_no_ll.pdf"
DEFAULT_ALIASES_OUTPUT = ROOT_DIR / "aadb_static_number_x86_no_ll.pdf"
DEFAULT_TEX_OUTPUT = ROOT_DIR / "benchmarks_full_icelake_static_sv_lp_licm_x86_no_ll.tex"
DEFAULT_DATABASE_SUMMARY_OUTPUT = ROOT_DIR / "database_summary.tex"

BENCHMARK_NAMES = {
	"631.deepsjeng_s": "Deepsjeng_s",
	"602.gcc_s": "Gcc_s",
	"638.imagick_s": "Imagick_s",
	"619.lbm_s": "Lbm_s",
	"641.leela_s": "Leela_s",
	"605.mcf_s": "Mcf_s",
	"644.nab_s": "Nab_s",
	"620.omnetpp_s": "Omnetpp_s",
	"600.perlbench_s": "Perlbench_s",
	"625.x264_s": "X264_s",
	"623.xalancbmk_s": "Xalancbmk_s",
	"657.xz_s": "Xz_s",
}

SVF_ALIAS_TIME_RE = re.compile(
	r"^\s*SVF Alias Analysis\s+\d+\s+([0-9]+(?:\.[0-9]+)?)s\b"
)
DATABASE_BUILD_TIME_RE = re.compile(
	r"^\s*.*database build\s+\d+\s+([0-9]+(?:\.[0-9]+)?)s\b"
)


def build_environment() -> dict[str, str]:
	"""Return an environment that prefers the repository's Python virtualenv."""
	env = os.environ.copy()
	if VENV_BIN_DIR.is_dir():
		env["PATH"] = f"{VENV_BIN_DIR}:{env.get('PATH', '')}"
	return env


def run_command(command: list[str], *, cwd: Path | None = None, env: dict[str, str] | None = None) -> None:
	"""Run a command and raise immediately if it fails."""
	print("+", " ".join(command))
	subprocess.run(command, cwd=cwd, env=env, check=True)


def build_benchmarks() -> None:
	if not HELPER_SCRIPT.exists():
		raise FileNotFoundError(f"Missing build helper: {HELPER_SCRIPT}")

	if not SOURCES_DIR.is_dir():
		raise FileNotFoundError(f"Missing Sources directory: {SOURCES_DIR}")

	run_command([sys.executable, str(HELPER_SCRIPT)], cwd=SOURCES_DIR, env=build_environment())


def report_database_time_percentages() -> None:
	"""Report database-build time as a percentage of SVF alias-analysis time."""
	percentages: list[tuple[str, float]] = []
	for benchmark in BENCHMARK_NAMES:
		build_dir = (
			SOURCES_DIR
			/ "SPEC_INSTALL"
			/ "benchspec"
			/ "CPU"
			/ benchmark
			/ "build"
		)
		log_pattern = "build_*/tmp_build_svf_opt_x86_icelake_sqlite_docker_x86_no_ll.log"
		log_paths = list(build_dir.glob(log_pattern))
		if not log_paths:
			raise FileNotFoundError(
				f"No x86 AADB build log found for {benchmark} under {build_dir}"
			)
		log_path = max(log_paths, key=lambda path: path.stat().st_mtime)

		svf_alias_times: list[float] = []
		database_build_times: list[float] = []
		with log_path.open(encoding="utf-8", errors="replace") as handle:
			for line in handle:
				if match := SVF_ALIAS_TIME_RE.search(line):
					svf_alias_times.append(float(match.group(1)))
				if match := DATABASE_BUILD_TIME_RE.search(line):
					database_build_times.append(float(match.group(1)))

		if len(svf_alias_times) != 1 or len(database_build_times) != 1:
			raise ValueError(
				f"Expected one SVF Alias Analysis and database build timing "
				f"in {log_path}; found {len(svf_alias_times)} and "
				f"{len(database_build_times)}"
			)

		svf_alias_time = svf_alias_times[0]
		database_build_time = database_build_times[0]
		if not math.isfinite(svf_alias_time) or svf_alias_time <= 0:
			raise ValueError(f"SVF Alias Analysis time must be finite and positive in {log_path}")
		if not math.isfinite(database_build_time) or database_build_time < 0:
			raise ValueError(f"Database build time must be finite and non-negative in {log_path}")
		percentages.append(
			(BENCHMARK_NAMES[benchmark], database_build_time / svf_alias_time * 100)
		)

	print("\nDatabase build time as a percentage of SVF Alias Analysis:")
	for benchmark, percentage in percentages:
		print(f"  {benchmark:<14} {percentage:.2f}%")
	average = sum(percentage for _, percentage in percentages) / len(percentages)
	print(f"  {'Average':<14} {average:.2f}%")


def draw_database_summary(output_path: Path) -> None:
	if not DATABASE_SUMMARY_SCRIPT.exists():
		raise FileNotFoundError(f"Missing database summary script: {DATABASE_SUMMARY_SCRIPT}")
	if not COMPILATION_CSV.exists():
		raise FileNotFoundError(f"Missing static metrics CSV: {COMPILATION_CSV}")

	run_command(
		[
			sys.executable,
			str(DATABASE_SUMMARY_SCRIPT),
			"--static-csv",
			str(COMPILATION_CSV),
			"--logs-dir",
			str(SOURCES_DIR / "SPEC_INSTALL" / "benchspec" / "CPU"),
			"--output",
			str(output_path),
		],
		cwd=ROOT_DIR,
		env=build_environment(),
	)


def normalize_compilation_csv(input_path: Path, output_path: Path) -> None:
	"""Write AADB/DefaultAA compilation-time ratios in benchmark_names order."""
	benchmark_names = BENCHMARK_NAMES
	benchmark_order = list(benchmark_names.values())

	with input_path.open(newline="", encoding="utf-8") as handle:
		reader = csv.DictReader(handle)
		required_columns = {"benchmark", "variant", "total_execution_time_seconds"}
		if not reader.fieldnames or not required_columns.issubset(reader.fieldnames):
			raise ValueError(
				f"{input_path} must contain columns: {', '.join(sorted(required_columns))}"
			)

		timings: dict[str, dict[str, float]] = {}
		for row in reader:
			benchmark = benchmark_names.get((row.get("benchmark") or "").strip())
			variant = (row.get("variant") or "").strip().lower()
			if benchmark not in benchmark_order or variant not in {"aadb", "defaultaa"}:
				continue
			if variant in timings.setdefault(benchmark, {}):
				continue
			try:
				value = float(row["total_execution_time_seconds"])
			except (TypeError, ValueError) as error:
				raise ValueError(f"Invalid compilation time for {benchmark}/{variant}") from error
			if not math.isfinite(value) or value <= 0:
				raise ValueError(f"Compilation time for {benchmark}/{variant} must be finite and positive")
			timings[benchmark][variant] = value

	ratios: list[tuple[str, float]] = []
	for benchmark in benchmark_order:
		variants = timings.get(benchmark, {})
		if not {"aadb", "defaultaa"}.issubset(variants):
			missing = sorted({"aadb", "defaultaa"} - variants.keys())
			raise ValueError(f"Missing {'/'.join(missing)} timing for {benchmark} in {input_path}")
		ratios.append((benchmark, variants["aadb"] / variants["defaultaa"]))

	geomean = math.exp(sum(math.log(value) for _, value in ratios) / len(ratios))
	with output_path.open("w", newline="", encoding="utf-8") as handle:
		writer = csv.writer(handle)
		writer.writerow(["Benchmark", "Value"])
		writer.writerows((benchmark, f"{value:.2f}") for benchmark, value in ratios)
		writer.writerow(["geomean", f"{geomean:.2f}"])


def draw_compilation_graph(output_path: Path) -> None:
	if not COMPILATION_PLOT.exists():
		raise FileNotFoundError(f"Missing plot script: {COMPILATION_PLOT}")

	if not COMPILATION_CSV.exists():
		raise FileNotFoundError(f"Missing compilation CSV: {COMPILATION_CSV}")

	normalize_compilation_csv(COMPILATION_CSV, COMPILATION_NORMALIZED_CSV)
	run_command(
		[
			sys.executable,
			str(COMPILATION_PLOT),
			"--csv",
			str(COMPILATION_NORMALIZED_CSV),
			"--out",
			str(output_path),
		],
		cwd=ROOT_DIR,
		env=build_environment(),
	)

def draw_aliases_graph(output_path: Path) -> None:
	if not ALIASES_PLOT.exists():
		raise FileNotFoundError(f"Missing plot script: {ALIASES_PLOT}")

	if not COMPILATION_CSV.exists():
		raise FileNotFoundError(f"Missing compilation CSV: {COMPILATION_CSV}")

	run_command(
		[
			sys.executable,
			str(ALIASES_PLOT),
			str(COMPILATION_CSV),
			"-o",
			str(output_path),
		],
		cwd=ROOT_DIR,
		env=build_environment(),
	)

def draw_tex_table(input_csv: Path, output_path: Path) -> None:
	if not EXTRACT_TABLE_FROM_CSV.exists():
		raise FileNotFoundError(f"Missing table extraction script: {EXTRACT_TABLE_FROM_CSV}")

	if not input_csv.exists():
		raise FileNotFoundError(f"Missing input CSV: {input_csv}")

	run_command(
		[
			sys.executable,
			str(EXTRACT_TABLE_FROM_CSV),
			"--input",
			str(input_csv),
			"--output",
			str(output_path),
		],
		cwd=ROOT_DIR,
		env=build_environment(),
	)

def parse_args() -> argparse.Namespace:
	parser = argparse.ArgumentParser(
		description="Build the benchmarks and generate the normalized compilation graph."
	)
	parser.add_argument(
		"--skip-build",
		action="store_true",
		help="Only draw the graph and skip the benchmark build step.",
	)
	parser.add_argument(
		"--skip-graph",
		action="store_true",
		help="Only build the benchmarks and skip graph generation.",
	)
	parser.add_argument(
		"--output",
		type=Path,
		default=DEFAULT_COMPILATION_OUTPUT,
		help="Output path for the compilation graph.",
	)
	parser.add_argument(
		"--aliases-output",
		type=Path,
		default=DEFAULT_ALIASES_OUTPUT,
		help="Output path for the aliases graph.",
	)
	parser.add_argument(
		"--csv",
		type=Path,
		default=COMPILATION_CSV,
		help="Input CSV used for the LaTeX table extraction.",
	)
	parser.add_argument(
		"--tex-output",
		type=Path,
		default=DEFAULT_TEX_OUTPUT,
		help="Output path for the generated LaTeX table.",
	)
	parser.add_argument(
		"--database-summary-output",
		type=Path,
		default=DEFAULT_DATABASE_SUMMARY_OUTPUT,
		help="Output path for the generated database metrics summary.",
	)
	return parser.parse_args()


def main() -> int:
	args = parse_args()

	if not args.skip_build:
		build_benchmarks()

	report_database_time_percentages()
	draw_database_summary(args.database_summary_output)

	if not args.skip_graph:
		draw_compilation_graph(args.output)
		draw_aliases_graph(args.aliases_output)
		draw_tex_table(args.csv, args.tex_output)
	return 0


if __name__ == "__main__":
	raise SystemExit(main())