const colors = {
  "畅通": "#148658", "缓行": "#e5a217", "拥堵": "#d83226",
  "严重拥堵": "#761431", "未知": "#798390"
};

const css = `
  :host { display:block; color:var(--primary-text-color); font-family:var(--ha-font-family-body,system-ui,sans-serif) }
  main { max-width:960px; margin:auto; padding:clamp(10px,3vw,32px); display:grid; gap:16px }
  article { background:var(--ha-card-background,var(--card-background-color)); border:1px solid var(--divider-color);
    border-radius:16px; padding:18px 20px; min-width:0 }
  header,.leg { display:flex; align-items:baseline; justify-content:space-between; gap:12px }
  header { margin-bottom:16px; flex-wrap:wrap; align-items:center; gap:6px 12px } header h2 { margin-inline-end:auto }
  .refresh { display:inline-flex; gap:6px; align-items:center; justify-content:center; min-width:40px; min-height:40px;
    padding:0 6px; border:0; border-radius:8px; background:transparent; color:var(--secondary-text-color); font:inherit; cursor:pointer }
  .refresh:hover { background:color-mix(in srgb,currentColor 8%,transparent) }
  .refresh time { line-height:20px }
  .refresh-icon { display:block; flex:none; width:16px; height:16px; color:var(--primary-color) }
  @media(prefers-reduced-motion:no-preference){.refresh:disabled .refresh-icon{animation:spin 1s linear infinite}}
  @keyframes spin { to {transform:rotate(360deg)} }
  button:focus-visible,summary:focus-visible,a:focus-visible { outline:2px solid var(--primary-color); outline-offset:2px }
  .refresh:disabled { opacity:.6; cursor:default } h2,p { margin:0 } h2 { font-size:1.18rem; overflow-wrap:anywhere }
  small,time,.roads { color:var(--secondary-text-color); font-size:.83rem }
  time { white-space:nowrap } .plans { display:grid; grid-template-columns:repeat(auto-fit,minmax(min(180px,100%),1fr)); gap:8px }
  .plan { display:grid; align-content:start; gap:5px; text-align:left; font:inherit; color:inherit; min-width:0 }
  button.plan { padding:10px 12px; border:1px solid var(--divider-color); border-radius:10px; background:transparent; cursor:pointer }
  .plan[aria-pressed=true] { background:color-mix(in srgb,var(--primary-color) 6%,transparent); border-color:var(--primary-color); box-shadow:inset 0 0 0 1px var(--primary-color) }
  .plan-label { font-size:.8rem } .metrics { display:flex; flex-wrap:wrap; align-items:baseline; gap:4px 10px }
  strong { font-size:1.45rem; font-variant-numeric:tabular-nums } .metrics span,.numbers { font-size:.9rem }
  details.itinerary { border-top:1px solid var(--divider-color); margin-top:14px; padding-top:10px }
  summary,a { color:var(--primary-color) } summary { cursor:pointer; width:fit-content }
  a { text-decoration:none; overflow-wrap:anywhere } a:hover { text-decoration:underline }
  ol { list-style:none; padding:0; margin:0 } li { padding:10px 0 0 } .roads { margin-top:10px; overflow-wrap:anywhere }
  .leg { flex-wrap:wrap; gap:4px 10px } .numbers { white-space:nowrap }
  .bar { display:flex; height:10px; border-radius:4px; overflow:hidden; margin:9px 0 6px }
  .steps { margin-top:6px; font-size:.9rem } .steps ol { list-style:decimal; padding-inline-start:1.6em }
  .departure { margin:0 0 16px; padding:14px 16px; border-inline-start:3px solid var(--primary-color);
    border-radius:0 10px 10px 0; background:color-mix(in srgb,var(--primary-color) 5%,var(--ha-card-background,var(--card-background-color))) }
  .eta { display:flex; align-items:baseline; flex-wrap:wrap; gap:4px 12px }
  .arrival { font-size:1rem; line-height:1.5 }
  .latest b { font-size:1.65rem; font-variant-numeric:tabular-nums; white-space:nowrap }
  .note { font-size:1rem; font-weight:600 }
  .note[data-tone=late] { color:var(--error-color,#bf3030) }
  .latest { display:flex; align-items:baseline; flex-wrap:wrap; gap:2px 14px; margin-bottom:4px }
  .target { color:var(--secondary-text-color); font-size:.9rem }
  .arrival b { font-variant-numeric:tabular-nums; font-weight:600 }
  .arrival[hidden] { display:none }
  .current-plan { font-weight:600; color:var(--primary-color); margin-inline-end:.5em }
  .traffic-key { display:flex; flex-wrap:wrap; gap:3px 12px }
  .traffic-key span { display:inline-flex; align-items:center; gap:4px }
  .traffic-key i { width:8px; height:8px; border-radius:50% }
  .steps li { padding:4px 0 } .empty { padding:8px 0 }
  @media(max-width:600px){main{padding:10px}article{padding:14px}.plans{grid-template-columns:1fr}
    .departure{padding:10px 12px}.eta{gap:2px 8px}.note{font-size:.9rem}.latest b{font-size:1.55rem}
    button.plan{grid-template-columns:minmax(0,1fr) auto;align-items:baseline;gap:3px 8px}
    button.plan .metrics{justify-content:flex-end}button.plan small{grid-column:1/-1}
    }
`;

