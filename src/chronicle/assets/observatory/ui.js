"use strict";

const $ = (selector) => document.querySelector(selector);
const token = location.hash.slice(1);
history.replaceState(null, "", "/");
const pages = ["Overview", "Projects", "Agents", "Timeline", "Knowledge", "System"];
const icons = [
  "M3 3h7v7H3z M14 3h7v7h-7z M3 14h7v7H3z M14 14h7v7h-7z",
  "M2 5h8l2 3h10v12H2z M2 11h20",
  "M2 20v-2a5 5 0 0 1 5-5h3a5 5 0 0 1 5 5v2 M12 7a3.5 3.5 0 1 1-7 0 3.5 3.5 0 1 1 7 0 M16 4q6 3 0 6 M17 13q5 1 5 7",
  "M6 3v18 M3 6h6 M3 12h6 M3 18h6 M12 6h9 M12 12h6 M12 18h9",
  "M3 4h7l2 2 2-2h7v15h-7l-2 2-2-2H3z M12 6v15",
  "M3 12h4l3-9 4 18 3-9h4",
];
const ru = {
  Overview: "Обзор",
  "Newest receipts": "Сначала новые поступления",
  "Oldest receipts": "Сначала ранние поступления",
  "Any source": "Все источники",
  "From (UTC)": "С (UTC)",
  "Through (UTC)": "По (UTC)",
  "Clear filters": "Сбросить фильтры",
  "Start date must not follow end date.": "Начальная дата должна быть не позже конечной.",
  "Previous": "Назад",
  "Next": "Далее",
  "Continue scan": "Продолжить поиск",
  "No matches in this batch. Continue to search older or newer receipts.":
    "В этой части журнала совпадений нет. Продолжи поиск по следующим записям.",
  "Snapshot": "Снимок",
  "Projection limited to recent receipts. Open Timeline to search history.":
    "Сводка учитывает только последние поступления. Для поиска по истории открой хронологию.",
  "History unavailable or cursor expired. Refresh to restart.":
    "История недоступна или срок действия запроса истёк. Нажми «Обновить», чтобы начать заново.",
  "Retry": "Повторить",
  "Oldest pending age (min)": "Время ожидания в очереди, мин",
  "Timeline for session": "Хронология сессии",
  "Journal": "Журнал",
  "Project picker limited. Enter an exact project ID below.":
    "В списке показана часть проектов. Ниже можно указать точный код проекта.",
  "Apply project": "Выбрать проект",
  "Search covers displayed fields only. Detail values stop at 800 characters.":
    "Поиск учитывает только видимые поля. В каждом поле подробностей доступны первые 800 символов.",

  "Records reviewed": "Просмотрено записей",
  artifact_id: "Идентификатор артефакта",
  artifact_type: "Тип артефакта",
  source_event_ids: "Связанные события",
  decision_id: "Идентификатор решения",
  supersedes: "Заменяет",
  execution_status: "Статус выполнения",
  test_runner: "Инструмент проверки",
  exit_code: "Код завершения",
  revision: "Версия записи",
  agent: "Агент",
  task: "Задача",
  last_activity: "Последняя активность",
  summary: "Описание",
  "Receipt order": "Порядок поступления",
  "Sync needs attention": "Проверь синхронизацию",
  "Receipt time and event time can differ. Dates filter event time.":
    "Время поступления и события могут различаться. Даты относятся ко времени события.",
  Projects: "Проекты",
  Agents: "Агенты",
  Timeline: "Хронология",
  Knowledge: "Знания",
  System: "Система",
  "Dark theme": "Тёмная тема",
  "Light theme": "Светлая тема",
  Demo: "Демо",
  Local: "Локально",
  "All projects": "Все проекты",
  Refresh: "Обновить",
  Close: "Закрыть",
  Loading: "Загрузка…",
  "Open the private link printed by Chronicle.": "Открой личную ссылку из терминала Chronicle.",
  "Cannot read the journal. Check the process, file and permissions, then refresh.":
    "Журнал недоступен. Проверь процесс, файл и права доступа, затем обнови страницу.",
  "No matching records. Clear the filters or select another project.":
    "Записей нет. Сбрось фильтры или выбери другой проект.",
  "No activity yet. Start an agent and drain the spool with chronicle agent --once.":
    "Пока нет событий. Запусти агента и выполни chronicle agent --once.",
  "Search records or source IDs  /": "Найти запись или источник  /",
  "All types": "Все типы",
  "No grouping": "Без группировки",
  "By day": "По дням",
  "By agent": "По агентам",
  "Recent events": "Последние события",
  "Session activity": "Активность сессий",
  "View timeline": "Вся хронология",
  "All sessions": "Все сессии",
  "Recent sessions": "Недавние сессии",
  "Events per minute": "События в минуту",
  "Last hour": "За последний час",
  Events: "События",
  Machines: "Компьютеры",
  "Active sessions": "Активные сессии",
  "Awaiting delivery": "Ждут отправки",
  Retrying: "Повторные попытки",
  "Last sync": "Последняя связь",
  "Oldest pending receipt": "Первое поступление в очереди",
  "Last error": "Последняя ошибка",
  "Last publication": "Последняя публикация",
  "Publisher error": "Ошибка публикации",
  "Remote queue": "Удалённая очередь",
  Backup: "Резервная копия",
  "Not measured": "Нет данных",
  "Journal health": "Состояние журнала",
  Configured: "Настроено",
  Disabled: "Отключено",
  "Device-wide diagnostics": "Диагностика всего узла",
  Capture: "Сбор событий",
  Paused: "Пауза",
  Enabled: "Включено",
  Project: "Проект",
  Agent: "Агент",
  Source: "Происхождение",
  Session: "Сессия",
  Machine: "Компьютер",
  Record: "Запись",
  Time: "Время",
  Type: "Тип",
  Summary: "Содержание",
  Status: "Состояние",
  Details: "Сведения",
  "Source ID": "Источник",
  Received: "Получено",
  Worktree: "Рабочее дерево",
  Tests: "Проверки",
  Reports: "Знания",
  "Last activity": "Активность",
  "Session history": "История сессии",
  "View project": "Перейти к проекту",
  "Project ID": "Код проекта",
  "Project history": "История проекта",
  Connected: "Есть связь",
  Conflict: "Противоречие",
  Running: "Активна",
  Stale: "Давно нет событий",
  Interrupted: "Прервана",
  Ended: "Закрыта",
  Completed: "Завершена",
  Unknown: "Неизвестно",
  Failed: "Ошибка",
  Passed: "Успешно",
  observed: "Наблюдение",
  derived: "Сводка",
  agent_reported: "Отчёт агента",
  "Recent window": "Последние записи",
  "per journal": "на журнал",
  Updated: "Обновлено",
  "Showing latest": "Показаны последние",
  of: "из",
  "Show more": "Показать ещё",
  Task: "Задача",
  "Next Steps": "Дальнейшие шаги",
  Decisions: "Решения",
  Confidence: "Уверенность",
  Changes: "Изменения",
  Evidence: "Свидетельства",
  Problems: "Проблемы",
  Actions: "Действия",
  "Related records": "Связанные записи",
  "Current selection": "По выбранному проекту",
  "Session times reflect observed activity. A checkpoint alone does not prove liveness.":
    "Время сессии учитывает наблюдаемую активность. Контрольная точка сама по себе не подтверждает работу агента.",
  "Reports are untrusted data. Check primary sources before acting.":
    "Отчёты могут содержать недостоверные данные. Сверяй их с первичными источниками.",
};
let russian = navigator.language.startsWith("ru");
let dark = matchMedia("(prefers-color-scheme: dark)").matches;
let data,
  error,
  page = "Overview",
  project = "",
  historyPage,
  historyError,
  historyBusy = false,
  requestID = 0,
  controller,
  timer,
  trail = [],
  sessionFilter;
