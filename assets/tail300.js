(() => {
  'use strict';
  // Chinese text on the Casebook pages never leaves one character alone on a line: the last two characters stay together,
  // titles break between phrases, and short column heads stay on one line.
  // The words do not change, nothing invisible is added, and the text is whole again before the reader switches language.
  const roots = [...document.querySelectorAll('main, aside.next250, footer')];
  if (!roots.length) return;
  const picker = document.getElementById('cb-locale');
  const skip = 'script,style,pre,code,textarea,select,svg,.tail300,.nw282,.nw221,.nw219,.pw-keep,.cb-phrase,.cb-title-group,#cb-locale';
  const han = /[\u3400-\u9fff\uf900-\ufaff]/;
  const last = /(?:\d[\d,.:]*\s?[\u3400-\u9fff]|[\u3400-\u9fff]{2})[\u3001\u3002\uff0c\uff1b\uff1a\uff1f\uff01\uff09\u300d\u300f\u3011\u300b\u3009\u2026.,;:?!)\]"'\u201d\u2019%]{0,4}\s*$/;
  const phrase = /(?<![目標])的(?!確)|(?<!參)與(?!否)|(?<![以普涉波])及(?![時格其])|[、／]|[\u3400-\u9fff](?=相隔)|(?![核比校針相面絕應反配成])[\u3400-\u9fff](?=對(?![照方象應等價外策話帳於比調]))/g;
  const boxed = /flex|grid|table$|table-row|contents/;
  const splitter = window.Intl && Intl.Segmenter ? new Intl.Segmenter('zh-Hant', { granularity: 'word' }) : null;
  const kept = new Map();   // text node -> [its whole text, what is left in it, the nodes added after it]

  const plain = t => document.createTextNode(t);
  const hold = t => {
    const span = document.createElement('span');
    span.className = 'tail300';
    // plain text: no page rule for span applies to it, and the site rule for Chinese text (text-wrap with !important) does not undo it
    span.style.setProperty('all', 'unset', 'important');
    span.style.setProperty('white-space', 'nowrap', 'important');
    span.textContent = t;
    return span;
  };
  // Where the kept end starts: the last two Chinese characters, a number with its unit, or the last phrase after a wide space (10/6　14:00　第 8 天).
  const cut = t => {
    const end = t.trimEnd().length, wide = t.lastIndexOf('\u3000', end - 1);
    if (wide > 0 && end - wide - 1 <= 8 && han.test(t.slice(wide + 1, end))) return wide + 1;
    const m = last.exec(t);
    if (!m) return -1;
    const lead = t.length - t.trimStart().length;
    return m.index > lead && t.slice(lead, m.index).length === 1 ? lead : m.index;   // three characters stay whole
  };
  // The phrases of a title; a phrase may also break at the space before a Latin word.
  const phrases = t => {
    const out = []; let from = 0, m; phrase.lastIndex = 0;
    while ((m = phrase.exec(t))) { const end = m.index + m[0].length; if (end - from >= 3 && t.trimEnd().length - end >= 2) { out.push(t.slice(from, end)); from = end; } }
    return out.concat(t.slice(from)).flatMap(w => w.split(/(?<=[\u3400-\u9fff]{3} )(?=[A-Za-z])/));
  };
  // The words of a phrase that is longer than its line, from the browser's own word list; a single character goes with the word before it.
  const groups = t => {
    const out = [], blank = x => !x.trim();
    for (const { segment: s } of splitter.segment(t)) {
      const prev = out[out.length - 1];
      if (out.length && !blank(prev) && !blank(s) && ((s.length === 1 && prev.length < 5) || prev.length === 1)) out[out.length - 1] = prev + s; else out.push(s);
    }
    if (out.length > 1 && out[out.length - 1].length === 1 && !blank(out[out.length - 2])) { const end = out.pop(); out[out.length - 1] += end; }
    return out;
  };
  // A phrase as nodes: kept whole, broken between words, or (in a browser without a word list) with its end kept.
  const nodes = (w, whole) => {
    const body = w.trim(), at = w.indexOf(body), out = [];
    if (!body) return [plain(w)];
    if (at) out.push(plain(w.slice(0, at)));
    if (whole) out.push(hold(body));
    else if (splitter) out.push(...groups(body).map(g => g.trim().length > 1 ? hold(g) : plain(g)));
    else { const i = cut(body); if (i > 0) out.push(plain(body.slice(0, i))); out.push(i < 0 ? plain(body) : hold(body.slice(i))); }
    if (at + body.length < w.length) out.push(plain(w.slice(at + body.length)));
    return out;
  };
  const room = el => {
    let box = el;
    while (box.parentElement && getComputedStyle(box).display.startsWith('inline')) box = box.parentElement;
    const st = getComputedStyle(box);
    return box.clientWidth - parseFloat(st.paddingLeft) - parseFloat(st.paddingRight);
  };
  const ends = next => !next || (next.nodeType === 1 && !next.matches('.nw221,.nw282,.nw219,.pw-keep')) || (next.nodeType === 3 && next.data[0] === '\n');
  const drop = added => added.forEach(x => x.remove());

  // Two rounds, so that the page is laid out twice and not once per text: look at every text, then change them all; last, measure the titles.
  const look = node => {
    const el = node.parentElement; let data = node.data;
    if (!el || kept.has(node) || el.closest(skip) || !el.getClientRects().length) return;
    const own = el.matches('.path-links a,.tool-links a') && data.trim().length > 5;   // the text of a flex link gets a box of its own
    if (!own && boxed.test(getComputedStyle(el).display)) return;
    const head = el.closest('h1,h2,h3,h4,summary'), next = own ? null : node.nextSibling, count = own ? 1 : el.childNodes.length;
    // a title whose last words the page keeps together itself: take them back, then break the whole title by phrase
    const back = head && count === 2 && next && next.nodeType === 1 && next.matches('.nw221,.nw219,.nw282') ? next : null;
    if (back) data += back.textContent; else if (!ends(next)) return;
    const size = data.trim().length, job = { node, data, own, back, left: '' };
    if (head && size > 5 && ![...head.querySelectorAll('.nw282,.cb-title-group,.cb-phrase')].some(x => !back?.contains(x))) { job.list = phrases(data); job.space = room(el); job.added = job.list.flatMap(w => nodes(w, true)); }
    else if (el.closest('th') && size <= 6) job.added = nodes(data, true);
    else {
      const i = cut(data);
      if (i < 0 || (!data.slice(0, i).trim() && count - (back ? 1 : 0) === 1)) return own ? { node, own } : undefined;
      job.left = data.slice(0, i); job.added = [hold(data.slice(i))];
    }
    return job;
  };
  const keep = list => {
    const jobs = list.map(look).filter(Boolean), titles = jobs.filter(j => j.list);
    for (const { node, data, own, back, left, added } of jobs) {
      if (own) { const box = document.createElement('span'); box.style.setProperty('all', 'unset', 'important'); node.before(box); box.append(node); }
      if (!added) continue;
      back?.remove(); node.data = left; node.after(...added); kept.set(node, [data, left, added]);
    }
    const long = titles.map(j => new Set(j.added.filter(x => x.nodeType === 1 && x.getBoundingClientRect().width > j.space).map(x => x.textContent)));
    titles.forEach((j, k) => {
      if (!long[k].size) return;
      drop(j.added); const added = j.list.flatMap(w => nodes(w, !long[k].has(w.trim()))); j.node.after(...added); kept.set(j.node, [j.data, '', added]);
    });
  };
  const restore = () => {
    for (const [node, [data, left, added]] of kept) { drop(added); if (node.isConnected && node.data === left) node.data = data; }
    kept.clear();
  };
  const sweep = () => {
    // a page script replaced this text: forget it and start again from what is there now
    for (const [node, [, left, added]] of kept) if (!node.isConnected || node.data !== left || added.some(x => !x.isConnected)) { drop(added); kept.delete(node); }
    const mine = new Set([...kept.values()].flatMap(([, , added]) => added));
    for (const root of roots) {
      const walk = document.createTreeWalker(root, NodeFilter.SHOW_TEXT), list = [];
      while (walk.nextNode()) {
        const node = walk.currentNode;
        if (mine.has(node) || !han.test(node.data)) continue;
        // sample letters keep their own line breaks, so each line has its own end
        if (node.parentElement?.closest('.copyarea')) { const at = node.data.indexOf('\n', 1); if (at > 0) node.splitText(at); }
        list.push(node);
      }
      keep(list);
      // column heads that a page helper split already, and cells with a sentence, which need room on phones
      for (const x of root.querySelectorAll('th .pw-keep')) if (x.parentElement.textContent.trim().length <= 6) x.parentElement.style.setProperty('white-space', 'nowrap', 'important');
      for (const x of root.querySelectorAll('.table-wrap td')) x.classList.toggle('tail300-long', han.test(x.textContent) && x.textContent.trim().length > 14);
    }
  };
  let queued = false;
  const later = () => { if (queued) return; queued = true; requestAnimationFrame(() => { queued = false; sweep(); }); };
  const watch = new MutationObserver(later);
  picker?.addEventListener('click', restore, true);
  let width = innerWidth;
  addEventListener('resize', () => { if (innerWidth === width) return; width = innerWidth; restore(); later(); });
  for (const root of roots) {
    root.addEventListener('toggle', later, true);
    watch.observe(root, { childList: true, subtree: true, characterData: true, attributes: true, attributeFilter: ['hidden', 'data-review-lang', 'lang', 'class'] });
  }
  for (const el of [document.documentElement, document.body]) watch.observe(el, { attributes: true, attributeFilter: ['lang', 'class', 'data-lang', 'data-mode'] });
  sweep();
})();
