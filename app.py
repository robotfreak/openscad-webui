"""
OpenSCAD Web Customizer - Flask Backend (Phase 2: Celery async rendering)
"""

import os
import re
import uuid
import json
import shutil
from pathlib import Path
from flask import Flask, render_template, jsonify, request, send_file, abort

from parser import get_designs, parse_scad_params
from renderer import render_stl, render_preview
from presets import init_db, list_presets, save_preset, delete_preset
from tasks import render_stl_task

app = Flask(__name__)

DESIGNS_DIR = Path(__file__).parent / "designs"
OUTPUT_DIR = Path(__file__).parent / "output"
PREVIEW_DIR = Path(__file__).parent / "preview"
OUTPUT_DIR.mkdir(exist_ok=True)
PREVIEW_DIR.mkdir(exist_ok=True)

# Initialize presets DB on startup
init_db()


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/designs")
def list_designs():
    """List all available .scad designs with their parameters."""
    designs = get_designs(str(DESIGNS_DIR))
    return jsonify(designs)


@app.route("/api/designs/<name>")
def design_detail(name):
    """Get full parameter schema for a single design."""
    scad_file = DESIGNS_DIR / f"{name}.scad"
    if not scad_file.exists():
        abort(404, description="Design not found")
    params = parse_scad_params(str(scad_file))
    return jsonify({
        "name": name,
        "filename": scad_file.name,
        "parameters": params,
    })


def _sanitize_design_name(name):
    """Sanitize a design name: only alphanumeric, underscore, hyphen, dot.
    Returns the sanitized name or None if invalid."""
    if not name or len(name) > 255:
        return None
    # Remove .scad extension if present
    if name.endswith('.scad'):
        name = name[:-5]
    # Only allow alphanumeric, underscore, hyphen, dot
    if not re.match(r'^[a-zA-Z0-9._-]+$', name):
        return None
    # Prevent path traversal
    if '..' in name or '/' in name or '\\' in name:
        return None
    return name


@app.route("/api/designs/upload", methods=["POST"])
def upload_design():
    """Upload a .scad file to the designs/ directory.
    Multipart form: file=<scad file>, name=<optional custom name>
    """
    if "file" not in request.files:
        return jsonify({"error": "Keine Datei hochgeladen"}), 400

    file = request.files["file"]
    if file.filename == "":
        return jsonify({"error": "Keine Datei ausgewaehlt"}), 400

    # Check extension
    if not file.filename.lower().endswith(".scad"):
        return jsonify({"error": "Nur .scad Dateien sind erlaubt"}), 400

    # Determine design name
    custom_name = request.form.get("name", "").strip()
    if custom_name:
        design_name = _sanitize_design_name(custom_name)
        if not design_name:
            return jsonify({"error": "Ungueltiger Design-Name. Nur Buchstaben, Zahlen, _ - . erlaubt"}), 400
    else:
        # Use original filename without extension
        original = file.filename.rsplit(".", 1)[0]
        design_name = _sanitize_design_name(original)
        if not design_name:
            return jsonify({"error": "Ungueltiger Dateiname"}), 400

    # Check if already exists
    target = DESIGNS_DIR / f"{design_name}.scad"
    if target.exists():
        return jsonify({"error": f"Design '{design_name}' existiert bereits"}), 409

    # Size limit: 5MB
    file.seek(0, 2)
    size = file.tell()
    file.seek(0)
    if size > 5 * 1024 * 1024:
        return jsonify({"error": "Datei zu gross (max 5MB)"}), 400

    # Save
    file.save(str(target))

    # Parse to verify it's valid and get parameter count
    try:
        params = parse_scad_params(str(target))
    except Exception as e:
        # Remove invalid file
        target.unlink(missing_ok=True)
        return jsonify({"error": f"Parser-Fehler: {e}"}), 400

    return jsonify({
        "name": design_name,
        "filename": target.name,
        "parameter_count": len(params),
        "message": f"Design '{design_name}' erfolgreich hochgeladen ({len(params)} Parameter)"
    }), 201


@app.route("/api/designs/<name>", methods=["DELETE"])
def delete_design(name):
    """Delete a .scad design file and its cached thumbnail."""
    design_name = _sanitize_design_name(name)
    if not design_name:
        return jsonify({"error": "Ungueltiger Design-Name"}), 400

    scad_file = DESIGNS_DIR / f"{design_name}.scad"
    if not scad_file.exists():
        return jsonify({"error": "Design nicht gefunden"}), 404

    scad_file.unlink()

    # Remove cached thumbnail
    thumb = PREVIEW_DIR / f"thumb_{design_name}.png"
    thumb.unlink(missing_ok=True)

    # Remove any generated previews for this design
    for f in PREVIEW_DIR.glob(f"{design_name}_*.png"):
        f.unlink(missing_ok=True)

    return jsonify({"deleted": True, "name": design_name})


