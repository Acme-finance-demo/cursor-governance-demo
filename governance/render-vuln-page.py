#!/usr/bin/env python3
"""snapshot.json を、静的な 1 枚の HTML レポートに落とす。

入力:
  snapshot.json   collect-snapshot.py の出力

出力:
  <out>/index.html      English (--lang en)
  <out>/index.ja.html   Japanese (--lang ja)
  Both when --lang all (default).

このページは断面であって監視画面ではない。生成時点の検出結果をそのまま焼き込み、
いつ検査した結果なのかをページ上に必ず出す。UI 文言だけが言語別で、データは同一の
snapshot.json を埋め込む。
"""

from __future__ import annotations

import argparse
import html
import json
import pathlib
import re
from datetime import datetime, timezone
from string import Template

from vuln_page_i18n import LANGS, STRINGS

SEVERITIES = ("CRITICAL", "HIGH", "MEDIUM")

TEMPLATE = """<!DOCTYPE html>
<html lang="$html_lang">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>$title</title>
<meta name="description" content="$description">
<link rel="alternate" hreflang="$html_lang" href="$self_href">
<link rel="alternate" hreflang="$other_html_lang" href="$other_lang_href">
<style>
:root {
  color-scheme: light;
  --plane:          #f9f9f7;
  --surface-1:      #fcfcfb;
  --text-primary:   #0b0b0b;
  --text-secondary: #52514e;
  --text-muted:     #898781;
  --grid:           #e1e0d9;
  --baseline:       #c3c2b7;
  --border:         rgba(11, 11, 11, 0.10);
  --series-1:       #2a78d6;
  --series-1-wash:  rgba(42, 120, 214, 0.10);
  --good:           #0ca30c;
  --good-ink:       #006300;
  --sev-critical:   #d03b3b;
  --sev-high:       #ec835a;
  --sev-medium:     #fab219;
  --shadow:         0 1px 2px rgba(11, 11, 11, 0.04);
}
@media (prefers-color-scheme: dark) {
  :root:where(:not([data-theme="light"])) {
    color-scheme: dark;
    --plane:          #0d0d0d;
    --surface-1:      #1a1a19;
    --text-primary:   #ffffff;
    --text-secondary: #c3c2b7;
    --text-muted:     #898781;
    --grid:           #2c2c2a;
    --baseline:       #383835;
    --border:         rgba(255, 255, 255, 0.10);
    --series-1:       #3987e5;
    --series-1-wash:  rgba(57, 135, 229, 0.16);
    --good:           #0ca30c;
    --good-ink:       #0ca30c;
    --shadow:         none;
  }
}
:root[data-theme="dark"] {
  color-scheme: dark;
  --plane:          #0d0d0d;
  --surface-1:      #1a1a19;
  --text-primary:   #ffffff;
  --text-secondary: #c3c2b7;
  --text-muted:     #898781;
  --grid:           #2c2c2a;
  --baseline:       #383835;
  --border:         rgba(255, 255, 255, 0.10);
  --series-1:       #3987e5;
  --series-1-wash:  rgba(57, 135, 229, 0.16);
  --good:           #0ca30c;
  --good-ink:       #0ca30c;
  --shadow:         none;
}

* { box-sizing: border-box; }
html { background: var(--plane); }
body {
  margin: 0;
  padding: 0 24px 64px;
  background: var(--plane);
  color: var(--text-primary);
  font: 400 15px/1.55 system-ui, -apple-system, "Segoe UI", sans-serif;
  -webkit-font-smoothing: antialiased;
}
.wrap { max-width: 1180px; margin: 0 auto; }
a { color: var(--series-1); text-decoration-thickness: 1px; text-underline-offset: 2px; }
a:hover { color: var(--text-primary); }

/* ---------- masthead ---------- */
.masthead { display: flex; flex-wrap: wrap; gap: 16px; align-items: flex-end;
  justify-content: space-between; padding: 40px 0 8px; }
.masthead h1 { margin: 0; font-size: 26px; font-weight: 600; letter-spacing: -0.01em; }
.masthead .org { margin: 4px 0 0; color: var(--text-secondary); font-size: 14px; }
.masthead .org b { color: var(--text-primary); font-weight: 600; }
.provenance { color: var(--text-muted); font-size: 13px; text-align: right; line-height: 1.7; }
.provenance strong { color: var(--text-secondary); font-weight: 500; }
.theme-toggle { margin-top: 8px; }
button.ghost {
  font: inherit; font-size: 13px; color: var(--text-secondary);
  background: var(--surface-1); border: 1px solid var(--border);
  border-radius: 8px; padding: 5px 10px; cursor: pointer;
}
button.ghost:hover { color: var(--text-primary); border-color: var(--baseline); }

.chrome-actions { display: flex; flex-wrap: wrap; gap: 8px; justify-content: flex-end;
  margin-top: 8px; align-items: center; }
.lang-switch a {
  font-size: 13px; color: var(--text-secondary);
  background: var(--surface-1); border: 1px solid var(--border);
  border-radius: 8px; padding: 5px 10px; text-decoration: none;
}
.lang-switch a:hover { color: var(--text-primary); border-color: var(--baseline); }
.lang-switch a[aria-current="page"] {
  color: var(--text-primary); border-color: var(--baseline); background: var(--grid);
  font-weight: 500; pointer-events: none;
}

.snapshot-note {
  margin: 20px 0 0; padding: 12px 16px; border: 1px solid var(--border);
  border-radius: 10px; background: var(--surface-1); box-shadow: var(--shadow);
  color: var(--text-secondary); font-size: 13.5px;
}
.snapshot-note b { color: var(--text-primary); font-weight: 600; }

/* ---------- hero + tiles ---------- */
.hero-row { display: grid; grid-template-columns: minmax(230px, 0.9fr) 2fr;
  gap: 16px; margin-top: 24px; align-items: stretch; }
.card {
  background: var(--surface-1); border: 1px solid var(--border);
  border-radius: 12px; padding: 18px 20px; box-shadow: var(--shadow);
}
.hero { display: flex; flex-direction: column; justify-content: center; }
.hero .label { color: var(--text-secondary); font-size: 13.5px; }
.hero .figure { font-size: 60px; line-height: 1.05; font-weight: 600;
  letter-spacing: -0.02em; margin: 6px 0 2px; }
.hero .sub { color: var(--text-muted); font-size: 13px; }

.tiles { display: grid; grid-template-columns: repeat(3, 1fr); gap: 16px; }
@media (max-width: 860px) {
  .hero-row { grid-template-columns: 1fr; }
  .tiles { grid-template-columns: repeat(2, 1fr); }
}
.tile { display: flex; flex-direction: column; }
.tile .label { display: flex; align-items: center; gap: 7px;
  color: var(--text-secondary); font-size: 13px; }
.tile a.sev-jump {
  color: inherit; text-decoration: underline; text-underline-offset: 2px;
  text-decoration-thickness: 1px;
}
.tile a.sev-jump:hover,
.tile a.sev-jump:focus-visible { color: var(--text-primary); }
.tile .value { font-size: 30px; font-weight: 600; letter-spacing: -0.01em; margin: 4px 0 0; }
.tile .sub { color: var(--text-muted); font-size: 12.5px; }
#findings { scroll-margin-top: 16px; }

/* severity icon: shape differs per level, so hue is never the only cue */
.sev-icon { flex: none; display: inline-block; vertical-align: -2px; }
.sev-swatch { width: 11px; height: 11px; flex: none; }

/* ---------- filters ---------- */
.filters {
  display: flex; flex-wrap: wrap; gap: 10px 14px; align-items: center;
  margin: 28px 0 0; padding: 12px 16px;
  background: var(--surface-1); border: 1px solid var(--border);
  border-radius: 12px; box-shadow: var(--shadow);
}
.filters .group { display: flex; align-items: center; gap: 8px; }
.filters .glabel { color: var(--text-muted); font-size: 12.5px; }
.chip {
  display: inline-flex; align-items: center; gap: 6px;
  font-size: 13px; color: var(--text-secondary);
  border: 1px solid var(--border); border-radius: 999px;
  padding: 4px 11px 4px 9px; cursor: pointer; user-select: none;
  background: transparent;
}
.chip:hover { border-color: var(--baseline); color: var(--text-primary); }
.chip[aria-pressed="true"] { color: var(--text-primary); border-color: var(--baseline);
  background: var(--grid); font-weight: 500; }
.chip .tick { width: 12px; font-weight: 700; color: var(--text-primary); }
.chip[aria-pressed="false"] .tick { visibility: hidden; }
select, input[type="search"] {
  font: inherit; font-size: 13px; color: var(--text-primary);
  background: var(--surface-1); border: 1px solid var(--border);
  border-radius: 8px; padding: 5px 8px; max-width: 260px;
}
input[type="search"] { min-width: 200px; }
.filters .spacer { flex: 1 1 auto; }
.filters .count { color: var(--text-secondary); font-size: 13px; font-variant-numeric: tabular-nums; }

/* ---------- sections ---------- */
section { margin-top: 32px; }
h2 { font-size: 17px; font-weight: 600; margin: 0 0 2px; letter-spacing: -0.005em; }
.sub-head { color: var(--text-secondary); font-size: 13.5px; margin: 0 0 14px; }
.policy-params {
  margin: 0 0 16px; padding: 0 0 0 1.25em;
  color: var(--text-secondary); font-size: 13.5px;
}
.policy-params li { margin: 0 0 6px; }
.policy-params code, .sub-head code {
  font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
  font-size: 12.5px; color: var(--text-primary);
}
.charts { display: grid; grid-template-columns: 1.25fr 1fr; gap: 16px; align-items: start; }
@media (max-width: 960px) { .charts { grid-template-columns: 1fr; } }

/* ---------- legend ---------- */
.legend { display: flex; flex-wrap: wrap; gap: 6px 16px; margin: 0 0 14px; padding: 0; list-style: none; }
.legend li { display: flex; align-items: center; gap: 7px;
  font-size: 12.5px; color: var(--text-secondary); }

/* ---------- bar chart ---------- */
.bars { display: flex; flex-direction: column; gap: 12px; margin: 0; }
.bar-row { display: grid; grid-template-columns: 200px 1fr; gap: 12px; align-items: center; }
@media (max-width: 620px) { .bar-row { grid-template-columns: 110px 1fr; } }
.bar-name { font-size: 12.5px; color: var(--text-secondary);
  overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.bar-name .ref { color: var(--text-muted); }
.bar-lane { display: flex; align-items: center; gap: 8px; min-width: 0; }
.bar-track { display: flex; flex: none; gap: 2px; height: 18px; min-width: 0; }
.bar-seg { position: relative; min-width: 3px; border: 0; padding: 0; cursor: default;
  border-radius: 0; transition: filter 120ms ease; }
.bar-seg::after { content: ""; position: absolute; inset: -5px -1px; }
.bar-seg:first-child { border-radius: 0; }
.bar-seg:last-child { border-top-right-radius: 4px; border-bottom-right-radius: 4px; }
.bar-seg:hover, .bar-seg:focus-visible { filter: brightness(1.12); outline: none; }
.bar-seg:focus-visible { box-shadow: 0 0 0 2px var(--surface-1), 0 0 0 4px var(--text-primary); }
.bar-value { font-size: 12.5px; color: var(--text-secondary);
  font-variant-numeric: tabular-nums; white-space: nowrap; }
.bar-zero { font-size: 12.5px; color: var(--good-ink); white-space: nowrap;
  display: inline-flex; align-items: center; gap: 5px; }
.axis-note { margin: 14px 0 0; padding-top: 10px; border-top: 1px solid var(--grid);
  color: var(--text-muted); font-size: 12px; }

/* ---------- package bars (single series) ---------- */
.pkg-row { display: grid; grid-template-columns: 1fr; gap: 3px; }
.pkg-head { display: flex; justify-content: space-between; gap: 10px; font-size: 12.5px; }
.pkg-head .name { color: var(--text-secondary); overflow: hidden;
  text-overflow: ellipsis; white-space: nowrap; }
.pkg-head .n { color: var(--text-secondary); font-variant-numeric: tabular-nums; flex: none; }
.pkg-track { height: 8px; background: var(--series-1-wash); border-radius: 4px; }
.pkg-fill { height: 8px; background: var(--series-1);
  border-top-right-radius: 4px; border-bottom-right-radius: 4px; min-width: 3px; }

/* ---------- tooltip ---------- */
.tip {
  position: fixed; z-index: 30; pointer-events: none; opacity: 0;
  transition: opacity 90ms ease; max-width: 280px;
  background: var(--surface-1); color: var(--text-primary);
  border: 1px solid var(--baseline); border-radius: 8px;
  padding: 8px 10px; font-size: 12.5px; line-height: 1.45;
  box-shadow: 0 6px 20px rgba(11, 11, 11, 0.16);
}
.tip[data-open="true"] { opacity: 1; }
.tip .tip-title { color: var(--text-secondary); font-size: 12px; margin-bottom: 4px; }
.tip .tip-row { display: flex; align-items: baseline; gap: 7px; }
.tip .tip-key { display: inline-block; width: 14px; height: 2px; flex: none;
  transform: translateY(-3px); }
.tip .tip-val { font-weight: 600; font-variant-numeric: tabular-nums; }
.tip .tip-name { color: var(--text-secondary); }

/* ---------- governance ---------- */
.gov { display: grid; grid-template-columns: repeat(4, 1fr); gap: 16px; }
@media (max-width: 860px) { .gov { grid-template-columns: repeat(2, 1fr); } }
.pr-list { list-style: none; margin: 14px 0 0; padding: 0;
  display: flex; flex-direction: column; gap: 0; }
.pr-list li { display: flex; gap: 12px; align-items: baseline;
  padding: 9px 0; border-top: 1px solid var(--grid); font-size: 13.5px; }
.pr-list li:first-child { border-top: 0; }
.pr-list .pr-repo { flex: none; width: 190px; color: var(--text-secondary); font-size: 13px; }
.pr-list .pr-title { flex: 1 1 auto; min-width: 0; }
.pr-list .pr-num { flex: none; color: var(--text-muted); font-variant-numeric: tabular-nums; }
@media (max-width: 720px) {
  .pr-list li { flex-wrap: wrap; gap: 4px 10px; }
  .pr-list .pr-repo { width: auto; }
}

/* ---------- table ---------- */
.table-wrap { overflow-x: auto; border: 1px solid var(--border);
  border-radius: 12px; background: var(--surface-1); box-shadow: var(--shadow); }
table { border-collapse: collapse; width: 100%; font-size: 13px; }
thead th {
  position: sticky; top: 0; z-index: 2; text-align: left; white-space: nowrap;
  background: var(--surface-1); color: var(--text-secondary);
  font-weight: 500; font-size: 12px; padding: 10px 12px;
  border-bottom: 1px solid var(--baseline); cursor: pointer; user-select: none;
}
thead th:hover { color: var(--text-primary); }
thead th .arrow { color: var(--text-muted); font-size: 10px; margin-left: 3px; }
tbody td { padding: 9px 12px; border-top: 1px solid var(--grid); vertical-align: top; }
tbody td.nowrap { white-space: nowrap; }
tbody td.fix { min-width: 190px; }
tbody td.manifest .pill { margin-left: 7px; }
thead th:nth-child(3), tbody td:nth-child(3) { text-align: right; }
tbody tr:hover { background: var(--grid); }
td.num { font-variant-numeric: tabular-nums; white-space: nowrap; }
td.mono, .mono { font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
  font-size: 12.5px; }
.sev-badge { display: inline-flex; align-items: center; gap: 6px; white-space: nowrap;
  font-size: 12px; font-weight: 500; color: var(--text-primary); }
.bump { color: var(--text-secondary); }
.bump b { color: var(--text-primary); font-weight: 600; }
.pill { display: inline-block; font-size: 11.5px; color: var(--text-secondary);
  border: 1px solid var(--border); border-radius: 999px; padding: 1px 8px; }
.table-foot { display: flex; flex-wrap: wrap; gap: 10px; justify-content: space-between;
  align-items: center; margin-top: 12px; color: var(--text-muted); font-size: 12.5px; }
.empty { padding: 28px 16px; text-align: center; color: var(--text-secondary); }

footer { margin-top: 44px; padding-top: 18px; border-top: 1px solid var(--grid);
  color: var(--text-muted); font-size: 12.5px; line-height: 1.7; }
footer a { color: var(--text-secondary); }

/* Texture / forced-colors: hue is never the only channel. */
@media (forced-colors: active) {
  .bar-seg, .pkg-fill { forced-color-adjust: none; border: 1px solid ButtonBorder; }
  .bar-seg[data-sev="CRITICAL"] { background: repeating-linear-gradient(45deg,
      CanvasText 0 2px, Canvas 2px 4px) !important; }
  .bar-seg[data-sev="HIGH"] { background: repeating-linear-gradient(135deg,
      CanvasText 0 1px, Canvas 1px 5px) !important; }
  .bar-seg[data-sev="MEDIUM"] { background: Canvas !important; }
}
@media print {
  body { padding: 0; }
  .filters, .theme-toggle { display: none; }
  .card, .table-wrap { break-inside: avoid; }
}
</style>
</head>
<body data-palette="$palette">
<div class="wrap">

<header class="masthead">
  <div>
    <h1>$title</h1>
    <p class="org">$org_before<b>$owner</b>$org_after</p>
  </div>
  <div>
    <div class="provenance">
      $scanned_label <strong>$scanned_human</strong><br>
      $built_label <strong>$generated_human</strong><br>
      $scanner_name &middot; <a href="$run_url">$workflow_run</a>
    </div>
    <div class="chrome-actions">
      <nav class="lang-switch" aria-label="$lang_nav_label">
        <a href="$self_href" hreflang="$html_lang" lang="$html_lang" aria-current="page">$self_lang_label</a>
        <a href="$other_lang_href" hreflang="$other_html_lang" lang="$other_html_lang">$other_lang_label</a>
      </nav>
      <div class="theme-toggle"><button class="ghost" id="theme-btn" type="button">$theme_btn</button></div>
    </div>
  </div>
</header>

<p class="snapshot-note">
  <b>$snapshot_note_lead</b>
  $snapshot_note_body
</p>

<div class="hero-row">
  <div class="card hero">
    <span class="label">$hero_label</span>
    <span class="figure" id="hero-figure">$total_findings</span>
    <span class="sub">$hero_sub</span>
  </div>
  <div class="tiles">
$severity_tiles
    <div class="card tile">
      <span class="label">$repos_label</span>
      <span class="value">$repo_count</span>
      <span class="sub">$repos_sub</span>
    </div>
    <div class="card tile">
      <span class="label">$prs_label</span>
      <span class="value">$agent_prs</span>
      <span class="sub">$prs_sub</span>
    </div>
    <div class="card tile">
      <span class="label">$fixable_label</span>
      <span class="value">$fixable_pct%</span>
      <span class="sub">$fixable_sub</span>
    </div>
  </div>
</div>

<div class="filters" role="group" aria-label="$filters_aria">
  <div class="group">
    <span class="glabel">$severity_label</span>
$severity_chips
  </div>
  <div class="group">
    <span class="glabel"><label for="f-repo">$repo_label</label></span>
    <select id="f-repo"><option value="">$all_repos</option>$repo_options</select>
  </div>
  <div class="group">
    <span class="glabel"><label for="f-eco">$eco_label</label></span>
    <select id="f-eco"><option value="">$all_ecosystems</option>$eco_options</select>
  </div>
  <div class="group">
    <label class="glabel" for="f-q">$search_label</label>
    <input id="f-q" type="search" placeholder="$search_placeholder" autocomplete="off">
  </div>
  <div class="spacer"></div>
  <span class="count" id="filter-count"></span>
  <button class="ghost" id="reset-btn" type="button">$reset</button>
</div>

<section>
  <h2>$where_h2</h2>
  <p class="sub-head">$where_sub</p>
  <div class="charts">
    <div class="card">
      <ul class="legend" id="sev-legend">$severity_legend</ul>
      <div class="bars" id="repo-bars"></div>
      <p class="axis-note" id="repo-axis-note"></p>
    </div>
    <div class="card">
      <h2 style="font-size:14px;margin-bottom:10px">$packages_h2</h2>
      <div class="bars" id="pkg-bars" style="gap:11px"></div>
      <p class="axis-note" id="pkg-axis-note"></p>
    </div>
  </div>
</section>

<section>
  <h2>$policy_h2</h2>
  <p class="sub-head">$policy_sub</p>
  <ul class="policy-params">
$policy_bullets
  </ul>
  <p class="sub-head">$coverage_note</p>
  <div class="gov">
    <div class="card tile">
      <span class="label">$auto_label</span>
      <span class="value">$auto_remediated</span>
      <span class="sub">$auto_sub</span>
    </div>
    <div class="card tile">
      <span class="label">$deferred_label</span>
      <span class="value">$deferred</span>
      <span class="sub">$deferred_sub</span>
    </div>
    <div class="card tile">
      <span class="label">$already_label</span>
      <span class="value">$already_open</span>
      <span class="sub">$already_sub</span>
    </div>
    <div class="card tile">
      <span class="label">$critical_repos_label</span>
      <span class="value">$critical_repos</span>
      <span class="sub">$critical_repos_sub</span>
    </div>
  </div>
</section>

<section>
  <h2>$prs_section_h2</h2>
  <p class="sub-head">$pr_subhead</p>
  <div class="card"><ul class="pr-list">$pr_items</ul></div>
</section>

<section id="findings">
  <h2>$findings_h2</h2>
  <p class="sub-head">$findings_sub</p>
  <div class="table-wrap">
    <table id="findings-table">
      <thead><tr>
        <th data-sort="severity" scope="col">$th_severity<span class="arrow"></span></th>
        <th data-sort="cve" scope="col">$th_advisory<span class="arrow"></span></th>
        <th data-sort="cvss" scope="col">$th_cvss<span class="arrow"></span></th>
        <th data-sort="package" scope="col">$th_package<span class="arrow"></span></th>
        <th data-sort="fixed" scope="col">$th_fix<span class="arrow"></span></th>
        <th data-sort="repo" scope="col">$th_repo<span class="arrow"></span></th>
        <th data-sort="target" scope="col">$th_manifest<span class="arrow"></span></th>
      </tr></thead>
      <tbody id="findings-body"></tbody>
    </table>
  </div>
  <div class="table-foot">
    <span id="table-count"></span>
    <span>$table_foot</span>
  </div>
</section>

<footer>
  <p>
    $footer_1
  </p>
  <p>
    $footer_2
  </p>
</footer>

</div>
<div class="tip" id="tip" role="tooltip" aria-hidden="true"></div>
<script id="snapshot-data" type="application/json">$data_json</script>
<script>$script</script>
</body>
</html>
"""

