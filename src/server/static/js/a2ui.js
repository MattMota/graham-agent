import { performanceChart } from "./chart.js";
import { dataTable } from "./views.js";
import { tickerPanel } from "./tickers.js";

/* ─────────────────────────── Superfície A2UI ────────────────────────────── */

// Só o catálogo do Graham. Texto vira textContent; o gráfico reusa chart.js.

const CATALOG = "graham://a2ui/v1";

function pointer(data, path) {
  if (typeof path !== "string" || !path.startsWith("/")) return undefined;
  let current = data;
  for (const raw of path.slice(1).split("/")) {
    if (current == null || typeof current !== "object") return undefined;
    current = current[raw.replaceAll("~1", "/").replaceAll("~0", "~")];
  }
  return current;
}

function resolve(value, data) {
  if (value && typeof value === "object" && !Array.isArray(value) && typeof value["@path"] === "string") {
    return pointer(data, value["@path"]);
  }
  return value;
}

function renderText(component, data) {
  const text = resolve(component.text, data);
  if (typeof text !== "string") return null;
  const el = document.createElement("p");
  el.className = component.variant === "caption" ? "tool-view-caption" : "a2ui-text";
  el.textContent = text;
  return el;
}

function renderChart(component, data) {
  const series = resolve(component.data, data);
  if (!Array.isArray(series) || !series.length) return null;
  return performanceChart(series);
}

function renderTable(component, data) {
  const columns = resolve(component.columns, data);
  const rows = resolve(component.rows, data);
  if (!Array.isArray(columns) || !Array.isArray(rows)) return null;
  const caption = resolve(component.caption, data);
  return dataTable(typeof caption === "string" ? caption : "", columns, rows);
}

function renderTickers(template, items) {
  if (template?.component !== "TickerCard" || !Array.isArray(items) || !items.length) return null;
  return tickerPanel(items);
}

function renderColumn(component, components, data) {
  const children = component.children;
  if (children && !Array.isArray(children) && children.componentId) {
    return renderTickers(components.get(children.componentId), pointer(data, children.path));
  }
  if (!Array.isArray(children)) return null;
  const el = document.createElement("div");
  el.className = "a2ui-column";
  for (const id of children) {
    const child = components.get(id);
    const drawn = child && renderComponent(child, components, data);
    if (drawn) el.append(drawn);
  }
  return el;
}

function renderComponent(component, components, data) {
  switch (component.component) {
    case "Column":
      return renderColumn(component, components, data);
    case "Text":
      return renderText(component, data);
    case "PerformanceChart":
      return renderChart(component, data);
    case "DataTable":
      return renderTable(component, data);
    case "TickerCard":
      return null;
    default:
      return null;
  }
}

function drawSurface(surface) {
  if (!surface || surface.catalogId !== CATALOG) return null;
  const components = new Map(
    (surface.components || []).filter((item) => item?.id).map((item) => [item.id, item]),
  );
  const root = components.get("root");
  if (!root) return null;
  const drawn = renderComponent(root, components, surface.dataModel || {});
  if (drawn) drawn.dataset.a2ui = surface.surfaceId || "";
  return drawn;
}

// As createSurface do catálogo do Graham. Uma fica no próprio elemento, para
// a vista da ferramenta a encontrar pelo id; várias vão juntas.
export function renderA2ui(operations) {
  if (!Array.isArray(operations)) return null;
  const drawn = operations
    .map((item) => drawSurface(item?.createSurface))
    .filter(Boolean);
  if (!drawn.length) return null;
  if (drawn.length === 1) return drawn[0];
  const wrap = document.createElement("div");
  wrap.className = "a2ui-column";
  for (const item of drawn) wrap.append(item);
  return wrap;
}

// A superfície fica no lugar do gráfico ou da tabela que a vista desenhou
// a partir do artifact. O cartão antigo não permanece ao lado.
export function mountSurface(view, surface) {
  const previous = view.querySelector("[data-a2ui]");
  if (previous && !surface.contains(previous)) previous.remove();
  // O gráfico do artifact é outra figura; o da superfície fica dentro dela.
  for (const chart of view.querySelectorAll(".perf-chart")) {
    if (!surface.contains(chart)) chart.remove();
  }
  if (surface.querySelector(".perf-chart")) {
    view.prepend(surface);
    return;
  }
  view.replaceChildren(surface);
}