function element(tag, text, cls) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (cls) node.className = cls;
  return node;
}

function formatDuration(minutes) {
  if (!Number.isFinite(minutes) || minutes < 0) return "耗时未知";
  if (minutes > 0 && minutes < 1) return "不到 1 分钟";
  const rounded = Math.round(minutes);
  const hours = Math.floor(rounded / 60);
  const rest = rounded % 60;
  if (!hours) return rest + " 分钟";
  return hours + " 小时" + (rest ? " " + rest + " 分钟" : "");
}

function formatDistance(km) {
  if (!Number.isFinite(km) || km < 0) return "距离未知";
  if (km < 1) return Math.round(km * 1000) + " 米";
  return km.toLocaleString("zh-CN", {maximumFractionDigits: 1}) + " 公里";
}

function formatTolls(yuan) {
  if (!Number.isFinite(yuan) || yuan < 0) return "收费未知";
  if (yuan === 0) return "免过路费";
  return "过路费 " + yuan.toLocaleString("zh-CN", {maximumFractionDigits: 2}) + " 元";
}

function segmentRow(leg, showMetrics) {
  const row = element("li");
  const head = element("div", undefined, "leg");
  const link = element("a", leg.origin + " → " + leg.destination + " ↗");
  if (leg.map_url?.startsWith("https://uri.amap.com/")) link.href = leg.map_url;
  link.target = "_blank";
  link.rel = "noopener noreferrer";
  head.append(link);
  if (showMetrics) head.append(element("span", formatDuration(leg.minutes) + " · " + formatDistance(leg.km), "numbers"));
  row.append(head);
  const bar = element("div", undefined, "bar");
  bar.setAttribute("aria-hidden", "true");
  const legend = element("small", undefined, "traffic-key");
  for (const [status, color] of Object.entries(colors)) {
    const meters = leg.traffic_meters?.[status];
    if (!(meters > 0)) continue;
    const piece = element("span");
    piece.style.flexGrow = meters;
    piece.style.backgroundColor = color;
    bar.append(piece);
    const label = element("span", status + " " + formatDistance(meters / 1000));
    const dot = element("i");
    dot.style.backgroundColor = color;
    dot.setAttribute("aria-hidden", "true");
    label.prepend(dot);
    legend.append(label);
  }
  if (legend.childElementCount) row.append(bar, legend);
  else row.append(element("small", "暂无路况数据"));
  if (leg.steps?.length) {
    const directions = element("details", undefined, "steps");
    directions.append(element("summary", "导航步骤（" + leg.steps.length + "）"));
    const steps = element("ol");
    for (const step of leg.steps) steps.append(element("li", step.text));
    directions.append(steps);
    row.append(directions);
  }
  return row;
}

