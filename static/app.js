// Sends text or a photo to the server and renders the result sections.
// All values are inserted with textContent to avoid HTML injection.

const UNCERTAIN_LABEL = "확인 필요";
const RESULT_SECTIONS = ["schedule-section", "explain-section", "checklist-section"];

function el(tag, text, className) {
  const node = document.createElement(tag);
  if (text !== undefined && text !== null) node.textContent = text;
  if (className) node.className = className;
  return node;
}

function uncertainBadge() {
  return el("span", `⚠ ${UNCERTAIN_LABEL}`, "badge");
}

function medLabel(m) {
  return m.name || UNCERTAIN_LABEL;
}

// ---------- Time labels ----------

// When one medicine lists the same time text more than once (e.g. "식후 30분" x3),
// number them ("1회차 식후 30분", ...) so they can be told apart.
// No meal names are added; distinct texts are shown unchanged.
function timeLabels(m) {
  const total = {};
  m.times.forEach((t) => { total[t] = (total[t] || 0) + 1; });
  const seen = {};
  return m.times.map((t) => {
    if (total[t] < 2) return t;
    seen[t] = (seen[t] || 0) + 1;
    return `${seen[t]}회차 ${t}`;
  });
}

// ---------- Schedule: group medicines by time ----------

function groupByTime(medicines) {
  const groups = new Map();
  const noTime = [];
  medicines.forEach((m) => {
    if (!m.times.length) {
      noTime.push(m);
      return;
    }
    timeLabels(m).forEach((t) => {
      if (!groups.has(t)) groups.set(t, []);
      groups.get(t).push(m);
    });
  });
  return { groups, noTime };
}

function scheduleItem(m) {
  const li = el("li", undefined, m.uncertain ? "uncertain" : "");
  li.append(el("span", medLabel(m), "med-name"));
  li.append(" · ", m.dose ? m.dose : `한 번에 먹는 양 ${UNCERTAIN_LABEL}`);
  if (m.uncertain) li.append(uncertainBadge());
  return li;
}

function timeCard(title, meds) {
  const card = el("div", undefined, "time-card");
  card.append(el("h3", title));
  const ul = el("ul");
  meds.forEach((m) => ul.append(scheduleItem(m)));
  card.append(ul);
  return card;
}

function renderSchedule(medicines) {
  const list = document.getElementById("schedule-list");
  list.replaceChildren();
  const { groups, noTime } = groupByTime(medicines);
  groups.forEach((meds, time) => list.append(timeCard(time, meds)));
  if (noTime.length) list.append(timeCard(`먹는 때 ${UNCERTAIN_LABEL}`, noTime));

  medicines.forEach((m) => {
    const days = m.days ? `${m.days} 동안` : `먹는 기간 ${UNCERTAIN_LABEL}`;
    list.append(el("p", `${medLabel(m)}: ${days}`, "days-line"));
  });
}

// ---------- Explain: one card per medicine ----------

function renderExplain(medicines) {
  const list = document.getElementById("explain-list");
  list.replaceChildren();
  medicines.forEach((m) => {
    const item = el("div", undefined, "explain-item" + (m.uncertain ? " uncertain" : ""));
    const title = el("h3", medLabel(m));
    if (m.uncertain) title.append(uncertainBadge());
    item.append(title);
    item.append(el("p", m.dose ? `한 번에 ${m.dose} 드세요.` : `한 번에 먹는 양: ${UNCERTAIN_LABEL}`));
    item.append(el("p", m.times.length ? `${timeLabels(m).join(", ")}에 드세요.` : `먹는 때: ${UNCERTAIN_LABEL}`));
    item.append(el("p", m.days ? `${m.days} 동안 드세요.` : `먹는 기간: ${UNCERTAIN_LABEL}`));
    if (m.how_to) item.append(el("p", m.how_to));
    if (m.note) item.append(el("p", `메모: ${m.note}`));
    item.append(el("p", `약 봉지 원문: "${m.source_text}"`, "source"));
    list.append(item);
  });
}

// ---------- Checklist: one box per time per medicine ----------

function updateProgress() {
  const boxes = document.querySelectorAll("#checklist-list input[type=checkbox]");
  const done = [...boxes].filter((b) => b.checked).length;
  document.getElementById("checklist-progress").textContent =
    done === boxes.length && boxes.length
      ? `모두 드셨습니다. (${done}개 중 ${done}개)`
      : `${boxes.length}개 중 ${done}개 드셨습니다.`;
}

function checklistItem(id, text) {
  const li = el("li");
  const label = el("label");
  label.htmlFor = id;
  const box = el("input");
  box.type = "checkbox";
  box.id = id;
  const status = el("span", "아직", "done-text");
  box.addEventListener("change", () => {
    label.classList.toggle("checked", box.checked);
    status.textContent = box.checked ? "먹었음" : "아직";
    updateProgress();
  });
  label.append(box, el("span", text, "item-text"), status);
  li.append(label);
  return li;
}

