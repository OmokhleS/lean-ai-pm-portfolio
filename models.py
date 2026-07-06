"""
models.py — Stateless worker functions, JSON schema handlers, ingestion parser,
and graph-building utility.

Zero-memory constraint: No graph objects live in runtime memory.
All state persists in storage/ as isolated node_[ID].json, edge_[ID].json,
and stakeholder_[ID].json files.
"""

import ast
import json
import operator
import os
import re
import uuid
from typing import Optional

STORAGE_DIR = os.path.join(os.path.dirname(__file__), "storage")


# ---------------------------------------------------------------------------
# Schema defaults & validation
# ---------------------------------------------------------------------------

DEFAULT_NODE = {
    "id": "",
    "number": 0,                       # Reference number shown on canvas
    "label": "",                       # Short display label for canvas
    "state": "unfulfilled",           # validated | unfulfilled | empty_skipped
    "formula": "",
    "current_value": None,
    "thresholds": {
        "threshold_min": 0.0,
        "iteration_caps": 10,
        "input_delta": 0.01,
    },
    "scale": "",
    "unit": "",
    "coordinates": {"x": 0.0, "y": 0.0},
    "execution_count": 0,
    "last_value": None,
    "node_type": "default",            # 'default' | 'junction'
}

DEFAULT_EDGE = {
    "id": "",
    "number": 0,                       # Reference number shown on canvas
    "source_id": "",
    "target_id": "",
    "multiplier": 1.0,
    "conditions": {
        "threshold_min": 0.0,
        "iteration_caps": 10,
        "input_delta": 0.01,
    },
    "is_backward": False,
    "directed": True,                  # False = no arrowhead (undirected)
}

DEFAULT_STAKEHOLDER = {
    "id": "",
    "depends_on": [],
}

VALID_NODE_STATES = {"validated", "unfulfilled", "empty_skipped"}
SAFE_STORAGE_ID_RE = re.compile(r"^[A-Za-z0-9_.:? \-→]+$")
SAFE_STORAGE_DIR = os.path.realpath(STORAGE_DIR)
SAFE_BINARY_OPERATORS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.Pow: operator.pow,
    ast.Mod: operator.mod,
}
SAFE_UNARY_OPERATORS = {
    ast.UAdd: operator.pos,
    ast.USub: operator.neg,
}


def _safe_storage_id(prefix: str, item_id: str) -> str:
    item_id = str(item_id).strip()
    if (
        not item_id
        or item_id in {".", ".."}
        or "/" in item_id
        or "\\" in item_id
        or not SAFE_STORAGE_ID_RE.fullmatch(item_id)
    ):
        raise ValueError(f"invalid {prefix}_id")
    return item_id


def _storage_file_path(prefix: str, item_id: str) -> str:
    safe_id = _safe_storage_id(prefix, item_id)
    filename = os.path.basename(f"{prefix}_{safe_id}.json")
    path = os.path.realpath(os.path.join(STORAGE_DIR, filename))
    if not path.startswith(f"{SAFE_STORAGE_DIR}{os.sep}"):
        raise ValueError(f"invalid {prefix}_id")
    return path


def _validate_node_schema(data: dict) -> dict:
    """Return a node dict guaranteed to have all required fields."""
    result = dict(DEFAULT_NODE)
    result.update({k: v for k, v in data.items() if k in DEFAULT_NODE})
    result["number"] = int(data.get("number", result["number"]))
    result["label"] = str(data.get("label", result["label"]))
    if result["state"] not in VALID_NODE_STATES:
        result["state"] = "unfulfilled"
    if not isinstance(result["thresholds"], dict):
        result["thresholds"] = dict(DEFAULT_NODE["thresholds"])
    else:
        for key, default in DEFAULT_NODE["thresholds"].items():
            result["thresholds"].setdefault(key, default)
    if not isinstance(result["coordinates"], dict):
        result["coordinates"] = {"x": 0.0, "y": 0.0}
    else:
        result["coordinates"].setdefault("x", 0.0)
        result["coordinates"].setdefault("y", 0.0)
    return result


def _validate_edge_schema(data: dict) -> dict:
    """Return an edge dict guaranteed to have all required fields."""
    result = dict(DEFAULT_EDGE)
    result.update({k: v for k, v in data.items() if k in DEFAULT_EDGE})
    result["number"] = int(data.get("number", result["number"]))
    result["directed"] = bool(data.get("directed", result["directed"]))
    try:
        result["multiplier"] = float(result["multiplier"])
    except (TypeError, ValueError):
        result["multiplier"] = 1.0
    if not isinstance(result["conditions"], dict):
        result["conditions"] = dict(DEFAULT_EDGE["conditions"])
    else:
        for key, default in DEFAULT_EDGE["conditions"].items():
            result["conditions"].setdefault(key, default)
    result["is_backward"] = bool(result["is_backward"])
    return result


