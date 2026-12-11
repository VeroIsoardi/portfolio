// Content negotiation for the home page: same URL, HTML or Markdown by Accept.
// Every other path passes straight through to GitHub Pages.
const PAGES = { '/': '/index.md', '/index.html': '/index.md' };

// q-value of the most specific range matching `mime` (exact, then type/*, then */*).
function quality(ranges, mime) {
  const [type] = mime.split('/');
  for (const pattern of [mime, `${type}/*`, '*/*']) {
    const range = ranges.find((r) => r.type === pattern);
    if (range) return range;
  }
  return null;
}

function parseAccept(header) {
  return (header || '*/*').toLowerCase().split(',').map((part) => {
    const [type, ...params] = part.split(';').map((s) => s.trim());
    const q = params.find((p) => p.startsWith('q='));
    const value = q ? Number(q.slice(2)) : 1;
    return { type, q: Number.isFinite(value) ? Math.min(Math.max(value, 0), 1) : 0 };
  }).filter((r) => r.type);
}

// 'markdown' | 'html' | null (neither acceptable)
export function negotiate(header) {
  const ranges = parseAccept(header);
  const md = quality(ranges, 'text/markdown');
  const html = quality(ranges, 'text/html');
  const mdQ = md ? md.q : 0;
  const htmlQ = html ? html.q : 0;
  if (mdQ === 0 && htmlQ === 0) return null;
  if (mdQ > htmlQ) return 'markdown';
  if (mdQ === htmlQ && md.type === 'text/markdown') return 'markdown';
  return 'html';
}

function withVary(response, contentType) {
  const res = new Response(response.body, response);
  const vary = res.headers.get('Vary');
  const tokens = (vary || '').toLowerCase().split(',').map((s) => s.trim());
  if (!tokens.includes('accept') && !tokens.includes('*')) res.headers.set('Vary', vary ? `${vary}, Accept` : 'Accept');
  if (contentType) res.headers.set('Content-Type', contentType);
  return res;
}

export default {
  async fetch(request) {
    const url = new URL(request.url);
    const markdownPath = PAGES[url.pathname];
    if (!markdownPath || !['GET', 'HEAD'].includes(request.method)) return fetch(request);

    const format = negotiate(request.headers.get('Accept'));
    if (!format) {
      return withVary(new Response('Not Acceptable: this page is text/html or text/markdown.\n', {
        status: 406, headers: { 'Content-Type': 'text/plain; charset=utf-8' },
      }));
    }
    if (format === 'markdown') {
      const md = await fetch(new Request(new URL(markdownPath, url), request));
      if (md.ok) return withVary(md, 'text/markdown; charset=utf-8');
      // No Markdown at origin yet: fall back to HTML rather than fail.
    }
    return withVary(await fetch(request));
  },
};
