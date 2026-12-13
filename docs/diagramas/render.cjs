// render.cjs - transforma cada diagrama HTML desta pasta em PNG (docs/img/).
// Uso (na raiz do projeto):  node docs/diagramas/render.cjs
// Precisa do Playwright (npm i -D playwright && npx playwright install chromium).
const { chromium } = require("playwright");
const fs = require("fs");
const path = require("path");

const pasta = __dirname;
const saida = path.join(pasta, "..", "img");
fs.mkdirSync(saida, { recursive: true });

(async () => {
  const browser = await chromium.launch();
  // deviceScaleFactor 2 = imagem nítida em tela retina e no zoom do GitHub
  const page = await browser.newPage({ viewport: { width: 1900, height: 1000 }, deviceScaleFactor: 2 });
  const alvo = process.argv[2]; // opcional: só um arquivo
  for (const arq of fs.readdirSync(pasta).filter(f => f.endsWith(".html") && (!alvo || f.includes(alvo)))) {
    await page.goto("file://" + path.join(pasta, arq));
    await page.waitForSelector("body[data-pronto='1']", { timeout: 45000 });
    const png = path.join(saida, arq.replace(".html", ".png"));
    await page.locator(".quadro").screenshot({ path: png });
    console.log("ok", path.relative(process.cwd(), png));
  }
  await browser.close();
})();
