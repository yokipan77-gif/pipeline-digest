(() => {
  'use strict';
  const $ = selector => document.querySelector(selector);
  const english = new URLSearchParams(location.search).get('lang') === 'en';
  const lines = lessonData[english ? 'en' : 'zh'];
  const query = $('#query');
  const terms = [...document.querySelectorAll('.term')];
  const hits = $('.hits');
  const guide = $('#guide');
  if (english) {
    document.documentElement.lang = 'en';
    document.title = 'Pipeline Digest · Searchable offline notes';
    document.querySelectorAll('[data-en]').forEach(el => { el.textContent = el.dataset.en; });
    $('.switch').textContent = '中文';
    $('.switch').lang = 'zh-CN';
    $('.switch').href = '?lang=zh';
    $('nav').setAttribute('aria-label', 'Navigation');
    $('#try').href = 'showcase/simpsons-paradox.en.html';
    $('#model').href = 'showcase/qwen3-4b.en.html';
    guide.href = guide.href.replace('USAGE.md', 'README.en.md');
    $('#setup').href = guide.href + '#quick-start';
    query.placeholder = 'Search transcript';
    query.setAttribute('aria-label', 'Search the sample transcript');
  }

  function search() {
    const value = query.value.trim();
    const pattern = value && new RegExp(value.replace(/[.*+?^\x24{}()|[\]\\]/g, '\\$&'), 'iu');
    const results = document.createDocumentFragment();
    let count = 0;
    lines.forEach(([stamp, text], index) => {
      const match = pattern && pattern.exec(text);
      if (pattern && !match) return;
      const link = document.createElement('a');
      link.className = 'hit';
      link.href = $('#try').getAttribute('href') + '#seg-' + index;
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
      results.append(link);
      count++;
    });
    $('#total').textContent = english ? count + ' of ' + lines.length + ' passages' :
      '找到 ' + count + ' 条原文';
    if (!count) {
      const empty = document.createElement('p');
      empty.className = 'empty';
      empty.textContent = english ? 'No matches. Try “pass rate”.' : '没找到这句话，试试“通过率”。';
      results.append(empty);
    }
    terms.forEach(button => button.setAttribute('aria-pressed', value === button.textContent));
    hits.replaceChildren(results);
    hits.scrollTop = 0;
  }

  function fill(value) {
    query.value = value;
    search();
  }
  terms.forEach(button => { button.onclick = () => fill(button.textContent); });
  $('#reset').onclick = () => { fill(terms[0].textContent); query.focus(); query.select(); };
  query.oninput = search;
  query.onkeydown = event => {
    if (event.key === 'Enter' && !event.isComposing) hits.querySelector('.hit')?.click();
  };
  document.addEventListener('keydown', event => {
    if (event.key === '/' && !event.ctrlKey && !event.metaKey && document.activeElement !== query) {
      event.preventDefault();
      query.focus();
      query.select();
    }
  });
  fill(terms[0].textContent);
  // Reconcile the results if the browser restores the input on Back.
  window.addEventListener('pageshow', search);

  const commands = [
    'python -m src.pipeline --demo',
    'python -m pip install ".[media]"\npython -m src.pipeline talk.mp4 --captions talk.vtt',
    'python -m pip install ".[asr]"\npython -m src.pipeline talk.mp3 --language auto',
  ];
  const code = $('#command');
  const copy = $('#copy');
  const modes = [...document.querySelectorAll('.modes button')];
  const copyLabel = copy.textContent;
  let timer;
  function choose(index) {
    code.textContent = commands[index] + (english ? ' --output-language en' : '') + ' --open';
    modes.forEach((button, i) => button.setAttribute('aria-pressed', i === index));
    copy.textContent = copyLabel;
  }
  modes.forEach((button, index) => { button.onclick = () => choose(index); });
  choose(0);
  copy.onclick = async () => {
    try {
      await navigator.clipboard.writeText(code.textContent);
      copy.textContent = english ? 'Copied' : '已复制';
    } catch {
      const range = document.createRange();
      range.selectNodeContents(code);
      const selection = window.getSelection();
      selection.removeAllRanges();
      selection.addRange(range);
      copy.textContent = english ? 'Select and copy' : '请手动复制';
    }
    clearTimeout(timer);
    timer = setTimeout(() => { copy.textContent = copyLabel; }, 2200);
  };
})();