const MINUTE_MS = 60_000;
const DAY_MS = 24 * 60 * MINUTE_MS;

function localTime(formatter, instant) {
  const {year, month, day, hour, minute, second} = Object.fromEntries(
    formatter.formatToParts(instant).map(part => [part.type, part.value])
  );
  return year + "-" + month + "-" + day + "T" + hour + ":" + minute + ":" + second;
}

function deadlineInZone(formatter, wallTime) {
  // wallTime encodes the desired calendar fields as UTC, without the HA zone offset.
  const offsetAt = instant => Date.parse(localTime(formatter, instant) + "Z") - instant;
  const before = offsetAt(wallTime - DAY_MS);
  const first = wallTime - before;
  const offset = offsetAt(first);
  if (offset === before) return first;
  const second = wallTime - offset;
  // For a missing or repeated local time, use the offset before the clock change.
  return offsetAt(second) === offset ? second : first;
}

function departureAt(advice, formatter, now) {
  if (!Number.isFinite(advice?.duration_seconds)) return advice;
  const localNow = localTime(formatter, now);
  const target = localNow.slice(0, 10) + "T" + advice.arrive_by.slice(11, 19);
  const wallToday = Date.parse(target + "Z");
  const today = deadlineInZone(formatter, wallToday);
  const tomorrow = localNow >= target;
  const wallTarget = tomorrow ? wallToday + DAY_MS : wallToday;
  const deadline = tomorrow ? deadlineInZone(formatter, wallTarget) : today;
  const trip = advice.duration_seconds * 1000;
  const eta = localTime(formatter, now + trip);
  const etaDay = eta.slice(0, 10);
  const nextDay = new Date(wallToday + DAY_MS).toISOString().slice(0, 10);
  const etaPrefix = etaDay === localNow.slice(0, 10) ? "" : etaDay === nextDay ? "明天 " : etaDay + " ";
  // Use the last whole minute that still arrives strictly before the deadline.
  const leave = Math.floor((deadline - trip - 1) / MINUTE_MS) * MINUTE_MS;
  return {
    eta: etaPrefix + eta.slice(11, 16),
    arrive_by: new Date(wallTarget).toISOString().slice(0, 19),
    leave_at: localTime(formatter, leave), tomorrow,
    margin_minutes: (today - Math.floor(now / 1000) * 1000 - trip) / MINUTE_MS
  };
}

function setText(node, text) {
  if (node.textContent !== text) node.textContent = text;
}

function updateDeparture(route, formatter, now) {
  const line = route.card.querySelector(".departure");
  if (!line) return;
  const advice = departureAt(route.sensor.attributes.departure, formatter, now);
  line.hidden = !advice;
  if (!advice) return;

  const arrival = advice.arrive_by.slice(11, 19);
  const target = (advice.tomorrow ? "明天 " : "") +
    (arrival.endsWith(":00") ? arrival.slice(0, 5) : arrival) + " 前";
  const margin = advice.margin_minutes;
  let status = "";
  if (Number.isFinite(margin)) {
    status = margin === 0 ? "准点" :
      (margin < 0 ? "晚到 " : "提前 ") + formatDuration(Math.abs(margin));
    if (advice.tomorrow) status = "相对今天目标，" + status;
  }
  const eta = line.querySelector(".arrival");
  eta.hidden = !advice.eta;
  if (advice.eta) setText(eta.querySelector("b"), advice.eta);
  const note = line.querySelector(".note");
  setText(note, status);
  const tone = margin < 0 ? "late" : "";
  if (note.dataset.tone !== tone) note.dataset.tone = tone;
  const leaveDay = advice.leave_at.slice(0, 10);
  const today = localTime(formatter, now).slice(0, 10);
  const leavePrefix = leaveDay === today ? "" :
    advice.tomorrow && leaveDay === advice.arrive_by.slice(0, 10) ? "明天 " : leaveDay + " ";
  setText(line.querySelector(".latest b"), leavePrefix + advice.leave_at.slice(11, 16));
  setText(line.querySelector(".target"), "目标 " + target);
}

