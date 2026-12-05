// Fetches the (sample) analysis result and renders each section.
// All values are inserted with textContent to avoid HTML injection.

const UNCERTAIN_LABEL = "확인 필요";

function el(tag, text, className) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (className) node.className = className;
  return node;
}

function valueOrCheck(value) {
  return value ? value : UNCERTAIN_LABEL;
}

function renderSchedule(medicines) {
  const body = document.getElementById("schedule-body");
  body.replaceChildren();
  medicines.forEach((m) => {
    const row = el("tr", undefined, m.uncertain ? "uncertain" : "");
    row.append(
      el("td", valueOrCheck(m.name)),
      el("td", valueOrCheck(m.dose)),
      el("td", m.times.length ? m.times.join(", ") : UNCERTAIN_LABEL),
      el("td", valueOrCheck(m.days)),
      el("td", m.uncertain ? UNCERTAIN_LABEL : "확인됨")
    );
    body.append(row);
  });
}

function renderExplain(medicines) {
  const list = document.getElementById("explain-list");
  list.replaceChildren();
  medicines.forEach((m) => {
    const item = el("div", undefined, "explain-item" + (m.uncertain ? " uncertain" : ""));
    const title = el("h3", m.name || UNCERTAIN_LABEL);
    if (m.uncertain) title.append(" ", el("span", UNCERTAIN_LABEL, "badge"));
    item.append(title);
    if (m.dose) item.append(el("p", `한 번에 ${m.dose} 드세요.`));
    if (m.times.length) item.append(el("p", `${m.times.join(", ")}에 드세요.`));
    if (m.days) item.append(el("p", `${m.days} 동안 드세요.`));
    if (m.how_to) item.append(el("p", m.how_to));
    if (m.note) item.append(el("p", `메모: ${m.note}`));
    item.append(el("p", `원문: "${m.source_text}"`, "source"));
    list.append(item);
  });
}

function renderChecklist(medicines) {
  const list = document.getElementById("checklist-list");
  list.replaceChildren();
  medicines.forEach((m, i) => {
    m.times.forEach((time, j) => {
      const id = `check-${i}-${j}`;
      const li = el("li");
      const label = el("label");
      label.htmlFor = id;
      const box = el("input");
      box.type = "checkbox";
      box.id = id;
      const text = `${time} - ${m.name || UNCERTAIN_LABEL}` + (m.uncertain ? ` (${UNCERTAIN_LABEL})` : "");
      label.append(box, text);
      li.append(label);
      list.append(li);
    });
  });
}

function showSections(visible) {
  ["schedule-section", "explain-section", "checklist-section"].forEach((id) => {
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
    [document.getElementById("analyze-button"), "분석하기"],
    [document.getElementById("photo-button"), "사진으로 분석하기"],
  ];
  buttons.forEach(([button, label]) => {
    button.disabled = busy;
    button.textContent = busy ? "분석 중..." : label;
  });
}

function showResult(data, fromPhoto) {
  renderSchedule(data.medicines);
  renderExplain(data.medicines);
  renderChecklist(data.medicines);
  showSections(true);
  const uncertainCount = data.medicines.filter((m) => m.uncertain).length;
  let message = uncertainCount
    ? `정리했습니다. "${UNCERTAIN_LABEL}" 항목이 ${uncertainCount}개 있습니다.`
    : "정리했습니다.";
  if (fromPhoto) {
    message += " 사진에서 읽은 글자를 위 칸에 넣었습니다. 약 봉지와 다르면 고친 뒤 [분석하기]를 누르세요.";
  }
  setStatus(message, "done");
}

// Sends a request built by makeRequest() and shows the result or an error.
async function runAnalysis(makeRequest, fromPhoto) {
  setBusy(true);
  showSections(false);
  setStatus("분석 중입니다. 잠시만 기다려 주세요.", "loading");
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
    setStatus("오류: 약 봉지에 적힌 글자를 먼저 입력해 주세요.", "error");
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

document.getElementById("analyze-button").addEventListener("click", analyzeText);
document.getElementById("photo-button").addEventListener("click", analyzePhoto);
