/* No real DOM, clock or fetch: each response and poll is released by the test. */
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
class Element {
  constructor(tag) {
    this.tagName = tag; this.children = []; this.events = {}; this._text = '';
    this.disabled = false; this.parentNode = null; this.value = ''; this.checked = false;
    this.attributes = {};
  }
  setAttribute(name, value) { this.attributes[name] = String(value); }
  getAttribute(name) { return name in this.attributes ? this.attributes[name] : null; }
  removeAttribute(name) { delete this.attributes[name]; }
  set textContent(value) { this._text = String(value); this.replaceChildren(); }
  get textContent() { return this._text + this.children.map(c => c.textContent).join(''); }
  appendChild(child) { child.parentNode = this; this.children.push(child); return child; }
  replaceChildren() { this.children.forEach(c => c.parentNode = null); this.children = []; }
  remove() {
    if (this.parentNode) {
      this.parentNode.children = this.parentNode.children.filter(c => c !== this);
      this.parentNode = null;
    }
  }
  addEventListener(name, fn) { this.events[name] = fn; }
  click() { if (!this.disabled) this.events.click(); }
}
const elements = new Map(), requests = [], intervals = [];
const radios = ['yes', 'no'].map(value => Object.assign(new Element('input'), {value}));
function element(id) {
  if (!elements.has(id)) elements.set(id, new Element(id));
  return elements.get(id);
}
const document = {
  documentElement: element('html'), getElementById: element, createElement: tag => new Element(tag),
  createElementNS: (_, tag) => new Element(tag),
  querySelectorAll: () => radios, querySelector: () => radios.find(r => r.checked) || null,
  cookie: 'routemark_console_theme=dark'
};
vm.runInNewContext(fs.readFileSync(process.argv[2], 'utf8'), {
  document,
  setInterval: fn => intervals.push(fn),
  fetch: (url, options) => new Promise((resolve, reject) => requests.push({url, options, resolve, reject})),
});
const drain = () => new Promise(setImmediate);
const row = {organisation: 'northwind', machine_label: 'Laptop', eligible: 2, pending: 0,
  acknowledged: '2026-10-12T01:46:00Z', failure: null};
const doc = rows => ({csrf: 'synthetic-csrf', create: '/synthetic-create', organisations: rows});
const reads = () => requests.filter(r => r.url === '/api/organisations');
const posts = () => requests.filter(r => r.options.method === 'POST');
const cards = () => element('connections').children;
const all = (from, keep) => from.children.flatMap(c => [...(keep(c) ? [c] : []), ...all(c, keep)]);
const remove = () => all(cards()[0], c => c.tagName === 'button')[0];
const busyLine = card => all(card, c => c.getAttribute('data-busy-for') !== null)[0];
const CHECKING = 'Checking the key\u2026', CONNECTING = 'Connecting\u2026', REMOVING = 'Removing the key\u2026';
const UNCONFIRMED = 'This counts tasks whose current facts the service has not yet confirmed receiving. Each ' +
  'receipt covers facts the tasks share, such as totals, so one newly finished task can put earlier tasks back in ' +
  'this count.';
const REMOVAL = 'Removing this key stops new sends for this organisation from this Routemark home. A request already ' +
  'sent may still arrive. This does not remove facts already received by the service or revoke the key on your ' +
  'other machines.';