@app.route("/api/designs/<name>/thumbnail")
def design_thumbnail(name):
    """Serve or generate a thumbnail PNG for a design with default parameters."""
    scad_file = DESIGNS_DIR / f"{name}.scad"
    if not scad_file.exists():
        abort(404, description="Design not found")

    cached = PREVIEW_DIR / f"thumb_{name}.png"
    if cached.exists():
        return send_file(cached, mimetype="image/png")

    params = {}
    schema = parse_scad_params(str(scad_file))
    for p in schema:
        params[p["name"]] = p.get("default")

    try:
        render_preview(str(scad_file), params, str(cached), size=(320, 240), timeout=60)
    except Exception as e:
        abort(500, description=f"Thumbnail render failed: {e}")

    if not cached.exists():
        abort(500, description="Thumbnail not produced")

    return send_file(cached, mimetype="image/png")


@app.route("/api/preview", methods=["POST"])
def preview():
    """
    POST JSON: { "design": "example", "params": { ... } }
    Synchronous PNG preview (fast). Returns preview URL immediately.
    """
    data = request.get_json()
    if not data:
        abort(400, "No JSON payload")

    design_name = data.get("design")
    params = data.get("params", {})

    if not design_name:
        abort(400, "Missing 'design' field")

    scad_file = DESIGNS_DIR / f"{design_name}.scad"
    if not scad_file.exists():
        abort(404, "Design not found")

    token = str(uuid.uuid4())[:8]
    output_file = PREVIEW_DIR / f"{design_name}_{token}.png"

    try:
        render_preview(str(scad_file), params, str(output_file), size=(640, 480))
    except Exception as e:
        return jsonify({"error": str(e)}), 500

    return jsonify({
        "preview_url": f"/api/preview/{token}.png",
        "token": token,
    })


@app.route("/api/preview/<token>.png")
def get_preview(token):
    """Serve a generated preview PNG."""
    for f in PREVIEW_DIR.glob(f"*_{token}.png"):
        return send_file(f, mimetype="image/png")
    abort(404, "Preview not found")


@app.route("/api/render", methods=["POST"])
def render():
    """
    POST JSON: { "design": "example", "params": { ... } }
    Queues a Celery job for STL rendering. Returns immediately with job_id.
    """
    data = request.get_json()
    if not data:
        abort(400, "No JSON payload")

    design_name = data.get("design")
    params = data.get("params", {})

    if not design_name:
        abort(400, "Missing 'design' field")

    scad_file = DESIGNS_DIR / f"{design_name}.scad"
    if not scad_file.exists():
        abort(404, "Design not found")

    # Validate params against schema
    schema = parse_scad_params(str(scad_file))
    schema_names = {p["name"] for p in schema}
    for key in params:
        if key not in schema_names:
            abort(400, f"Unknown parameter: {key}")

    # Queue async Celery task
    task = render_stl_task.delay(design_name, params)

    return jsonify({
        "job_id": task.id,
        "status": "queued",
        "design": design_name,
    })


@app.route("/api/jobs/<job_id>")
def job_status(job_id):
    """Poll render job status via Celery."""
    task = render_stl_task.AsyncResult(job_id)
    result = {
        "job_id": job_id,
        "status": task.status,
    }
    if task.status == "PENDING":
        result["status"] = "queued"
    elif task.status == "STARTED":
        result["status"] = task.info.get("status", "rendering") if task.info else "rendering"
        result["token"] = task.info.get("token") if task.info else None
    elif task.status == "FAILURE":
        result["status"] = "error"
        result["error"] = str(task.result)
    elif task.status == "SUCCESS":
        data = task.result
        result.update(data)
        result["status"] = "done"

    return jsonify(result)


@app.route("/api/download/<token>")
def download(token):
    """Download a generated STL file (attachment)."""
    for f in OUTPUT_DIR.glob(f"*_{token}.stl"):
        return send_file(f, as_attachment=True, download_name=f.name)
    abort(404, "File not found")


@app.route("/api/stl/<token>")
def stl_inline(token):
    """Serve STL inline for 3D viewer (no attachment)."""
    for f in OUTPUT_DIR.glob(f"*_{token}.stl"):
        return send_file(f, mimetype="model/stl")
    abort(404, "File not found")


# ===================== PRESETS =====================

@app.route("/api/presets", methods=["GET"])
def get_presets():
    """List presets for a design. Query param: design=<name>"""
    design = request.args.get("design")
    if not design:
        abort(400, "Missing 'design' query parameter")
    presets = list_presets(design)
    return jsonify(presets)


@app.route("/api/presets", methods=["POST"])
def create_preset():
    """
    POST JSON: { "design": "example", "preset_name": "...", "params": { ... } }
    """
    data = request.get_json()
    if not data:
        abort(400, "No JSON payload")

    design = data.get("design")
    preset_name = data.get("preset_name")
    params = data.get("params", {})

    if not design or not preset_name:
        abort(400, "Missing 'design' or 'preset_name'")

    preset_id = save_preset(design, preset_name, params)
    return jsonify({"id": preset_id, "preset_name": preset_name, "design": design})


@app.route("/api/presets/<id>", methods=["DELETE"])
def remove_preset(id):
    """Delete a preset by id."""
    if delete_preset(int(id)):
        return jsonify({"deleted": True})
    abort(404, "Preset not found")


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8765, debug=True)
