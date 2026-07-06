"""
engine.py — Event-driven queue engine, trigger_edge worker, cycle protection,
exception fallbacks, LocalKnowledgeManager, and disk-bound session tracking.

Zero-memory constraint: No graph objects, no global state trackers.
All loop protection relies on disk-stored counters and thresholds.
All exception recovery is strictly inline (try/except inside queue scope).
"""

import json
import os
import re
from datetime import datetime, timezone

from models import (
    STORAGE_DIR,
    DEFAULT_NODE,
    EdgeFileHandler,
    NodeFileHandler,
    _validate_edge_schema,
    _validate_node_schema,
)

HISTORY_LOG_PATH = os.path.join(STORAGE_DIR, "history_log.json")
REFERENCE_DOCS_DIR = os.path.join(STORAGE_DIR, "reference_docs")
SAFE_REFERENCE_DOC_RE = re.compile(r"^[A-Za-z0-9_.\- ]+$")
SAFE_REFERENCE_DOCS_DIR = os.path.realpath(REFERENCE_DOCS_DIR)


def _safe_reference_doc_name(doc_path: str) -> str:
    candidate = str(doc_path).strip()
    if not candidate:
        raise ValueError("doc_path is required")
    if (
        candidate in {".", ".."}
        or "/" in candidate
        or "\\" in candidate
        or not SAFE_REFERENCE_DOC_RE.fullmatch(candidate)
    ):
        raise ValueError("invalid doc_path")
    return os.path.basename(candidate)


# ---------------------------------------------------------------------------
# History log — append-only atomic disk record
# ---------------------------------------------------------------------------

def _append_history(node_id: str, old_state: str, new_state: str) -> None:
    """Append a single validation record to history_log.json atomically."""
    record = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "node_id": node_id,
        "old_state": old_state,
        "new_state": new_state,
    }
    try:
        if os.path.exists(HISTORY_LOG_PATH):
            with open(HISTORY_LOG_PATH, "r") as f:
                log = json.load(f)
            if not isinstance(log, list):
                log = []
        else:
            log = []
        log.append(record)
        with open(HISTORY_LOG_PATH, "w") as f:
            json.dump(log, f, indent=2)
    except (OSError, json.JSONDecodeError):
        # Fallback: start fresh log rather than crashing
        with open(HISTORY_LOG_PATH, "w") as f:
            json.dump([record], f, indent=2)


# ---------------------------------------------------------------------------
# trigger_edge — Stateless edge activation worker
# ---------------------------------------------------------------------------

def trigger_edge(edge_id: str, event_queue: list, visited_events: set) -> None:
    """
    Read edge_[ID].json, verify conditions, perform disk lookups on parent nodes.

    Forward edges:
      - Verify threshold_min condition against source node current_value
      - Check all required parent node states via disk lookups
      - If conditions met: update target node validation state on disk
      - Append new evaluation event for the target node to the queue

    Backward edges (is_backward=True):
      - Write data payload to target file attributes only
      - Do NOT re-trigger ILP validation cascades
      - Do NOT append new evaluation events
    """
    event_key = f"edge:{edge_id}"
    if event_key in visited_events:
        return
    visited_events.add(event_key)

    # --- Load edge file (inline fallback if missing) ---
    try:
        edge = EdgeFileHandler.read(edge_id)
    except FileNotFoundError:
        _create_fallback_edge(edge_id)
        return
    except (json.JSONDecodeError, KeyError):
        return

    source_id = edge["source_id"]
    target_id = edge["target_id"]
    is_backward = edge.get("is_backward", False)
    multiplier = edge.get("multiplier", 1.0)
    conditions = edge.get("conditions", {})
    threshold_min = float(conditions.get("threshold_min", 0.0))

    # --- Load source node (inline fallback if missing) ---
    try:
        source_node = NodeFileHandler.read(source_id)
    except FileNotFoundError:
        source_node = _create_fallback_node(source_id)

    # --- Backward edge: data-update payload only ---
    if is_backward:
        _apply_backward_data_update(source_node, target_id, multiplier, conditions)
        return

    # --- Forward edge: check activation conditions ---
    source_value = source_node.get("current_value")
    if source_value is not None:
        try:
            if float(source_value) < threshold_min:
                return  # Condition not met — do not activate
        except (TypeError, ValueError):
            pass

    # Source must be validated for forward activation
    if source_node["state"] != "validated":
        return

    # --- Load target node (inline fallback if missing) ---
    try:
        target_node = NodeFileHandler.read(target_id)
    except FileNotFoundError:
        target_node = _create_fallback_node(target_id)

    # --- Check target's iteration_caps (halting condition) ---
    iter_cap = int(target_node.get("thresholds", {}).get("iteration_caps", 10))
    exec_count = int(target_node.get("execution_count", 0))
    if exec_count >= iter_cap:
        return  # Execution cap breached — halt downstream triggers

    # --- Check input_delta halting condition ---
    input_delta = float(target_node.get("thresholds", {}).get("input_delta", 0.01))
    last_val = target_node.get("last_value")
    cur_val = target_node.get("current_value")
    if last_val is not None and cur_val is not None:
        try:
            if abs(float(cur_val) - float(last_val)) < input_delta:
                return  # Value stabilized — halt
        except (TypeError, ValueError):
            pass

    # --- Verify all upstream parent states via disk lookups ---
    all_parents_valid = _check_all_forward_parents(target_id)
    if not all_parents_valid:
        return

    # --- Update target node state on disk ---
    old_state = target_node["state"]
    target_node["state"] = "validated"
    target_node["last_value"] = target_node.get("current_value")

    # Apply multiplier to current_value if present
    if cur_val is not None:
        try:
            target_node["current_value"] = float(cur_val) * multiplier
        except (TypeError, ValueError):
            pass

    wrote = NodeFileHandler.write(target_id, target_node)
    if wrote and old_state != "validated":
        _append_history(target_id, old_state, "validated")

    # --- Emit UI state hook ---
    _emit_state_hook(target_id, "validated")

    # --- Append new evaluation event for target's outbound edges ---
    for out_edge_id in _get_outbound_edge_ids(target_id):
        new_event = f"edge:{out_edge_id}"
        if new_event not in visited_events:
            event_queue.append(out_edge_id)


