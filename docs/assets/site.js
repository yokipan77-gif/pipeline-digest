(() => {
  'use strict';
  const $ = selector => document.querySelector(selector);
  const zh = new URLSearchParams(location.search).get('lang') === 'zh';
  const query = $('#query');
  const reset = $('#reset');
  const hits = $('.hits');
  const lines = lessonData[zh ? 'zh' : 'en'];
  const defaultQuery = zh ? '权重' : 'weights';
  if (zh) {
    document.documentElement.lang = 'zh-CN';
    document.title = 'Pipeline Digest · 从音视频生成可搜索的离线笔记';
    document.querySelectorAll('[data-zh]').forEach(el => { el.textContent = el.dataset.zh; });
    $('.switch').textContent = 'English';
    $('.switch').lang = 'en';
    $('.switch').href = '?lang=en';
    $('nav').setAttribute('aria-label', '导航');
    $('#try').href = 'showcase/preview.html';
    $('#model').href = 'showcase/qwen3-4b.html';
    $('#guide').href = 'https://github.com/yokipan77-gif/pipeline-digest/blob/main/README.zh-CN.md';
    $('#setup').href = 'https://github.com/yokipan77-gif/pipeline-digest/blob/main/USAGE.md#setup';
    query.placeholder = '查找原文';
    query.setAttribute('aria-label', '搜索示例逐字稿');
  }
  function search() {
    const value = query.value.trim();
    const pattern = value && new RegExp(value.replace(/[.*+?^\x24{}()|[\]\\]/g, '\\$&'), 'iu');
    const fragment = document.createDocumentFragment();
    let count = 0;
    lines.forEach(([stamp, text], i) => {
      const match = pattern && pattern.exec(text);
      if (pattern && !match) return;
      const link = document.createElement('a');
      link.className = 'hit';
      link.href = $('#try').getAttribute('href') + '#seg-' + i;
      const time = document.createElement('time');
      time.textContent = stamp;
      const body = document.createElement('span');
      if (match) {
        const mark = document.createElement('mark');
        mark.textContent = match[0];
        body.append(text.slice(0, match.index), mark, text.slice(match.index + match[0].length));
      } else body.textContent = text;
      const arrow = document.createElement('b');
      arrow.textContent = '↗';
      arrow.setAttribute('aria-hidden', 'true');
      link.append(time, body, arrow);
      fragment.append(link);
      count++;
    });
    $('#total').textContent = zh ? '命中 ' + count + ' / ' + lines.length + ' 条原文' :
      count + ' of ' + lines.length + ' passages';
    if (!count) fragment.append(zh ? '没有匹配的原句，请试试“通过率”。' : 'No matches. Try “pass rate”.');
    hits.replaceChildren(fragment);
    hits.scrollTop = 0;
  }
  query.oninput = search;
  reset.onclick = () => {
    query.value = defaultQuery;
    search();
    query.focus();
    query.select();
  };
  document.addEventListener('keydown', event => {
    if (event.key === '/' && !event.ctrlKey && !event.metaKey && document.activeElement !== query) {
      event.preventDefault();
      query.focus();
      query.select();
    }
  });
  query.value = defaultQuery;
  search();
})();