SCRIPT = """
'use strict';

const I18N = __I18N_JSON__;
const SNAPSHOT = JSON.parse(document.getElementById('snapshot-data').textContent);
const SEVERITIES = ['CRITICAL', 'HIGH', 'MEDIUM'];
const SEV_VAR = { CRITICAL: 'var(--sev-critical)', HIGH: 'var(--sev-high)', MEDIUM: 'var(--sev-medium)' };
const SEV_RANK = { CRITICAL: 3, HIGH: 2, MEDIUM: 1 };

// Shape carries the level as well as hue, so a status color never stands alone.
const SEV_SHAPE = {
  CRITICAL: '<rect x="1.4" y="1.4" width="13.2" height="13.2" rx="2.4"/>',
  HIGH: '<polygon points="8,1 15.4,14.4 0.6,14.4"/>',
  MEDIUM: '<circle cx="8" cy="8" r="6.6"/>'
};

function sevIcon(sev, size) {
  const px = size || 13;
  return '<svg class="sev-icon" width="' + px + '" height="' + px + '" viewBox="0 0 16 16" ' +
    'aria-hidden="true" fill="' + SEV_VAR[sev] + '">' + SEV_SHAPE[sev] + '</svg>';
}

const REPOS = new Map(SNAPSHOT.repos.map(r => [r.slug, r]));
function fill(template, values) {
  return template.replace(/[{]([A-Za-z0-9_]+)[}]/g, (_, key) => String(values[key]));
}

const fmt = n => n.toLocaleString(I18N.locale);

/* ---------------- filter state ---------------- */

const state = {
  severities: new Set(SEVERITIES),
  repo: '',
  ecosystem: '',
  query: '',
  sort: 'severity',
  dir: 'desc'
};

function severityFromLocation() {
  const match = /^#findings-(CRITICAL|HIGH|MEDIUM)$/.exec(location.hash);
  return match ? match[1] : '';
}

function syncSeverityChips() {
  for (const chip of document.querySelectorAll('.chip[data-severity]')) {
    chip.setAttribute('aria-pressed', String(state.severities.has(chip.dataset.severity)));
  }
}

/* One selected severity is recorded in the hash, so the tile links are real
   history entries and the back button returns to the previous breakdown. */
function reflectSeverityHash() {
  const only = state.severities.size === 1 ? Array.from(state.severities)[0] : '';
  const next = only ? '#findings-' + only : '';
  if ((location.hash || '') === next) return;
  history.replaceState(null, '', location.pathname + location.search + next);
}

function showSeverity(sev, scroll) {
  state.severities = new Set([sev]);
  syncSeverityChips();
  render();
  if (scroll) {
    document.getElementById('findings').scrollIntoView({ behavior: 'auto', block: 'start' });
  }
}

function matches(f) {
  if (!state.severities.has(f.severity)) return false;
  if (state.repo && f.repo !== state.repo) return false;
  if (state.ecosystem && f.ecosystem !== state.ecosystem) return false;
  if (state.query) {
    const q = state.query.toLowerCase();
    if (!(f.cve.toLowerCase().includes(q) || f.package.toLowerCase().includes(q) ||
          (f.title || '').toLowerCase().includes(q))) return false;
  }
  return true;
}

/* ---------------- tooltip ---------------- */

const tip = document.getElementById('tip');

function showTip(target, title, rows) {
  tip.textContent = '';
  const head = document.createElement('div');
  head.className = 'tip-title';
  head.textContent = title;
  tip.appendChild(head);
  for (const row of rows) {
    const line = document.createElement('div');
    line.className = 'tip-row';
    if (row.color) {
      const key = document.createElement('span');
      key.className = 'tip-key';
      key.style.background = row.color;
      line.appendChild(key);
    }
    const val = document.createElement('span');
    val.className = 'tip-val';
    val.textContent = row.value;
    line.appendChild(val);
    const name = document.createElement('span');
    name.className = 'tip-name';
    name.textContent = row.label;
    line.appendChild(name);
    tip.appendChild(line);
  }
  const box = target.getBoundingClientRect();
  tip.dataset.open = 'true';
  tip.setAttribute('aria-hidden', 'false');
  const own = tip.getBoundingClientRect();
  let left = box.left + box.width / 2 - own.width / 2;
  left = Math.max(8, Math.min(left, window.innerWidth - own.width - 8));
  let top = box.top - own.height - 8;
  if (top < 8) top = box.bottom + 8;
  tip.style.left = left + 'px';
  tip.style.top = top + 'px';
}

function hideTip() {
  tip.dataset.open = 'false';
  tip.setAttribute('aria-hidden', 'true');
}

/* ---------------- chart: findings per repository ---------------- */

const repoBars = document.getElementById('repo-bars');
const repoNote = document.getElementById('repo-axis-note');

function renderRepoBars(rows) {
  const byRepo = new Map();
  for (const repo of SNAPSHOT.repos) {
    byRepo.set(repo.slug, { CRITICAL: 0, HIGH: 0, MEDIUM: 0, total: 0 });
  }
  for (const f of rows) {
    const bucket = byRepo.get(f.repo);
    if (!bucket) continue;
    bucket[f.severity] += 1;
    bucket.total += 1;
  }

  const entries = [...byRepo.entries()]
    .filter(([slug]) => !state.repo || slug === state.repo)
    .sort((a, b) => b[1].total - a[1].total ||
      a[0].localeCompare(b[0]));
  const max = Math.max(1, ...entries.map(([, c]) => c.total));

  repoBars.textContent = '';
  for (const [slug, counts] of entries) {
    const repo = REPOS.get(slug);
    const row = document.createElement('div');
    row.className = 'bar-row';

    const name = document.createElement('div');
    name.className = 'bar-name';
    name.textContent = repo.name;
    if (repo.ref && repo.ref !== 'main') {
      const ref = document.createElement('span');
      ref.className = 'ref';
      ref.textContent = ' @' + repo.ref;
      name.appendChild(ref);
    }
    name.title = slug + (repo.ref ? ' @ ' + repo.ref : '');
    row.appendChild(name);

    const lane = document.createElement('div');
    lane.className = 'bar-lane';

    if (counts.total === 0 && repo.total === 0) {
      const clean = document.createElement('span');
      clean.className = 'bar-zero';
      clean.innerHTML = '<svg width="13" height="13" viewBox="0 0 16 16" aria-hidden="true" ' +
        'fill="none" stroke="var(--good)" stroke-width="2.2" stroke-linecap="round" ' +
        'stroke-linejoin="round"><path d="M2.5 8.6 6.3 12.4 13.5 4.2"/></svg>';
      clean.append(document.createTextNode(I18N.no_findings));
      lane.appendChild(clean);
    } else if (counts.total === 0) {
      const none = document.createElement('span');
      none.className = 'bar-value';
      none.style.color = 'var(--text-muted)';
      none.textContent = I18N.none_matching;
      lane.appendChild(none);
    } else {
      const track = document.createElement('div');
      track.className = 'bar-track';
      // 88% ではなく 100% まで使うと、末尾の数値ラベルが入らない。
      track.style.width = (counts.total / max * 88).toFixed(2) + '%';
      for (const sev of SEVERITIES) {
        if (!counts[sev]) continue;
        const seg = document.createElement('button');
        seg.type = 'button';
        seg.className = 'bar-seg';
        seg.dataset.sev = sev;
        seg.style.flex = String(counts[sev]);
        seg.style.background = SEV_VAR[sev];
        seg.setAttribute('aria-label', fill(I18N.bar_aria, {
          repo: repo.name, count: counts[sev], sev: sev, total: counts.total
        }));
        const describe = () => showTip(seg, repo.name,
          SEVERITIES.filter(s => counts[s]).map(s => ({
            color: SEV_VAR[s], value: fmt(counts[s]), label: s
          })));
        seg.addEventListener('pointerenter', describe);
        seg.addEventListener('focus', describe);
        seg.addEventListener('pointerleave', hideTip);
        seg.addEventListener('blur', hideTip);
        track.appendChild(seg);
      }
      lane.appendChild(track);
      const value = document.createElement('span');
      value.className = 'bar-value';
      value.textContent = fmt(counts.total);
      lane.appendChild(value);
    }
    row.appendChild(lane);
    repoBars.appendChild(row);
  }

  const shown = entries.reduce((sum, [, c]) => sum + c.total, 0);
  const top = entries[0];
  repoNote.textContent = top && shown > 0
    ? fill(I18N.repo_note, {
        shown: fmt(shown),
        name: REPOS.get(top[0]).name,
        pct: Math.round(top[1].total / shown * 100)
      })
    : I18N.no_match_filters;
}

/* ---------------- chart: most affected packages ---------------- */

const pkgBars = document.getElementById('pkg-bars');
const pkgNote = document.getElementById('pkg-axis-note');
const PKG_LIMIT = 12;

function renderPackageBars(rows) {
  const counts = new Map();
  for (const f of rows) {
    if (!f.package) continue;
    counts.set(f.package, (counts.get(f.package) || 0) + 1);
  }
  const ranked = [...counts.entries()]
    .sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0]));
  const shown = ranked.slice(0, PKG_LIMIT);
  const max = Math.max(1, ...shown.map(([, n]) => n));

  pkgBars.textContent = '';
  for (const [pkg, n] of shown) {
    const row = document.createElement('div');
    row.className = 'pkg-row';

    const head = document.createElement('div');
    head.className = 'pkg-head';
    const name = document.createElement('span');
    name.className = 'name mono';
    name.textContent = pkg;
    name.title = pkg;
    const num = document.createElement('span');
    num.className = 'n';
    num.textContent = fmt(n);
    head.append(name, num);

    const track = document.createElement('div');
    track.className = 'pkg-track';
    const fillBar = document.createElement('div');
    fillBar.className = 'pkg-fill';
    fillBar.style.width = (n / max * 100).toFixed(2) + '%';
    track.appendChild(fillBar);

    row.append(head, track);
    pkgBars.appendChild(row);
  }

  if (!ranked.length) {
    const empty = document.createElement('p');
    empty.className = 'axis-note';
    empty.style.borderTop = '0';
    empty.textContent = I18N.no_packages;
    pkgBars.appendChild(empty);
    pkgNote.textContent = '';
    return;
  }
  pkgNote.textContent = ranked.length > PKG_LIMIT
    ? fill(I18N.pkg_note_top, { limit: PKG_LIMIT, total: fmt(ranked.length) })
    : fill(I18N.pkg_note_all, { total: fmt(ranked.length) });
}

/* ---------------- table ---------------- */

const body = document.getElementById('findings-body');
const tableCount = document.getElementById('table-count');
const ROW_LIMIT = 600;

function sortKey(f) {
  switch (state.sort) {
    case 'severity': return SEV_RANK[f.severity] * 100 + (f.cvss || 0);
    case 'cvss': return f.cvss === null ? -1 : f.cvss;
    case 'cve': return f.cve;
    case 'package': return f.package;
    case 'fixed': return f.fixed || '';
    case 'repo': return REPOS.get(f.repo).name;
    case 'target': return f.target;
    default: return 0;
  }
}

function renderTable(rows) {
  const sorted = rows.slice().sort((a, b) => {
    const ka = sortKey(a), kb = sortKey(b);
    let cmp = typeof ka === 'string' ? ka.localeCompare(kb) : ka - kb;
    if (cmp === 0) cmp = SEV_RANK[b.severity] - SEV_RANK[a.severity] ||
      a.package.localeCompare(b.package) || a.cve.localeCompare(b.cve);
    else if (state.dir === 'desc') cmp = -cmp;
    return cmp;
  });

  body.textContent = '';
  if (!sorted.length) {
    const tr = document.createElement('tr');
    const td = document.createElement('td');
    td.colSpan = 7;
    td.className = 'empty';
    td.textContent = I18N.no_match_filters;
    tr.appendChild(td);
    body.appendChild(tr);
    tableCount.textContent = '';
    return;
  }

  const frag = document.createDocumentFragment();
  for (const f of sorted.slice(0, ROW_LIMIT)) {
    const tr = document.createElement('tr');

    const sev = document.createElement('td');
    sev.className = 'nowrap';
    const badge = document.createElement('span');
    badge.className = 'sev-badge';
    badge.innerHTML = sevIcon(f.severity);
    badge.append(document.createTextNode(f.severity));
    sev.appendChild(badge);

    const cve = document.createElement('td');
    cve.className = 'mono nowrap';
    if (f.url) {
      const link = document.createElement('a');
      link.href = f.url;
      link.rel = 'noreferrer';
      link.textContent = f.cve;
      if (f.title) link.title = f.title;
      cve.appendChild(link);
    } else {
      cve.textContent = f.cve;
    }

    const cvss = document.createElement('td');
    cvss.className = 'num';
    cvss.textContent = f.cvss === null ? '\\u2014' : f.cvss.toFixed(1);

    const pkg = document.createElement('td');
    pkg.className = 'mono';
    pkg.textContent = f.package;

    const fix = document.createElement('td');
    fix.className = 'bump mono fix';
    if (f.fixed) {
      fix.append(document.createTextNode(f.installed + ' \\u2192 '));
      const to = document.createElement('b');
      to.textContent = f.fixed;
      fix.appendChild(to);
    } else {
      fix.append(document.createTextNode(f.installed + ' \\u2192 '));
      const none = document.createElement('span');
      none.className = 'pill';
      none.textContent = I18N.no_fix_yet;
      fix.appendChild(none);
    }

    const repo = document.createElement('td');
    repo.className = 'nowrap';
    const repoLink = document.createElement('a');
    repoLink.href = 'https://github.com/' + f.repo;
    repoLink.rel = 'noreferrer';
    repoLink.textContent = f.repo.split('/')[1];
    repo.appendChild(repoLink);

    const target = document.createElement('td');
    target.className = 'nowrap manifest';
    const file = document.createElement('span');
    file.className = 'mono';
    file.textContent = f.target;
    const pill = document.createElement('span');
    pill.className = 'pill';
    pill.textContent = f.ecosystem;
    target.append(file, pill);

    tr.append(sev, cve, cvss, pkg, fix, repo, target);
    frag.appendChild(tr);
  }
  body.appendChild(frag);

  tableCount.textContent = sorted.length > ROW_LIMIT
    ? fill(I18N.table_truncated, { limit: fmt(ROW_LIMIT), total: fmt(sorted.length) })
    : fill(I18N.table_listed, { total: fmt(sorted.length) });
}

/* ---------------- wiring ---------------- */

const filterCount = document.getElementById('filter-count');

function render() {
  const rows = SNAPSHOT.findings.filter(matches);
  filterCount.textContent = fill(I18N.filter_count, {
    shown: fmt(rows.length),
    total: fmt(SNAPSHOT.findings.length)
  });
  renderRepoBars(rows);
  renderPackageBars(rows);
  renderTable(rows);
  hideTip();
}

for (const chip of document.querySelectorAll('.chip[data-severity]')) {
  chip.addEventListener('click', () => {
    const sev = chip.dataset.severity;
    if (state.severities.has(sev)) {
      if (state.severities.size === 1) return;
      state.severities.delete(sev);
    } else {
      state.severities.add(sev);
    }
    chip.setAttribute('aria-pressed', String(state.severities.has(sev)));
    render();
    reflectSeverityHash();
  });
}

for (const link of document.querySelectorAll('a.sev-jump')) {
  link.addEventListener('click', () => {
    const sev = link.dataset.severity;
    if (location.hash === '#findings-' + sev) showSeverity(sev, true);
  });
}

window.addEventListener('hashchange', () => {
  const sev = severityFromLocation();
  if (sev) showSeverity(sev, true);
});

const repoSelect = document.getElementById('f-repo');
const ecoSelect = document.getElementById('f-eco');
const querySearch = document.getElementById('f-q');

repoSelect.addEventListener('change', () => { state.repo = repoSelect.value; render(); });
ecoSelect.addEventListener('change', () => { state.ecosystem = ecoSelect.value; render(); });
querySearch.addEventListener('input', () => { state.query = querySearch.value.trim(); render(); });

document.getElementById('reset-btn').addEventListener('click', () => {
  state.severities = new Set(SEVERITIES);
  state.repo = '';
  state.ecosystem = '';
  state.query = '';
  state.sort = 'severity';
  state.dir = 'desc';
  for (const chip of document.querySelectorAll('.chip[data-severity]')) {
    chip.setAttribute('aria-pressed', 'true');
  }
  repoSelect.value = '';
  ecoSelect.value = '';
  querySearch.value = '';
  markSort();
  render();
  if (location.hash) {
    history.pushState(null, '', location.pathname + location.search);
  }
});

function markSort() {
  for (const th of document.querySelectorAll('#findings-table thead th')) {
    const arrow = th.querySelector('.arrow');
    const active = th.dataset.sort === state.sort;
    arrow.textContent = active ? (state.dir === 'desc' ? '\\u25BC' : '\\u25B2') : '';
    th.setAttribute('aria-sort', active
      ? (state.dir === 'desc' ? 'descending' : 'ascending') : 'none');
  }
}

for (const th of document.querySelectorAll('#findings-table thead th')) {
  th.addEventListener('click', () => {
    const key = th.dataset.sort;
    if (state.sort === key) {
      state.dir = state.dir === 'desc' ? 'asc' : 'desc';
    } else {
      state.sort = key;
      state.dir = key === 'cve' || key === 'package' || key === 'repo' ||
        key === 'target' || key === 'fixed' ? 'asc' : 'desc';
    }
    markSort();
    render();
  });
}

const themeBtn = document.getElementById('theme-btn');
themeBtn.addEventListener('click', () => {
  const dark = matchMedia('(prefers-color-scheme: dark)').matches;
  const current = document.documentElement.dataset.theme || (dark ? 'dark' : 'light');
  document.documentElement.dataset.theme = current === 'dark' ? 'light' : 'dark';
});

window.addEventListener('scroll', hideTip, { passive: true });
const openedAt = severityFromLocation();
if (openedAt) state.severities = new Set([openedAt]);
markSort();
render();
if (openedAt) {
  syncSeverityChips();
  document.getElementById('findings').scrollIntoView({ behavior: 'auto', block: 'start' });
}"""