function planChooser(selectPlan, selector, attributes) {
  const group = element("div", undefined, "plans");
  group.setAttribute("role", "group");
  group.setAttribute("aria-label", "全程路线方案");
  const multiple = attributes.plans.length > 1;
  for (const [index, plan] of attributes.plans.entries()) {
    const number = plan.number ?? index + 1;
    const option = "方案 " + number;
    const button = element(multiple ? "button" : "div", undefined, "plan");
    const title = option + (plan.recommended ? (attributes.chunked ? " · 分段推荐" : " · 高德推荐") : "");
    if (multiple || number !== 1) {
      const label = element("span", title, "plan-label");
      if (multiple && index === attributes.selected_index) label.prepend(element("span", "已选", "current-plan"));
      button.append(label);
    }
    const metrics = element("div", undefined, "metrics");
    metrics.append(element("strong", formatDuration(plan.minutes)), element("span", formatDistance(plan.km)));
    const traffic = plan.congested_km == null ? "路况未知" : "已知拥堵 " + formatDistance(plan.congested_km);
    button.append(metrics, element("small", formatTolls(plan.tolls) + " · " + traffic));
    group.append(button);
    if (!multiple) continue;
    button.setAttribute("aria-pressed", String(index === attributes.selected_index));
    button.disabled = !selector?.attributes.options?.includes(option);
    button.onclick = async () => {
      try {
        await selectPlan(selector.entity_id, option);
      } catch {
        const error = element("small", "切换失败，请刷新后重试。");
        error.setAttribute("role", "alert");
        button.append(error);
      }
    };
  }
  return group;
}

function collectRoutes(entries, states) {
  const routes = new Map();
  for (const entry of entries?.values() ?? []) {
    routes.set(entry.entry_id, {title: entry.title, disabled: Boolean(entry.disabled_by)});
  }
  for (const state of Object.values(states)) {
    const a = state.attributes;
    const id = a.amap_route_id ?? a.amap_refresh_for;
    if (!id) continue;
    // Live states can arrive before the config-entry subscription's first snapshot.
    if (!routes.has(id)) {
      if (entries) continue;
      routes.set(id, {disabled: false});
    }
    const route = routes.get(id);
    if (a.amap_refresh_for) route.refreshId = state.entity_id;
    else if (state.entity_id.startsWith("select.")) route.selector = state;
    else if (state.entity_id.startsWith("sensor.")) {
      route.sensor = state;
      route.title ??= a.route_name;
    }
  }
  return routes;
}