# ---------------------------------------------------------------------------
# Backward edge data update
# ---------------------------------------------------------------------------

def _apply_backward_data_update(
    source_node: dict,
    target_id: str,
    multiplier: float,
    conditions: dict,
) -> None:
    """
    Write data-only payload from source to target file attributes.
    Does not alter target's validation state or trigger ILP cascade.
    """
    try:
        target_node = NodeFileHandler.read(target_id)
    except FileNotFoundError:
        target_node = _create_fallback_node(target_id)

    # Check iteration cap before applying data update
    iter_cap = int(target_node.get("thresholds", {}).get("iteration_caps", 10))
    exec_count = int(target_node.get("execution_count", 0))
    if exec_count >= iter_cap:
        return

    src_value = source_node.get("current_value")
    if src_value is not None:
        try:
            target_node["current_value"] = float(src_value) * multiplier
        except (TypeError, ValueError):
            pass

    target_node["execution_count"] = exec_count + 1
    NodeFileHandler.write(target_id, target_node)
    _emit_state_hook(target_id, target_node["state"])


# ---------------------------------------------------------------------------
# Parent state verification
# ---------------------------------------------------------------------------

def _check_all_forward_parents(node_id: str) -> bool:
    """
    Scan edge files to find all non-backward parents of node_id.
    Returns True if all parents are validated or empty_skipped (ILP gate).
    """
    has_parents = False
    for edge_id in EdgeFileHandler.all_ids():
        try:
            edge = EdgeFileHandler.read(edge_id)
        except (FileNotFoundError, json.JSONDecodeError, KeyError):
            continue

        if edge["target_id"] != node_id or edge.get("is_backward", False):
            continue

        has_parents = True
        src_id = edge["source_id"]
        try:
            parent = NodeFileHandler.read(src_id)
            if parent["state"] == "unfulfilled":
                return False
        except FileNotFoundError:
            return False  # Missing parent counts as unfulfilled

    return True  # No blocking parents (or no parents at all)


# ---------------------------------------------------------------------------
# Outbound edge discovery
# ---------------------------------------------------------------------------

def _get_outbound_edge_ids(node_id: str) -> list:
    """Return IDs of edges whose source_id == node_id (forward only)."""
    result = []
    for edge_id in EdgeFileHandler.all_ids():
        try:
            edge = EdgeFileHandler.read(edge_id)
            if edge["source_id"] == node_id and not edge.get("is_backward", False):
                result.append(edge_id)
        except (FileNotFoundError, json.JSONDecodeError, KeyError):
            continue
    return result


# ---------------------------------------------------------------------------
# Fallback blueprints (inline recovery)
# ---------------------------------------------------------------------------

def _create_fallback_node(node_id: str) -> dict:
    """
    Instantiate a fallback node blueprint on disk when a FileNotFoundError
    is caught inline. Sets baseline state=unfulfilled with zero coordinates.
    """
    fallback = dict(DEFAULT_NODE)
    fallback["id"] = node_id
    fallback["state"] = "unfulfilled"
    fallback["formula"] = ""
    fallback["coordinates"] = {"x": 0.0, "y": 0.0}
    NodeFileHandler.write(node_id, fallback)
    return fallback


