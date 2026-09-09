"""
OpenSCAD Customizer Parameter Parser v2
Supports BOTH native OpenSCAD Customizer format (Thingiverse-style) AND
our custom format.

Native format:
    /* [Group Name] */
    // Label text (optional)
    variable = default; // [options]

    Where [options] can be:
    - [true] / [false]           → checkbox
    - [option1,option2,...]      → dropdown (strings or numbers)
    - [label1:value1,label2:v2]  → dropdown with labels
    - [min:max] or [min:max,step] → slider (numbers only)
    - [min:max] with string def  → spinbox (text)

Custom format (fallback):
    /* [Group Name] */
    // Label [type: hint]
    variable = default;

Hidden parameters ("/* [Hidden] */" group) are skipped by default.
"""

import re
import json
from pathlib import Path
from typing import List, Dict, Any, Optional


def parse_scad_params(filepath: str) -> List[Dict[str, Any]]:
    """
    Parse a .scad file and return a list of parameter definitions.
    """
    text = Path(filepath).read_text()
    lines = text.splitlines()
    params = []
    i = 0
    current_group = "Parameters"

    while i < len(lines):
        line = lines[i]
        stripped = line.strip()

        # --- Skip empty lines, block comments, includes ---
        if not stripped:
            i += 1
            continue

        # Skip block comments (except /* [Group] */)
        if stripped.startswith("/*") and not re.match(r'/\*\s*\[(.+?)\]\s*\*/', stripped):
            # Skip until */
            if "*/" not in stripped:
                while i < len(lines) and "*/" not in lines[i]:
                    i += 1
            i += 1
            continue

        # Skip use/include/module/function declarations
        if any(stripped.startswith(kw) for kw in ("use ", "include ", "module ", "function ", "echo(", "//----")):
            i += 1
            continue

        # --- Group header: /* [Group Name] */ ---
        group_match = re.match(r'/\*\s*\[(.+?)\]\s*\*/', stripped)
        if group_match:
            current_group = group_match.group(1).strip()
            i += 1
            continue

        # Skip hidden group entirely
        if current_group.lower() in ("hidden", "advanced", "debug"):
            # Still need to skip parameter lines in hidden group
            # Check if next line is a var declaration
            var_decl = _extract_var_decl(lines, i)
            if var_decl:
                i = var_decl['next_idx']
                continue
            i += 1
            continue

        # --- Look for parameter definition ---
        # Two possible formats:
        # Format 1 (native):  // Label (optional)  
        #                      variable = default; // [options]
        # Format 2 (custom):  // Label [type: hint]
        #                      variable = default;

        # Try Format 2 first (explicit type on comment line)
        custom_match = re.match(
            r'//\s*(.+?)\s*\[(\w+)(?::\s*([^\]]*))?\]\s*$',
            stripped
        )

        if custom_match:
            label = custom_match.group(1).strip()
            param_type = custom_match.group(2).strip().lower()
            hint = custom_match.group(3).strip() if custom_match.group(3) else ""

            # Next line(s) should have the variable declaration
            var_decl = _extract_var_decl(lines, i + 1)
            if not var_decl:
                i += 1
                continue

            param = _build_param(
                var_decl['name'], var_decl['default'], label,
                param_type, hint, current_group
            )
            params.append(param)
            i = var_decl['next_idx']
            continue

        # --- Format 1 (native OpenSCAD Customizer) ---
        # Look for: "// Label" or directly "variable = value; // [options]"
        # or multi-line with comment before var

        # Check if current line is a single-line comment (not a group)
        if stripped.startswith("//") and not stripped.startswith("//------"):
            # This is a label comment or description
            label_text = stripped[2:].strip()

            # Check next line for variable declaration
            var_decl = _extract_var_decl(lines, i + 1)
            if not var_decl:
                i += 1
                continue

            # Extract options from the var declaration line
            param = _parse_native_var(
                var_decl['name'], var_decl['default'],
                var_decl['options'], label_text, current_group
            )
            params.append(param)
            i = var_decl['next_idx']
            continue

        # No comment before — maybe inline format: variable = value; // [options]
        var_decl = _extract_var_decl(lines, i)
        if var_decl:
            param = _parse_native_var(
                var_decl['name'], var_decl['default'],
                var_decl['options'], None, current_group
            )
            if var_decl['options'] or not _should_skip_bare_var(var_decl['name'], var_decl['default']):
                params.append(param)
            i = var_decl['next_idx']
            continue

        i += 1

    return params


