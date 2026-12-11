import { performanceChart } from "./chart.js";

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

function renderColumn(component, components, data) {
  if (!Array.isArray(component.children)) return null;
  const el = document.createElement("div");
  el.className = "a2ui-column";
  for (const id of component.children) {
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
    default:
      return null;
  }
}

// A primeira createSurface do catálogo do Graham, ou null.
export function renderA2ui(operations) {
  if (!Array.isArray(operations)) return null;
  const surface = operations.find((item) => item?.createSurface)?.createSurface;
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

// Troca o gráfico do artifact pela superfície. A tabela da vista permanece.
export function mountSurface(view, surface) {
  const previous = view.querySelector("[data-a2ui], .perf-chart");
  if (previous) previous.replaceWith(surface);
  else view.prepend(surface);
}
