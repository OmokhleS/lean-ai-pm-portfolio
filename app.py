"""
app.py — Flask + Vanilla JS Canvas web interface.

Zero-memory UI constraint: Every render fetches fresh from storage/.
No graph topology held in application memory between requests.
"""

import json
import os

from flask import Flask, jsonify, request, Response

from engine import Engine, LocalKnowledgeManager
from models import (
    STORAGE_DIR,
    EdgeFileHandler,
    NodeFileHandler,
    add_connection,
    ingest,
)

app = Flask(__name__)


@app.errorhandler(ValueError)
def handle_value_error(error):
    return jsonify({"error": str(error)}), 400

# ---------------------------------------------------------------------------
# Embedded HTML + Vanilla JS Canvas
# ---------------------------------------------------------------------------

HTML_TEMPLATE = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <title>Zero-Memory Graph — Lean AI PM Portfolio</title>
  <style>
    * { box-sizing: border-box; margin: 0; padding: 0; }
    body { font-family: 'Segoe UI', sans-serif; background: #0f1117; color: #e0e0e0; display: flex; height: 100vh; overflow: hidden; }

    /* Sidebar */
    #sidebar { width: 320px; min-width: 280px; background: #1a1d27; border-right: 1px solid #2e3147; display: flex; flex-direction: column; padding: 20px; gap: 16px; overflow-y: auto; }
    #sidebar h1 { font-size: 14px; font-weight: 700; color: #7c8cf8; text-transform: uppercase; letter-spacing: 1px; }
    #sidebar h2 { font-size: 12px; font-weight: 600; color: #9ca3af; text-transform: uppercase; letter-spacing: 0.5px; margin-bottom: 4px; }
    .panel { background: #22263a; border-radius: 8px; padding: 14px; }
    label { font-size: 12px; color: #9ca3af; display: block; margin-bottom: 4px; }
    textarea, input[type=text], input[type=number] {
      width: 100%; background: #0f1117; border: 1px solid #2e3147; border-radius: 5px;
      color: #e0e0e0; font-size: 12px; padding: 7px 9px; resize: vertical;
    }
    textarea { min-height: 80px; }
    input[type=text]:focus, textarea:focus { outline: none; border-color: #7c8cf8; }
    button {
      width: 100%; padding: 9px; border-radius: 5px; border: none; cursor: pointer;
      font-size: 12px; font-weight: 600; transition: background 0.15s;
    }
    .btn-primary { background: #7c8cf8; color: #fff; }
    .btn-primary:hover { background: #6070e0; }
    .btn-success { background: #22c55e; color: #fff; margin-top: 6px; }
    .btn-success:hover { background: #16a34a; }
    .btn-connect { background: #f59e0b; color: #0f1117; }
    .btn-connect:hover { background: #d97706; }
    .btn-doc { background: #a855f7; color: #fff; }
    .btn-doc:hover { background: #9333ea; }
    #status-log { font-size: 11px; color: #6b7280; background: #0f1117; border-radius: 5px; padding: 8px; max-height: 120px; overflow-y: auto; white-space: pre-wrap; font-family: monospace; }

    /* Legend */
    .legend-item { display: flex; align-items: center; gap: 8px; font-size: 11px; color: #9ca3af; margin-bottom: 4px; }
    .legend-dot { width: 12px; height: 12px; border-radius: 50%; flex-shrink: 0; }

    /* Canvas area */
    #canvas-area { flex: 1; position: relative; overflow: hidden; background: #0f1117; }
    #graph-canvas { display: block; }
    #canvas-overlay { position: absolute; top: 10px; right: 14px; font-size: 11px; color: #4b5563; }
  </style>
</head>
<body>

<div id="sidebar">
  <h1>Lean AI PM Graph</h1>

  <!-- Data Ingestion Hub -->
  <div class="panel">
    <h2>Data Ingestion Hub</h2>
    <label for="ingest-text">Problem Statement</label>
    <textarea id="ingest-text" placeholder="Describe the problem statement..."></textarea>
    <button class="btn-primary" onclick="doIngest()">Ingest & Spawn Path</button>
    <button class="btn-success" onclick="doRun()">Run Engine Sweep</button>
  </div>

  <!-- Human-Readable Provisioning -->
  <div class="panel">
    <h2>Add Connection</h2>
    <label>Source Node ID</label>
    <input type="text" id="conn-source" placeholder="e.g. market_landscape">
    <label style="margin-top:8px;">Target Node ID</label>
    <input type="text" id="conn-target" placeholder="e.g. problem_statement">
    <label style="margin-top:8px;">Multiplier</label>
    <input type="number" id="conn-mult" value="1.0" step="0.1">
    <label style="margin-top:8px;">
      <input type="checkbox" id="conn-backward"> Backward Edge (data-only)
    </label>
    <button class="btn-connect" style="margin-top:10px;" onclick="doConnect()">Add Connection</button>
  </div>

  <!-- Reference Document Check -->
  <div class="panel">
    <h2>Knowledge Check</h2>
    <label>Node ID</label>
    <input type="text" id="doc-node" placeholder="e.g. why">
    <label style="margin-top:8px;">Reference Doc (filename in reference_docs/)</label>
    <input type="text" id="doc-file" placeholder="e.g. guidelines.md">
    <button class="btn-doc" style="margin-top:10px;" onclick="doDocCheck()">Check Against Doc</button>
  </div>

  <!-- View controls -->
  <div class="panel">
    <h2>View</h2>
    <button class="btn-primary" onclick="fetchGraph(true)">Fit Graph</button>
  </div>

  <!-- Legend -->
  <div class="panel">
    <h2>Legend</h2>
    <div class="legend-item"><div class="legend-dot" style="background:#22c55e;"></div>Validated</div>
    <div class="legend-item"><div class="legend-dot" style="background:#ef4444;"></div>Unfulfilled</div>
    <div class="legend-item"><div class="legend-dot" style="background:#6b7280;"></div>Empty / Skipped</div>
  </div>

  <!-- Status log -->
  <div class="panel">
    <h2>Status</h2>
    <div id="status-log">Ready.</div>
  </div>
</div>

<!-- Canvas -->
<div id="canvas-area">
  <canvas id="graph-canvas"></canvas>
  <div id="canvas-overlay">Scroll to zoom · Drag canvas · Click node/edge to edit</div>
</div>

<!-- Floating context panel -->
<div id="ctx-panel" style="display:none; position:fixed; z-index:200; background:#1a1d27; border:1px solid #374151; border-radius:8px; padding:14px; width:280px; box-shadow:0 6px 24px rgba(0,0,0,0.6); font-size:12px;">
  <div id="ctx-content"></div>
</div>

<script>
// ---------------------------------------------------------------------------
// Canvas setup & pan/zoom
// ---------------------------------------------------------------------------
const canvas = document.getElementById('graph-canvas');
const ctx = canvas.getContext('2d');
let graphData = { nodes: [], edges: [] };
let transform = { x: 0, y: 0, scale: 1 };
let isPanning = false, panStart = { x: 0, y: 0 }, panOrigin = { x: 0, y: 0 };
let dragNode = null, dragStartWorld = null, dragStartScreen = null;

function resizeCanvas() {
  canvas.width  = window.innerWidth  - 322;
  canvas.height = window.innerHeight;
  drawGraph();
}
window.addEventListener('resize', resizeCanvas);

function canvasPos(e) {
  const r = canvas.getBoundingClientRect();
  return { x: e.clientX - r.left, y: e.clientY - r.top };
}
function screenToWorld(sx, sy) {
  return {
    x: (sx - transform.x - canvas.width  / 2) / transform.scale,
    y: (sy - transform.y - canvas.height / 2) / transform.scale,
  };
}

// ---------------------------------------------------------------------------
// Global box border helper (used by drawGraph + hit testing)
// ---------------------------------------------------------------------------
function boxBorderPt(nodeId, toX, toY) {
  const BW = 55, BH = 25;
  const node = graphData.nodes.find(n => n.id === nodeId);
  if (!node) return { x: toX, y: toY };
  const c = worldToScreen(node.coordinates.x, node.coordinates.y);
  if (node.node_type === 'junction') return c;
  const bw = BW * transform.scale, bh = BH * transform.scale;
  const dx = toX - c.x, dy = toY - c.y;
  if (Math.abs(dx) < 0.5 && Math.abs(dy) < 0.5) return c;
  const tx = Math.abs(dx) > 0.5 ? bw / Math.abs(dx) : Infinity;
  const ty = Math.abs(dy) > 0.5 ? bh / Math.abs(dy) : Infinity;
  const t = Math.min(tx, ty);
  return { x: c.x + t * dx, y: c.y + t * dy };
}

// ---------------------------------------------------------------------------
// Hit testing
// ---------------------------------------------------------------------------
function hitTestNode(pos) {
  const BW = 55, BH = 25;
  // Regular nodes first
  for (const node of graphData.nodes) {
    if (node.node_type === 'junction') continue;
    const c = worldToScreen(node.coordinates.x, node.coordinates.y);
    const bw = BW * transform.scale, bh = BH * transform.scale;
    if (pos.x >= c.x - bw && pos.x <= c.x + bw &&
        pos.y >= c.y - bh && pos.y <= c.y + bh) return node;
  }
  // Junction dots (larger hit radius than visual)
  for (const node of graphData.nodes) {
    if (node.node_type !== 'junction') continue;
    const c = worldToScreen(node.coordinates.x, node.coordinates.y);
    if (Math.hypot(pos.x - c.x, pos.y - c.y) < Math.max(12, 14 * transform.scale)) return node;
  }
  return null;
}
function distToSeg(p, a, b) {
  const dx = b.x-a.x, dy = b.y-a.y, len2 = dx*dx+dy*dy;
  if (len2 === 0) return Math.hypot(p.x-a.x, p.y-a.y);
  const t = Math.max(0, Math.min(1, ((p.x-a.x)*dx+(p.y-a.y)*dy)/len2));
  return Math.hypot(p.x-(a.x+t*dx), p.y-(a.y+t*dy));
}
function hitTestEdge(pos) {
  for (const edge of graphData.edges) {
    const src = graphData.nodes.find(n => n.id === edge.source_id);
    const tgt = graphData.nodes.find(n => n.id === edge.target_id);
    if (!src || !tgt) continue;
    const sc = worldToScreen(src.coordinates.x, src.coordinates.y);
    const tc = worldToScreen(tgt.coordinates.x, tgt.coordinates.y);
    const s  = boxBorderPt(edge.source_id, tc.x, tc.y);
    const t  = boxBorderPt(edge.target_id, sc.x, sc.y);
    if (distToSeg(pos, s, t) < 9) return edge;
  }
  return null;
}

// ---------------------------------------------------------------------------
// Mouse: drag nodes + pan canvas + click to select
// ---------------------------------------------------------------------------
canvas.addEventListener('mousedown', e => {
  const pos = canvasPos(e);
  const node = hitTestNode(pos);
  if (node) {
    dragNode = node;
    dragStartWorld  = { x: node.coordinates.x, y: node.coordinates.y };
    dragStartScreen = { x: pos.x, y: pos.y };
    return;
  }
  isPanning = true;
  panStart  = { x: e.clientX, y: e.clientY };
  panOrigin = { x: transform.x, y: transform.y };
});
canvas.addEventListener('mousemove', e => {
  if (dragNode) {
    const pos   = canvasPos(e);
    const world = screenToWorld(pos.x, pos.y);
    dragNode.coordinates.x = world.x;
    dragNode.coordinates.y = world.y;
    drawGraph();
    return;
  }
  if (!isPanning) return;
  transform.x = panOrigin.x + (e.clientX - panStart.x);
  transform.y = panOrigin.y + (e.clientY - panStart.y);
  drawGraph();
});
canvas.addEventListener('mouseup', e => {
  const pos = canvasPos(e);
  if (dragNode) {
    const moved = Math.hypot(pos.x - dragStartScreen.x, pos.y - dragStartScreen.y);
    if (moved > 5) {
      saveNodePosition(dragNode);
    } else {
      // Click on node
      dragNode.coordinates.x = dragStartWorld.x;
      dragNode.coordinates.y = dragStartWorld.y;
      showNodePanel(dragNode, e.clientX, e.clientY);
    }
    dragNode = null; dragStartWorld = null; dragStartScreen = null;
    drawGraph();
    return;
  }
  if (isPanning) {
    isPanning = false;
    const moved = Math.hypot(e.clientX - panStart.x, e.clientY - panStart.y);
    if (moved < 5) {
      // Click on canvas — check edge
      const edge = hitTestEdge(pos);
      if (edge) showEdgePanel(edge, e.clientX, e.clientY);
      else hidePanel();
    }
  }
});
canvas.addEventListener('mouseleave', () => { isPanning = false; });
canvas.addEventListener('wheel', e => {
  e.preventDefault();
  const delta = e.deltaY > 0 ? 0.9 : 1.1;
  transform.scale = Math.min(Math.max(transform.scale * delta, 0.2), 4);
  drawGraph();
}, { passive: false });

// ---------------------------------------------------------------------------
// State colors — tri-state mapping
// ---------------------------------------------------------------------------
const STATE_COLORS = {
  validated:    '#22c55e',
  unfulfilled:  '#ef4444',
  empty_skipped:'#6b7280',
};
const STATE_GLOW = {
  validated:    'rgba(34,197,94,0.35)',
  unfulfilled:  'rgba(239,68,68,0.25)',
  empty_skipped:'rgba(107,114,128,0.2)',
};

function nodeColor(state) { return STATE_COLORS[state] || STATE_COLORS.unfulfilled; }
function nodeGlow(state)  { return STATE_GLOW[state]  || STATE_GLOW.unfulfilled; }

// ---------------------------------------------------------------------------
// Draw graph
// ---------------------------------------------------------------------------
function worldToScreen(x, y) {
  return {
    x: x * transform.scale + transform.x + canvas.width / 2,
    y: y * transform.scale + transform.y + canvas.height / 2,
  };
}

function drawGraph() {
  ctx.clearRect(0, 0, canvas.width, canvas.height);
  const BW = 55, BH = 25;  // box half-dimensions in world space

  // Draw edges
  graphData.edges.forEach(edge => {
    const src = graphData.nodes.find(n => n.id === edge.source_id);
    const tgt = graphData.nodes.find(n => n.id === edge.target_id);
    if (!src || !tgt) return;

    const sc = worldToScreen(src.coordinates.x, src.coordinates.y);
    const tc = worldToScreen(tgt.coordinates.x, tgt.coordinates.y);
    const s  = boxBorderPt(edge.source_id, tc.x, tc.y);
    const t  = boxBorderPt(edge.target_id, sc.x, sc.y);

    ctx.beginPath();
    ctx.moveTo(s.x, s.y);
    ctx.lineTo(t.x, t.y);
    ctx.strokeStyle = edge.is_backward ? '#f59e0b' : '#4b5563';
    ctx.lineWidth   = edge.is_backward ? 2 : 1.5;
    ctx.setLineDash(edge.is_backward ? [6, 3] : []);
    ctx.stroke();
    ctx.setLineDash([]);

    // Arrowhead (directed edges only)
    if (edge.directed !== false) {
      const angle = Math.atan2(t.y - s.y, t.x - s.x);
      const ar = 7;
      ctx.beginPath();
      ctx.moveTo(t.x, t.y);
      ctx.lineTo(t.x - ar * Math.cos(angle - 0.4), t.y - ar * Math.sin(angle - 0.4));
      ctx.lineTo(t.x - ar * Math.cos(angle + 0.4), t.y - ar * Math.sin(angle + 0.4));
      ctx.closePath();
      ctx.fillStyle = edge.is_backward ? '#f59e0b' : '#4b5563';
      ctx.fill();
    }

    // Edge number — only for numbered edges, fixed 8px screen space
    if (edge.number) {
      const midX = (s.x + t.x) / 2;
      const midY = (s.y + t.y) / 2;
      ctx.fillStyle = 'rgba(15,17,23,0.88)';
      ctx.fillRect(midX - 11, midY - 7, 22, 14);
      ctx.fillStyle = edge.is_backward ? '#f59e0b' : '#6b7280';
      ctx.font = 'bold 8px monospace';
      ctx.textAlign = 'center';
      ctx.textBaseline = 'middle';
      ctx.fillText('E' + edge.number, midX, midY);
    }
  });

  // Draw nodes (rectangles)
  graphData.nodes.forEach(node => {
    const { x, y } = worldToScreen(node.coordinates.x, node.coordinates.y);
    const color = nodeColor(node.state);

    // Junction nodes — small filled dot only
    if (node.node_type === 'junction') {
      ctx.beginPath();
      ctx.arc(x, y, Math.max(3, 4 * transform.scale), 0, Math.PI * 2);
      ctx.fillStyle = '#6b7280';
      ctx.fill();
      return;
    }

    const bw  = BW * transform.scale * 2;   // full screen width
    const bh  = BH * transform.scale * 2;   // full screen height
    const cr  = Math.min(5, bh * 0.15);     // corner radius

    // Glow
    ctx.shadowColor = nodeGlow(node.state);
    ctx.shadowBlur  = 10;

    // Box fill
    ctx.beginPath();
    ctx.roundRect(x - bw / 2, y - bh / 2, bw, bh, cr);
    ctx.fillStyle = '#1a1d27';
    ctx.fill();
    ctx.shadowBlur = 0;

    // Border
    ctx.strokeStyle = color;
    ctx.lineWidth   = 1.5;
    ctx.stroke();

    // State colour bar across top of box
    const barH = Math.max(3, 4 * transform.scale);
    ctx.fillStyle = color;
    ctx.fillRect(x - bw / 2 + cr, y - bh / 2, bw - cr * 2, barH);

    // Node number — ALWAYS 14px bold, fixed screen space
    ctx.fillStyle    = color;
    ctx.font         = 'bold 14px monospace';
    ctx.textAlign    = 'left';
    ctx.textBaseline = 'top';
    ctx.fillText('#' + (node.number || ''), x - bw / 2 + 5, y - bh / 2 + barH + 2);

    // Label — ALWAYS 10px, fixed screen space, centred
    const raw    = (node.label || node.id.replace(/_/g, ' '));
    const words  = raw.split(' ');
    const line1  = words.slice(0, 2).join(' ');
    const line2  = words.length > 2 ? words.slice(2, 4).join(' ') : '';
    ctx.fillStyle    = '#d1d5db';
    ctx.font         = '10px "Segoe UI", sans-serif';
    ctx.textAlign    = 'center';
    ctx.textBaseline = 'middle';
    if (line2) {
      ctx.fillText(line1, x, y - 4);
      ctx.fillText(line2, x, y + 5);
    } else {
      ctx.fillText(line1, x, y + 3);
    }
  });
}

// ---------------------------------------------------------------------------
// API calls
// ---------------------------------------------------------------------------
function log(msg) {
  const el = document.getElementById('status-log');
  el.textContent = msg;
}

async function fetchGraph(fit = false) {
  const res = await fetch('/api/graph');
  graphData = await res.json();
  if (fit) fitGraph(); else drawGraph();
}

async function doIngest() {
  const text = document.getElementById('ingest-text').value.trim();
  if (!text) { log('Enter a problem statement first.'); return; }
  log('Ingesting...');
  const res = await fetch('/api/ingest', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ text }),
  });
  const data = await res.json();
  log('Created nodes: ' + (data.nodes || []).join(', '));
  await fetchGraph(true);
}

async function doRun() {
  log('Running engine sweep...');
  const res = await fetch('/api/run', { method: 'POST' });
  const summary = await res.json();
  // Single-pass canvas update from summary payload
  Object.entries(summary).forEach(([nodeId, state]) => {
    const node = graphData.nodes.find(n => n.id === nodeId);
    if (node) node.state = state;
  });
  drawGraph();
  log('Sweep complete: ' + JSON.stringify(summary, null, 2));
}

async function doConnect() {
  const source = document.getElementById('conn-source').value.trim();
  const target = document.getElementById('conn-target').value.trim();
  const mult   = parseFloat(document.getElementById('conn-mult').value) || 1.0;
  const backward = document.getElementById('conn-backward').checked;
  if (!source || !target) { log('Source and target are required.'); return; }
  log('Adding connection...');
  const res = await fetch('/api/connect', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ source, target, logic_dict: { multiplier: mult, is_backward: backward } }),
  });
  const data = await res.json();
  log('Edge created: ' + (data.id || 'unknown'));
  await fetchGraph(true);
}

// ---------------------------------------------------------------------------
// Context panel
// ---------------------------------------------------------------------------
function hidePanel() {
  document.getElementById('ctx-panel').style.display = 'none';
}
function positionPanel(cx, cy) {
  const p = document.getElementById('ctx-panel');
  p.style.display = 'block';
  const pw = 280, ph = 320;
  const left = Math.min(cx + 12, window.innerWidth  - pw - 10);
  const top  = Math.min(cy + 12, window.innerHeight - ph - 10);
  p.style.left = left + 'px';
  p.style.top  = top  + 'px';
}
function showNodePanel(node, cx, cy) {
  const c = document.getElementById('ctx-content');
  // Junction dot — minimal panel
  if (node.node_type === 'junction') {
    c.innerHTML = `
      <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:10px;">
        <span style="color:#6b7280;font-weight:700;">Junction Point</span>
        <button onclick="hidePanel()" style="background:none;border:none;color:#6b7280;cursor:pointer;font-size:18px;line-height:1;">x</button>
      </div>
      <label style="color:#9ca3af;">Connect from this junction to:</label>
      <div style="display:flex;gap:6px;margin-top:4px;">
        <input id="pnl-conn-to" placeholder="#8 or node_id" style="flex:1;background:#0f1117;border:1px solid #374151;border-radius:4px;color:#e0e0e0;font-size:11px;padding:5px;">
        <button onclick="addConnFrom('${node.id}')" style="padding:5px 10px;background:#22c55e;border:none;border-radius:4px;color:#fff;font-size:12px;cursor:pointer;">+</button>
      </div>
      <hr style="border-color:#374151;margin:10px 0;">
      <button onclick="deleteNodeCmd('${node.id}')" style="width:100%;padding:6px;background:#450a0a;border:1px solid #7f1d1d;border-radius:4px;color:#fca5a5;font-size:11px;cursor:pointer;">Delete Junction</button>
    `;
    positionPanel(cx, cy);
    return;
  }
  const dirColor = '#ef4444';
  c.innerHTML = `
    <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:10px;">
      <span style="color:#7c8cf8;font-weight:700;">#${node.number || '?'} ${node.label || node.id}</span>
      <button onclick="hidePanel()" style="background:none;border:none;color:#6b7280;cursor:pointer;font-size:18px;line-height:1;">x</button>
    </div>
    <label style="color:#9ca3af;">Formula / Content</label>
    <textarea id="pnl-formula" style="width:100%;min-height:72px;background:#0f1117;border:1px solid #374151;border-radius:4px;color:#e0e0e0;font-size:11px;padding:6px;resize:vertical;margin-top:4px;box-sizing:border-box;">${(node.formula||'').replace(/`/g,"'")}</textarea>
    <button onclick="saveNodeFormula('${node.id}')" style="width:100%;margin-top:6px;padding:6px;background:#7c8cf8;border:none;border-radius:4px;color:#fff;font-size:11px;cursor:pointer;">Save Formula</button>
    <hr style="border-color:#374151;margin:10px 0;">
    <label style="color:#9ca3af;">Add connection to node ID:</label>
    <div style="display:flex;gap:6px;margin-top:4px;">
      <input id=\"pnl-conn-to\" placeholder=\"#8 or node_id\" style=\"flex:1;background:#0f1117;border:1px solid #374151;border-radius:4px;color:#e0e0e0;font-size:11px;padding:5px;\">
      <button onclick="addConnFrom('${node.id}')" style="padding:5px 10px;background:#22c55e;border:none;border-radius:4px;color:#fff;font-size:12px;cursor:pointer;">+</button>
    </div>
    <hr style="border-color:#374151;margin:10px 0;">
    <button onclick="deleteNodeCmd('${node.id}')" style="width:100%;padding:6px;background:#450a0a;border:1px solid #7f1d1d;border-radius:4px;color:#fca5a5;font-size:11px;cursor:pointer;">Delete Node</button>
  `;
  positionPanel(cx, cy);
}
function showEdgePanel(edge, cx, cy) {
  const c = document.getElementById('ctx-content');
  const dirLabel = edge.directed === false ? 'Undirected (no arrow)' : 'Directed (has arrow)';
  c.innerHTML = `
    <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:10px;">
      <span style="color:#f59e0b;font-weight:700;">E${edge.number||'?'}: ${edge.source_id} → ${edge.target_id}</span>
      <button onclick="hidePanel()" style="background:none;border:none;color:#6b7280;cursor:pointer;font-size:18px;line-height:1;">x</button>
    </div>
    <button onclick="toggleDir('${edge.id}')" style="width:100%;padding:7px;background:#1e3a5f;border:1px solid #3b82f6;border-radius:4px;color:#93c5fd;font-size:11px;cursor:pointer;margin-bottom:6px;">Toggle Direction (now: ${dirLabel})</button>
    <button onclick="addJunctionOnEdge('${edge.id}')" style="width:100%;padding:7px;background:#1a2e1a;border:1px solid #22c55e;border-radius:4px;color:#86efac;font-size:11px;cursor:pointer;margin-bottom:6px;">Add Junction at Midpoint</button>
    <hr style="border-color:#374151;margin:10px 0;">
    <button onclick="deleteEdgeCmd('${edge.id}')" style="width:100%;padding:7px;background:#450a0a;border:1px solid #7f1d1d;border-radius:4px;color:#fca5a5;font-size:11px;cursor:pointer;">Delete Edge</button>
  `;
  positionPanel(cx, cy);
}

async function saveNodeFormula(nodeId) {
  const formula = document.getElementById('pnl-formula').value;
  await fetch('/api/node/' + encodeURIComponent(nodeId) + '/update', {
    method: 'POST', headers: {'Content-Type':'application/json'},
    body: JSON.stringify({ formula })
  });
  await fetchGraph(); hidePanel(); log('Formula saved.');
}
async function addConnFrom(sourceId) {\n  let target = document.getElementById('pnl-conn-to').value.trim();\n  if (!target) { log('Enter a target: #8 or node_id'); return; }\n  // Resolve #number -> actual node id\n  const numMatch = target.match(/^#(\\d+)$/);\n  if (numMatch) {\n    const num = parseInt(numMatch[1]);\n    const found = graphData.nodes.find(n => n.number === num);\n    if (!found) { log('No node with number ' + num + ' found.'); return; }\n    target = found.id;\n  }\n  await fetch('/api/connect', {\n    method: 'POST', headers: {'Content-Type':'application/json'},\n    body: JSON.stringify({ source: sourceId, target, logic_dict: {} })\n  });\n  await fetchGraph(true); hidePanel(); log('Connected: ' + sourceId + ' \u2192 ' + target);\n}
async function deleteNodeCmd(nodeId) {
  if (!confirm('Delete node ' + nodeId + '?')) return;
  await fetch('/api/node/' + encodeURIComponent(nodeId), { method: 'DELETE' });
  await fetchGraph(true); hidePanel();
}
async function deleteEdgeCmd(edgeId) {
  await fetch('/api/edge/' + encodeURIComponent(edgeId), { method: 'DELETE' });
  await fetchGraph(true); hidePanel(); log('Edge deleted.');
}
async function toggleDir(edgeId) {
  await fetch('/api/edge/' + encodeURIComponent(edgeId) + '/toggle-direction', { method: 'POST' });
  await fetchGraph(true); hidePanel();
}
async function addJunctionOnEdge(edgeId) {
  const res = await fetch('/api/edge/' + encodeURIComponent(edgeId) + '/add-junction', { method: 'POST' });
  const data = await res.json();
  await fetchGraph(true); hidePanel();
  log('Junction added: ' + (data.junction_id || 'error'));
}
async function saveNodePosition(node) {
  await fetch('/api/node/' + encodeURIComponent(node.id) + '/move', {
    method: 'POST', headers: {'Content-Type':'application/json'},
    body: JSON.stringify({ x: node.coordinates.x, y: node.coordinates.y })
  });
}

async function doDocCheck() {
  const nodeId  = document.getElementById('doc-node').value.trim();
  const docFile = document.getElementById('doc-file').value.trim();
  if (!nodeId || !docFile) { log('Node ID and doc filename are required.'); return; }
  log('Checking against reference doc...');
  const res = await fetch('/api/check_doc', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ node_id: nodeId, doc_path: docFile }),
  });
  const data = await res.json();
  log(`Node "${nodeId}" → ${data.state}`);
  await fetchGraph(true);
}

// ---------------------------------------------------------------------------
// Fit graph to viewport
// ---------------------------------------------------------------------------
function fitGraph() {
  if (!graphData.nodes.length) return;
  const xs = graphData.nodes.map(n => n.coordinates.x);
  const ys = graphData.nodes.map(n => n.coordinates.y);
  const minX = Math.min(...xs), maxX = Math.max(...xs);
  const minY = Math.min(...ys), maxY = Math.max(...ys);
  const pad = 80;
  const gw = (maxX - minX) || 1;
  const gh = (maxY - minY) || 1;
  const sx = (canvas.width  - pad * 2) / gw;
  const sy = (canvas.height - pad * 2) / gh;
  transform.scale = Math.min(sx, sy, 1.2);
  transform.x = -((minX + maxX) / 2) * transform.scale;
  transform.y = -((minY + maxY) / 2) * transform.scale;
  drawGraph();
}

// ---------------------------------------------------------------------------
// Boot
// ---------------------------------------------------------------------------
document.addEventListener('DOMContentLoaded', function() {
  canvas.width  = window.innerWidth  - 322;
  canvas.height = window.innerHeight;
  // Sanity check — draw background so we know canvas is alive
  ctx.fillStyle = '#0f1117';
  ctx.fillRect(0, 0, canvas.width, canvas.height);
  fetchGraph(true);
});
</script>
</body>
</html>"""


# ---------------------------------------------------------------------------
# Flask routes
# ---------------------------------------------------------------------------

@app.route("/")
def index():
    return Response(HTML_TEMPLATE, mimetype="text/html")


@app.route("/api/graph")
def api_graph():
    """
    Read all node and edge files fresh from disk on every call.
    Zero in-memory caching — stateless per request.
    """
    nodes = []
    for node_id in NodeFileHandler.all_ids():
        try:
            node = NodeFileHandler.read(node_id)
            nodes.append(node)
        except (FileNotFoundError, json.JSONDecodeError):
            continue

    edges = []
    for edge_id in EdgeFileHandler.all_ids():
        try:
            edge = EdgeFileHandler.read(edge_id)
            edges.append(edge)
        except (FileNotFoundError, json.JSONDecodeError):
            continue

    return jsonify({"nodes": nodes, "edges": edges})


@app.route("/api/ingest", methods=["POST"])
def api_ingest():
    """Accept raw text, write root node, spawn fixed downstream path."""
    body = request.get_json(force=True, silent=True) or {}
    text = str(body.get("text", "")).strip()
    if not text:
        return jsonify({"error": "text field is required"}), 400
    created = ingest(text)
    return jsonify({"nodes": created})


@app.route("/api/run", methods=["POST"])
def api_run():
    """Trigger a full engine sweep. Returns flat summary payload."""
    engine = Engine()
    summary = engine.run()
    return jsonify(summary)


@app.route("/api/connect", methods=["POST"])
def api_connect():
    """
    Add a connection between two nodes.
    Body: { source, target, logic_dict, coordinates }
    """
    body = request.get_json(force=True, silent=True) or {}
    source = str(body.get("source", "")).strip()
    target = str(body.get("target", "")).strip()
    if not source or not target:
        return jsonify({"error": "source and target are required"}), 400

    logic_dict = body.get("logic_dict", {})
    if not isinstance(logic_dict, dict):
        logic_dict = {}
    coordinates = body.get("coordinates")

    edge_data = add_connection(source, target, logic_dict, coordinates)
    return jsonify(edge_data)


@app.route("/api/check_doc", methods=["POST"])
def api_check_doc():
    """
    Cross-reference a node's attributes against a reference document.
    Body: { node_id, doc_path }
    """
    body = request.get_json(force=True, silent=True) or {}
    node_id = str(body.get("node_id", "")).strip()
    doc_path = str(body.get("doc_path", "")).strip()
    if not node_id or not doc_path:
        return jsonify({"error": "node_id and doc_path are required"}), 400

    manager = LocalKnowledgeManager()
    new_state = manager.check(node_id, doc_path)
    return jsonify({"node_id": node_id, "state": new_state})


@app.route("/api/node/<path:node_id>/move", methods=["POST"])
def api_move_node(node_id):
    body = request.get_json(force=True, silent=True) or {}
    try:
        node = NodeFileHandler.read(node_id)
    except FileNotFoundError:
        return jsonify({"error": "not found"}), 404
    node["coordinates"] = {"x": float(body.get("x", 0)), "y": float(body.get("y", 0))}
    NodeFileHandler.write(node_id, node)
    return jsonify({"status": "ok"})


@app.route("/api/node/<path:node_id>/update", methods=["POST"])
def api_update_node(node_id):
    body = request.get_json(force=True, silent=True) or {}
    try:
        node = NodeFileHandler.read(node_id)
    except FileNotFoundError:
        return jsonify({"error": "not found"}), 404
    if "formula" in body:
        node["formula"] = str(body["formula"])
    if "label" in body:
        node["label"] = str(body["label"])
    NodeFileHandler.write(node_id, node)
    return jsonify({"status": "ok"})


@app.route("/api/node/<path:node_id>", methods=["DELETE"])
def api_delete_node(node_id):
    NodeFileHandler.delete(node_id)
    return jsonify({"status": "ok"})


@app.route("/api/edge/<path:edge_id>", methods=["DELETE"])
def api_delete_edge(edge_id):
    EdgeFileHandler.delete(edge_id)
    _cleanup_orphan_junctions()
    return jsonify({"status": "ok"})


def _cleanup_orphan_junctions():
    """Delete junction nodes that have no remaining edges."""
    connected = set()
    for eid in EdgeFileHandler.all_ids():
        try:
            edge = EdgeFileHandler.read(eid)
            connected.add(edge["source_id"])
            connected.add(edge["target_id"])
        except Exception:
            continue
    for nid in NodeFileHandler.all_ids():
        try:
            node = NodeFileHandler.read(nid)
            if node.get("node_type") == "junction" and nid not in connected:
                NodeFileHandler.delete(nid)
        except Exception:
            continue


@app.route("/api/edge/<path:edge_id>/toggle-direction", methods=["POST"])
def api_toggle_direction(edge_id):
    try:
        edge = EdgeFileHandler.read(edge_id)
    except FileNotFoundError:
        return jsonify({"error": "not found"}), 404
    edge["directed"] = not edge.get("directed", True)
    EdgeFileHandler.write(edge_id, edge)
    return jsonify({"directed": edge["directed"]})


@app.route("/api/edge/<path:edge_id>/add-junction", methods=["POST"])
def api_add_junction(edge_id):
    try:
        edge = EdgeFileHandler.read(edge_id)
    except FileNotFoundError:
        return jsonify({"error": "not found"}), 404
    src_id = edge["source_id"]
    tgt_id = edge["target_id"]
    try:
        src_node = NodeFileHandler.read(src_id)
        tgt_node = NodeFileHandler.read(tgt_id)
    except FileNotFoundError:
        return jsonify({"error": "source or target not found"}), 404
    mx = (src_node["coordinates"]["x"] + tgt_node["coordinates"]["x"]) / 2
    my = (src_node["coordinates"]["y"] + tgt_node["coordinates"]["y"]) / 2
    jct_id = f"jct_{src_id[:10]}_{tgt_id[:10]}"
    from models import DEFAULT_NODE, _validate_node_schema
    jn = dict(DEFAULT_NODE)
    jn.update({"id": jct_id, "number": 0, "label": "", "formula": "",
               "state": "empty_skipped", "coordinates": {"x": mx, "y": my},
               "node_type": "junction"})
    NodeFileHandler.write(jct_id, _validate_node_schema(jn))
    EdgeFileHandler.delete(edge_id)
    from models import DEFAULT_EDGE, _validate_edge_schema
    for suffix, s, t in [("_a", src_id, jct_id), ("_b", jct_id, tgt_id)]:
        e = dict(DEFAULT_EDGE)
        e.update({"id": edge_id + suffix, "number": 0,
                  "source_id": s, "target_id": t,
                  "directed": edge.get("directed", True)})
        EdgeFileHandler.write(edge_id + suffix, _validate_edge_schema(e))
    return jsonify({"junction_id": jct_id, "status": "ok"})


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    os.makedirs(STORAGE_DIR, exist_ok=True)
    os.makedirs(os.path.join(STORAGE_DIR, "reference_docs"), exist_ok=True)
    app.run(debug=os.environ.get("FLASK_DEBUG", "").lower() in {"1", "true", "yes"}, port=5000)
