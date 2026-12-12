// Build HTML from the doc modules, check every page for overflow, then print to PDF.
const fs = require('fs');
const path = require('path');
const { chromium } = require('playwright');
const OUT = path.resolve(__dirname, '..');
const DOCS = (process.argv[2] || 'docs,workflow,hosting').split(',');
const NAMES = { docs: 'DataDesk-Docs', workflow: 'DataDesk-Workflow', hosting: 'DataDesk-Hosting-and-Tools' };

(async () => {
  const browser = await chromium.launch();
  const page = await browser.newPage();
  for (const d of DOCS) {
    delete require.cache[require.resolve(`./${d}.js`)];
    const html = require(`./${d}.js`)();
    const htmlPath = path.join(OUT, `${NAMES[d]}.html`);
    fs.writeFileSync(htmlPath, html);
    await page.goto('file://' + htmlPath);
    await page.evaluate(() => document.fonts.ready);
    const problems = await page.evaluate(() => [...document.querySelectorAll('.content')].map((c, i) => {
      const over = c.scrollHeight - c.clientHeight;
      const wide = [...c.querySelectorAll('*')].filter((e) => e.scrollWidth > e.clientWidth + 2 && getComputedStyle(e).overflow !== 'visible').length;
      const room = c.clientHeight - [...c.children].reduce((m, e) => Math.max(m, e.offsetTop + e.offsetHeight - c.offsetTop), 0);
      return { page: i + 1, over, wide, room };
    }));
    for (const p of problems) {
      const flag = p.over > 1 ? 'OVERFLOW' : p.room > 250 ? 'sparse' : '';
      console.log(`${NAMES[d]} p${p.page}: over=${p.over}px room=${p.room}px ${flag}`);
    }
    await page.pdf({ path: path.join(OUT, `${NAMES[d]}.pdf`), format: 'A4', printBackground: true, preferCSSPageSize: true });
  }
  await browser.close();
})();