# ページ上で使う色。palette.md の status パレットと categorical slot 1。
# status は severity（good -> critical の状態）に、slot 1 は単系列の棒に使う。
PALETTE = "#d03b3b,#ec835a,#fab219,#2a78d6"

SEV_SHAPE = {
    "CRITICAL": '<rect x="1.4" y="1.4" width="13.2" height="13.2" rx="2.4"/>',
    "HIGH": '<polygon points="8,1 15.4,14.4 0.6,14.4"/>',
    "MEDIUM": '<circle cx="8" cy="8" r="6.6"/>',
}


POLICY_PATH = pathlib.Path(__file__).resolve().parent.parent / "cursor-sdk" / "src" / "policy.ts"


def severity_note(sev, auto, s):
    if sev in auto:
        return s["severity_note_auto"]
    return s["severity_note_manual"]


def read_auto_remediate_severities(path=POLICY_PATH):
    """The one value policy.ts exposes for editing: AUTO_REMEDIATE_SEVERITIES."""
    text = path.read_text()
    match = re.search(
        r"AUTO_REMEDIATE_SEVERITIES\s*=\s*new Set\(\[([^\]]*)\]\)",
        text,
    )
    if not match:
        raise SystemExit(f"AUTO_REMEDIATE_SEVERITIES not found in {path}")
    return re.findall(r'"([A-Z]+)"', match.group(1))