function renderChecklist(medicines) {
  const list = document.getElementById("checklist-list");
  list.replaceChildren();
  medicines.forEach((m, i) => {
    const suffix = m.uncertain ? ` (${UNCERTAIN_LABEL})` : "";
    const times = m.times.length ? timeLabels(m) : [`먹는 때 ${UNCERTAIN_LABEL}`];
    times.forEach((time, j) => {
      list.append(checklistItem(`check-${i}-${j}`, `${time} - ${medLabel(m)}${suffix}`));
    });
  });
  updateProgress();
}

// ---------- Status and requests ----------

function showSections(visible) {
  RESULT_SECTIONS.forEach((id) => {
    document.getElementById(id).hidden = !visible;
  });
}

function setStatus(text, kind) {
  const status = document.getElementById("status-message");
  status.textContent = text;
  status.className = kind || "";
}

function setBusy(busy) {
  const buttons = [
    [document.getElementById("analyze-button"), "글자로 정리하기"],
    [document.getElementById("photo-button"), "사진으로 정리하기"],
  ];
  buttons.forEach(([button, label]) => {
    button.disabled = busy;
    button.textContent = busy ? "정리하는 중..." : label;
  });
}

function showResult(data, fromPhoto) {
  renderSchedule(data.medicines);
  renderExplain(data.medicines);
  renderChecklist(data.medicines);
  showSections(true);
  const uncertainCount = data.medicines.filter((m) => m.uncertain).length;
  let message = `약 ${data.medicines.length}개를 정리했습니다.`;
  if (uncertainCount) message += ` "${UNCERTAIN_LABEL}" 표시가 ${uncertainCount}개 있습니다. 약사·의사에게 물어보세요.`;
  if (fromPhoto) message += " 사진에서 읽은 글자를 '방법 2' 칸에 넣었습니다. 약 봉지와 다르면 고친 뒤 [글자로 정리하기]를 누르세요.";
  setStatus(message, "done");
  document.getElementById("schedule-section").scrollIntoView({ behavior: "smooth" });
}

// Sends a request built by makeRequest() and shows the result or an error.
async function runAnalysis(makeRequest, fromPhoto) {
  setBusy(true);
  showSections(false);
  setStatus("정리하는 중입니다. 잠시만 기다려 주세요. (최대 1분)", "loading");
  try {
    const res = await makeRequest();
    const data = await res.json();
    if (fromPhoto && data.transcript) {
      document.getElementById("input-text").value = data.transcript;
    }
    if (!res.ok || data.unreadable) {
      setStatus("오류: " + (data.message || "글자를 읽지 못했습니다. 다시 시도해 주세요."), "error");
      return;
    }
    showResult(data, fromPhoto);
  } catch (err) {
    setStatus("오류: 연결에 문제가 있습니다. 잠시 후 다시 시도해 주세요.", "error");
  } finally {
    setBusy(false);
  }
}

function analyzeText() {
  const text = document.getElementById("input-text").value.trim();
  if (!text) {
    showSections(false);
    setStatus("오류: 약 봉지에 적힌 글자를 먼저 적어 주세요.", "error");
    return;
  }
  runAnalysis(() => fetch("/api/analyze", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ text }),
  }), false);
}

function analyzePhoto() {
  const file = document.getElementById("photo-file").files[0];
  if (!file) {
    showSections(false);
    setStatus("오류: 약 봉지 사진을 먼저 골라 주세요.", "error");
    return;
  }
  const form = new FormData();
  form.append("image", file);
  runAnalysis(() => fetch("/api/analyze-image", { method: "POST", body: form }), true);
}

// Local preview only: the photo is shown in this browser, not uploaded until the button is pressed.
let previewUrl = null;
function onPhotoChosen() {
  const file = document.getElementById("photo-file").files[0];
  const img = document.getElementById("photo-preview");
  if (previewUrl) URL.revokeObjectURL(previewUrl);
  previewUrl = null;
  if (!file) {
    img.hidden = true;
    document.getElementById("photo-name").textContent = "아직 고른 사진이 없습니다.";
    return;
  }
  previewUrl = URL.createObjectURL(file);
  img.src = previewUrl;
  img.hidden = false;
  document.getElementById("photo-name").textContent = `고른 사진: ${file.name}`;
}

document.getElementById("analyze-button").addEventListener("click", analyzeText);
document.getElementById("photo-button").addEventListener("click", analyzePhoto);
document.getElementById("photo-file").addEventListener("change", onPhotoChosen);
document.getElementById("print-button").addEventListener("click", () => window.print());
