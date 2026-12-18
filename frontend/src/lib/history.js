// Investigation history, stored in this browser only (localStorage).
const KEY = "rootly.history.v1";
const MAX = 30;

export function loadHistory() {
  try {
    return JSON.parse(localStorage.getItem(KEY) || "[]");
  } catch {
    return [];
  }
}

function write(list) {
  try {
    localStorage.setItem(KEY, JSON.stringify(list));
  } catch {
    /* storage full or unavailable: ignore */
  }
  return list;
}

export function saveReport(report) {
  const entry = { id: String(Date.now()), createdAt: new Date().toISOString(), repository: report.repository, report };
  return write([entry, ...loadHistory()].slice(0, MAX));
}

export function removeReport(id) {
  return write(loadHistory().filter((e) => e.id !== id));
}

export function clearHistory() {
  return write([]);
}