def _extract_var_decl(lines: List[str], start_idx: int) -> Optional[Dict[str, Any]]:
    """
    Extract a variable declaration starting at start_idx.
    Returns dict with 'name', 'default', 'options', 'next_idx' or None.
    Handles multi-line declarations and inline // [options].
    """
    decl_lines = []
    j = start_idx
    while j < len(lines):
        dl = lines[j].rstrip()
        if not dl.strip():
            j += 1
            continue
        # If we haven't started collecting yet, skip standalone comments
        # But NOT inline options like: var = val; // [options]
        stripped = dl.strip()
        if stripped.startswith("//") and not stripped.startswith("//["):
            if not decl_lines:
                j += 1
                continue
            break
        # Don't cross group headers
        if re.match(r'/\*\s*\[', stripped):
            break
        decl_lines.append(dl)
        if ";" in dl:
            break
        j += 1

    if not decl_lines:
        return None

    decl = " ".join(decl_lines)

    # Extract inline options:  // [content]
    options_str = None
    opts_match = re.search(r'//\s*\[(.+?)\]\s*$', decl)
    if opts_match:
        options_str = opts_match.group(1).strip()
        decl = decl[:opts_match.start()].strip()

    # Remove trailing semicolon and match "var = value"
    decl_clean = decl.rstrip(" ;\t")
    var_match = re.match(r'(\w+)\s*=\s*(.+)', decl_clean)
    if not var_match:
        return None

    return {
        'name': var_match.group(1),
        'default': var_match.group(2).strip(),
        'options': options_str,
        'next_idx': j + 1,
    }


def _parse_native_var(name: str, default_raw: str, options_str: Optional[str],
                       label: Optional[str], group: str) -> Dict[str, Any]:
    """
    Parse a native OpenSCAD Customizer variable declaration.
    """
    default_val = _parse_value(default_raw)
    param = {
        "name": name,
        "label": label if label else name.replace("_", " ").title(),
        "type": "text",
        "group": group,
        "default": default_val,
    }

    if not options_str:
        param["type"] = _guess_type_from_value(default_val)
        return param

    opt = options_str.strip()

    # === Boolean: [true] or [false] ===
    if opt.lower() == "true":
        param["type"] = "checkbox"
        return param
    if opt.lower() == "false":
        param["type"] = "checkbox"
        param["default"] = False
        return param

    # === Numeric ranges ===
    # Split by ':' first — [0:0.5:20] gives parts [0, 0.5, 20]
    # If all parts are numbers, determine min:step:max vs min:max,step
    colon_parts = [p.strip() for p in opt.split(":")]
    if len(colon_parts) == 3:
        # [min:step:max] format (OpenSCAD native slider)
        try:
            vals = [float(p) for p in colon_parts]
            param["type"] = "slider"
            param["min"] = vals[0]
            param["max"] = vals[2]
            param["step"] = vals[1]
            return param
        except ValueError:
            pass
    elif len(colon_parts) == 2:
        # [min:max] or [min:max,step]
        # Check if second part has a comma: "0.1:250,None" or "0:90,None"
        step = None
        part2 = colon_parts[1]
        if "," in part2:
            sub_parts = [p.strip() for p in part2.split(",")]
            part2 = sub_parts[0]
            # step might be "None" — ignore it
            try:
                step = float(sub_parts[1])
                if step <= 0:
                    step = None
            except ValueError:
                step = None
        try:
            min_v = float(colon_parts[0])
            max_v = float(part2)
            param["type"] = "slider"
            param["min"] = min_v
            param["max"] = max_v
            if step:
                param["step"] = step
            return param
        except ValueError:
            pass

    # === Comma-separated ===
    comma_parts = [p.strip() for p in opt.split(",")]
    if len(comma_parts) >= 2:
        # Check for label:value pairs: "25:25mm,30:30mm"
        has_labels = all(":" in p for p in comma_parts)
        if has_labels:
            options = []
            values = []
            for p in comma_parts:
                lp = [x.strip().strip('"').strip("'") for x in p.split(":", 1)]
                if len(lp) >= 2:
                    options.append(lp[0])
                    values.append(_parse_value(lp[1]))
            param["type"] = "dropdown"
            param["options"] = options
            param["option_values"] = values
            return param

        # Not label:value — check if exactly [0, 1] → checkbox
        try:
            nums = [float(p) for p in comma_parts]
            if len(nums) == 2 and sorted(nums) == [0.0, 1.0]:
                param["type"] = "checkbox"
                return param
        except ValueError:
            pass

        # Check if all are numbers → slider
        try:
            nums = [float(p) for p in comma_parts]
            param["type"] = "slider"
            param["min"] = min(nums)
            param["max"] = max(nums)
            param["step"] = _compute_step(nums)
            return param
        except ValueError:
            pass

        # Bare string options: "opt1,opt2,opt3"
        string_opts = [p.strip().strip('"').strip("'") for p in comma_parts]
        param["type"] = "dropdown"
        param["options"] = string_opts
        return param

    # Single value left: treat as single-option dropdown
    param["type"] = "dropdown"
    param["options"] = [opt.strip('"').strip("'")]
    return param


