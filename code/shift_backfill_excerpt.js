// Excerpt from a Tampermonkey userscript that backfills shift-level labor reports.
// Internal hostnames, report names, and parameter values are removed.
// The full script runs read-only in the user's own logged-in browser session.

// Some report tools build their CSV export in the browser (a blob: URL), so there is
// no CSV endpoint to request. Instead, fetch the HTML report and read the table cells
// by their stable CSS classes rather than by visible header text, which can change.
const COLS = [
  ['Actual Volume', 'actualVolume'],
  ['Actual Hours',  'actualTimeSeconds'],   // class name says seconds; cell shows hours
  ['Actual Rate',   'actualProductivity'],
  ['Plan Rate',     'planProductivity'],
  ['% to Plan',     'ratioToPlan']
];
const num = s => (s || '').replace(/[,%\s]/g, '');

function parseReport(html) {
  const doc = new DOMParser().parseFromString(html, 'text/html');
  const txt = el => (el ? el.textContent : '').replace(/\s+/g, ' ').trim();
  const rows = [];
  let main = '', core = '';                       // carried down because of rowspan
  doc.querySelectorAll('tr').forEach(tr => {
    if (!tr.querySelector('td.actualVolume')) return;
    const m = tr.querySelector('td.mainProcess'); if (m) main = txt(m);
    const c = tr.querySelector('td.coreProcess'); if (c) core = txt(c);
    rows.push([main, core, txt(tr.querySelector('td.lineItemName'))]
      .concat(COLS.map(([, cls]) => num(txt(tr.querySelector('td.' + cls))))));
  });
  return rows;
}

// One shift at a time, with a pause, and progress saved so a stopped run resumes.
async function backfill(jobs, gapMs, buildUrl, store) {
  for (const job of jobs) {
    if (store.done.has(job.key)) continue;        // resume support
    const res = await fetch(buildUrl(job), { credentials: 'include' });
    const rows = parseReport(await res.text());
    if (rows.length) {
      rows.forEach(r => store.rows.push([job.date, job.shift].concat(r)));
      store.done.add(job.key);
      store.save();
    }
    await new Promise(r => setTimeout(r, gapMs)); // be gentle with the server
  }
}
