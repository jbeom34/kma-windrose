const $ = (id) => document.getElementById(id);
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, c => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"}[c]));
let roseChart = null, weekChart = null;

async function getJSON(url, opt) {
  const r = await fetch(url, opt);
  if (!r.ok) {
    let msg = r.statusText;
    try { msg = (await r.json()).detail || msg; } catch (e) {}
    throw new Error(msg);
  }
  return r.json();
}

function table(el, rows, onClick) {
  if (!rows || !rows.length) { el.innerHTML = "<p>(없음)</p>"; return; }
  const cols = Object.keys(rows[0]);
  const cls = (v) => v === "특이" ? ' class="hot"' : (v === "주목" ? ' class="warm"' : "");
  el.innerHTML = "<table><thead><tr>" + cols.map(c => `<th>${esc(c)}</th>`).join("") + "</tr></thead><tbody>"
    + rows.map((r, i) => `<tr data-i="${i}">` + cols.map(c => `<td${cls(r[c])}>${esc(r[c])}</td>`).join("") + "</tr>").join("")
    + "</tbody></table>";
  if (onClick) el.querySelectorAll("tbody tr").forEach(tr => tr.onclick = () => onClick(rows[tr.dataset.i]));
}

async function showRose(stn, year, month) {
  const d = await getJSON(`/api/rose/${stn}/${year}/${month}`);
  const total = (s) => d.dirs.map((_, k) => s.speeds.reduce((a, row) => a + row[k], 0));
  const ds = [];
  if (d.base) ds.push({label: `기준 평균(${d.base_years.length}년)`, data: total(d.base),
                       borderColor: "#888", backgroundColor: "rgba(136,136,136,0.15)"});
  ds.push({label: `${year}년 원자료`, data: total(d.raw), borderColor: "#1f6feb", backgroundColor: "rgba(31,111,235,0.12)"});
  if (d.corrected) ds.push({label: `${year}년 보정(${d.correction_deg > 0 ? "+" : ""}${d.correction_deg.toFixed(1)}°)`,
                            data: total(d.corrected), borderColor: "#e8590c", backgroundColor: "rgba(232,89,12,0.08)"});
  $("roseTitle").textContent = `${month}월 바람장미 (방위별 비율 %, 정온 제외)`;
  $("roseNote").textContent = `정온: 기준 ${d.base ? d.base.calm.toFixed(1) : "-"}%, 올해 ${d.raw.calm.toFixed(1)}%`
    + ` / 기준 연도: ${d.base_years.join(", ")}`;
  if (roseChart) roseChart.destroy();
  roseChart = new Chart($("rose"), {type: "radar", data: {labels: d.dirs, datasets: ds},
    options: {scales: {r: {beginAtZero: true}}, plugins: {legend: {position: "bottom"}}}});
}

function drawWeekly(rep) {
  const w = rep.weekly || [];
  const stepDate = rep.step ? String(rep.step.date).slice(0, 10) : null;
  if (weekChart) weekChart.destroy();
  if (!w.length) { $("weekNote").textContent = "비교할 주별 자료가 없습니다"; return; }
  const ma = w.map((_, i) => {
    const s = w.slice(Math.max(0, i - 3), i + 1).map(x => x.change);
    return s.reduce((a, b) => a + b, 0) / s.length;
  });
  const k = stepDate ? w.findIndex(x => x.week_start === stepDate) : -1;
  const lvl = w.map((_, i) => k < 0 ? null : (i < k ? rep.step.before : rep.step.after));
  weekChart = new Chart($("weekly"), {type: "line",
    data: {labels: w.map(x => x.week_start), datasets: [
      {label: "주별 변화", data: w.map(x => x.change), borderColor: "rgba(31,111,235,0.35)", tension: 0,
       pointRadius: w.map(x => x.week_start === stepDate ? 7 : 1.5),
       pointBackgroundColor: w.map(x => x.week_start === stepDate ? "#d00" : "rgba(31,111,235,0.6)")},
      {label: "4주 이동평균", data: ma, borderColor: "#e8590c", borderWidth: 2.5, pointRadius: 0, tension: 0.2},
      {label: "계단 전후 평균", data: lvl, borderColor: "#444", borderDash: [6, 4], borderWidth: 1.5, pointRadius: 0}]},
    options: {plugins: {legend: {position: "bottom"}}, scales: {y: {title: {display: true, text: "도(°)"}}}}});
  $("weekNote").textContent = rep.step
    ? `빨간 점 = 가장 뚜렷한 변화 시점(${stepDate}), 전 ${rep.step.before.toFixed(0)}° → 후 ${rep.step.after.toFixed(0)}°, 기준 지점: ${rep.refs.join(", ")}`
    : "";
}

async function load(refresh) {
  const stn = $("stn").value, year = $("year").value;
  $("status").textContent = refresh ? "보고서를 다시 만드는 중... (수십 초 걸릴 수 있음)" : "불러오는 중...";
  $("load").disabled = $("refresh").disabled = true;      // 계산이 겹치지 않게 끝날 때까지 버튼을 잠금
  try {
    const rep = refresh
      ? await getJSON(`/api/report/${stn}/${year}/refresh`, {method: "POST", headers: {"Content-Type": "application/json"}, body: "{}"})
      : await getJSON(`/api/report/${stn}/${year}`);
    $("summary").innerHTML = rep.summary.map(s => `<li>${esc(s)}</li>`).join("");
    table($("months"), rep.months, r => showRose(stn, year, r["월"]));
    table($("qc"), rep.qc);
    table($("maint"), rep.maintenance);
    drawWeekly(rep);
    const pick = rep.months.find(r => r["판정(보정)"] === "특이")
      || rep.months.find(r => r["판정(원)"] === "특이") || rep.months[rep.months.length - 1];
    if (pick) await showRose(stn, year, pick["월"]);
    $("status").textContent = "";
  } catch (e) {
    $("status").textContent = "오류: " + e.message;
  } finally {
    $("load").disabled = $("refresh").disabled = false;
  }
}

(async function init() {
  const st = await getJSON("/api/stations");
  $("stn").innerHTML = st.map(s => `<option value="${s.stn}">${esc(s.name)} (${s.stn})</option>`).join("");
  if (st.some(s => s.stn === 159)) $("stn").value = "159";
  $("year").value = new Date().getFullYear();
  $("load").onclick = () => load(false);
  $("refresh").onclick = () => load(true);
  load(false);
})();