function routeCard(id, route, selectPlan, refresh, refreshing, oldCard) {
  const card = element("article");
  const header = element("header");
  header.append(element("h2", route.title));
  card.append(header);
  let refreshButton;
  if (route.refreshId && !route.disabled) {
    const button = element("button", undefined, "refresh");
    button.type = "button";
    button.disabled = refreshing;
    if (refreshing) button.setAttribute("aria-busy", "true");
    button.title = "立即刷新";
    button.setAttribute("aria-label", route.title + "，立即刷新");
    const svgNS = "http://www.w3.org/2000/svg";
    const icon = document.createElementNS(svgNS, "svg");
    icon.setAttribute("class", "refresh-icon");
    icon.setAttribute("viewBox", "0 0 24 24");
    const arrow = document.createElementNS(svgNS, "path");
    arrow.setAttribute("d", "M20 7v5h-5 M20 12a8 8 0 1 0-2.34 5.66");
    arrow.setAttribute("fill", "none");
    arrow.setAttribute("stroke", "currentColor");
    arrow.setAttribute("stroke-width", "2");
    arrow.setAttribute("stroke-linecap", "round");
    arrow.setAttribute("stroke-linejoin", "round");
    icon.append(arrow);
    icon.setAttribute("aria-hidden", "true");
    button.append(icon);
    refreshButton = button;
    button.onclick = () => refresh(id, route.refreshId);
    header.append(button);
  }
  const sensor = route.sensor;
  const a = sensor?.attributes;
  if (route.disabled || !Array.isArray(a?.legs) || ["unknown", "unavailable"].includes(sensor.state)) {
    card.append(element("p", route.disabled ? "路线已停用。" : "路况暂不可用。", "empty"));
    return card;
  }
  if (a.updated_at) {
    const timestamp = new Date(a.updated_at);
    const options = {hour:"2-digit", minute:"2-digit"};
    if (timestamp.toDateString() !== new Date().toDateString()) Object.assign(options, {month:"numeric", day:"numeric"});
    const time = element("time", timestamp.toLocaleString("zh-CN", options) + " 更新");
    time.dateTime = a.updated_at;
    if (refreshButton) {
      refreshButton.prepend(time);
      refreshButton.setAttribute("aria-label", route.title + "，" + time.textContent + "，立即刷新");
    } else {
      header.append(time);
    }
  }
  const departure = element("div", undefined, "departure");
  const eta = element("p", undefined, "eta");
  const arrival = element("span", undefined, "arrival");
  arrival.append("现在出发，", element("b"), " 到达");
  eta.append(arrival, element("span", undefined, "note"));
  const latest = element("p", undefined, "latest");
  const cutoff = element("span");
  cutoff.append("最晚 ", element("b"), " 出发");
  latest.append(cutoff, element("span", undefined, "target"));
  departure.append(latest, eta);
  card.append(departure);
  if (a.selection_fallback) card.append(element("p", "本次未匹配到原选路线，暂用其他可用方案。"));
  if (a.plans?.length) card.append(planChooser(selectPlan, route.selector, a));

  const openStates = new Map();
  for (const item of oldCard?.querySelectorAll("details") ?? []) openStates.set(item.dataset.key, item.open);
  const details = element("details", undefined, "itinerary");
  details.dataset.key = id;
  details.open = openStates.get(id) ?? true;
  details.append(element("summary", "路线详情"));
  const selected = a.plans?.[a.selected_index];
  if (selected?.roads?.length) details.append(element("p", "途经 " + selected.roads.join(" → "), "roads"));
  const list = element("ol");
  for (const [index, leg] of a.legs.entries()) {
    const row = segmentRow(leg, a.legs.length > 1);
    const steps = row.querySelector(".steps");
    if (steps) {
      steps.dataset.key = [id, a.selected_index, index, leg.origin, leg.destination].join("|");
      steps.open = openStates.get(steps.dataset.key) ?? false;
    }
    list.append(row);
  }
  details.append(list);
  card.append(details);
  return card;
}

function sameState(previous, next) {
  return previous === next || (previous?.last_updated && previous.last_updated === next?.last_updated &&
    previous.entity_id === next.entity_id);
}

