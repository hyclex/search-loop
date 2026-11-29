"use strict";
const $ = id => document.getElementById(id);
const el = (tag, text, cls) => {
    const node = document.createElement(tag);
    if (text !== undefined)
        node.textContent = text;
    if (cls)
        node.className = cls;
    return node;
};
const show = (id, visible) => { $(id).hidden = !visible; };
const fmt = (v, digits = 2) => v == null ? "—" : v.toLocaleString(undefined, { maximumFractionDigits: digits });
const clock = s => {
    s = Math.max(0, Math.floor(s));
    return [Math.floor(s / 3600), Math.floor(s / 60) % 60, s % 60].map(n => String(n).padStart(2, "0")).join(":");
};
function button(label, fn) {
    const node = el("button", label);
    node.onclick = fn;
    return node;
}
function fold(label) {
    const node = el("details");
    node.append(el("summary", label));
    return node;
}
let key, snapshot, replay, stats, steps = [], cursor = 0, page = "index", version = 0, statsRequest = 0;
function report(err) { $("error").textContent = err.message; show("error", true); }
async function api(path, params = {}) {
    const response = await fetch("/api/" + path + "?" + new URLSearchParams({ snapshot, ...params }));
    if (!response.ok) {
        const failure = await response.json().catch(() => ({}));
        throw Error(failure.error || "Could not load " + path + " (" + response.status + ").");
    }
    return response.json();
}
function table(headers, rows) {
    const wrap = el("div", undefined, "scroll"), t = el("table"), head = t.createTHead().insertRow(), body = t.createTBody();
    for (const h of headers)
        head.append(el("th", h));
    for (const row of rows) {
        const tr = body.insertRow();
        for (const value of row) {
            const cell = tr.insertCell();
            cell.append(value instanceof Node ? value : document.createTextNode(String(value)));
        }
    }
    wrap.append(t);
    return wrap;
}
let campaigns = [], phase = "search";
const phaseLabel = p => p === "search" ? "Search" : "Compilation " + p;
async function catalog() {
    const v = ++version;
    key = null;
    page = "index";
    show("index", true);
    show("campaign", false);
    show("error", false);
    const data = await api("campaigns");
    if (v !== version)
        return;
    campaigns = data.rows;
    const rows = data.rows.map(r => [button(r.name, () => openCampaign(r.key).catch(report)), phaseLabel(r.phase), new Date(r.at).toLocaleString(undefined, { timeZoneName: "short" }),
        clock(r.seconds), r.status, fmt(r.net)]);
    $("catalog").replaceChildren(rows.length ? table(["Campaign", "Default phase", "Started", "Duration", "Status", "Account quota change (pp)"], rows) :
        el("p", "No compatible campaigns found. Choose a raw root containing search or compilation profiles, or launch with --demo."));
    if (data.skipped)
        $("catalog").append(el("p", data.skipped + " incompatible or unreadable profiles skipped.", "note"));
}
async function openCampaign(id, selected) {
    const v = ++version;
    const campaign = campaigns.find(c => c.key === id);
    selected = selected || campaign.phase;
    const data = await api("open", { campaign: id, phase: selected });
    if (v !== version)
        return;
    key = id;
    phase = data.phase;
    $("phase").replaceChildren(...campaign.phases.map(p => new Option(phaseLabel(p),p)));
    $("phase").value = phase;
    $("queue").parentElement.hidden = phase !== "search";
    $("active").parentElement.parentElement.classList.toggle("compiler", phase !== "search");
    snapshot = data.snapshot;
    replay = null;
    stats = null;
    cursor = 0;
    $("name").textContent = data.name;
    $("lo").value = 0;
    $("hi").value = 8;
    show("index", false);
    show("campaign", true);
    show("error", false);
    await tab("statistics");
}
async function tab(name) {
    page = name;
    show("statistics", name === "statistics");
    show("replay", name === "replay");
    $("profiling").setAttribute("aria-current", name === "statistics");
    $("replaying").setAttribute("aria-current", name === "replay");
    if (name === "statistics")
        return loadStats();
    const token = snapshot;
    if (!replay) {
        const data = await api("replay");
        if (snapshot !== token || page !== "replay")
            return;
        replay = data;
        buildSteps();
    }
    drawReplay();
}
async function loadStats() {
    const request = ++statsRequest, token = snapshot;
    const data = await api("stats", { lo: $("lo").value, hi: $("hi").value });
    if (snapshot !== token || request !== statsRequest)
        return;
    stats = data;
    drawStats();
}
function drawStats() {
    if (!stats)
        return;
    const avg = $("mode").selectedIndex === 1;
    const total = stats.rows.reduce((s, r) => s + (r.pp ?? 0), 0);
    const knownCredits = stats.rows.filter(r => r.owner === "search").reduce((sum, r) => sum + (r.credits ?? 0), 0);
    const content = $("tables");
    const summary = el("div", undefined, "summary");
    const counts = {};
    for (const r of stats.rows)
        for (const [unit, count] of Object.entries(r.units))
            counts[unit] = (counts[unit] || 0) + count;
    const pp = stats.rows.some(r => r.pp != null) ? fmt(total, 4) + " pp" : "Unavailable";
    for (const [label, value] of [["Selected window", clock(stats.window[1] - stats.window[0])], ["Estimated weekly usage", pp],
        ["Observed work", Object.entries(counts).map(([k, n]) => fmt(n) + " " + k + (n === 1 ? "" : "s")).join(" · ") || "No completed units"]]) {
        const card = el("div");
        card.append(el("small", label), el("strong", value));
        summary.append(card);
    }
    content.replaceChildren(summary, el("p", stats.basis + ". Selected phase account movement: " + fmt(stats.net) + " pp. " + stats.critical + ".", "note"));
    const headers = ["Agent / model · effort", "Weekly pp" + (avg ? " / unit" : ""), "Share", "Recorded credits", "Input tokens", "Output tokens", "Count / basis", "Aggregate s", "Critical path s"];
    if (avg)
        headers.push("Mean request latency (s)");
    function grid(rows, details = false) {
        return table([details ? "Function / stage" : headers[0], ...headers.slice(1)], rows.map(r => {
            const label = el("div", r.tag ?? r.actor);
            if (r.models.length)
                label.append(el("small", r.models.join(", ")));
            const mixed = Object.keys(r.units).length > 1;
            const tokenVal = (value, n) => n ? fmt(avg ? (mixed ? null : value / n) : value) : "—";
            const count = Object.entries(r.units).map(([k, v]) => v + " " + k + (v === 1 ? "" : "s")).join(", ") || "—";
            const vals = [label, fmt(avg ? (r.count && !mixed && r.pp != null ? r.pp / r.count : null) : r.pp, 4),
                total && r.pp != null ? fmt(100 * r.pp / total) + "%" : !total && knownCredits && r.owner === "search" && r.credits != null ? fmt(100 * r.credits / knownCredits) + "%" : "—", fmt(r.credits, 4), tokenVal(r.input, r.ni), tokenVal(r.output, r.no), count, fmt(r.time), fmt(r.critical)];
            if (avg)
                vals.push(r.nlat ? fmt(r.latency / r.nlat) : "—");
            return vals;
        }));
    }
    for (const owner of ["search", "candidate"]) {
        const rows = stats.rows.filter(r => r.owner === owner && (phase === "search" || ["Compile-Planner","Compile-Implementer"].includes(r.actor)));
        if (rows.length)
            content.append(el("h2", owner === "search" ? (phase === "search" ? "Search agents" : "Compiler agents") : "Candidate work"), grid(rows));
    }
    const coverage = stats.rows.filter(r => r.count).map(r => r.actor + " · input " + r.ni + "/" + r.count + ", output " + r.no + "/" + r.count);
    if (coverage.length) {
        const d = fold("Token reporting coverage");
        d.append(el("p", coverage.join(" | ")));
        content.append(d);
    }
    content.append(el("p", "Token averages use units reporting that field. Aggregate and critical-path seconds are window totals. — means unavailable.", "note"));
    for (const rows of stats.details)
        if (rows.length)
            content.append(el("h2", rows[0].actor + " · functions"), grid(rows, true));
    if (!stats.details.length)
        content.append(el("p", "Credit coverage is insufficient to rank functions in this window.", "note"));
    for (const w of stats.warnings)
        content.append(el("p", w, "note"));
}
function buildSteps() {
    const ev = replay.events;
    steps = [];
    for (let i = 0; i < ev.length; i++) {
        const first = i, end = ev[i + 1];
        if (ev[i].phase === "start" && end?.id === ev[i].id && end.quiet && !end.queue && !end.test) {
            let j = i + 2;
            while (j + 1 < ev.length && ev[j].phase === "start" && ev[j + 1].id === ev[j].id &&
                JSON.stringify(ev[j + 1].quiet) === JSON.stringify(end.quiet) && !ev[j + 1].queue && !ev[j + 1].test)
                j += 2;
            if (j > i + 2)
                i = j - 1;
        }
        steps.push({ first, last: i });
    }
}
function move(i) { cursor = Math.min(steps.length - 1, Math.max(0, i)); drawReplay(); }
function evidence(op, field) {
    const details = fold(field === "input" ? "Input" : "Output");
    let loaded = false, token = snapshot;
    async function load(offset) {
        const r = await api("evidence", { op, field, offset });
        if (token !== snapshot)
            return;
        details.append(el("pre", r.unavailable ?? r.text));
        if (r.next != null) {
            const more = button("Load more", () => { more.remove(); load(r.next).catch(report); });
            details.append(more);
        }
    }
    details.ontoggle = () => { if (details.open && !loaded) {
        loaded = true;
        load(0).catch(report);
    } };
    return details;
}
function drawReplay() {
    const ev = replay.events, { first, last } = steps[cursor], e = ev[last];
    const jumps = $("jumps"), active = new Set(), queueJumps = [], testJumps = [], compilerJumps = [];
    let prior = null, current = null;
    for (let i = 0; i < steps.length; i++) {
        const edge = ev[steps[i].last];
        const operation = replay.ops[edge.id];
        if (operation.kind === "assignment" || (operation.kind === "agent_turn" && edge.phase === "start") ||
            (operation.kind === "main" && edge.phase === "finish")) {
            compilerJumps.push([i, operation.actor + " · " + operation.kind + " " + edge.phase + " · " + clock(edge.t-replay.start)]);
        }
        if (edge.queue) {
            const q = edge.queue;
            if (!prior || JSON.stringify([q.queue, q.lane]) !== JSON.stringify([prior.queue, prior.lane]))
                queueJumps.push([i, "Revision " + (q.revision ?? "?") + " · " + q.queue.length + " pending"]);
            prior = q;
            if (i <= cursor)
                current = q;
        }
        if (edge.test)
            testJumps.push([i, edge.test]);
    }
    jumps.replaceChildren(el("h2", "Elapsed time"));
    for (let i = 0; i <= 10; i++) {
        const t = replay.start + (replay.end - replay.start) * i / 10;
        const step = i === 10 ? steps.length - 1 : i === 0 ? 0 : steps.findIndex(s => ev[s.last].t >= t);
        jumps.append(button(i === 0 ? "0T" : i + "/10T", () => move(step < 0 ? steps.length - 1 : step)));
    }
    for (const [title, items] of (phase === "search" ? [["Queue changes", queueJumps], ["Evaluation finishes", testJumps]] : [["Compiler dispatch and handoff",compilerJumps]])) {
        jumps.append(el("h2", title));
        if (!items.length)
            jumps.append(el("small", "No recorded observations"));
        for (const [i, label] of items)
            jumps.append(button(label, () => move(i)));
    }
    for (let i = 0; i <= last; i++) {
        const edge = ev[i];
        if (edge.phase === "start")
            active.add(edge.id);
        else
            active.delete(edge.id);
    }
    const pos = $("position");
    const spend = replay.spend.filter(([t, , op]) => t < e.t || (t === e.t && (replay.ops[op].e !== t || ev.slice(0, last + 1).some(x => x.id === op && x.phase === "finish"))));
    pos.replaceChildren(el("strong", clock(Math.min(replay.end, e.t) - replay.start) + " elapsed"), el("p", "Step " + (cursor + 1) + " of " + steps.length + " · " +
        active.size + " active · " + (replay.spend.length ? fmt(spend.reduce((s, r) => s + r[1], 0), 4) + " estimated weekly pp" : "weekly usage unavailable")), el("small", e.at + " · observation " + e.seq), el("p", replay.basis, "note"));
    if (last > first) {
        const group = fold((last - first + 1) / 2 + " unchanged polls · " + fmt(e.t - ev[first].t) + " s");
        for (let i = first; i <= last; i++) {
            const raw = ev[i];
            const detail = fold(raw.at + " · " + raw.id + " · " + raw.phase);
            detail.append(evidence(raw.id, raw.phase === "start" ? "input" : "output"));
            group.append(detail);
        }
        pos.append(group);
    }
    $("prev").disabled = cursor === 0;
    $("next").disabled = cursor === steps.length - 1;
    const qpanel = $("queue");
    qpanel.replaceChildren();
    if (!current)
        qpanel.append(el("p", "Awaiting first recorded queue."));
    else {
        qpanel.append(el("p", (current.queue.length ? current.queue.length + " pending" : "Queue empty") + " · revision " + (current.revision ?? "?")));
        for (const id of current.queue) {
            const d = fold(id);
            d.append(el("pre", JSON.stringify(current.ideas?.[id] ?? "Details unavailable", null, 2)));
            qpanel.append(d);
        }
        if (current.lane) {
            const d = fold("Selected · " + (typeof current.lane === "string" ? current.lane : JSON.stringify(current.lane)));
            d.append(el("pre", JSON.stringify(current.ideas?.[current.lane] ?? current.lane, null, 2)));
            qpanel.append(d);
        }
    }
    const ops = $("active");
    ops.replaceChildren();
    for (const id of new Set([e.id, ...Array.from(active).reverse()])) {
        const r = replay.ops[id], state = id === e.id ? (e.phase === "finish" ? r.status : "started") : "running";
        const d = fold(r.actor + " · " + (r.tool ?? r.kind) + " · " + state);
        d.open = id === e.id;
        d.append(el("p", id + (r.parent ? " · parent " + r.parent : "") + (r.retry ? " · retry of " + r.retry : ""), "note"), evidence(id, "input"));
        if (id === e.id && e.phase === "finish")
            d.append(evidence(id, "output"));
        ops.append(d);
    }
}
for (let i = 0; i <= 8; i++) {
    const label = i === 0 ? "0T" : i === 8 ? "T" : i + "/8T";
    if (i < 8)
        $("lo").add(new Option(label, i));
    if (i > 0)
        $("hi").add(new Option(label, i));
}
$("lo").onchange = () => { if (+$("lo").value >= +$("hi").value)
    $("hi").value = +$("lo").value + 1; loadStats().catch(report); };
$("hi").onchange = () => { if (+$("lo").value >= +$("hi").value)
    $("lo").value = +$("hi").value - 1; loadStats().catch(report); };
$("mode").onchange = drawStats;
$("refresh").onclick = () => (key ? refreshCampaign() : catalog()).catch(report);
async function refreshCampaign() {
    campaigns = (await api("campaigns")).rows;
    await openCampaign(key, phase);
}
$("phase").onchange = () => openCampaign(key,$("phase").value).catch(report);
$("back").onclick = () => catalog().catch(report);
$("profiling").onclick = () => tab("statistics").catch(report);
$("replaying").onclick = () => tab("replay").catch(report);
$("prev").onclick = () => move(cursor - 1);
$("next").onclick = () => move(cursor + 1);
document.addEventListener("keydown", e => { if (page === "replay" && replay && !["SELECT", "INPUT", "TEXTAREA"].includes(e.target.tagName) && ["ArrowLeft", "ArrowRight"].includes(e.key)) {
    e.preventDefault();
    move(cursor + (e.key === "ArrowLeft" ? -1 : 1));
} });
catalog().catch(report);