def policy_parameter_notes(severities, s):
    current = ", ".join(f"<code>{html.escape(sev)}</code>" for sev in severities)
    if not current:
        current = "<code>(empty)</code>"
    items = [bullet.format(current=current) for bullet in s["policy_bullets"]]
    return "\n".join(f"    <li>{item}</li>" for item in items)


def sev_icon(sev, size=13):
    return (
        f'<svg class="sev-icon" width="{size}" height="{size}" viewBox="0 0 16 16" '
        f'aria-hidden="true" fill="var(--sev-{sev.lower()})">{SEV_SHAPE[sev]}</svg>'
    )


def human_time(iso, unknown="unknown"):
    """ISO8601 -> "2026-09-16 06:08 UTC"。空なら unknown。"""
    if not iso:
        return unknown
    text = iso.replace("Z", "+00:00")
    try:
        moment = datetime.fromisoformat(text)
    except ValueError:
        return iso
    return moment.astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")


def render(snapshot, lang="en"):
    if lang not in STRINGS:
        raise SystemExit(f"unsupported lang: {lang!r} (choose from {', '.join(LANGS)})")
    s = STRINGS[lang]
    repos = snapshot["repos"]
    findings = snapshot["findings"]
    owner = snapshot["owner"]
    total = len(findings)

    auto_severities = set(read_auto_remediate_severities())
    by_severity = {sev: sum(1 for f in findings if f["severity"] == sev) for sev in SEVERITIES}
    unique_cves = len({f["cve"] for f in findings})
    affected_packages = len({f["package"] for f in findings if f["package"]})
    fixable = sum(1 for f in findings if f["fixed"])
    clean_repos = sum(1 for r in repos if r["total"] == 0)
    critical_repos = sum(1 for r in repos if r["bySeverity"]["CRITICAL"] > 0)

    decisions = [d for r in repos for d in r["decisions"]]
    auto_remediated = sum(1 for d in decisions if d["action"] == "auto_remediate")
    deferred = sum(1 for d in decisions if d["action"] == "comment_only")
    already_open = sum(1 for d in decisions if d["outcome"] == "already_open")

    # 修正エージェントが開いた PR は cursor/ ブランチから来る。それ以外（Dependabot や
    # 人が開いたもの）は同じ一覧に混ぜず、件数だけ出す。
    agent_prs = [p for p in snapshot["openPullRequests"] if p["head"].startswith("cursor/")]
    other_prs = len(snapshot["openPullRequests"]) - len(agent_prs)

    severity_tiles = "\n".join(
        f"""    <div class="card tile">
      <span class="label">{sev_icon(sev)}<a class="sev-jump" href="#findings-{sev}" data-severity="{sev}">{sev}</a></span>
      <span class="value">{by_severity[sev]:,}</span>
      <span class="sub">{by_severity[sev] * 100 // total if total else 0}% {s["of_findings"]} &middot; {severity_note(sev, auto_severities, s)}</span>
    </div>"""
        for sev in SEVERITIES
    )

    severity_chips = "\n".join(
        f'    <button class="chip" type="button" data-severity="{sev}" aria-pressed="true">'
        f'<span class="tick" aria-hidden="true">&check;</span>{sev_icon(sev, 11)}{sev}</button>'
        for sev in SEVERITIES
    )

    severity_legend = "".join(
        f"<li>{sev_icon(sev)}{sev}</li>" for sev in SEVERITIES
    )

    repo_options = "".join(
        f'<option value="{html.escape(r["slug"], quote=True)}">'
        f'{html.escape(r["name"])}</option>'
        for r in sorted(repos, key=lambda r: -r["total"])
    )
    ecosystems = sorted({f["ecosystem"] for f in findings if f["ecosystem"]})
    eco_options = "".join(
        f'<option value="{html.escape(e, quote=True)}">{html.escape(e)}</option>'
        for e in ecosystems
    )

    if agent_prs:
        pr_items = "".join(
            f'<li><span class="pr-repo">{html.escape(p["repo"].split("/")[1])}</span>'
            f'<span class="pr-title"><a href="{html.escape(p["url"], quote=True)}" rel="noreferrer">'
            f'{html.escape(p["title"])}</a></span>'
            f'<span class="pr-num">#{p["number"]}</span></li>'
            for p in sorted(agent_prs, key=lambda p: (p["repo"], -p["number"]))
        )
    else:
        pr_items = f'<li><span class="pr-title">{s["pr_empty"]}</span></li>'

    if len(agent_prs) == 1:
        pr_subhead = s["pr_subhead_one"]
    else:
        pr_subhead = s["pr_subhead_many"].format(n=len(agent_prs))
    if other_prs == 1:
        pr_subhead += s["pr_subhead_other_one"]
    elif other_prs:
        pr_subhead += s["pr_subhead_other_many"].format(n=other_prs)
    else:
        pr_subhead += s["pr_subhead_end"]

    decided_packages = len({d["package"] for d in decisions if d["package"]})
    coverage_note = s["coverage_note"].format(
        decided=decided_packages, affected=affected_packages
    )

    runs_url = (
        f"https://github.com/{owner}/cursor-governance-demo/actions/workflows/"
        "fleet-governance.yml"
    )
    policy_url = (
        f"https://github.com/{owner}/cursor-governance-demo/blob/main/"
        "cursor-sdk/src/policy.ts"
    )
    scanned_human = human_time(snapshot["scannedAt"], s["unknown_time"])
    generated_human = human_time(snapshot["generatedAt"], s["unknown_time"])
    scanner_name = html.escape(snapshot["scanner"])

    fmt_vars = {
        "scanner_name": scanner_name,
        "unique_cves": f"{unique_cves:,}",
        "affected_packages": f"{affected_packages:,}",
        "clean_repos": clean_repos,
        "fixable": f"{fixable:,}",
        "total_findings": f"{total:,}",
        "policy_url": policy_url,
        "runs_url": runs_url,
        "repo_count": len(repos),
    }

    def nest(key):
        return s[key].format(**fmt_vars)

    script = SCRIPT.replace(
        "__I18N_JSON__",
        json.dumps(s["js"], ensure_ascii=False),
    )

    page = Template(TEMPLATE).safe_substitute(
        palette=PALETTE,
        html_lang=s["html_lang"],
        other_html_lang=s["other_html_lang"],
        self_href=s["filename"],
        other_lang_href=s["other_filename"],
        self_lang_label=s["self_lang_label"],
        other_lang_label=s["other_lang_label"],
        lang_nav_label=s["lang_nav_label"],
        title=s["title"],
        description=html.escape(
            s["meta_description"].format(
                total=f"{total:,}",
                repos=len(repos),
                owner=owner,
                when=scanned_human,
            )
        ),
        org_before=s["org_before"],
        org_after=s["org_after"],
        owner=html.escape(owner),
        scanned_label=s["scanned_label"],
        built_label=s["built_label"],
        scanned_human=scanned_human,
        generated_human=generated_human,
        scanner_name=scanner_name,
        workflow_run=s["workflow_run"],
        run_url=html.escape(snapshot["runUrl"] or runs_url, quote=True),
        theme_btn=s["theme_btn"],
        snapshot_note_lead=s["snapshot_note_lead"],
        snapshot_note_body=nest("snapshot_note_body"),
        hero_label=s["hero_label"],
        total_findings=f"{total:,}",
        hero_sub=nest("hero_sub"),
        severity_tiles=severity_tiles,
        repos_label=s["repos_label"],
        repo_count=len(repos),
        repos_sub=nest("repos_sub"),
        prs_label=s["prs_label"],
        agent_prs=len(agent_prs),
        prs_sub=s["prs_sub"],
        fixable_label=s["fixable_label"],
        fixable_pct=fixable * 100 // total if total else 0,
        fixable_sub=nest("fixable_sub"),
        filters_aria=s["filters_aria"],
        severity_label=s["severity_label"],
        severity_chips=severity_chips,
        repo_label=s["repo_label"],
        all_repos=s["all_repos"],
        repo_options=repo_options,
        eco_label=s["eco_label"],
        all_ecosystems=s["all_ecosystems"],
        eco_options=eco_options,
        search_label=s["search_label"],
        search_placeholder=html.escape(s["search_placeholder"], quote=True),
        reset=s["reset"],
        where_h2=s["where_h2"],
        where_sub=s["where_sub"],
        severity_legend=severity_legend,
        packages_h2=s["packages_h2"],
        policy_h2=s["policy_h2"],
        policy_sub=nest("policy_sub"),
        policy_bullets=policy_parameter_notes(read_auto_remediate_severities(), s),
        coverage_note=coverage_note,
        auto_label=s["auto_label"],
        auto_remediated=auto_remediated,
        auto_sub=s["auto_sub"],
        deferred_label=s["deferred_label"],
        deferred=deferred,
        deferred_sub=s["deferred_sub"],
        already_label=s["already_label"],
        already_open=already_open,
        already_sub=s["already_sub"],
        critical_repos_label=s["critical_repos_label"],
        critical_repos=critical_repos,
        critical_repos_sub=nest("critical_repos_sub"),
        prs_section_h2=s["prs_section_h2"],
        pr_subhead=pr_subhead,
        pr_items=pr_items,
        findings_h2=s["findings_h2"],
        findings_sub=s["findings_sub"],
        th_severity=s["th_severity"],
        th_advisory=s["th_advisory"],
        th_cvss=s["th_cvss"],
        th_package=s["th_package"],
        th_fix=s["th_fix"],
        th_repo=s["th_repo"],
        th_manifest=s["th_manifest"],
        table_foot=nest("table_foot"),
        footer_1=nest("footer_1"),
        footer_2=nest("footer_2"),
        data_json=json.dumps(snapshot, ensure_ascii=False, separators=(",", ":")).replace(
            "</", "<\\/"
        ),
        script=script,
    )
    return page


def write_pages(snapshot, out_dir, langs):
    out_dir.mkdir(parents=True, exist_ok=True)
    written = []
    for lang in langs:
        target = out_dir / STRINGS[lang]["filename"]
        target.write_text(render(snapshot, lang))
        size = target.stat().st_size
        print(f"{target} ({size / 1024:.0f} KB)")
        written.append(target)
    return written


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Render fleet vulnerability Pages HTML (English and/or Japanese)."
    )
    parser.add_argument("--snapshot", required=True, type=pathlib.Path)
    parser.add_argument("--out", required=True, type=pathlib.Path)
    parser.add_argument(
        "--lang",
        choices=[*LANGS, "all"],
        default="all",
        help="Language to render (default: all → index.html and index.ja.html).",
    )
    args = parser.parse_args()

    snapshot = json.loads(args.snapshot.read_text())
    langs = LANGS if args.lang == "all" else (args.lang,)
    write_pages(snapshot, args.out, langs)


if __name__ == "__main__":
    main()
