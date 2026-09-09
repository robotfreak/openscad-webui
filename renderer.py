"""
OpenSCAD CLI Renderer
Generates STL (or other formats) from .scad files with overridden parameters.
"""

import subprocess
import tempfile
import json
import os
from pathlib import Path
from typing import Dict, Any


def render_stl(
    scad_path: str,
    params: Dict[str, Any],
    output_path: str,
    timeout: int = 300,
) -> str:
    """
    Render an STL from a .scad file with given parameters.

    Uses OpenSCAD's --export-format stl and -p/-P JSON parameter passing.
    Falls back to -D flags if JSON method fails (older OpenSCAD versions).
    """
    scad_path = Path(scad_path).resolve()
    output_path = Path(output_path).resolve()

    # Ensure output directory exists
    output_path.parent.mkdir(parents=True, exist_ok=True)

    # Method 1: JSON parameter file (OpenSCAD 2021.01+)
    json_params = {"parameterSets": {"customizer": params}}

    with tempfile.NamedTemporaryFile(
        mode="w", suffix=".json", delete=False
    ) as tmp:
        json.dump(json_params, tmp)
        tmp_path = tmp.name

    try:
        cmd = [
            "openscad",
            "-p", tmp_path,
            "-P", "customizer",
            "-o", str(output_path),
            str(scad_path),
        ]
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=timeout,
        )
        if result.returncode == 0 and output_path.exists():
            return str(output_path)

        # If JSON method failed, try -D fallback
        if "unknown option" in result.stderr.lower() or "invalid" in result.stderr.lower():
            return _render_with_d_flags(scad_path, params, output_path, timeout)

        # Otherwise re-raise the error
        raise RuntimeError(f"OpenSCAD failed: {result.stderr}")

    finally:
        os.unlink(tmp_path)


def _render_with_d_flags(
    scad_path: Path,
    params: Dict[str, Any],
    output_path: Path,
    timeout: int,
) -> str:
    """Fallback: use -D variable=value flags for older OpenSCAD."""
    cmd = ["openscad", "-o", str(output_path)]

    for key, val in params.items():
        if isinstance(val, bool):
            vstr = "true" if val else "false"
        elif isinstance(val, str):
            vstr = f'"{val}"'
        elif isinstance(val, (list, tuple)):
            vstr = "[" + ", ".join(str(v) for v in val) + "]"
        else:
            vstr = str(val)
        cmd.extend(["-D", f"{key}={vstr}"])

    cmd.append(str(scad_path))

    result = subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        timeout=timeout,
    )

    if result.returncode != 0:
        raise RuntimeError(f"OpenSCAD failed: {result.stderr}")
    if not output_path.exists():
        raise RuntimeError("OpenSCAD did not produce output file")

    return str(output_path)


def render_preview(
    scad_path: str,
    params: Dict[str, Any],
    output_path: str,
    size: tuple = (640, 480),
    timeout: int = 120,
) -> str:
    """
    Render a PNG preview from a .scad file with given parameters.
    Uses --export-format=png with --imgsize.
    Sets LIBGL_ALWAYS_SOFTWARE=1 for headless/Pi compatibility.
    """
    scad_path = Path(scad_path).resolve()
    output_path = Path(output_path).resolve()
    output_path.parent.mkdir(parents=True, exist_ok=True)

    json_params = {"parameterSets": {"customizer": params}}

    with tempfile.NamedTemporaryFile(
        mode="w", suffix=".json", delete=False
    ) as tmp:
        json.dump(json_params, tmp)
        tmp_path = tmp.name

    env = os.environ.copy()
    env["LIBGL_ALWAYS_SOFTWARE"] = "1"

    try:
        cmd = [
            "xvfb-run", "--auto-servernum", "--server-args=-screen 0 640x480x24",
            "openscad",
            "-p", tmp_path,
            "-P", "customizer",
            "-o", str(output_path),
            "--export-format=png",
            f"--imgsize={size[0]},{size[1]}",
            str(scad_path),
        ]
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=timeout,
            env=env,
        )

        if result.returncode != 0:
            # Fallback to -D flags
            return _render_preview_with_d_flags(
                scad_path, params, output_path, size, timeout, env
            )

        if not output_path.exists():
            raise RuntimeError("OpenSCAD did not produce preview file")

        return str(output_path)

    finally:
        os.unlink(tmp_path)


def _render_preview_with_d_flags(
    scad_path: Path,
    params: Dict[str, Any],
    output_path: Path,
    size: tuple,
    timeout: int,
    env: dict,
) -> str:
    """Fallback PNG preview with -D flags."""
    cmd = [
        "xvfb-run", "--auto-servernum", "--server-args=-screen 0 640x480x24",
        "openscad",
        "-o", str(output_path),
        "--export-format=png",
        f"--imgsize={size[0]},{size[1]}",
    ]

    for key, val in params.items():
        if isinstance(val, bool):
            vstr = "true" if val else "false"
        elif isinstance(val, str):
            vstr = f'"{val}"'
        elif isinstance(val, (list, tuple)):
            vstr = "[" + ", ".join(str(v) for v in val) + "]"
        else:
            vstr = str(val)
        cmd.extend(["-D", f"{key}={vstr}"])

    cmd.append(str(scad_path))

    result = subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        timeout=timeout,
        env=env,
    )

    if result.returncode != 0:
        raise RuntimeError(f"OpenSCAD preview failed: {result.stderr}")
    if not output_path.exists():
        raise RuntimeError("OpenSCAD did not produce preview file")

    return str(output_path)
