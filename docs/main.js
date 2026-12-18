(function () {
  "use strict";
  const D = window.A2_DATA;
  const REDUCED = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  const $ = (s, el) => (el || document).querySelector(s);
  const $$ = (s, el) => Array.from((el || document).querySelectorAll(s));
  const clamp = (v) => Math.max(0, Math.min(1, v));

  /* ---------- scroll reveal, wipes, bars, count-up ---------- */
  function onceVisible(els, fn, threshold) {
    if (!("IntersectionObserver" in window)) { els.forEach(fn); return; }
    const io = new IntersectionObserver((entries) => {
      entries.forEach((e) => { if (e.isIntersecting) { io.unobserve(e.target); fn(e.target); } });
    }, { threshold: threshold || 0.15 });
    els.forEach((el) => io.observe(el));
  }
  onceVisible($$(".reveal"), (el) => el.classList.add("in"), 0.08);
  onceVisible($$(".wipe"), (el) => el.classList.add("in"), 0.25);

  function countUp(el) {
    const to = +el.dataset.count, from = +el.dataset.from, dec = +el.dataset.dec;
    const pre = el.dataset.prefix || "", suf = el.dataset.suffix || "";
    const show = (v) => { el.textContent = pre + v.toFixed(dec) + suf; };
    if (REDUCED) { show(to); return; }
    const t0 = performance.now(), dur = 1400;
    (function tick(now) {
      const p = clamp((now - t0) / dur), e = 1 - Math.pow(1 - p, 3);
      show(from + (to - from) * e);
      if (p < 1) requestAnimationFrame(tick);
    })(t0);
  }
  onceVisible($$(".num[data-count]"), countUp, 0.6);

  const bars = $("#bars");
  if (bars) {
    const max = 44;
    $$(".row", bars).forEach((r) => { $("b", r).textContent = (+r.dataset.mean).toFixed(1); });
    onceVisible([bars], () => {
      bars.classList.add("in");
      $$(".row", bars).forEach((r) => {
        const mean = +r.dataset.mean, waste = +r.dataset.waste;
        $(".use", r).style.width = ((mean - waste) / max * 100) + "%";
        $(".waste", r).style.width = (waste / max * 100) + "%";
        if (!waste) { $(".waste", r).style.display = "none"; $(".use", r).style.borderRadius = "4px"; }
      });
    }, 0.4);
  }

  /* ---------- GIFs ---------- */
  const restart = $("#restart-pair");
  if (restart) restart.addEventListener("click", () => {
    ["#gif-random", "#gif-ours"].forEach((id) => {
      const img = $(id), src = img.getAttribute("src").split("?")[0];
      img.src = src + "?r=" + Date.now();
    });
  });
  function tabs(boxId, imgId, noteId) {
    const box = $(boxId), img = $(imgId), note = noteId && $(noteId);
    if (!box) return;
    box.addEventListener("click", (e) => {
      const b = e.target.closest("button");
      if (!b) return;
      $$("button", box).forEach((x) => x.classList.toggle("on", x === b));
      img.src = "assets/gifs/" + b.dataset.src;
      if (note) note.textContent = b.dataset.note || "";
    });
  }
  tabs("#tabs-five", "#gif-five", "#note-five");
  tabs("#tabs-early", "#gif-early");
  const det = $("details");
  if (det) det.addEventListener("toggle", () => {   // load the hidden GIF only when opened
    const img = $("#gif-early");
    if (det.open && !img.getAttribute("src")) img.src = img.dataset.base + img.dataset.first;
  });

  /* ---------- Part I: the six route pairs for n = 2 ---------- */
  (function perm() {
    const box = $("#perm");
    if (!box) return;
    const orders = ["12|", "21|", "1|2", "2|1", "|12", "|21"];
    const toks = {}; $$(".tok", box).forEach((t) => { toks[t.dataset.t] = t; });
    const v = (c) => "<i>v</i><sub>" + c + "</sub>";
    const says = (r, s) => "<i>R</i><sub>" + r + "</sub> " +
      (s.length === 2 ? "visits " + v(s[0]) + " then " + v(s[1]) : s.length ? "visits " + v(s) : "stays at the depot");
    const pairs = $("#perm-pairs");
    pairs.innerHTML = orders.map((o) => "<span>" + o + "</span>").join("");
    let i = 0;
    function show() {
      const o = orders[i];
      o.split("").forEach((c, slot) => { toks[c].style.transform = "translateX(" + slot * 56 + "px)"; });
      const [a, b] = o.split("|");
      $("#perm-read").innerHTML = says(1, a) + ", &nbsp;" + says(2, b);
      $$("span", pairs).forEach((el, k) => el.classList.toggle("on", k === i));
    }
    show();
    if (!REDUCED) setInterval(() => { i = (i + 1) % orders.length; show(); }, 1900);
  })();

  if (!D) return;

  /* ---------- Figure 1: scoring three candidates on the toy map ---------- */
  (function fig1() {
    const svg = $("#fig1-svg");
    if (!svg) return;
    const F = D.fig1, C = 40, NS = "http://www.w3.org/2000/svg";
    const mk = (tag, attrs, parent) => {
      const el = document.createElementNS(NS, tag);
      for (const k in attrs) el.setAttribute(k, attrs[k]);
      (parent || svg).appendChild(el);
      return el;
    };
    const COL = { ".": "#f6f5f1", "#": "#1e1e1e", "?": "#bdbcb7" };
    const cells = mk("g", {}), fill = mk("g", {}), lines = mk("g", {}), marks = mk("g", {});
    F.rows.forEach((row, y) => row.split("").forEach((ch, x) => {
      const t = ch === "#" || ch === "?" ? ch : ".";
      mk("rect", { x: x * C, y: y * C, width: C, height: C, fill: COL[t], stroke: "#fff", "stroke-width": 1 }, cells);
    }));
    F.agents.forEach(([x, y]) => mk("circle", { cx: x * C + C / 2, cy: y * C + C / 2, r: 13, fill: "#e07b00", stroke: "#0b0b0b", "stroke-width": 1.4 }, marks));
    const cand = {};
    Object.keys(F.cands).forEach((k) => {
      const [x, y] = F.cands[k].pos;
      const g = mk("g", { class: "cand" }, marks);
      mk("circle", { cx: x * C + C / 2, cy: y * C + C / 2, r: 18, fill: "#fff", stroke: "#0b0b0b", "stroke-width": 1.6 }, g);
      const t = mk("text", { x: x * C + C / 2, y: y * C + C / 2 + 6, "text-anchor": "middle", "font-size": 17, "font-weight": 700, "font-family": "Arial, sans-serif", fill: "#0b0b0b" }, g);
      t.textContent = k;
      cand[k] = g;
    });
    const star = mk("path", { d: starPath(0, 0, 15, 6.4), fill: "#e07b00", stroke: "#0b0b0b", "stroke-width": 1.2, opacity: 0 }, marks);

    const stage = $("#fig1-stage"), table = $("#fig1-table");
    const row = (k) => $('tr[data-k="' + k + '"]', table);
    const wColor = (w) => {
      const k = Math.round(Math.log(w) / Math.log(0.3));
      return ["#1f4e9c", "#5f8fd0", "#a9c3e8", "#b6bfce"][Math.min(k, 3)];
    };
    const mid = ([x, y]) => [x * C + C / 2, y * C + C / 2];
    let gen = 0, placed = null;
    const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

    function clearOverlay() { fill.innerHTML = ""; lines.innerHTML = ""; }
    function select(k) {
      Object.keys(cand).forEach((j) => {
        cand[j].classList.toggle("dim", !!k && j !== k);
        $("circle", cand[j]).setAttribute("stroke-width", j === k ? 3.6 : 1.6);
      });
      $$("tbody tr", table).forEach((tr) => tr.classList.toggle("active", tr.dataset.k === k));
    }
    function resetAll() {
      clearOverlay(); select(null); star.setAttribute("opacity", 0); star.classList.remove("pop");
      if (placed) { marks.removeChild(placed); placed = null; }
      Object.keys(cand).forEach((j) => { cand[j].style.opacity = ""; });
      $$("tbody tr", table).forEach((tr) => {
        tr.classList.remove("win");
        $(".r", tr).textContent = $(".f", tr).textContent = $(".s", tr).textContent = "–";
        $(".star", tr).textContent = "";
      });
    }
    function blockedRay(k) {
      const [cx, cy] = mid(F.cands[k].pos), [wx, wy] = mid(F.blocked.wall), [tx, ty] = mid(F.blocked.target);
      mk("line", { x1: cx, y1: cy, x2: wx, y2: wy, stroke: "#0b0b0b", "stroke-width": 1.8, pathLength: 1, class: "ray" }, lines);
      mk("line", { x1: wx, y1: wy, x2: tx, y2: ty, stroke: "#0b0b0b", "stroke-width": 1.5, "stroke-dasharray": "2 5" }, lines);
      mk("path", { d: "M-8 -8L8 8M-8 8L8 -8", transform: "translate(" + wx + " " + wy + ")", stroke: "#d8392b", "stroke-width": 4, "stroke-linecap": "round", fill: "none" }, lines);
    }
    function rayCell([x, y, w]) {
      mk("rect", { x: x * C, y: y * C, width: C, height: C, fill: wColor(w), stroke: "#fff", "stroke-width": 1 }, fill);
      const lab = { 0: "1", 1: ".3", 2: ".09" }[Math.round(Math.log(w) / Math.log(0.3))];
      if (lab) {
        const t = mk("text", { x: x * C + C / 2, y: y * C + C / 2 + 5, "text-anchor": "middle", "font-size": 13, "font-family": "Arial, sans-serif", fill: lab === "1" ? "#fff" : "#0b0b0b", opacity: lab === "1" ? 0.95 : 0.75 }, fill);
        t.textContent = lab;
      }
    }
    function frontierCell(k, p) {
      const [cx, cy] = mid(F.cands[k].pos), [x, y] = mid(p);
      mk("rect", { x: p[0] * C, y: p[1] * C, width: C, height: C, fill: "#118a5e", stroke: "#fff", "stroke-width": 1 }, fill);
      mk("line", { x1: cx, y1: cy, x2: x, y2: y, stroke: "#118a5e", "stroke-width": 1.8, pathLength: 1, class: "ray" }, lines);
    }
    function finish() {
      const [bx, by] = mid(F.cands[F.best].pos);
      star.setAttribute("transform", "translate(" + (bx + 24) + " " + (by - 24) + ")");
      star.setAttribute("opacity", 1); star.classList.add("pop");
      row(F.best).classList.add("win"); $(".star", row(F.best)).textContent = "★";
    }
    function showAll(k) {          // the finished overlay of one candidate, drawn at once
      clearOverlay(); select(k);
      F.cands[k].cells.forEach(rayCell); blockedRay(k);
      F.cands[k].seen.forEach((p) => frontierCell(k, p));
    }
    function place(k) {            // the new agent lands on the chosen corner
      const [x, y] = mid(F.cands[k].pos);
      star.setAttribute("opacity", 0); cand[k].style.opacity = 0;
      placed = mk("circle", { cx: x, cy: y, r: 13, fill: "#e07b00", stroke: "#0b0b0b", "stroke-width": 1.4, class: "pop" }, marks);
    }
    const byDist = (k) => {
      const [cx, cy] = F.cands[k].pos;
      return F.cands[k].cells.slice().sort((a, b) =>
        Math.hypot(a[0] - cx, a[1] - cy) - Math.hypot(b[0] - cx, b[1] - cy));
    };

    function staticFinal() {       // reduced motion: the finished picture, no loop
      resetAll();
      Object.keys(F.cands).forEach((k) => {
        const c = F.cands[k];
        $(".r", row(k)).textContent = c.ray.toFixed(1); $(".f", row(k)).textContent = c.frontier;
        $(".s", row(k)).textContent = c.score.toFixed(1);
      });
      showAll(F.best); finish();
      stage.textContent = F.best + " has the best total, so the next agent goes to " + F.best + ".";
    }

    async function play() {
      const me = ++gen, alive = () => me === gen;
      while (alive()) {
        resetAll();
        stage.textContent = "What the team knows. A, B and C are the options for the next agent.";
        await sleep(2200); if (!alive()) return;
        for (const k of ["B", "A", "C"]) {
          const c = F.cands[k], r = row(k);
          clearOverlay(); select(k);
          stage.textContent = k + ": rays into the unknown (a guess).";
          if (k === F.best) { blockedRay(k); await sleep(700); if (!alive()) return; }
          let sum = 0;
          const order = byDist(k);
          if (!order.length) {
            stage.textContent = k + ": every ray hits a seen wall, so the guess is 0.";
            await sleep(1500); if (!alive()) return;
          }
          for (const cell of order) {
            rayCell(cell); sum += cell[2]; $(".r", r).textContent = sum.toFixed(1);
            await sleep(26); if (!alive()) return;
          }
          $(".r", r).textContent = c.ray.toFixed(1);
          await sleep(900); if (!alive()) return;
          stage.textContent = k + ": frontier cells it can already see (certain).";
          let n = 0; $(".f", r).textContent = 0;
          for (const p of c.seen) {
            frontierCell(k, p); $(".f", r).textContent = ++n;
            await sleep(260); if (!alive()) return;
          }
          await sleep(600); if (!alive()) return;
          $(".s", r).textContent = c.score.toFixed(1);
          stage.textContent = k + " scores " + c.ray.toFixed(1) + " + " + c.frontier + " = " + c.score.toFixed(1) + ".";
          await sleep(1700); if (!alive()) return;
        }
        showAll(F.best); finish();
        stage.textContent = "Back to " + F.best + ": " + F.cands[F.best].score.toFixed(1) + " is the best total.";
        await sleep(3200); if (!alive()) return;
        clearOverlay(); select(null); place(F.best);
        stage.textContent = "The next agent is placed at " + F.best + ".";
        await sleep(4200);
      }
    }
    $("#fig1-replay").addEventListener("click", () => { REDUCED ? staticFinal() : play(); });
    if (REDUCED) staticFinal(); else onceVisible([svg], play, 0.35);
  })();

  function starPath(cx, cy, R, r) {
    let d = "";
    for (let i = 0; i < 10; i++) {
      const a = -Math.PI / 2 + i * Math.PI / 5, rad = i % 2 ? r : R;
      d += (i ? "L" : "M") + (cx + rad * Math.cos(a)).toFixed(2) + " " + (cy + rad * Math.sin(a)).toFixed(2);
    }
    return d + "Z";
  }

  /* ---------- Figure 2: one run, decision by decision ---------- */
  (function fig2() {
    const cv = $("#fig2-canvas");
    if (!cv) return;
    const F = D.fig2, n = F.steps.length, W = F.w, H = F.h;
    const ctx = cv.getContext("2d"), S = cv.width / W;
    const RGB = { "?": [140, 140, 140], ".": [217, 237, 232], "#": [31, 36, 43] }, FLASH = [255, 209, 60];
    const T = { reveal: 800, cands: 500, pick: 700, hold: 700 };
    const STEP = T.reveal + T.cands + T.pick + T.hold, END = 3800, TOTAL = n * STEP + END;
    const vmax = Math.max.apply(null, F.steps.map((s) => s.score));
    const blues = (v) => {
      const p = clamp(v / vmax), a = [247, 251, 255], b = [8, 69, 148];
      return "rgb(" + a.map((x, i) => Math.round(x + (b[i] - x) * Math.pow(p, 0.8))).join(",") + ")";
    };
    const gridOf = (i) => (i < n ? F.steps[i].grid : F.final.grid);
    const agentsOf = (i) => (i < n ? F.steps[i].agents : F.final.agents);
    const el = { title: $("#fig2-title"), n: $("#fig2-n"), score: $("#fig2-score"), nw: $("#fig2-new"),
                 cov: $("#fig2-cov"), bar: $("#fig2-bar"), play: $("#fig2-play"), slider: $("#fig2-slider") };
    el.slider.max = n;
    let t = 0, playing = !REDUCED, last = 0, shown = -1;

    function draw(i, local) {
      const g = gridOf(i), prev = i > 0 ? gridOf(i - 1) : null;
      const a = prev ? clamp(local / T.reveal) : 1;
      for (let k = 0; k < g.length; k++) {
        let c = RGB[g[k]];
        if (prev && prev[k] !== g[k] && a < 1) {
          const from = a < 0.35 ? RGB[prev[k]] : FLASH, to = a < 0.35 ? FLASH : c;
          const p = a < 0.35 ? a / 0.35 : (a - 0.35) / 0.65;
          c = from.map((v, j) => Math.round(v + (to[j] - v) * p));
        }
        ctx.fillStyle = "rgb(" + c[0] + "," + c[1] + "," + c[2] + ")";
        ctx.fillRect((k % W) * S, Math.floor(k / W) * S, S + 0.5, S + 0.5);
      }
      const dot = (x, y, r) => { ctx.beginPath(); ctx.arc((x + 0.5) * S, (y + 0.5) * S, r, 0, 6.2832); };
      if (i < n) {
        const st = F.steps[i], ca = clamp((local - T.reveal) / T.cands);
        if (ca > 0) {
          ctx.globalAlpha = ca; ctx.lineWidth = 1.6; ctx.strokeStyle = "#0b0b0b";
          st.cands.forEach(([x, y, s]) => { dot(x, y, S * 0.52); ctx.fillStyle = blues(s); ctx.fill(); ctx.stroke(); });
          ctx.globalAlpha = 1;
        }
      }
      const ag = agentsOf(i);
      ctx.fillStyle = "#eb6834";
      ag.slice(1).forEach(([x, y], j) => {
        const isNew = prev && j === ag.length - 2;       // the agent placed by the previous decision
        dot(x, y, S * (isNew ? 0.42 + 0.5 * (1 - a) : 0.42)); ctx.fill();
      });
      ctx.fillStyle = "#e34948";
      ctx.fillRect((F.depot[0] - 0.1) * S, (F.depot[1] - 0.1) * S, S * 1.2, S * 1.2);
      if (i < n) {
        const st = F.steps[i], p = clamp((local - T.reveal - T.cands) / T.pick);
        if (p > 0) {
          const e = 1 + 2.70158 * Math.pow(p - 1, 3) + 1.70158 * Math.pow(p - 1, 2);   // ease-out-back
          const R = S * 1.75 * e;
          ctx.save();
          ctx.translate((st.chosen[0] + 0.5) * S, (st.chosen[1] + 0.5) * S);
          ctx.fillStyle = "#eda100"; ctx.strokeStyle = "#0b0b0b"; ctx.lineWidth = 2;
          const path = new Path2D(starPath(0, 0, R, R * 0.43));
          ctx.fill(path); ctx.stroke(path);
          ctx.restore();
        }
      }
    }
    function panel(i) {
      if (i === shown) return;
      shown = i;
      const pct = (v) => Math.round(v * 100) + "%";
      if (i < n) {
        const st = F.steps[i];
        el.title.textContent = "Decision " + (i + 1) + " of " + n;
        el.n.textContent = st.cands.length; el.score.textContent = st.score.toFixed(1);
        el.nw.textContent = i ? "+" + F.steps[i - 1].new + " from the last agent" : "–";
        el.cov.textContent = pct(st.cov); el.bar.style.width = pct(st.cov);
      } else {
        el.title.textContent = "Covered with " + n + " agents";
        el.n.textContent = "–"; el.score.textContent = "–";
        el.nw.textContent = "+" + F.steps[n - 1].new + " from the last agent";
        el.cov.textContent = "100%"; el.bar.style.width = "100%";
      }
      el.slider.value = i;
    }
    function render() {
      const i = Math.min(n, Math.floor(t / STEP));
      draw(i, t - i * STEP); panel(i);
    }
    function loop(now) {
      if (playing) {
        t += Math.min(100, now - last);
        if (t >= TOTAL) t = 0;
        render();
      }
      last = now;
      requestAnimationFrame(loop);
    }
    function setPlaying(p) { playing = p; el.play.textContent = p ? "Pause" : "Play"; }
    el.play.addEventListener("click", () => setPlaying(!playing));
    el.slider.addEventListener("input", () => {
      setPlaying(false);
      const i = +el.slider.value;
      t = i * STEP + (i < n ? STEP - 1 : END - 1);     // show the decision with its pick made
      render();
    });
    if (REDUCED) { setPlaying(false); t = n * STEP + 1; }
    render();
    onceVisible([cv], () => { last = performance.now(); requestAnimationFrame(loop); }, 0.3);
  })();
})();
