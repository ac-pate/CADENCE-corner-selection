/* Results charts. Axes are drawn at once; only the data animates in when the chart scrolls into view. */
(function () {
  "use strict";
  const D = window.A2_CHARTS;
  if (!D) return;
  const NS = "http://www.w3.org/2000/svg";
  const COLORS = { random: "#8a8984", most_edge: "#1baf7a", gray_los_wide: "#e87ba4",
                   ray_frontier: "#eda100", expected_view: "#6250d6" };
  const LABEL = { random: "random", most_edge: "most-edge", gray_los_wide: "gray-LOS-wide",
                  ray_frontier: "ray-frontier", expected_view: "expected-view" };
  const INK = "#16181d", MUTED = "#5b6068", GRID = "#e9eaec";
  const W = 440, H = 270, M = { l: 50, r: 12, t: 30, b: 44 };
  const X0 = M.l, X1 = W - M.r, Y0 = H - M.b, Y1 = M.t;

  // small seeded generator so the jitter is the same on every load
  function rng(seed) {
    let a = seed >>> 0;
    return () => { a = (a + 0x6D2B79F5) | 0; let t = Math.imul(a ^ (a >>> 15), 1 | a);
      t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
  }
  function mk(parent, tag, attrs, text) {
    const el = document.createElementNS(NS, tag);
    for (const k in attrs) el.setAttribute(k, attrs[k]);
    if (text != null) el.textContent = text;
    parent.appendChild(el);
    return el;
  }
  // an element that appears `t` ms after the chart comes into view
  function later(el, cls, t) { el.setAttribute("class", cls); el.style.setProperty("--t", Math.round(t) + "ms"); return el; }
  const diamond = (x, y, r) => "M" + x + " " + (y - r) + "L" + (x + r) + " " + y + "L" + x + " " + (y + r) + "L" + (x - r) + " " + y + "Z";

  function frame(id, o) {
    const svg = document.getElementById(id);
    if (!svg) return null;
    svg.setAttribute("viewBox", "0 0 " + W + " " + H);
    const g = mk(svg, "g", { "font-family": "inherit", "font-size": 11.5, fill: MUTED });
    o.yticks.forEach((v) => {
      const y = o.y(v);
      mk(g, "line", { x1: X0, x2: X1, y1: y, y2: y, stroke: GRID, "stroke-width": 1 });
      mk(g, "text", { x: X0 - 7, y: y + 4, "text-anchor": "end" }, o.yfmt ? o.yfmt(v) : v);
    });
    mk(g, "line", { x1: X0, x2: X1, y1: Y0, y2: Y0, stroke: INK, "stroke-width": 1 });
    mk(g, "text", { x: 14, y: (Y0 + Y1) / 2, "text-anchor": "middle", fill: INK,
                    transform: "rotate(-90 14 " + (Y0 + Y1) / 2 + ")" }, o.ylabel);
    if (o.xlabel) mk(g, "text", { x: (X0 + X1) / 2, y: H - 6, "text-anchor": "middle", fill: INK }, o.xlabel);
    (o.xticks || []).forEach(([x, lab]) => {
      lab.split("\n").forEach((line, i) => mk(g, "text", { x: x, y: Y0 + 15 + i * 12, "text-anchor": "middle" }, line));
    });
    let lx = X0;
    (o.legend || []).forEach(([p, lab, shape]) => {
      if (shape === "line") mk(g, "line", { x1: lx, x2: lx + 14, y1: 13, y2: 13, stroke: COLORS[p], "stroke-width": 2.4 });
      else if (shape === "diamond") mk(g, "path", { d: diamond(lx + 6, 13, 5), fill: COLORS[p] });
      else mk(g, "circle", { cx: lx + 6, cy: 13, r: 4, fill: COLORS[p] });
      const t = mk(g, "text", { x: lx + (shape === "line" ? 19 : 15), y: 17, fill: INK }, lab);
      lx += (shape === "line" ? 19 : 15) + lab.length * 6.1 + 14;
    });
    return { svg: svg, g: mk(svg, "g", { "font-family": "inherit", "font-size": 11.5 }) };
  }
  const lin = (d0, d1, r0, r1) => (v) => r0 + (v - d0) / (d1 - d0) * (r1 - r0);

  /* ---- Figure 3: deployments relative to random (log scale) ---- */
  (function () {
    const pols = ["most_edge", "gray_los_wide", "ray_frontier", "expected_view"];
    const ly = lin(Math.log(0.12), Math.log(1.6), Y0, Y1), y = (v) => ly(Math.log(v));
    const cx = (i) => X0 + (X1 - X0) * (i + 0.5) / pols.length;
    const f = frame("chart-rel", { y: y, yticks: [0.125, 0.25, 0.5, 1], ylabel: "deployments / random",
      xticks: pols.map((p, i) => [cx(i), LABEL[p]]) });
    if (!f) return;
    mk(f.g, "line", { x1: X0, x2: X1, y1: y(1), y2: y(1), stroke: MUTED, "stroke-width": 1.2, "stroke-dasharray": "5 4" });
    mk(f.g, "text", { x: X1, y: y(1) - 6, "text-anchor": "end", fill: MUTED }, "random = 1");
    const HALF = 36, rand = rng(7);
    pols.forEach((p, i) => {
      const d = D.rel[p], x = cx(i), base = i * 260;
      const dens = (v) => {                       // violin half-width at value v (linear interpolation)
        const t = (v - d.ys[0]) / (d.ys[d.ys.length - 1] - d.ys[0]) * (d.ys.length - 1);
        const k = Math.max(0, Math.min(d.ys.length - 2, Math.floor(t)));
        return d.dens[k] + (d.dens[k + 1] - d.dens[k]) * (t - k);
      };
      // 1) the 300 runs, scattered inside the shape they will form
      d.vals.forEach((v) => {
        const w = HALF * Math.max(0.12, dens(v)) * 0.86;
        later(mk(f.g, "circle", { cx: (x + (rand() * 2 - 1) * w).toFixed(1), cy: y(v).toFixed(1), r: 1.7,
                                  fill: COLORS[p], "fill-opacity": 0.55 }), "d", base + rand() * 650);
      });
      // 2) then the spread: violin outline, box and median
      const after = base + 950;
      let path = "";
      d.ys.forEach((v, k) => { path += (k ? "L" : "M") + (x + HALF * d.dens[k]).toFixed(1) + " " + y(v).toFixed(1); });
      for (let k = d.ys.length - 1; k >= 0; k--) path += "L" + (x - HALF * d.dens[k]).toFixed(1) + " " + y(d.ys[k]).toFixed(1);
      later(mk(f.g, "path", { d: path + "Z", fill: COLORS[p], "fill-opacity": 0.22, stroke: COLORS[p], "stroke-width": 1 }), "fade", after);
      const box = later(mk(f.g, "g", {}), "fade", after + 250);
      mk(box, "line", { x1: x, x2: x, y1: y(d.lo), y2: y(d.hi), stroke: "#52514e", "stroke-width": 1.2 });
      mk(box, "rect", { x: x - 7, width: 14, y: y(d.q3), height: y(d.q1) - y(d.q3), fill: "#fff", stroke: "#52514e", "stroke-width": 1.2 });
      mk(box, "line", { x1: x - 7, x2: x + 7, y1: y(d.med), y2: y(d.med), stroke: INK, "stroke-width": 2 });
      mk(box, "text", { x: x + 12, y: y(d.med) + 4, fill: INK, "font-weight": 600 }, d.med.toFixed(2));
    });
  })();

  /* ---- extra: mean coverage after each deployment ---- */
  (function () {
    const pols = ["random", "most_edge", "gray_los_wide", "ray_frontier"];
    const XM = 45, x = lin(0, XM, X0, X1), y = lin(0, 1, Y0, Y1);
    const f = frame("chart-cov", { y: y, yticks: [0, 0.25, 0.5, 0.75, 1], yfmt: (v) => Math.round(v * 100) + "%",
      ylabel: "map seen", xlabel: "deployments", xticks: [0, 10, 20, 30, 40].map((v) => [x(v), String(v)]),
      legend: pols.map((p) => [p, LABEL[p], "line"]) });
    if (!f) return;
    mk(f.g, "line", { x1: X0, x2: X1, y1: y(0.9), y2: y(0.9), stroke: MUTED, "stroke-width": 1, "stroke-dasharray": "5 4" });
    mk(f.g, "text", { x: X1, y: y(0.9) + 15, "text-anchor": "end", fill: MUTED }, "90% seen");
    pols.forEach((p, i) => {
      const d = D.cov[p].slice(0, XM + 1).map((v, k) => (k ? "L" : "M") + x(k).toFixed(1) + " " + y(v).toFixed(1)).join("");
      later(mk(f.g, "path", { d: d, fill: "none", stroke: COLORS[p], "stroke-width": p === "ray_frontier" ? 3 : 2,
                              "stroke-linejoin": "round", pathLength: 1 }), "line", i * 260);
    });
  })();

  /* ---- Figure 4: mean deployments on each map ---- */
  (function () {
    const pols = ["random", "gray_los_wide", "ray_frontier"], n = D.permap.random.length;
    const x = lin(-0.8, n - 0.2, X0, X1), y = lin(0, 70, Y0, Y1);
    const f = frame("chart-permap", { y: y, yticks: [0, 20, 40, 60], ylabel: "deployments",
      xlabel: "30 maps, sorted by random's mean",
      legend: pols.map((p) => [p, LABEL[p], p === "ray_frontier" ? "diamond" : "dot"]) });
    if (!f) return;
    const STEP = 55, spread = n * STEP + 250;
    const lines = mk(f.g, "g", {}), dots = mk(f.g, "g", {});
    pols.forEach((p) => D.permap[p].forEach((m, i) => {
      // 1) the means sweep in from left to right
      const el = p === "ray_frontier"
        ? mk(dots, "path", { d: diamond(x(i), y(m.mean), 4.6), fill: COLORS[p], stroke: "#fff", "stroke-width": 0.6 })
        : mk(dots, "circle", { cx: x(i), cy: y(m.mean), r: 3.2, fill: COLORS[p], stroke: "#fff", "stroke-width": 0.6 });
      later(el, "d", i * STEP);
      // 2) then the best-to-worst range of each
      later(mk(lines, "line", { x1: x(i), x2: x(i), y1: y(m.min), y2: y(m.max), stroke: COLORS[p],
                                "stroke-width": 1.6, "stroke-opacity": 0.38 }), "fade", spread + i * 18);
    }));
  })();

  /* ---- Figure 5: random's spread from one fixed start ---- */
  (function () {
    const n = D.rvar.length;
    const x = lin(-0.6, n - 0.4, X0, X1), y = lin(0, 70, Y0, Y1);
    const f = frame("chart-rvar", { y: y, yticks: [0, 20, 40, 60], ylabel: "deployments",
      xlabel: "map id (one fixed start point)", xticks: D.rvar.map((m, i) => [x(i), m.map]),
      legend: [["random", "random (30 seeds)", "dot"], ["ray_frontier", LABEL.ray_frontier, "diamond"]] });
    if (!f) return;
    const rand = rng(3), w = (x(1) - x(0)) * 0.2;
    D.rvar.forEach((m, i) => {
      // 1) the 30 random runs splatter in
      m.vals.forEach((v) => later(mk(f.g, "circle", { cx: (x(i) + (rand() * 2 - 1) * w).toFixed(1), cy: y(v), r: 3,
        fill: COLORS.random, "fill-opacity": 0.65 }), "d", rand() * 1000));
      // 2) then the rule's single run from the same start
      later(mk(f.g, "path", { d: diamond(x(i), y(m.main), 6.5), fill: COLORS.ray_frontier, stroke: "#fff", "stroke-width": 1 }),
            "d", 1250 + i * 110);
    });
  })();

  const figs = Array.from(document.querySelectorAll("figure.chart"));
  if (!("IntersectionObserver" in window)) { figs.forEach((el) => el.classList.add("in")); return; }
  const io = new IntersectionObserver((es) => es.forEach((e) => {
    if (e.isIntersecting) { io.unobserve(e.target); e.target.classList.add("in"); }
  }), { threshold: 0.45 });
  figs.forEach((el) => io.observe(el));
})();