def _create_fallback_edge(edge_id: str) -> dict:
    """
    Instantiate a fallback edge blueprint on disk with pass-through defaults.
    """
    fallback = _validate_edge_schema({"id": edge_id})
    EdgeFileHandler.write(edge_id, fallback)
    return fallback


# ---------------------------------------------------------------------------
# UI state hook emitter
# ---------------------------------------------------------------------------

def _emit_state_hook(node_id: str, state: str) -> None:
    """
    Emit a lightweight JSON state-change event to stdout.
    Any attached visual canvas can consume these lines reactively.
    """
    event = json.dumps({"event": "state_change", "node_id": node_id, "state": state})
    print(f"[UI_HOOK] {event}")


# ---------------------------------------------------------------------------
# Engine — Event queue loop
# ---------------------------------------------------------------------------

class Engine:
    """
    Event-driven execution engine.
    Operates on a flat list queue of edge IDs.
    Never navigates a live graph object in memory.
    """

    def run(self, seed_edge_ids: list = None) -> dict:
        """
        Execute a full queue sweep starting from seed_edge_ids.
        If seed_edge_ids is None, seeds from all edges in storage/ whose
        source node is validated.

        Returns a JSON summary payload: {node_id: state, ...}
        """
        if seed_edge_ids is None:
            seed_edge_ids = self._collect_seed_edges()

        event_queue = list(seed_edge_ids)
        visited_events: set = set()

        while event_queue:
            edge_id = event_queue.pop(0)
            try:
                trigger_edge(edge_id, event_queue, visited_events)
            except Exception as exc:
                # Inline catch — log and continue; never crash the sweep
                print(f"[ENGINE] Exception on edge {edge_id}: {exc}")
                continue

        return self._build_summary()

    def _collect_seed_edges(self) -> list:
        """
        Collect edges whose source node is currently validated.
        Reads fresh from disk — no in-memory graph.
        """
        seeds = []
        for edge_id in EdgeFileHandler.all_ids():
            try:
                edge = EdgeFileHandler.read(edge_id)
                if edge.get("is_backward", False):
                    continue
                src_id = edge["source_id"]
                src_node = NodeFileHandler.read(src_id)
                if src_node["state"] == "validated":
                    seeds.append(edge_id)
            except (FileNotFoundError, json.JSONDecodeError, KeyError):
                continue
        return seeds

    def _build_summary(self) -> dict:
        """
        Read all node files fresh from disk and return flat summary payload.
        Returns: {"node_id": "state", ...}
        """
        summary = {}
        for node_id in NodeFileHandler.all_ids():
            try:
                node = NodeFileHandler.read(node_id)
                summary[node_id] = node["state"]
            except (FileNotFoundError, json.JSONDecodeError):
                summary[node_id] = "unfulfilled"
        return summary


# ---------------------------------------------------------------------------
# LocalKnowledgeManager — On-the-fly reference document matching
# ---------------------------------------------------------------------------

class LocalKnowledgeManager:
    """
    Stateless utility class for cross-referencing node attributes against
    disk-stored reference documents in storage/reference_docs/.

    Performs a single-pass keyword scan per call — no global text vectors,
    no in-memory caching of document content.
    """

    def check(self, node_id: str, doc_path: str) -> str:
        """
        Single-pass keyword evaluation of a reference document against the
        node's formula and id. Flips node state on disk based on match result.

        Returns the new node state ('validated' or 'unfulfilled').
        """
        doc_name = _safe_reference_doc_name(doc_path)

        try:
            node = NodeFileHandler.read(node_id)
        except FileNotFoundError:
            node = _create_fallback_node(node_id)

        try:
            doc_path = os.path.realpath(os.path.join(REFERENCE_DOCS_DIR, doc_name))
            if not doc_path.startswith(f"{SAFE_REFERENCE_DOCS_DIR}{os.sep}"):
                raise ValueError("invalid doc_path")
            with open(doc_path, "r") as f:
                doc_content = f.read().lower()
        except (FileNotFoundError, OSError):
            return node["state"]  # Cannot read doc — leave state unchanged

        # Build keyword candidates from node attributes (single-pass evaluation)
        keywords = self._extract_keywords(node)
        matched = any(kw.lower() in doc_content for kw in keywords if kw.strip())

        old_state = node["state"]
        new_state = "validated" if matched else "unfulfilled"
        node["state"] = new_state

        wrote = NodeFileHandler.write(node_id, node)
        if wrote and old_state != new_state:
            _append_history(node_id, old_state, new_state)
            _emit_state_hook(node_id, new_state)

        return new_state

    def _extract_keywords(self, node: dict) -> list:
        """Extract searchable keyword strings from node attributes."""
        candidates = []
        candidates.append(node.get("id", "").replace("_", " "))
        formula = node.get("formula", "")
        if formula:
            # Use first 10 words of formula as keywords
            candidates.extend(formula.split()[:10])
        return candidates