# ---------------------------------------------------------------------------
# NodeFileHandler
# ---------------------------------------------------------------------------

class NodeFileHandler:
    @staticmethod
    def path(node_id: str) -> str:
        return _storage_file_path("node", node_id)

    @staticmethod
    def read(node_id: str) -> dict:
        path = _storage_file_path("node", node_id)
        with open(path, "r") as f:
            raw = json.load(f)
        return _validate_node_schema(raw)

    @staticmethod
    def write(node_id: str, data: dict) -> bool:
        """Write node to disk. Returns True if write occurred, False if skipped (identical)."""
        data = _validate_node_schema(data)
        path = _storage_file_path("node", node_id)
        # Redundant-write elimination
        if os.path.exists(path):
            try:
                with open(path, "r") as f:
                    existing = json.load(f)
                if existing == data:
                    return False
            except (json.JSONDecodeError, OSError):
                pass
        with open(path, "w") as f:
            json.dump(data, f, indent=2)
        return True

    @staticmethod
    def exists(node_id: str) -> bool:
        return os.path.exists(_storage_file_path("node", node_id))

    @staticmethod
    def delete(node_id: str) -> None:
        path = _storage_file_path("node", node_id)
        if os.path.exists(path):
            os.remove(path)

    @staticmethod
    def all_ids() -> list:
        """Return all node IDs found in storage/."""
        ids = []
        for fname in os.listdir(STORAGE_DIR):
            if fname.startswith("node_") and fname.endswith(".json"):
                ids.append(fname[5:-5])
        return ids


# ---------------------------------------------------------------------------
# EdgeFileHandler
# ---------------------------------------------------------------------------

class EdgeFileHandler:
    @staticmethod
    def path(edge_id: str) -> str:
        return _storage_file_path("edge", edge_id)

    @staticmethod
    def read(edge_id: str) -> dict:
        path = _storage_file_path("edge", edge_id)
        with open(path, "r") as f:
            raw = json.load(f)
        return _validate_edge_schema(raw)

    @staticmethod
    def write(edge_id: str, data: dict) -> bool:
        """Write edge to disk. Returns True if write occurred, False if skipped."""
        data = _validate_edge_schema(data)
        path = _storage_file_path("edge", edge_id)
        if os.path.exists(path):
            try:
                with open(path, "r") as f:
                    existing = json.load(f)
                if existing == data:
                    return False
            except (json.JSONDecodeError, OSError):
                pass
        with open(path, "w") as f:
            json.dump(data, f, indent=2)
        return True

    @staticmethod
    def exists(edge_id: str) -> bool:
        return os.path.exists(_storage_file_path("edge", edge_id))

    @staticmethod
    def delete(edge_id: str) -> None:
        path = _storage_file_path("edge", edge_id)
        if os.path.exists(path):
            os.remove(path)

    @staticmethod
    def all_ids() -> list:
        """Return all edge IDs found in storage/."""
        ids = []
        for fname in os.listdir(STORAGE_DIR):
            if fname.startswith("edge_") and fname.endswith(".json"):
                ids.append(fname[5:-5])
        return ids


# ---------------------------------------------------------------------------
# StakeholderFileHandler
# ---------------------------------------------------------------------------

class StakeholderFileHandler:
    @staticmethod
    def path(stakeholder_id: str) -> str:
        return _storage_file_path("stakeholder", stakeholder_id)

    @staticmethod
    def read(stakeholder_id: str) -> dict:
        path = _storage_file_path("stakeholder", stakeholder_id)
        with open(path, "r") as f:
            raw = json.load(f)
        result = dict(DEFAULT_STAKEHOLDER)
        result.update({k: v for k, v in raw.items() if k in DEFAULT_STAKEHOLDER})
        if not isinstance(result["depends_on"], list):
            result["depends_on"] = []
        return result

    @staticmethod
    def write(stakeholder_id: str, data: dict) -> bool:
        result = dict(DEFAULT_STAKEHOLDER)
        result.update({k: v for k, v in data.items() if k in DEFAULT_STAKEHOLDER})
        path = _storage_file_path("stakeholder", stakeholder_id)
        if os.path.exists(path):
            try:
                with open(path, "r") as f:
                    existing = json.load(f)
                if existing == result:
                    return False
            except (json.JSONDecodeError, OSError):
                pass
        with open(path, "w") as f:
            json.dump(result, f, indent=2)
        return True


