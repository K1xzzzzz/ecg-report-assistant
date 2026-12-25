const $ = (id) => document.getElementById(id);
const SESSION = "web-" + Math.random().toString(36).slice(2, 9);

function esc(s) {
  return String(s ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
}

function metaBar(meta) {
  if (!meta) return "";
  const bits = [
    `引擎：${esc(meta.engine === "llm" ? meta.model : "规则基线")}`,
    `RAG：${meta.use_rag ? "开" : "关"}`,
    `耗时：${meta.latency_ms} ms`,
    `Token：${meta.prompt_tokens}+${meta.completion_tokens}`,
  ];
  if (meta.degraded) bits.push(`<span style="color:#e2556a">${esc(meta.degraded)}</span>`);
  return `<div class="meta">${bits.map((b) => `<span>${b}</span>`).join("")}</div>`;
}

function list(items) {
  if (!items || !items.length) return "<p class='note'>（无）</p>";
  return `<ul>${items.map((i) => `<li>${esc(typeof i === "string" ? i : JSON.stringify(i))}</li>`).join("")}</ul>`;
}

async function post(url, body) {
  const resp = await fetch(url, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  if (!resp.ok) throw new Error((await resp.text()).slice(0, 300));
  return resp.json();
}

async function health() {
  try {
    const r = await fetch("/api/health").then((x) => x.json());
    $("status").textContent = r.llm_ready
      ? `模型已接入：${r.model}　知识库：${r.kb_docs} 篇`
      : `未检测到模型配置（当前为规则基线模式，可在 .env 中配置 LLM_API_KEY 后启用大模型）　知识库：${r.kb_docs} 篇`;
    if (r.disclaimer) $("disclaimer").textContent = r.disclaimer;
  } catch (e) {
    $("status").textContent = "健康检查失败：" + e.message;
  }
}

document.querySelectorAll(".tab").forEach((btn) => {
  btn.addEventListener("click", () => {
    document.querySelectorAll(".tab").forEach((b) => b.classList.remove("active"));
    document.querySelectorAll(".panel").forEach((p) => p.classList.remove("active"));
    btn.classList.add("active");
    $("panel-" + btn.dataset.tab).classList.add("active");
  });
});

// 报告解读
$("btn-report").addEventListener("click", async () => {
  const btn = $("btn-report");
  btn.disabled = true;
  $("out-report").innerHTML = "<p class='note'>解读中…</p>";
  try {
    const r = await post("/api/report", {
      text: $("report-text").value,
      use_rag: $("report-rag").checked,
      structured: $("report-struct").checked,
    });
    let html = "";
    if (r.rhythm || r.findings) {
      html += `<div class="card"><h3>节律与测量</h3><p>节律：${esc(r.rhythm || "—")}</p>`;
      const m = r.measurements || {};
      html += `<p class="note">PR ${esc(m.pr_ms ?? "—")} ms　QRS ${esc(m.qrs_ms ?? "—")} ms　QTc ${esc(m.qtc_ms ?? "—")} ms</p></div>`;
      html += `<div class="card"><h3>关键发现</h3>${list(r.findings)}</div>`;
      html += `<div class="card"><h3>结论</h3>${list(r.conclusion)}</div>`;
      html += `<div class="card"><h3>建议</h3>${list(r.advice)}</div>`;
    } else {
      html += `<div class="card"><h3>解读</h3><div class="a">${esc(r.text || r.summary)}</div></div>`;
    }
    if (r.citations && r.citations.length) {
      html += `<div class="card"><h3>引用</h3>${r.citations.map((c) => `<span class="chip">${esc(c.id)} ${esc(c.title)}</span>`).join("")}</div>`;
    }
    html += metaBar(r.meta);
    $("out-report").innerHTML = html;
  } catch (e) {
    $("out-report").innerHTML = `<p class="note">请求失败：${esc(e.message)}</p>`;
  } finally {
    btn.disabled = false;
  }
});

// 知识问答
$("btn-qa").addEventListener("click", async () => {
  const q = $("qa-text").value.trim();
  if (!q) return;
  const btn = $("btn-qa");
  btn.disabled = true;
  try {
    const r = await post("/api/qa", {
      question: q,
      use_rag: $("qa-rag").checked,
      session_id: $("qa-memory").checked ? SESSION : null,
    });
    const turn = document.createElement("div");
    turn.className = "turn card";
    const cites = (r.citations || []).map((c) => `<span class="chip">${esc(c.id)} ${esc(c.title)}</span>`).join("");
    turn.innerHTML = `<div class="q">问：${esc(q)}</div><div class="a">${esc(r.answer || r.text)}</div>` +
      (cites ? `<div style="margin-top:8px">${cites}</div>` : "") + metaBar(r.meta);
    $("out-qa").prepend(turn);
  } catch (e) {
    $("out-qa").prepend(`<p class="note">请求失败：${esc(e.message)}</p>`);
  } finally {
    btn.disabled = false;
  }
});

$("btn-reset").addEventListener("click", async () => {
  await post("/api/session/reset?session_id=" + encodeURIComponent(SESSION), {});
  $("out-qa").innerHTML = "<p class='note'>会话已清空</p>";
});

// 风险分层
$("btn-risk").addEventListener("click", async () => {
  const btn = $("btn-risk");
  btn.disabled = true;
  $("out-risk").innerHTML = "<p class='note'>评估中…</p>";
  const case_ = {
    hr: +$("r-hr").value, qt_ms: +$("r-qt").value, rr_ms: +$("r-rr").value,
    pvc: +$("r-pvc").value, total_beats: +$("r-total").value,
    symptom: $("r-symptom").value, history: $("r-history").value, sex: $("r-sex").value,
  };
  try {
    const r = await post("/api/risk", {
      case: case_, use_rag: $("risk-rag").checked, structured: $("risk-struct").checked,
    });
    const lvl = r.level || (r.computed && r.computed.level) || "—";
    let html = `<div class="card"><h3>风险等级</h3><span class="level ${esc(lvl)}">${esc(lvl)}</span>
      <p class="note">室早负荷：${esc(r.pvc_burden_pct ?? (r.computed || {}).pvc_burden_pct ?? "—")}%　QTc：${esc(r.qtc_ms ?? (r.computed || {}).qtc_ms ?? "—")} ms</p></div>`;
    html += `<div class="card"><h3>判断依据</h3>${list(r.reasons || (r.computed || {}).high_reasons || [])}</div>`;
    html += `<div class="card"><h3>建议</h3>${list(r.actions || (r.computed || {}).actions || [])}</div>`;
    if (r.text) html += `<div class="card"><h3>完整说明</h3><div class="a" style="white-space:pre-wrap">${esc(r.text)}</div></div>`;
    if (r.citations && r.citations.length) {
      html += `<div class="card"><h3>引用</h3>${r.citations.map((c) => `<span class="chip">${esc(c.id)} ${esc(c.title)}</span>`).join("")}</div>`;
    }
    html += metaBar(r.meta);
    $("out-risk").innerHTML = html;
  } catch (e) {
    $("out-risk").innerHTML = `<p class="note">请求失败：${esc(e.message)}</p>`;
  } finally {
    btn.disabled = false;
  }
});

// 知识库检索
$("btn-kb").addEventListener("click", async () => {
  const q = $("kb-text").value.trim();
  const r = await fetch("/api/kb?q=" + encodeURIComponent(q)).then((x) => x.json());
  if (!r.hits.length) {
    $("out-kb").innerHTML = "<p class='note'>没有命中，换一组关键词试试。</p>";
    return;
  }
  $("out-kb").innerHTML = r.hits.map((h) => `<div class="card"><h3>${esc(h.id)}　${esc(h.title)}　<span class="chip">score ${h.score}</span></h3>
    <p>${esc(h.content)}</p><p class="note">来源：${esc(h.source)}</p></div>`).join("");
});

health();