const poll = () => intervals.forEach(fn => fn());
// The final pass of M6: what the place of the cards says while the page's first read is under way.
const READING = 'Reading the organisations this machine is connected to\u2026';
const COULD_NOT_READ = 'The console could not read organisation connections. Try again.';
const reading = () => element('reading');
function saysItIsReading(why) {
  assert.equal(reading().textContent, READING, why);
  assert.equal(reading().hidden, false, 'and the line is in view');
  assert.equal(all(reading(), c => c.tagName === 'span' && c.className === 'skeleton').length, 1,
    'with the console\'s own mark of a read under way before its words');
  assert.equal(reading().children[0].className, 'skeleton');
}
// The key box takes what is typed while the page reads, and what was typed is still in the box when the
// answer comes, whichever answer it is. Reading sends nothing. The button beside the box is another
// matter: the console refuses a check that does not carry its token (403), and the page is given that
// token in a read's answer and nowhere else, so until a read has answered the button cannot send a check.
// It is on the moment an answer brings the token; a read that failed brought none.
function typesAKeyWhileItReads() {
  assert.equal(element('check').disabled, true, 'the page holds no token yet, so the button cannot send a check');
  element('key').value = 'synthetic-key';
}
function theKeyIsStillThere(theTokenCame = true) {
  assert.equal(element('key').value, 'synthetic-key', 'a key typed before the answer is still in the box after it');
  assert.equal(element('check').disabled, !theTokenCame, theTokenCame ?
    'and the button is on, now that the page holds the token' : 'and no token came, so the button is still off');
  assert.equal(posts().length, 0, 'and nothing was sent for it');
}
// A person presses Check key. A browser sends no click to a button that is off; the second line reaches
// the button's own handler all the same, so "no check without a token" does not rest on the browser alone.
function pressesCheck() { element('check').click(); element('check').events.click(); }
const tokenOf = request => request.options.headers['X-Routemark-CSRF'];
function saysNothingOfReading(why) {
  assert.equal(reading().textContent, '', why);
  assert.equal(reading().hidden, true, 'and the line is out of view');
}
function answer(request, value) { request.resolve({ok: true, json: () => Promise.resolve(value)}); }
async function initial() { answer(reads()[0], doc([row])); await drain(); }
async function stage(earlier = 0, preview = {}) {
  element('key').value = 'synthetic-key'; element('check').click();
  answer(posts().at(-1), {person: 'Sam', organisation: 'northwind', earlier, ticket: 'ticket', preview});
  await drain();
  // Complete any read requested after checking a key.
  for (const read of reads()) answer(read, doc([row]));
  await drain();
}
function shownDate(at) {
  const date = new Date(at);
  const year = date.getFullYear() !== new Date().getFullYear() ? 'numeric' : undefined;
  return date.toLocaleString('en-GB', {day: 'numeric', month: 'short', year, hour: '2-digit', minute: '2-digit'});
}
const cases = {
  async switch_theme() {
    const root = document.documentElement, button = element('theme');
    assert.equal(root.getAttribute('data-theme'), 'dark');
    for (const next of ['system', 'light', 'dark']) {
      button.click();
      assert.equal(root.getAttribute('data-theme'), next === 'system' ? null : next);
      assert.equal(document.cookie, 'routemark_console_theme=' + next + '; Max-Age=31536000; SameSite=Strict; Path=/');
      assert.ok(button.getAttribute('aria-label').toLowerCase().includes(next));
    }
    assert.equal(posts().length, 0);
  },
  async reading_then_cards() {
    saysItIsReading('before the first answer, the place of the cards says the page is reading');
    assert.equal(cards().length, 0);
    typesAKeyWhileItReads();
    await initial();
    saysNothingOfReading('the line goes when the cards arrive');
    assert.equal(cards().length, 1);
    assert.equal(element('message').textContent, '');
    theKeyIsStillThere();
  },
  async reading_then_none() {
    saysItIsReading('before the first answer');
    typesAKeyWhileItReads();
    answer(reads()[0], doc([])); await drain();
    saysNothingOfReading('the line goes when the answer is that no organisation is connected');
    assert.equal(cards().length, 0);
    assert.equal(element('message').textContent, '');
    theKeyIsStillThere();
  },
  async reading_then_failure() {
    saysItIsReading('before the first answer');
    typesAKeyWhileItReads();
    reads()[0].reject(new Error('offline')); await drain();
    saysNothingOfReading('the line goes when the read failed');
    assert.equal(element('message').textContent, COULD_NOT_READ, 'which the page says in the words it had');
    assert.equal(cards().length, 0);
    theKeyIsStillThere(false);
  },
  async reading_first_read_only() {
    // The page's own polling: a later read changes nothing a person sees while it is under way.
    await initial(); const card = cards()[0];
    poll(); assert.equal(reads().length, 2, 'a later read is under way');
    saysNothingOfReading('a later read is not said');
    assert.equal(cards()[0], card);
    answer(reads().at(-1), doc([{...row, pending: 1}])); await drain();
    saysNothingOfReading('nor when it has answered');
    poll(); reads().at(-1).reject(new Error('offline')); await drain();
    saysNothingOfReading('nor when it failed');
    assert.equal(element('message').textContent, '', 'a poll does not replace connection form messages');
    const status = element('receipt-status');
    assert.equal(status.hidden, false);
    assert.match(status.textContent, /could not be refreshed.*Last updated/);
    const held = cards()[0];
    poll(); answer(reads().at(-1), doc([{...row, pending: 1}])); await drain();
    assert.equal(status.hidden, true);
    assert.equal(cards()[0], held, 'a recovered read keeps an unchanged card');
  },
  async reading_not_again_after_failure() {
    reads()[0].reject(new Error('offline')); await drain();
    saysNothingOfReading('the first read failed, and the page said so');
    poll(); assert.equal(reads().length, 2);
    saysNothingOfReading('the next read, a poll, is not said');
    answer(reads().at(-1), doc([row])); await drain();
    saysNothingOfReading('nor once its cards are drawn');
    assert.equal(cards().length, 1);
  },
  // What the founder met on 2026-10-13 (NOTES-PACKAGE.md, 41): on a home whose first read takes seconds he
  // pasted a key and pressed Check key before the answer. The check went without a token and was refused,
  // the key was gone from the box, and the first read's answer was thrown away as stale, token and all.
  // While the page holds no token, the button cannot send a check. The cases named token_ say it.
  async token_button_waits() {
    assert.equal(reads().length, 1, 'the first read is under way');
    assert.equal(element('check').disabled, true,
      'before the first read answers the page holds no token, and the Check key button is off');
    element('key').value = 'synthetic-key';
    assert.equal(element('check').disabled, true, 'typing a key does not turn it on');
    await initial();
    assert.equal(element('check').disabled, false, 'the button is on the moment the answer brings the token');
    poll(); reads().at(-1).reject(new Error('offline')); await drain();
    assert.equal(element('check').disabled, false, 'and a later read that fails takes no token away');
  },
  async token_click_sends_nothing() {
    saysItIsReading('before the first answer');
    element('key').value = 'synthetic-key'; pressesCheck();
    assert.equal(posts().length, 0, 'a check was sent before the page held a token');
    assert.equal(element('check-status').textContent, '', 'nothing is said to be under way');
    assert.equal(element('check').getAttribute('aria-busy'), null);
    assert.equal(element('message').textContent, '', 'and nothing is said to have failed');
    await initial();
    // A press that sent nothing began nothing, so the first read's answer is the page's to show.
    assert.equal(cards().length, 1, 'the first read\'s answer is drawn, not thrown away');
    saysNothingOfReading('and the line goes with it');
    assert.equal(reads().length, 1, 'no second read was needed');
    assert.equal(posts().length, 0);
  },
  async token_key_kept() {
    element('key').value = 'synthetic-key'; pressesCheck();
    assert.equal(element('key').value, 'synthetic-key',
      'a key pasted and pressed for before the answer is still in the box');
    await initial();
    assert.equal(element('key').value, 'synthetic-key', 'and is still there when the cards arrive');
    assert.equal(element('check').disabled, false, 'with the button on');
    assert.equal(element('message').textContent, '');
  },
  async token_check_carries_it() {
    element('key').value = 'synthetic-key'; pressesCheck();
    await initial(); element('check').click();
    assert.equal(posts().length, 1, 'one check is sent, the one pressed for once the page held the token');
    assert.equal(posts()[0].url, '/api/organisation/connect');
    assert.equal(tokenOf(posts()[0]), 'synthetic-csrf', 'and it carries the token the read\'s answer gave');
    assert.deepEqual(JSON.parse(posts()[0].options.body), {action: 'check', key: 'synthetic-key'},
      'with the key that was typed before the answer');
    assert.equal(element('key').value, '', 'the box is emptied when a check is sent, as before');
    assert.equal(element('check-status').textContent, CHECKING);
    answer(posts()[0], {person: 'Sam', organisation: 'northwind', earlier: 0, ticket: 'ticket', preview: {}});
    await drain();
    assert.equal(element('checked').hidden, false, 'and what the check offers is shown, as before');
    assert.equal(element('identity').textContent, 'Connect as Sam');
    assert.equal(element('verified').textContent, 'Key checked for Sam at northwind');
  },
  async token_after_a_failed_read() {
    element('key').value = 'synthetic-key';
    reads()[0].reject(new Error('offline')); await drain();
    assert.equal(element('message').textContent, COULD_NOT_READ, 'a failed read is said in the words the page had');
    saysNothingOfReading('and the line goes, as before');
    assert.equal(element('check').disabled, true,
      'a read that failed brought no token, so the button still cannot send a check');
    pressesCheck();
    assert.equal(posts().length, 0, 'a check was sent without a token after a failed read');
    assert.equal(element('key').value, 'synthetic-key', 'the key is still in the box');
    poll(); assert.equal(reads().length, 2, 'the page reads again by itself');
    answer(reads().at(-1), doc([row])); await drain();
    assert.equal(element('check').disabled, false, 'the button is on the moment a read brings the token');
    assert.equal(element('key').value, 'synthetic-key', 'with the key still in the box');
    assert.equal(cards().length, 1);
    element('check').click();
    assert.equal(posts().length, 1);
    assert.equal(tokenOf(posts()[0]), 'synthetic-csrf', 'and the check carries it');
    assert.equal(JSON.parse(posts()[0].options.body).key, 'synthetic-key');
  },
  async token_with_none_connected() {
    // No row is needed to check and connect a key: the answer that none is connected brings the token too.
    answer(reads()[0], doc([])); await drain();
    assert.equal(cards().length, 0);
    assert.equal(element('check').disabled, false, 'the answer that none is connected brings the token too');
    element('key').value = 'synthetic-key'; element('check').click();
    assert.equal(posts().length, 1);
    assert.equal(tokenOf(posts()[0]), 'synthetic-csrf');
    answer(posts()[0], {person: 'Sam', organisation: 'northwind', earlier: 0, ticket: 'ticket', preview: {}});
    await drain(); element('connect').click();
    assert.equal(posts().length, 2);
    assert.equal(tokenOf(posts()[1]), 'synthetic-csrf', 'the connection carries the token, as before');
    answer(posts()[1], {connected: true}); await drain();
    assert.equal(element('message').textContent, '');
    // A read asked for before the connection cannot describe it; the one after it draws the card.
    for (const read of reads()) answer(read, doc([])); await drain();
    answer(reads().at(-1), doc([row])); await drain();
    assert.equal(cards().length, 1);
  },
  async token_card_and_removal_as_before() {
    // Nothing of a connected organisation's card or of its removal waits on anything new.
    await initial(); const card = cards()[0], button = remove();
    assert.match(card.textContent, /northwind/);
    assert.equal(button.disabled, false, 'Remove key is on as soon as its card is drawn');
    button.click();
    assert.equal(posts().length, 1);
    assert.equal(posts()[0].url, '/api/organisation/remove');
    assert.equal(tokenOf(posts()[0]), 'synthetic-csrf', 'a removal carries the token, as before');
    assert.deepEqual(JSON.parse(posts()[0].options.body), {organisation: 'northwind'});
    assert.equal(busyLine(card).textContent, REMOVING);
    assert.equal(button.disabled, true, 'and is not asked for twice');
    assert.equal(element('check').disabled, true, 'holding the token does not turn Check key on while a removal is out');
    answer(posts()[0], {removed: true}); await drain();
    assert.equal(cards().length, 0, 'a confirmed removal takes its card away');
    assert.match(element('message').textContent, /^Key removed\./);
    assert.equal(element('check').disabled, false, 'and Check key is on again, the token still held');
    answer(reads().at(-1), doc([])); await drain();
    assert.equal(cards().length, 0);
    assert.equal(element('check').disabled, false);
  },
  async busy_check() {
    await initial(); element('key').value = 'synthetic-key'; element('check').click();
    assert.equal(element('check-status').textContent, CHECKING, 'the check says it is under way');
    assert.equal(element('check').getAttribute('aria-busy'), 'true');
    assert.equal(element('check').disabled, true);
    answer(posts().at(-1), {person: 'Sam', organisation: 'northwind', earlier: 0, ticket: 'ticket', preview: {}});
    await drain();
    assert.equal(element('check-status').textContent, '', 'the in-progress words clear when the reply is in');
    assert.equal(element('check').getAttribute('aria-busy'), null);
    assert.equal(element('check').disabled, false);
    element('check').click(); posts().at(-1).reject(new Error('offline')); await drain();
    assert.equal(element('check-status').textContent, '', 'and clear after a failure too');
    assert.equal(element('message').textContent, 'The console did not confirm the key check. Check the key and try again.');
  },
  async busy_connect() {
    await initial(); await stage(); element('connect').click();
    assert.equal(element('connect-status').textContent, CONNECTING);
    assert.equal(element('connect').getAttribute('aria-busy'), 'true');
    posts().at(-1).reject(new Error('offline')); await drain();
    assert.equal(element('connect-status').textContent, '');
    assert.equal(element('connect').getAttribute('aria-busy'), null);
    assert.equal(element('message').textContent, 'The console did not confirm the connection. Check the key and try again. Your local work is unaffected.');
    element('connect').click(); assert.equal(element('connect-status').textContent, CONNECTING);
    answer(posts().at(-1), {connected: true}); await drain();
    assert.equal(element('connect-status').textContent, '');
  },
  async busy_remove() {
    await initial(); const button = remove(), card = cards()[0]; button.click();
    assert.equal(busyLine(card).textContent, REMOVING);
    assert.equal(button.getAttribute('aria-busy'), 'true');
    posts().at(-1).reject(new Error('offline')); await drain();
    assert.equal(busyLine(card).textContent, '');
    assert.equal(button.getAttribute('aria-busy'), null);
    assert.equal(element('message').textContent, 'Key removal was not confirmed. Try again.');
  },
  async stale_frozen() {
    await initial(); poll(); const slow = reads().at(-1); poll();
    element('key').value = 'synthetic-key'; element('check').click();
    answer(slow, doc([row])); await drain();
    assert.equal(element('check').disabled, true, 'a stale read never re-enables a frozen control');
    assert.equal(remove().disabled, true);
    assert.equal(element('check-status').textContent, CHECKING, 'nor clears the words of the request still out');
    for (const read of reads()) read.reject(new Error('late')); await drain();
    assert.equal(element('check').disabled, true);
    assert.equal(remove().disabled, true);
    assert.equal(element('check-status').textContent, CHECKING);
    assert.equal(element('message').textContent, '');
  },
  async pending_words() {
    answer(reads()[0], doc([{...row, pending: 2, acknowledged: null}])); await drain();
    const text = cards()[0].textContent;
    assert.match(text, /2 tasks are waiting for confirmed receipt\./, 'the approved sentence stays');
    assert.ok(text.includes(UNCONFIRMED), 'and is said to be current facts, not new tasks');
    assert.match(text, /Waiting since: unknown\./);
  },
  async removal_words_in_view() {
    await initial(); const card = cards()[0];
    const said = all(card, c => c._text === REMOVAL);
    assert.equal(said.length, 1, 'the approved removal sentence is on the card once');
    const details = card.children[0];
    assert.equal(details.tagName, 'details');
    assert.equal(details.open, false);
    assert.equal(all(details, c => c === said[0]).length, 1);
    const foot = said[0].parentNode;
    assert.equal(foot.children[2].children[0], remove(), 'the action immediately follows the warning');
    for (let up = foot; up !== details; up = up.parentNode) {
      assert.notEqual(up.tagName, 'details', 'no further disclosure separates the warning from its action');
    }
  },
  async failure_reason() {
    answer(reads()[0], doc([{...row, failure: {at: '2026-10-12T01:46:00Z', reason: 'gaierror'}}])); await drain();
    const card = cards()[0];
    assert.match(card.textContent, /Receipt was not confirmed\./);
    const said = all(card, c => c.textContent === 'gaierror' && c.children.length === 0);
    assert.equal(said.length, 1, 'the reason is its own piece of data');
    const line = said[0].parentNode;
    assert.ok(line.textContent.startsWith('The sender said: '), 'under a label naming whose words they are');
    assert.ok(all(card, c => /Receipt was not confirmed\./.test(c._text)).length === 1);
  },
  async not_subscribed_sentence() {
    // M7 (TEAM-4 as reworded 2026-10-12): the service's one fixed answer is kept on the machine as the reason
    // "not subscribed", and the card says it in the one sentence, with the organisation's name as the card
    // shows it and the failure's time as the card formats dates. No link, no instruction, no cause.
    const at = '2026-10-12T01:46:00Z';
    answer(reads()[0], doc([{...row, failure: {at, reason: 'not subscribed'}}])); await drain();
    const card = cards()[0];
    const sentence = 'northwind is not subscribed to the team service, which refused this machine\'s last send on ' +
      shownDate(at) + '. Nothing on this machine is affected: its rows stay here and go by ' +
      'themselves if the organisation subscribes again.';
    assert.equal(all(card, c => c._text === sentence && c.children.length === 0).length, 1,
      'the one sentence is on the card, once, as a line of its own');
    assert.doesNotMatch(card.textContent, /Receipt was not confirmed/, 'in the place of the old lines');
    assert.doesNotMatch(card.textContent, /The sender said/);
    assert.equal(all(card, c => c.tagName === 'code').length, 0, 'the reason is not shown as the sender\'s words');
    assert.equal(all(card, c => c.tagName === 'a').length, 0, 'and there is no link');
  },
  async not_subscribed_only_for_that_reason() {
    // Every other reason renders as before: the date line, then the sender's words under their label.
    const at = '2026-10-12T01:46:00Z';
    for (const [n, reason] of ['ValueError', 'Not subscribed', 'not subscribed.'].entries()) {
      if (n) { poll(); }
      answer(reads().at(-1), doc([{...row, failure: {at, reason}}])); await drain();
      const card = cards()[0];
      assert.doesNotMatch(card.textContent, /is not subscribed to the team service/, 'only that reason says it');
      assert.equal(all(card, c => c._text === 'Last send attempt: ' + shownDate(at) +
        '. Receipt was not confirmed.').length, 1, 'the old first line, unchanged');
      const said = all(card, c => c.tagName === 'code' && c._text === reason);
      assert.equal(said.length, 1, 'the reason is its own piece of data');
      assert.equal(said[0].parentNode._text, 'The sender said: ', 'under its label, unchanged');
    }
  },
  async service_said_sentence() {
    // The founder's 5.8 of 2026-10-18 ("A, a later round"): where the card says a send failed, the service's
    // one line, kept on the machine through the remover as the failure's `said`, in one sentence of its own,
    // after the sender's words, which are unchanged. Text, through the page's own escaping: never markup.
    const at = '2026-10-12T01:46:00Z';
    const said = 'A recorded person does not belong to this <b>organisation</b>.';
    answer(reads()[0], doc([{...row, failure: {at, reason: 'ValueError', said}}])); await drain();
    const card = cards()[0];
    // The line ends its own sentence, so the page adds no second period (Codex's review of night-2, row 6).
    const sentence = all(card, c => c._text === 'The service said: ' + said && c.children.length === 0);
    assert.equal(sentence.length, 1, 'the service\'s line is on the card, once, in its one sentence');
    assert.equal(sentence[0].tagName, 'p', 'as a line of its own');
    assert.equal(all(card, c => c.tagName === 'b').length, 0, 'the line is text, never markup');
    assert.equal(all(card, c => c._text === 'Last send attempt: ' + shownDate(at) +
      '. Receipt was not confirmed.').length, 1, 'the old first line, unchanged');
    const sender = all(card, c => c.tagName === 'code' && c._text === 'ValueError');
    assert.equal(sender.length, 1, 'the sender\'s words, unchanged');
    assert.equal(sender[0].parentNode._text, 'The sender said: ');
    const failure = sender[0].parentNode.parentNode;
    assert.ok(failure.children.indexOf(sentence[0]) > failure.children.indexOf(sender[0].parentNode),
      'after the sender\'s words, in the same place');
  },
  async service_said_ends_its_sentence_once() {
    // The page adds its own period only where the service's line does not end in `.`, `!` or `?` (the F11
    // rule `attribute` uses for a reason): never two, and never none.
    const at = '2026-10-12T01:46:00Z';
    for (const [n, [said, shown]] of [
      ['A recorded person does not belong to this organisation', 'A recorded person does not belong to this organisation.'],
      ['Is this key still current?', 'Is this key still current?'],
      ['Refused!', 'Refused!'],
      ['Refused.', 'Refused.'],
    ].entries()) {
      if (n) { poll(); }
      answer(reads().at(-1), doc([{...row, failure: {at, reason: 'ValueError', said}}])); await drain();
      const card = cards()[0];
      assert.equal(all(card, c => c._text === 'The service said: ' + shown && c.children.length === 0).length, 1,
        'the service\'s line ends in exactly one mark: ' + JSON.stringify(said));
      assert.doesNotMatch(card.textContent, /[.!?]\.(?!\d)/, 'no second mark after the line\'s own');
    }
  },
  async service_said_absent() {
    // Without a `said`, or with one that is not a string of words, nothing new: the card is as it was.
    const at = '2026-10-12T01:46:00Z';
    for (const [n, failure] of [{at, reason: 'ValueError'}, {at, reason: 'ValueError', said: ''},
      {at, reason: 'ValueError', said: 7}, {at, reason: 'not subscribed'}].entries()) {
      if (n) { poll(); }
      answer(reads().at(-1), doc([{...row, failure}])); await drain();
      const card = cards()[0];
      assert.doesNotMatch(card.textContent, /The service said/, 'nothing new without the service\'s line');
    }
  },
  async receipt_states() {
    answer(reads()[0], doc([row, {...row, organisation: 'atlas', pending: 1},
      {...row, organisation: 'cedar', eligible: 0, acknowledged: null},
      {...row, organisation: 'harbour', pending: 1, failure: {reason: 'offline'}},
      {...row, organisation: 'south', failure: {reason: 'not subscribed'}}]));
    await drain();
    assert.equal(element('count').textContent, '5 connected on this machine');
    const lines = cards().map(card => card.children[0].children[0].textContent);
    assert.match(lines[0], /All confirmed/);
    assert.match(lines[1], /1 pending/);
    assert.match(lines[2], /No finished tasks.*None yet/);
    assert.match(lines[3], /Send failed/);
    assert.match(lines[4], /Not subscribed/);
    const details = cards()[0].children[0];
    details.open = true; details.events.toggle();
    poll(); answer(reads().at(-1), doc([{...row, pending: 2}])); await drain();
    assert.equal(cards()[0].children[0].open, true, 'keep delivery details open when receipts change');
  },
  async first_connection() {
    answer(reads()[0], doc([])); await drain();
    assert.equal(element('entry').hidden, false);
    assert.equal(element('add').hidden, true);
    assert.equal(element('delivery').hidden, true);
    element('key').value = 'synthetic-key';
    poll(); answer(reads().at(-1), doc([row])); await drain();
    assert.equal(element('entry').hidden, false, 'an incoming connection must not hide a partially typed key');
    assert.equal(element('key').value, 'synthetic-key');
    assert.equal(element('cancel').hidden, false);
    element('cancel').click();
    assert.equal(element('key').value, '');
    assert.equal(element('delivery').hidden, false);
    assert.equal(posts().length, 0);
  },
  async cancel_setup() {
    await initial();
    assert.equal(element('entry').hidden, true);
    element('add').click();
    assert.equal(element('entry').hidden, false);
    await stage(1, {tasks: [{project: 'orders-app', task: 'Sample text'}]});
    assert.equal(element('checked').hidden, false);
    assert.equal(element('entry').hidden, true);
    assert.equal(element('delivery').hidden, true);
    assert.equal(element('connect').disabled, true);
    radios[0].checked = true; radios[0].events.change();
    element('label').value = 'Laptop'; element('label').events.input();
    element('document').open = true;
    element('cancel').click();
    assert.equal(element('checked').hidden, true);
    assert.equal(element('delivery').hidden, false);
    assert.equal(element('label').value, '');
    assert.equal(element('preview').textContent, '');
    assert.equal(element('document').open, false);
    assert.equal(radios[0].checked, false);
    element('connect').events.click();
    assert.equal(posts().length, 1, 'only the key check ran');
  },
  async preview_text() {
    await initial();
    await stage(0, {projects: [{name: 'same', tasks: 1}, {name: 'same', tasks: 1},
      {name: 'mixed', tasks: 2}, {name: 'empty', tasks: 1}, {name: 'missing', tasks: 1}],
      tasks: [{project: 'same'}, {project: 'same', task: 'Sample'}, {project: 'mixed', task: 'Sample'},
        {project: 'mixed', task: null}, {project: 'empty', task: null}], direct: {total: 2}});
    const table = all(element('preview-summary'), c => c.tagName === 'tbody')[0];
    assert.deepEqual(table.children.map(r => r.children[2].textContent),
      ['See document', 'See document', 'Included for 1 of 2', 'No text', 'See document']);
    assert.match(element('preview-summary').textContent, /Direct runs2/);
  },
  async preview_summary() {
    await initial();
    const preview = {projects: [{name: 'orders-app', numbered: false, tasks: 3}, {name: 'billing', numbered: false, tasks: 1}],
      tasks: [{project: 'orders-app'}, {project: 'orders-app'}, {project: 'orders-app'}, {project: 'billing', task: 'Sample'}],
      direct: {total: 0, ended: 0}, machine_label: null};
    await stage(0, preview);
    const table = all(element('preview-summary'), c => c.tagName === 'tbody')[0];
    assert.deepEqual(table.children.map(r => r.children.map(c => c.textContent)),
      [['orders-app', '3', 'Excluded'], ['billing', '1', 'Included']]);
    assert.match(element('verified').textContent, /Sam/);
    assert.equal(element('label-value').textContent, 'Absent', 'an empty label is shown as absent');
    element('label').value = 'Workshop laptop'; element('label').events.input();
    assert.equal(element('label-value').textContent, 'Workshop laptop', 'the label as typed');
    assert.equal(element('preview').textContent, JSON.stringify(preview, null, 2), 'the document is unchanged');
  },
  async sending_words() {
    // The founder's words of 2026-10-12 (M4b), brought up to format 4 on his yes of 2026-10-13 (M6): the facts
    // of each merge and the waiting lines go too, and a send starts at four more moments.
    answer(reads()[0], doc([{...row, pending: 2, acknowledged: null}])); await drain();
    assert.ok(cards()[0].textContent.includes('Routemark checks for pending changes every 30 seconds while this ' +
      'console is running. With the console stopped, the next attempt\'s end, judgement, question, answer, ' +
      'task carried on, merge, abandon, attribution or verdict triggers another attempt. Your local work ' +
      'does not wait for sending.'), 'the approved words on the card');
    await stage();
    assert.equal(element('sending').textContent, 'Connecting starts automatic sending of summaries for projects ' +
      'whose own files name northwind: their finished tasks, including earlier ones, with the facts of each ' +
      'merge; the numbers of every attempt that has ended; and one line for each run that is waiting on a ' +
      'review or on an answer. Finished means merged or abandoned.');
  },
  async preview_attempts() {
    // M4b: the number of ended attempts in the previewed document, beside the finished tasks.
    await initial();
    const preview = {projects: [{name: 'orders-app', numbered: false, tasks: 1}], tasks: [{}],
      attempts: [{run: 'a'}, {run: 'b'}, {run: 'c'}], direct: {total: 0, ended: 0}, machine_label: null};
    await stage(0, preview);
    const summary = () => element('preview-summary').textContent;
    assert.match(summary(), /Finished tasks1/);
    assert.match(summary(), /Ended attempts3/, 'the ended attempts are counted in the preview');
    assert.equal(element('preview').textContent, JSON.stringify(preview, null, 2), 'the document is unchanged');
  },
  async preview_waiting() {
    // M6: the number of waiting lines in the previewed document, beside its ended attempts.
    await initial();
    const preview = {projects: [{name: 'orders-app', numbered: false, tasks: 1}], tasks: [{}],
      attempts: [{run: 'a'}, {run: 'b'}], waiting: [{run: 'b', waits_on: 'review'}, {run: 'c', waits_on: 'answer'},
        {run: 'c', waits_on: 'review'}], direct: {total: 0, ended: 0}, machine_label: null};
    await stage(0, preview);
    const summary = () => element('preview-summary').textContent;
    assert.match(summary(), /Ended attempts2/);
    assert.match(summary(), /Waiting on a review or an answer3/, 'the waiting lines are counted in the preview');
    assert.ok(summary().indexOf('Ended attempts') < summary().indexOf('Waiting on a review or an answer'),
      'beside the ended attempts, after them');
    assert.equal(element('preview').textContent, JSON.stringify(preview, null, 2), 'the document is unchanged');
  },
  async preview_waiting_absent() {
    await initial(); await stage(0, {projects: [], tasks: [], direct: {total: 0, ended: 0}, machine_label: null});
    assert.match(element('preview-summary').textContent, /Waiting on a review or an answer0/,
      'a document with no waiting section says 0');
    await stage(0, {projects: [], tasks: [], waiting: 'not a list', direct: {total: 0, ended: 0}, machine_label: null});
    assert.match(element('preview-summary').textContent, /Waiting on a review or an answer0/);
  },
  async preview_attempts_absent() {
    await initial(); await stage(0, {projects: [], tasks: [], direct: {total: 0, ended: 0}, machine_label: null});
    assert.match(element('preview-summary').textContent, /Ended attempts0/, 'a document with no attempts says 0');
  },
  async preview_empty() {
    await initial(); await stage(0, {projects: [], tasks: [], direct: {total: 0, ended: 0}, machine_label: null});
    assert.ok(element('preview-summary').textContent.includes(
      'No finished tasks or direct work are eligible for organisation "northwind" in this document; it may ' +
      'still hold ended attempts\' numbers or lines of runs that wait on a review or an answer. ' +
      'A project names its organisation with the line org = "northwind" at the top of its routemark.toml, above [checks].'));
  },
  async poll_keeps_cards() {
    await initial(); const card = cards()[0], button = remove();
    poll(); answer(reads().at(-1), doc([row])); await drain();
    assert.equal(cards()[0], card, 'an unchanged read keeps the card, its open fold and the keyboard focus');
    assert.equal(remove(), button);
    poll(); answer(reads().at(-1), doc([{...row, pending: 1}])); await drain();
    assert.notEqual(cards()[0], card, 'a changed read draws it again');
  },
  async slow_poll() {
    for (let n = 0; n < 10; n++) poll();
    assert.equal(reads().length, 1, 'slow initial read must not accumulate polling requests');
    await initial(); poll(); poll();
    assert.equal(reads().length, 2, 'only one subsequent polling read may be pending');
  },
  async pending_remove() {
    await initial(); poll(); const slow = reads().at(-1), button = remove();
    button.click(); poll(); poll();
    answer(slow, doc([row])); await drain();
    assert.equal(remove(), button, 'a pre-removal read must not replace the pending button');
    assert.equal(button.disabled, true, 'pending removal stays disabled');
    assert.equal(reads().length, 2, 'no polling read begins during removal');
    button.click(); assert.equal(posts().length, 1, 'no duplicate removal');
  },
  async stale_success() {
    await initial(); poll(); const slow = reads().at(-1);
    remove().click(); answer(posts().at(-1), {removed: true}); await drain();
    // A fresh empty response can arrive first if implementation cancels/detaches the old read.
    if (reads().at(-1) !== slow) { answer(reads().at(-1), doc([])); await drain(); }
    assert.equal(cards().length, 0, 'confirmed removal must hide its card immediately');
    answer(slow, doc([{...row, machine_label: null, pending: 2}])); await drain();
    assert.equal(cards().length, 0, 'late pre-removal data must not resurrect a removed card');
    assert.match(element('message').textContent, /^Key removed\./);
    assert.notEqual(reads().at(-1), slow, 'a fresh read follows removal');
    answer(reads().at(-1), doc([])); await drain();
    assert.equal(cards().length, 0);
  },
  async stale_failure() {
    // First read renders rows; keep a second read pending across removal.
    await initial(); poll(); const slow = reads().at(-1);
    remove().click(); answer(posts().at(-1), {removed: true}); await drain();
    slow.reject(new Error('old request failed')); await drain();
    assert.equal(cards().length, 0, 'late failure cannot restore a removed card');
    assert.match(element('message').textContent, /^Key removed\./);
    answer(reads().at(-1), doc([])); await drain();
  },
  async remove_retry() {
    await initial(); const button = remove(); button.click();
    posts().at(-1).reject(new Error('offline')); await drain();
    assert.equal(button.disabled, false, 'failed removal is retryable');
    assert.equal(cards().length, 1);
    assert.equal(element('message').textContent, 'Key removal was not confirmed. Try again.');
    button.click(); assert.equal(posts().length, 2);
    answer(posts().at(-1), {removed: true}); await drain();
    assert.equal(cards().length, 0);
  },
  async refresh_failure() {
    await initial(); remove().click(); answer(posts().at(-1), {removed: true}); await drain();
    reads().at(-1).reject(new Error('follow-up read failed')); await drain();
    assert.equal(cards().length, 0, 'follow-up read failure must not undo confirmed removal');
    assert.match(element('message').textContent, /^Key removed\./);
    const count = reads().length; poll(); assert.equal(reads().length, count + 1);
    answer(reads().at(-1), doc([])); await drain();
  },
  async connect_refresh() {
    await initial(); await stage(); poll(); const slow = reads().at(-1), button = remove();
    element('label').value = 'Desktop'; element('connect').click(); poll();
    answer(slow, doc([row])); await drain();
    assert.equal(remove(), button, 'a poll must not replace connection controls during connect');
    assert.equal(element('connect').disabled, true);
    assert.equal(button.disabled, true);
    assert.equal(element('check').disabled, true);
    // Radio changes must not re-enable a submitted connection.
    radios[0].checked = true; radios[0].events.change();
    assert.equal(element('connect').disabled, true);
    answer(posts().at(-1), {connected: true}); await drain();
    answer(reads().at(-1), doc([{...row, machine_label: 'Desktop'}])); await drain();
    assert.match(cards()[0].textContent, /Desktop/);
    assert.equal(element('checked').hidden, true);
    poll(); reads().at(-1).reject(new Error('offline')); await drain();
    assert.equal(element('message').textContent, '', 'a read failure is not a failed connection');
  },
  async connect_stale() {
    await initial(); await stage(); poll(); const slow = reads().at(-1);
    // Headers have arrived, but the JSON body has not. It is still an old read.
    let body;
    slow.resolve({ok: true, json: () => new Promise(resolve => body = resolve)}); await drain();
    element('label').value = 'Desktop'; element('connect').click();
    answer(posts().at(-1), {connected: true}); await drain();
    const count = reads().length;
    poll(); poll(); assert.equal(reads().length, count, 'no overlap while old body is pending');
    body(doc([{...row, machine_label: 'Old label'}])); await drain();
    assert.doesNotMatch(cards()[0].textContent, /Old label/);
    assert.equal(reads().length, count + 1, 'exactly one fresh read follows connect');
    answer(reads().at(-1), doc([{...row, machine_label: 'Desktop'}])); await drain();
    assert.match(cards()[0].textContent, /Desktop/);
  },
  async claim_choice() {
    await initial(); await stage(2);
    assert.equal(element('connect').disabled, true, 'earlier tasks still require the offered answer');
    radios[1].checked = true; radios[1].events.change();
    assert.equal(element('connect').disabled, false);
    element('connect').click();
    assert.equal(JSON.parse(posts().at(-1).options.body).claim, false);
    posts().at(-1).reject(new Error('offline')); await drain();
    assert.equal(element('connect').disabled, false, 'the answer survives a failed attempt');
  },
  async connect_retry() {
    await initial(); await stage(); element('connect').click();
    posts().at(-1).reject(new Error('offline')); await drain();
    assert.equal(element('connect').disabled, false);
    const count = posts().length; element('connect').click(); assert.equal(posts().length, count + 1);
    answer(posts().at(-1), {connected: true}); await drain();
    reads().at(-1).reject(new Error('follow-up read failed')); await drain();
    assert.equal(element('checked').hidden, true);
    assert.equal(element('message').textContent, '', 'successful connect survives failed follow-up read');
  },
};
(async () => { await cases[process.argv[3]](); })().catch(error => { console.error(error); process.exitCode = 1; });