# ---------------------------------------------------------------------------
# execute_node — Stateless worker (zero topology awareness)
# ---------------------------------------------------------------------------

def _get_parent_node_ids(node_id: str) -> list:
    """
    Scan all edge files to find edges whose target_id == node_id.
    Returns list of (source_id, is_backward) tuples.
    """
    parents = []
    for edge_id in EdgeFileHandler.all_ids():
        try:
            edge = EdgeFileHandler.read(edge_id)
            if edge["target_id"] == node_id:
                parents.append((edge["source_id"], edge.get("is_backward", False)))
        except (FileNotFoundError, json.JSONDecodeError, KeyError):
            continue
    return parents


def _ilp_check(node_id: str) -> str:
    """
    Inductive Logic Programming validation check.
    Returns the state the node should be in based on parent states:
    - All required (non-backward) parents validated → 'validated'
    - Any required parent unfulfilled → 'unfulfilled'
    - All required parents empty_skipped (or no parents) → 'empty_skipped'
    """
    parent_entries = _get_parent_node_ids(node_id)
    # Only forward (non-backward) edges count for ILP validation
    required_parents = [src for src, is_bwd in parent_entries if not is_bwd]

    if not required_parents:
        return "validated"

    states = []
    for src_id in required_parents:
        try:
            parent = NodeFileHandler.read(src_id)
            states.append(parent["state"])
        except FileNotFoundError:
            states.append("unfulfilled")

    if all(s == "validated" for s in states):
        return "validated"
    if all(s == "empty_skipped" for s in states):
        return "empty_skipped"
    if any(s == "unfulfilled" for s in states):
        return "unfulfilled"
    # Mixed validated + empty_skipped → validated (non-blocking passes through)
    if all(s in ("validated", "empty_skipped") for s in states):
        return "validated"
    return "unfulfilled"


def _apply_formula(formula: str, current_value, multiplier: float = 1.0):
    """
    Apply a simple formula string to current_value.
    Supports basic arithmetic expressions using 'value' as the variable.
    Returns the computed float, or current_value if formula is blank/invalid.
    """
    if not formula or not formula.strip():
        return current_value
    try:
        local = {"value": float(current_value) if current_value is not None else 0.0}
        expression = ast.parse(formula, mode="eval")
        result = _evaluate_formula_ast(expression.body, local)
        return float(result) * multiplier
    except Exception:
        return current_value


def _evaluate_formula_ast(node: ast.AST, local: dict):
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
        return node.value
    if isinstance(node, ast.Name) and node.id == "value":
        return local["value"]
    if isinstance(node, ast.BinOp) and type(node.op) in SAFE_BINARY_OPERATORS:
        left = _evaluate_formula_ast(node.left, local)
        right = _evaluate_formula_ast(node.right, local)
        return SAFE_BINARY_OPERATORS[type(node.op)](left, right)
    if isinstance(node, ast.UnaryOp) and type(node.op) in SAFE_UNARY_OPERATORS:
        operand = _evaluate_formula_ast(node.operand, local)
        return SAFE_UNARY_OPERATORS[type(node.op)](operand)
    raise ValueError("unsupported formula")


def execute_node(node_file_path: str) -> dict:
    """
    Stateless worker: load one node file, apply formula, run ILP check,
    update state and value, write back to disk.
    Returns the updated node dict.
    Zero global topology awareness — reads only the single file + parent files.
    """
    node_id = os.path.basename(node_file_path).replace("node_", "").replace(".json", "")
    with open(node_file_path, "r") as f:
        node = _validate_node_schema(json.load(f))

    # Apply formula
    new_value = _apply_formula(node["formula"], node["current_value"])
    node["current_value"] = new_value

    # ILP state check
    derived_state = _ilp_check(node_id)
    node["state"] = derived_state
    node["execution_count"] = node.get("execution_count", 0) + 1

    NodeFileHandler.write(node_id, node)
    return node


# ---------------------------------------------------------------------------
# add_connection — Layout-aware graph builder
# ---------------------------------------------------------------------------