def _guess_type_from_value(value: Any) -> str:
    """Guess parameter type from its default value."""
    if isinstance(value, bool):
        return "checkbox"
    if isinstance(value, (list, tuple)):
        return "vector"
    if isinstance(value, str):
        return "text"
    return "number"


def _build_param(name: str, default_raw: str, label: str, param_type: str,
                 hint: str, group: str) -> Dict[str, Any]:
    """Build param dict from custom format."""
    default_val = _parse_value(default_raw)
    param = {
        "name": name,
        "label": label,
        "type": param_type,
        "group": group,
        "default": default_val,
    }

    if param_type in ("slider", "spinbox"):
        parts = hint.split(",")
        range_parts = parts[0].split(":")
        if len(range_parts) == 2:
            try:
                param["min"] = _parse_value(range_parts[0].strip())
                param["max"] = _parse_value(range_parts[1].strip())
            except:
                pass
        if len(parts) == 2:
            try:
                param["step"] = _parse_value(parts[1].strip())
            except:
                pass

    elif param_type == "dropdown":
        options = re.findall(r'"([^"]*)"', hint)
        param["options"] = options if options else []

    elif param_type == "checkbox":
        param["type"] = "checkbox"

    elif param_type == "vector":
        param["dimensions"] = len(hint.split(",")) if hint else 3

    return param


def _parse_value(raw: str) -> Any:
    """Parse an OpenSCAD value string to Python."""
    raw = raw.strip()

    if raw == "true":
        return True
    if raw == "false":
        return False

    # Number (int or float)
    try:
        if "." in raw or "e" in raw.lower():
            return float(raw)
        return int(raw)
    except ValueError:
        pass

    # String with quotes
    if (raw.startswith('"') and raw.endswith('"')) or (raw.startswith("'") and raw.endswith("'")):
        return raw[1:-1]

    # Vector [x, y, z]
    if raw.startswith("[") and raw.endswith("]"):
        inner = raw[1:-1]
        parts = [p.strip() for p in inner.split(",")]
        return [_parse_value(p) for p in parts]

    return raw


def _compute_step(nums: List[float]) -> float:
    """Compute a reasonable step size from number array options."""
    diffs = [nums[i+1] - nums[i] for i in range(len(nums)-1)]
    if not diffs:
        return 1.0
    unique_diffs = set(round(d, 6) for d in diffs)
    if len(unique_diffs) == 1:
        step = list(unique_diffs)[0]
        if step > 0:
            return step
    return 1.0


def _should_skip_bare_var(name: str, default_raw: str) -> bool:
    """Heuristic: skip variables that aren't customizer parameters."""
    # Skip if no options and looks like a constant (all caps, underscore prefix, etc.)
    if name.startswith("_"):
        return True
    if re.match(r'^[A-Z_0-9]+$', name):
        return True
    return False


def get_designs(designs_dir: str = "designs") -> List[Dict[str, Any]]:
    """List all .scad files in the designs directory with their parameters."""
    designs = []
    dpath = Path(designs_dir)
    if not dpath.exists():
        return designs

    for scad_file in sorted(dpath.glob("*.scad")):
        params = parse_scad_params(str(scad_file))
        designs.append({
            "name": scad_file.stem,
            "filename": scad_file.name,
            "parameters": params,
        })

    return designs


if __name__ == "__main__":
    # Quick test
    import sys
    if len(sys.argv) > 1:
        params = parse_scad_params(sys.argv[1])
        print(json.dumps(params, indent=2))
    else:
        # Test current designs
        import os
        os.chdir(Path(__file__).parent)
        for d in get_designs():
            print(f"\n=== {d['name']} ===")
            for p in d['parameters']:
                print(f"  {p['name']}: {p['type']} = {p['default']} ({p['label']}) [{p['group']}]")
                if "min" in p: print(f"    range: {p.get('min')} - {p.get('max')} step {p.get('step')}")
                if "options" in p: print(f"    options: {p['options']}")
