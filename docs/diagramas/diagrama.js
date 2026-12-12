// diagrama.js - desenha as ligacoes (setas) entre caixas de um diagrama HTML.
//
// Como usar numa pagina:
//   <div class="quadro"> ... caixas com id ... </div>
//   <script type="application/json" id="ligacoes">[
//     {"de": "cliente", "para": "pedido", "rotulo": "faz", "card": ["1", "N"]},
//     {"de": "a", "para": "b", "estilo": "forte tracejada", "seta": true, "rota": "baixo", "folga": 40}
//   ]</script>
//   <script src="diagrama.js"></script>
//
// A posicao das caixas vem do proprio layout (CSS); este script so mede e liga.
// Assim da para mexer no HTML a vontade sem recalcular coordenadas na mao.
(function () {
  const NS = "http://www.w3.org/2000/svg";
  const quadro = document.querySelector(".quadro");
  const lista = JSON.parse(document.getElementById("ligacoes").textContent);

  function caixa(id) {
    const el = document.getElementById(id);
    if (!el) throw new Error("caixa nao encontrada: " + id);
    const r = el.getBoundingClientRect(), q = quadro.getBoundingClientRect();
    return { x: r.left - q.left, y: r.top - q.top, w: r.width, h: r.height,
             cx: r.left - q.left + r.width / 2, cy: r.top - q.top + r.height / 2 };
  }

  // Ponto na borda da caixa na direcao de (px, py): onde a linha "sai" da caixa.
  function borda(c, px, py) {
    const dx = px - c.cx, dy = py - c.cy;
    if (dx === 0 && dy === 0) return { x: c.cx, y: c.cy };
    const sx = (c.w / 2) / Math.abs(dx || 1e-9), sy = (c.h / 2) / Math.abs(dy || 1e-9);
    const s = Math.min(sx, sy);
    return { x: c.cx + dx * s, y: c.cy + dy * s };
  }

  function el(tag, attrs, pai) {
    const e = document.createElementNS(NS, tag);
    for (const k in attrs) e.setAttribute(k, attrs[k]);
    pai.appendChild(e);
    return e;
  }

  function desenhar() {
    const svg = el("svg", { class: "setas" }, quadro);
    const defs = el("defs", {}, svg);
    for (const [id, cor] of [["ponta", "#6d6d77"], ["ponta-forte", "#ff7a1a"]]) {
      const m = el("marker", { id, viewBox: "0 0 10 10", refX: 9, refY: 5, markerWidth: 8, markerHeight: 8, orient: "auto-start-reverse" }, defs);
      el("path", { d: "M0,0 L10,5 L0,10 z", fill: cor, stroke: "none" }, m);
    }

    for (const l of lista) {
      const a = caixa(l.de), b = caixa(l.para);
      let pts;
      if (l.rota === "baixo" || l.rota === "cima") {
        // cotovelo: sai por baixo (ou por cima) de A, anda na horizontal, entra por baixo (cima) de B
        const baixo = l.rota === "baixo", folga = l.folga || 40;
        const ya = baixo ? a.y + a.h : a.y, yb = baixo ? b.y + b.h : b.y;
        const yv = baixo ? Math.max(ya, yb) + folga : Math.min(ya, yb) - folga;
        pts = [{ x: a.cx, y: ya }, { x: a.cx, y: yv }, { x: b.cx, y: yv }, { x: b.cx, y: yb }];
      } else {
        // reto; se as caixas estao alinhadas, a linha sai do meio da parte que se sobrepoe
        const sobX = Math.min(a.x + a.w, b.x + b.w) - Math.max(a.x, b.x);
        const sobY = Math.min(a.y + a.h, b.y + b.h) - Math.max(a.y, b.y);
        if (sobX > 30) {
          const x = (Math.max(a.x, b.x) + Math.min(a.x + a.w, b.x + b.w)) / 2;
          pts = a.cy < b.cy ? [{ x, y: a.y + a.h }, { x, y: b.y }] : [{ x, y: a.y }, { x, y: b.y + b.h }];
        } else if (sobY > 20) {
          const y = (Math.max(a.y, b.y) + Math.min(a.y + a.h, b.y + b.h)) / 2;
          pts = a.cx < b.cx ? [{ x: a.x + a.w, y }, { x: b.x, y }] : [{ x: a.x, y }, { x: b.x + b.w, y }];
        } else {
          pts = [borda(a, b.cx, b.cy), borda(b, a.cx, a.cy)];
        }
      }

      const forte = (l.estilo || "").includes("forte");
      const p = el("path", { d: "M" + pts.map(p => p.x + "," + p.y).join(" L"), class: l.estilo || "" }, svg);
      if (l.seta) p.setAttribute("marker-end", forte ? "url(#ponta-forte)" : "url(#ponta)");

      // cardinalidades perto de cada ponta ("1", "N"...)
      if (l.card) {
        const ends = [[pts[0], pts[1]], [pts[pts.length - 1], pts[pts.length - 2]]];
        l.card.forEach((txt, i) => {
          if (!txt) return;
          const [p0, p1] = ends[i];
          const len = Math.hypot(p1.x - p0.x, p1.y - p0.y) || 1;
          const ux = (p1.x - p0.x) / len, uy = (p1.y - p0.y) / len;
          const t = el("text", { class: "card", x: p0.x + ux * 16 - uy * 12, y: p0.y + uy * 16 + ux * 12 + 5, "text-anchor": "middle" }, svg);
          t.textContent = txt;
        });
      }

      // rotulo numa "pilula" no meio do caminho
      if (l.rotulo) {
        let tot = 0; const seg = [];
        for (let i = 1; i < pts.length; i++) { const d = Math.hypot(pts[i].x - pts[i - 1].x, pts[i].y - pts[i - 1].y); seg.push(d); tot += d; }
        let alvo = tot / 2, i = 0;
        while (alvo > seg[i]) { alvo -= seg[i]; i++; }
        const f = alvo / seg[i];
        const mx = pts[i].x + (pts[i + 1].x - pts[i].x) * f, my = pts[i].y + (pts[i + 1].y - pts[i].y) * f;
        const t = el("text", { x: mx, y: my + 4.5, "text-anchor": "middle" }, svg);
        t.textContent = l.rotulo;
        const bb = t.getBBox();
        const r = el("rect", { class: "pilula", x: bb.x - 8, y: bb.y - 4, width: bb.width + 16, height: bb.height + 8, rx: 11 }, svg);
        svg.insertBefore(r, t);
      }
    }
    document.body.dataset.pronto = "1"; // o render.cjs espera isso antes da foto
  }

  // espera as fontes (o tamanho das caixas depende delas)
  (document.fonts ? document.fonts.ready : Promise.resolve()).then(desenhar);
})();