def add_connection(
    source: str,
    target: str,
    logic_dict: Optional[dict] = None,
    coordinates: Optional[dict] = None,
) -> dict:
    """
    Programmatically generate and append edge and node files to storage/.
    Incremental — never overwrites active node files.
    Returns the created edge data.
    """
    if logic_dict is None:
        logic_dict = {}

    # Determine if this is a backward edge
    is_backward = bool(logic_dict.get("is_backward", False))

    # Build edge data with fallback pass-through schema for missing keys
    edge_id = logic_dict.get("id") or f"edge_{source}_to_{target}"
    edge_data = _validate_edge_schema({
        "id": edge_id,
        "source_id": source,
        "target_id": target,
        "multiplier": logic_dict.get("multiplier", 1.0),
        "conditions": {
            "threshold_min": logic_dict.get("threshold_min", 0.0),
            "iteration_caps": logic_dict.get("iteration_caps", 10),
            "input_delta": logic_dict.get("input_delta", 0.01),
        },
        "is_backward": is_backward,
    })
    EdgeFileHandler.write(edge_id, edge_data)

    # Ensure source node file exists (do not overwrite if active)
    if not NodeFileHandler.exists(source):
        src_coords = (coordinates or {}).get("source", {"x": 0.0, "y": 0.0})
        src_node = dict(DEFAULT_NODE)
        src_node["id"] = source
        src_node["coordinates"] = src_coords
        NodeFileHandler.write(source, src_node)

    # Ensure target node file exists (do not overwrite if active)
    if not NodeFileHandler.exists(target):
        tgt_coords = (coordinates or {}).get("target", {"x": 100.0, "y": 0.0})
        tgt_node = dict(DEFAULT_NODE)
        tgt_node["id"] = target
        tgt_node["coordinates"] = tgt_coords
        NodeFileHandler.write(target, tgt_node)

    return edge_data


# ---------------------------------------------------------------------------
# check_loop — Stateless cycle detection
# ---------------------------------------------------------------------------

def check_loop(source_id: str, target_id: str) -> bool:
    """
    Returns True if target_id feeds back (directly or transitively) to source_id,
    by scanning edge files only. No graph object loaded into memory.
    """
    visited = set()
    queue = [target_id]
    while queue:
        current = queue.pop(0)
        if current == source_id:
            return True
        if current in visited:
            continue
        visited.add(current)
        for edge_id in EdgeFileHandler.all_ids():
            try:
                edge = EdgeFileHandler.read(edge_id)
                if edge["source_id"] == current and not edge.get("is_backward", False):
                    queue.append(edge["target_id"])
            except (FileNotFoundError, json.JSONDecodeError, KeyError):
                continue
    return False


# ---------------------------------------------------------------------------
# Ingestion Parser — Root node entry point
# ---------------------------------------------------------------------------

# Fixed initial downstream path
INITIAL_PATH = ["problem_statement", "why", "market_landscape"]

INITIAL_COORDINATES = [
    {"x": 100.0, "y": 300.0},
    {"x": 350.0, "y": 300.0},
    {"x": 600.0, "y": 300.0},
]


def ingest(text_block: str) -> list:
    """
    Stateless ingestion parser. Accepts raw text, writes the root node
    (problem_statement) with the supplied text as formula, then spawns
    the fixed downstream placeholder path:
        problem_statement → why → market_landscape

    Returns list of created/updated node IDs.
    """
    created = []

    # Write root node with supplied text
    root_id = INITIAL_PATH[0]
    root_node = dict(DEFAULT_NODE)
    root_node["id"] = root_id
    root_node["formula"] = text_block.strip()
    root_node["state"] = "validated"   # root is self-validating on ingestion
    root_node["coordinates"] = INITIAL_COORDINATES[0]
    NodeFileHandler.write(root_id, root_node)
    created.append(root_id)

    # Spawn downstream placeholder nodes and edges
    for i in range(1, len(INITIAL_PATH)):
        node_id = INITIAL_PATH[i]
        if not NodeFileHandler.exists(node_id):
            placeholder = dict(DEFAULT_NODE)
            placeholder["id"] = node_id
            placeholder["coordinates"] = INITIAL_COORDINATES[i]
            NodeFileHandler.write(node_id, placeholder)
        created.append(node_id)

        edge_id = f"edge_{INITIAL_PATH[i-1]}_to_{INITIAL_PATH[i]}"
        if not EdgeFileHandler.exists(edge_id):
            add_connection(
                source=INITIAL_PATH[i - 1],
                target=INITIAL_PATH[i],
                logic_dict={"id": edge_id, "threshold_min": 0.0},
                coordinates={
                    "source": INITIAL_COORDINATES[i - 1],
                    "target": INITIAL_COORDINATES[i],
                },
            )

    return created