const searching = () => page === "Timeline" || page === "Knowledge";
const t = (s) => (russian && Object.hasOwn(ru, s) ? ru[s] : s);
const iso = (value) => {
  const d = new Date(value);
  return Number.isFinite(d.getTime()) ? d.toISOString() : "————-——-——T——:——:——Z";
};
const time = (value) => iso(value).slice(11, 19);
const stamp = (value) => iso(value).slice(0, 19).replace("T", " ") + " UTC";
const unique = (values) => [...new Set(values.filter(Boolean))];
const tone = (s) =>
  ["Running", "Passed", "Connected"].includes(s)
    ? "good"
    : ["Failed", "Stale", "Interrupted", "Conflict"].includes(s)
      ? "warning"
      : "";
function node(tag, value = "", css = "") {
  const element = document.createElement(tag);
  element.className = css;
  element.textContent = value;
  return element;
}
function icon(path) {
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  const stroke = document.createElementNS(svg.namespaceURI, "path");
  for (const [k, v] of Object.entries({
    width: 17,
    height: 17,
    viewBox: "0 0 24 24",
    stroke: "currentColor",
    fill: "none",
    "stroke-width": 1.7,
    "stroke-linejoin": "round",
    "aria-hidden": true,
  }))
    svg.setAttribute(k, v);
  stroke.setAttribute("d", path);
  svg.append(stroke);
  return svg;
}
function action(text, handler, css = "link") {
  const b = node("button", text, css);
  b.onclick = handler;
  return b;
}
function options(id, label, values) {
  const select = $(id);
  const old = select.value;
  select.setAttribute("aria-label", t(label));
  select.replaceChildren(...values.map(([value, name]) => new Option(name, value)));
  if (values.some(([v]) => v === old)) select.value = old;
}
function go(next, pid = project, query = "", session = null) {
  if ($("#heading").closest("dialog").open) $("dialog").close();
  page = next;
  project = pid;
  cancelHistory();
  sessionFilter = session;
  $("#query").value = query;
  $("#kind").value = $("#group").value = $("#source").value = "";
  $("#order").value = "desc";
  $("#start").value = $("#end").value = "";
  historyPage = historyError = null;
  trail = [];
  if (searching() && data) loadHistory();
  else render();
  $("h1").focus();
  window.scrollTo(0, 0);
}
function row(parent, cells, onClick, css = "") {
  const item = onClick ? action("", onClick, "row " + css) : node("div", "", "row head " + css);
  for (const field of cells) {
    const cell = field instanceof Node ? field : node("span", field || "—");
    cell.title = cell.textContent;
    item.append(cell);
  }
  parent.append(item);
}
const names = new Map();
const projectName = (id) => names.get(id) || id;
const heading = (text, button) => {
  const div = node("div", "", "section");
  div.append(node("h2", t(text)));
  if (button) div.append(button);
  $("#content").append(div);
};
function list(items) {
  const dl = node("dl");
  for (const [key, value] of items) {
    if (value == null || value === "") continue;
    dl.append(node("dt", t(key)), node("dd", value));
  }
  return dl;
}
function show(title, rows, links = []) {
  $("#heading").textContent = title;
  $("#detail").replaceChildren(list(rows), ...links);
  if (!$("dialog").open) $("dialog").showModal();
  $("dialog").scrollTop = 0;
  $("#close").focus();
}
function inspect(e) {
  const related = (historyPage?.events || data.events).filter(
    (other) =>
      other.project === e.project &&
      other !== e &&
      (other.id === e.details.supersedes ||
        other.details.supersedes === e.id ||
        [other, e].some((item, i) => {
          try {
            return JSON.parse(item.details.source_event_ids || "[]").includes(i ? other.id : e.id);
          } catch {
            return false;
          }
        })),
  );
  const links = [action(t("Project history"), () => go("Timeline", e.project))];
  if (related.length)
    links.push(node("h3", t("Related records")), ...related.map((r) => action(r.id, () => inspect(r))));
  show(
    e.kind,
    [
      ["Summary", e.title],
      ["Status", e.conflict ? t("Conflict") : t(e.status)],
      ["Source", t(e.source)],
      ["Source ID", e.id],
      ["Journal", e.ledger],
      ["Time", stamp(e.at)],
      ["Received", stamp(e.received)],
      ["Project ID", e.project],
      ["Agent", e.agent],
      ["Machine", e.computer],
      ["Session", e.session],
      ["Worktree", e.worktree],
      ...Object.entries(e.details),
    ],
    links,
  );
}
function eventsTable(events) {
  const group = $("#group").value;
  const buckets = new Map();
  for (const e of events) {
    const key = group === "day" ? iso(e.at).slice(0, 10) : group === "agent" ? e.agent || "—" : "";
    if (!buckets.has(key)) buckets.set(key, []);
    buckets.get(key).push(e);
  }
  for (const [label, items] of buckets) {
    if (label) $("#content").append(node("h3", label));
    const columns = ["UTC", "Project", "Agent", "Type"];
    if (searching()) columns.push("Source");
    row($("#content"), [...columns, "Summary"].map(t), null, searching() ? "history" : "");
    for (const e of items) {
      const status = e.conflict ? "Conflict" : e.status;
      const title = [t(status), e.title].filter(Boolean).join(" · ");
      row(
        $("#content"),
        [
          node("time", searching() ? stamp(e.at).slice(0, 19) : time(e.at)),
          projectName(e.project),
          e.agent,
          node("span", e.kind, "mono"),
          ...(searching() ? [t(e.source)] : []),
          node("span", title || (searching() ? e.id : t(e.source)), tone(status)),
        ],
        () => inspect(e),
        searching() ? "history" : "",
      );
    }
  }
}
function sessionsTable(sessions, events) {
  row($("#content"), ["Agent", "Machine", "Project", "Status", "Last activity"].map(t), null, "sessions");
  for (const s of sessions) {
    const history = events.filter(
      (e) =>
        e.project === s.project &&
        e.session === s.session &&
        e.agent === s.agent &&
        e.computer === s.computer,
    );
    row(
      $("#content"),
      [
        node("b", s.agent),
        s.computer,
        projectName(s.project),
        node("span", t(s.status), tone(s.status)),
        node("time", stamp(s.at).slice(5)),
      ],
      () => {
        show(
          s.agent,
          [
            ["Status", t(s.status)],
            ["Session", s.session],
            ["Machine", s.computer],
            ["Project ID", s.project],
            ["Worktree", s.worktree],
            ["Source", t(s.source)],
            [
              "Task",
              history.find((e) => e.details.Task)?.details.Task ||
                history.find((e) => e.details.task)?.details.task,
            ],
            ["Last activity", stamp(s.at)],
          ],
          [
            action(t("Timeline for session"), () => go("Timeline", s.project, "", s)),
            node("h3", t("Session history")),
            ...history.map((e) => action(time(e.at) + "  " + e.kind + "  " + e.title, () => inspect(e))),
          ],
        );
      },
      "sessions",
    );
  }
}
function chart(events) {
  const end = Date.parse(data.at);
  const counts = Array(60).fill(0);
  for (const e of events) {
    const index = 59 - Math.floor((end - Date.parse(e.at)) / 60000);
    if (index >= 0 && index < 60) counts[index]++;
  }
  const total = counts.reduce((a, b) => a + b);
  heading("Events per minute", node("span", t("Last hour") + " · " + total, "muted"));
  const svg = icon("");
  svg.setAttribute("class", "chart");
  svg.setAttribute("viewBox", "0 0 600 50");
  svg.setAttribute("preserveAspectRatio", "none");
  svg.removeAttribute("aria-hidden");
  svg.setAttribute("role", "img");
  svg.setAttribute("aria-label", t("Events per minute") + " · " + counts.join(", "));
  const max = Math.max(1, ...counts);
  counts.forEach((value, i) => {
    const rect = document.createElementNS(svg.namespaceURI, "rect");
    const height = (48 * value) / max;
    for (const [k, v] of Object.entries({
      width: 6,
      x: i * 10 + 2,
      y: 50 - height,
      height,
      fill: "currentColor",
      stroke: "none",
    }))
      rect.setAttribute(k, v);
    const title = document.createElementNS(svg.namespaceURI, "title");
    title.textContent = time(end - (60 - i) * 60000) + " UTC · " + value;
    rect.append(title);
    svg.append(rect);
  });
  const axis = node("div", "", "axis muted");
  for (const minutes of [60, 45, 30, 15, 0])
    axis.append(node("span", time(end - minutes * 60000).slice(0, 5)));
  $("#content").append(svg, axis);
}
function systemPanel(s) {
  const unknown = t("Not measured");
  const config = (b) => (b == null ? unknown : t(b ? "Configured" : "Disabled"));
  const last = (m) =>
    m
      ? [
          m.code,
          m.status === "connected" ? t("Connected") : m.status === "failed" ? t("Failed") : "",
          m.status_code,
          m.at && stamp(typeof m.at === "number" ? m.at * 1000 : m.at),
        ]
          .filter(Boolean)
          .join(" · ")
      : unknown;
  heading("Journal health");
  $("#content").append(
    list([
      ["Capture", s.paused == null ? unknown : t(s.paused ? "Paused" : "Enabled")],
      ["Collector", config(s.collector)],
      ["Awaiting delivery", s.pending ?? unknown],
      ["Retrying", s.retries ?? unknown],
      ["Oldest pending receipt", s.oldest && stamp(s.oldest)],
      ["Oldest pending age (min)", s.oldest && (Date.parse(data.at) >= Date.parse(s.oldest)
        ? Math.floor((Date.parse(data.at) - Date.parse(s.oldest)) / 60000) : unknown)],
      ["Last sync", last(s.connection)],
      ["Last error", last(s.last_error)],
      ["Notion", config(s.notion)],
      ["Last publication", last(s["notion:last_publish"])],
      ["Publisher error", last(s.publisher_error)],
      ["Remote queue", unknown],
      ["Backup", unknown],
    ]),
  );
}
function body(events, sessions) {
  const out = $("#content");
  const projects = unique(events.map((e) => e.project));
  const recent = sessions.filter((s) => s.status === "Running");
  if (page === "System") return systemPanel(data.system);
  if (searching() && !events.length && historyPage.next) {
    out.append(node("p", t("No matches in this batch. Continue to search older or newer receipts."), "empty"));
    return;
  }
  if (!events.length || (page === "Agents" && !sessions.length)) {
    out.append(
      node(
        "div",
        t(
          !data.events.length && !data.scope && !searching()
            ? "No activity yet. Start an agent and drain the spool with chronicle agent --once."
            : "No matching records. Clear the filters or select another project.",
        ),
        "empty",
      ),
    );
    return;
  }
  if (page === "Overview") {
    const stats = node("div", "", "stats");
    for (const [label, value] of [
      ["Active sessions", recent.length],
      ["Machines", unique(events.map((e) => e.computer)).length],
      ["Projects", projects.length],
      ["Events", events.length],
    ]) {
      const item = node("div");
      item.append(node("span", t(label), "muted"), node("strong", value));
      stats.append(item);
    }
    out.append(stats);
    if (data.system.retries || data.system.connection?.status === "failed" || data.system.last_error) {
      const summary = [
        data.system.retries && t("Retrying") + " · " + data.system.retries,
        data.system.connection?.status === "failed" && "Collector · " + t("Failed"),
        data.system.last_error?.code,
      ]
        .filter(Boolean)
        .join("  /  ");
      out.append(action(summary + "  →", () => go("System"), "link warning"));
    }
    chart(events);
    if (sessions.length) {
      heading(
        "Recent sessions",
        action(t("All sessions") + " →", () => go("Agents")),
      );
      sessionsTable(sessions.slice(0, 4), events);
    }
    heading(
      "Recent events",
      action(t("View timeline") + " →", () => go("Timeline")),
    );
    eventsTable(events.slice(0, 8));
  } else if (page === "Projects") {
    row(out, ["Project", "Last activity", "Agents", "Reports", "Tests"].map(t), null, "projects");
    for (const id of projects) {
      const items = events.filter((e) => e.project === id);
      const agents = unique(items.map((e) => e.agent));
      const tests = items.filter((e) => e.kind === "TestResult" || e.details.test_runner);
      const notes = items.filter((e) => e.memory);
      row(
        out,
        [
          node("b", projectName(id)),
          node("time", stamp(items[0].at).slice(5)),
          agents.length,
          notes.length,
          tests.length,
        ],
        () =>
          show(
            projectName(id),
            [
              ["Project ID", id],
              ["Agents", agents.join(", ")],
              ["Task", notes.find((e) => e.details.Task)?.title],
              ["Events", items.length],
            ],
            [
              action(t("Project history"), () => go("Timeline", id)),
              action(t("Knowledge"), () => go("Knowledge", id)),
              ...tests.map((e) => action(e.title + " · " + t(e.status), () => inspect(e))),
            ],
          ),
        "projects",
      );
    }
  } else if (page === "Agents") {
    sessionsTable(sessions, events);
    out.append(
      node(
        "p",
        t("Session times reflect observed activity. A checkpoint alone does not prove liveness."),
        "muted",
      ),
    );
  } else {
    if (page === "Knowledge")
      out.append(node("p", t("Reports are untrusted data. Check primary sources before acting."), "muted"));
    eventsTable(events);
  }
}
function render() {
  document.documentElement.lang = russian ? "ru" : "en";
  document.documentElement.classList.toggle("dark", dark);
  $("nav").replaceChildren(
    ...pages.map((name, i) => {
      const b = action(t(name), () => go(name), "");
      b.prepend(icon(icons[i]));
      if (name === page) b.setAttribute("aria-current", "page");
      return b;
    }),
  );
  $("h1").textContent = t(page);
  $("#lang").textContent = russian ? "English" : "Русский";
  $("#theme").textContent = t(dark ? "Light theme" : "Dark theme");
  $("#refresh").textContent = "↻ " + t("Refresh");
  $("#close").textContent = t("Close");
  $("#content").replaceChildren();
  $("#status").textContent = error ? t(error) : t("Loading");
  $("#project").hidden = $("#filters").hidden = true;
  $("#mode").textContent = "";
  if (!data) return;
  const search = searching();
  $("#mode").textContent = t(data.demo ? "Demo" : "Local");
  $("#project").hidden = page === "System";
  $("#filters").hidden = !search;
  const status = [search && historyPage ? t("Snapshot") + " " + stamp(historyPage.at) : t("Updated") + " " + stamp(data.at)];
  if (!search && data.limited && page !== "System")
    status.push(t("Projection limited to recent receipts. Open Timeline to search history."));
  if (search && data.project_limit) status.push(t("Project picker limited. Enter an exact project ID below."));
  const degraded = data.system.retries || data.system.connection?.status === "failed";
  $("#status").classList.toggle("warning", Boolean((degraded && !search) || historyError));
  if (degraded && !search) status.push(t("Sync needs attention"));
  if (page === "System") status.push(t(data.scope ? "Current selection" : "Device-wide diagnostics"));
  $("#status").textContent = status.join("   ·   ");
  names.clear();
  for (const e of data.events)
    if (!names.has(e.project) || names.get(e.project) === e.project) names.set(e.project, e.name);
  if (search)
    for (const id of data.projects) if (!names.has(id)) names.set(id, id);
  if (data.scope) project = data.scope;
  if (project && !names.has(project)) names.set(project, project);
  options("#project", "Project", [
    ["", t("All projects")],
    ...[...names].map(([id, name]) => [id, name === id ? id : name + " · " + id]),
  ]);
  $("#project").value = project;
  $("#project").disabled = Boolean(data.scope);
  let events = data.events.filter(
    (e) => (!project || e.project === project) && (page !== "Knowledge" || e.memory),
  );
  const sessions = data.sessions
    .filter((s) => !project || s.project === project)
    .sort((a, b) => Date.parse(b.at) - Date.parse(a.at));
  if (search) {
    $("#query").placeholder = t("Search records or source IDs  /");
    $("#query").setAttribute("aria-label", $("#query").placeholder);
    options("#kind", "Type", [
      ["", t("All types")],
      ...data.kinds.map((k) => [k, k]),
    ]);
    options("#group", "No grouping", [
      ["", t("No grouping")],
      ["day", t("By day")],
      ["agent", t("By agent")],
    ]);
    options("#source", "Source", [
      ["", t("Any source")],
      ...["observed", "agent_reported", "derived"].map((k) => [k, t(k)]),
    ]);
    options("#order", "Receipt order", [
      ["desc", t("Newest receipts")],
      ["asc", t("Oldest receipts")],
    ]);
    $("#exact").hidden = !data.project_limit || Boolean(data.scope);
    $("#exact-label").textContent = t("Project ID");
    $("#apply-project").textContent = t("Apply project");
    $("#from-label").textContent = t("From (UTC)");
    $("#to-label").textContent = t("Through (UTC)");
    $("#clear").textContent = t("Clear filters");
    $("#content").setAttribute("aria-busy", String(historyBusy));
    if (sessionFilter) $("#content").append(node("p", t("Session") + " · " + sessionFilter.session));
    if (historyError) {
      $("#status").textContent = t(historyError);
      $("#content").append(action(t("Retry"), () => loadHistory()));
      return;
    }
    if (historyBusy || !historyPage) {
      $("#status").textContent = t("Loading");
      return;
    }
    const hint = $("#query").value
      ? "Search covers displayed fields only. Detail values stop at 800 characters."
      : "Receipt time and event time can differ. Dates filter event time.";
    $("#content").append(node("p", t(hint), "muted"));
    events = historyPage.events;
  }
  body(events, sessions);
  if (search) {
    const pager = node("div", "", "pager");
    pager.append(node("span", t("Records reviewed") + " · " + historyPage.scanned + " / " + t("Events") + " · " + events.length));
    if (trail.length)
      pager.append(action(t("Previous"), () => loadHistory(trail[trail.length - 1], -1), ""));
    if (historyPage.next)
      pager.append(action(t(events.length ? "Next" : "Continue scan"), () => loadHistory(historyPage.next, 1), ""));
    $("#content").append(pager);
  }
}
function cancelHistory() {
  requestID++;
  clearTimeout(timer);
  controller?.abort();
  historyBusy = false;
  $("#content").setAttribute("aria-busy", "false");
}
async function loadHistory(cursor = "", move = 0) {
  cancelHistory();
  const id = requestID;
  controller = new AbortController();
  const params = {
    project: data.scope || project,
    view: page === "Knowledge" ? "memory" : "all",
    order: $("#order").value || "desc",
    query: $("#query").value,
    kind: $("#kind").value,
    source: $("#source").value,
    start: $("#start").value,
    end: $("#end").value,
    cursor,
  };
  if (sessionFilter)
    Object.assign(params, {
      session: sessionFilter.session,
      computer: sessionFilter.computer || "",
      ledger: sessionFilter.computer === null ? "fip_records" : "events",
      agent: sessionFilter.agent || "",
    });
  if (params.end && params.start > params.end) {
    historyError = "Start date must not follow end date.";
    return render();
  }
  historyBusy = true;
  historyError = null;
  render();
  try {
    let result, first;
    let reviewed = 0;
    for (let i = 0; i < 8; i++) {
      const res = await fetch("/history", {
        method: "POST",
        body: JSON.stringify(params),
        headers: { Authorization: "Bearer " + token, "Content-Type": "application/json" },
        credentials: "omit",
        redirect: "error",
        cache: "no-store",
        signal: controller.signal,
      });
      if (!res.ok) throw new Error();
      result = await res.json();
      if (id !== requestID) return;
      if (!first) first = result.cursor;
      reviewed += result.scanned;
      if (result.events.length || !result.next) break;
      $("#status").textContent = t("Loading") + " · " + t("Records reviewed") + " · " + reviewed;
      params.cursor = result.next;
    }
    result.scanned = reviewed;
    result.cursor = first;
    if (move === 1) {
      trail.push(historyPage.cursor);
      if (trail.length > 12) trail.shift();
    } else if (move === -1) trail.pop();
    else trail = [];
    historyPage = result;
    const conflicts = new Set(data.events.filter(e => e.conflict).map(e => e.id));
    for (const e of result.events)
      if (e.ledger === "events" && conflicts.has(e.id)) e.conflict = true;
  } catch {
    if (id !== requestID) return;
    historyError = "History unavailable or cursor expired. Refresh to restart.";
  }
  historyBusy = false;
  render();
  if (move) {
    $("h1").focus();
    window.scrollTo(0, 0);
  }
}
async function refresh() {
  cancelHistory();
  $("dialog").close();
  historyPage = historyError = null;
  data = error = null;
  render();
  if (!token) {
    error = "Open the private link printed by Chronicle.";
    return render();
  }
  $("#refresh").disabled = true;
  try {
    const res = await fetch("/snapshot", {
      headers: { Authorization: "Bearer " + token },
      credentials: "omit",
      redirect: "error",
      cache: "no-store",
    });
    if (!res.ok) throw new Error();
    data = await res.json();
    error = null;
    if (searching()) await loadHistory();
    else render();
  } catch {
    data = null;
    error = "Cannot read the journal. Check the process, file and permissions, then refresh.";
    render();
  } finally {
    $("#refresh").disabled = false;
  }
}
$("#lang").onclick = () => {
  russian = !russian;
  render();
};
$("#theme").onclick = () => {
  dark = !dark;
  render();
};
$("#refresh").onclick = refresh;
$("#close").onclick = () => $("dialog").close();
$("#project").onchange = (e) => go(page, e.target.value);
$("#clear").onclick = () => go(page);
$("#apply-project").onclick = () => {
  const pid = $("#pid").value.trim();
  $("#pid").value = "";
  go(page, pid);
};
$("#pid").onkeydown = (event) => {
  if (event.key === "Enter") $("#apply-project").click();
};
$("#group").onchange = render;
for (const id of ["#kind", "#source", "#start", "#end", "#order"])
  $(id).onchange = () => loadHistory();
$("#query").oninput = () => {
  cancelHistory();
  historyBusy = true;
  historyError = null;
  render();
  timer = setTimeout(() => loadHistory(), 180);
};
document.addEventListener("keydown", (e) => {
  if (
    data && e.key === "/" &&
    !e.metaKey &&
    !e.altKey &&
    !e.ctrlKey &&
    !$("dialog").open &&
    !["INPUT", "SELECT"].includes(e.target.tagName)
  ) {
    e.preventDefault();
    if ($("#filters").hidden) go("Timeline");
    $("#query").focus();
  }
});
render();
refresh();