class AmapCommuteCard extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({mode:"open"});
    this.main = element("main");
    this.message = element("p", undefined, "empty");
    this.main.append(this.message);
    this.shadowRoot.append(element("style", css), this.main);
    this.cards = new Map();
    this.refreshing = new Set();
  }

  setConfig() {}

  connectedCallback() {
    this.watchEntries();
    document.addEventListener("visibilitychange", this.tick);
    this.tick();
  }

  disconnectedCallback() {
    clearTimeout(this.minuteTimer);
    document.removeEventListener("visibilitychange", this.tick);
    this.subscription?.unsubscribe?.();
    this.subscription = undefined;
  }

  set hass(hass) {
    const previous = this.ha;
    this.ha = hass;
    const timeZone = hass.config?.time_zone;
    const zoneChanged = !this.clock || timeZone !== previous?.config?.time_zone;
    if (zoneChanged) {
      this.clock = new Intl.DateTimeFormat("en-GB", {
        timeZone, year: "numeric", month: "2-digit", day: "2-digit",
        hour: "2-digit", minute: "2-digit", second: "2-digit", hourCycle: "h23"
      });
    }
    this.watchEntries();
    if (previous?.states !== hass.states || previous?.connection !== hass.connection || zoneChanged) this.render(zoneChanged);
  }

  tick = () => {
    clearTimeout(this.minuteTimer);
    if (!this.isConnected || document.hidden) return;
    const now = Date.now();
    for (const route of this.cards.values()) updateDeparture(route, this.clock, now);
    this.minuteTimer = setTimeout(this.tick, MINUTE_MS - now % MINUTE_MS);
  };

  watchEntries() {
    const connection = this.ha?.connection;
    if (!this.isConnected || !connection || this.subscription?.connection === connection) return;
    this.subscription?.unsubscribe?.();
    const subscription = {connection};
    this.subscription = subscription;
    this.entries = undefined;
    connection.subscribeMessage(changes => {
      if (this.subscription !== subscription) return;
      // HA sends a full snapshot on (re)connect, then individual changes.
      const snapshot = !changes.length || changes[0].type === null;
      if (snapshot || !this.entries) this.entries = new Map();
      let changed = snapshot;
      for (const {type, entry} of changes) {
        if (entry.domain !== "amap_commute") continue;
        if (type === "removed") this.entries.delete(entry.entry_id);
        else this.entries.set(entry.entry_id, entry);
        changed = true;
      }
      if (changed) this.render();
    }, {type: "config_entries/subscribe"}).then(unsubscribe => {
      if (this.subscription === subscription) subscription.unsubscribe = unsubscribe;
      else unsubscribe();
    }).catch(() => {
      if (this.subscription === subscription) {
        subscription.failed = true;
        this.render();
      }
    });
  }

  selectPlan = (entityId, option) =>
    this.ha.callService("select", "select_option", {entity_id: entityId, option});

  refresh = async (id, entityId) => {
    if (this.refreshing.has(id)) return;
    this.refreshing.add(id);
    const card = this.cards.get(id).card;
    const button = card.querySelector(".refresh");
    button.disabled = true;
    button.setAttribute("aria-busy", "true");
    card.querySelector(".refresh-error")?.remove();
    try {
      await this.ha.callService("button", "press", {entity_id: entityId});
    } catch {
      const error = element("small", "刷新失败，请重试。", "refresh-error");
      error.setAttribute("role", "alert");
      this.cards.get(id)?.card.querySelector("header").after(error);
    } finally {
      this.refreshing.delete(id);
      const current = this.cards.get(id)?.card.querySelector(".refresh");
      if (current) {
        current.disabled = false;
        current.removeAttribute("aria-busy");
      }
    }
  };

  render(zoneChanged = false) {
    const routes = collectRoutes(this.entries, this.ha.states);
    for (const [id, route] of routes) {
      if (!route.title) continue;
      const old = this.cards.get(id);
      const rebuild = !old || route.title !== old.title || route.disabled !== old.disabled || route.refreshId !== old.refreshId ||
        !sameState(old.sensor, route.sensor) || !sameState(old.selector, route.selector);
      if (rebuild) {
        route.card = routeCard(id, route, this.selectPlan, this.refresh, this.refreshing.has(id), old?.card);
        if (old) old.card.replaceWith(route.card);
        else this.main.append(route.card);
      } else {
        route.card = old.card;
      }
      if (rebuild || zoneChanged) updateDeparture(route, this.clock, Date.now());
      this.cards.set(id, route);
    }
    for (const [id, old] of this.cards) {
      if (!routes.get(id)?.title) {
        old.card.remove();
        this.cards.delete(id);
      }
    }
    this.message.hidden = this.cards.size > 0;
    if (!this.message.hidden) {
      if (this.entries) this.message.textContent = "请在「设置 → 设备与服务」中添加高德通勤路线。";
      else this.message.textContent = this.subscription?.failed ? "暂时无法读取通勤路线。" : "正在读取通勤路线…";
    }
  }
}

customElements.define("amap-commute-card", AmapCommuteCard);
