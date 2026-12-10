import test from 'node:test';
import assert from 'node:assert/strict';
import { describeSemanticDom, actOnSemanticDom } from '../web/semantic-dom.js';

function makeEl({ tag = 'BUTTON', attrs = {}, text = '', disabled = false, hidden = false, value = '', checked = false, options = [], children = [] } = {}) {
  const el = {
    tagName: tag,
    disabled,
    hidden,
    value,
    checked,
    textContent: text,
    options,
    parentElement: null,
    style: {},
    classList: { contains: (c) => (attrs.class || '').split(' ').includes(c) },
    getAttribute(k) {
      if (k === 'hidden' && hidden) return '';
      return attrs[k] ?? null;
    },
    click() { el._clicked = true; },
    dispatchEvent(ev) { el._events.push(ev.type); },
    _events: [],
    _children: children,
  };
  for (const ch of children) ch.parentElement = el;
  return el;
}

function makeRoot(all) {
  return {
    querySelectorAll() { return all; },
    querySelector(sel) {
      const m = sel.match(/data-armature-id="([^"]+)"/);
      if (!m) return null;
      return all.find((e) => e.getAttribute('data-armature-id') === m[1]) || null;
    },
  };
}

test('describeSemanticDom compacts >20 selects, skips hidden trees, and supports since_hash', () => {
  const hiddenWrap = makeEl({ tag: 'DIV', hidden: true });
  const hiddenBtn = makeEl({ attrs: { 'data-armature-id': 'overview.hidden_btn' }, text: 'Hidden' });
  hiddenBtn.parentElement = hiddenWrap;

  const bigOpts = Array.from({ length: 254 }, (_, i) => ({ value: String(i), textContent: `ID ${i}` }));
  const sel = makeEl({ tag: 'SELECT', attrs: { 'data-armature-id': 'servos.port.select' }, value: '/dev/ttyCH343USB0', options: bigOpts });
  const btn = makeEl({ attrs: { 'data-armature-id': 'servos.action.soft_stand', 'aria-label': 'Soft Stand' }, text: 'Soft Stand' });

  const root = makeRoot([hiddenBtn, sel, btn]);
  const d1 = describeSemanticDom(root, { route: '/servos', compact: true });
  assert.equal(d1.controls.length, 2);
  assert.equal(d1.controls.some((c) => c.id === 'overview.hidden_btn'), false);
  const selDesc = d1.controls.find((c) => c.id === 'servos.port.select');
  assert.equal(selDesc.optionCount, 254);
  assert.equal(selDesc.options, undefined);

  const d2 = describeSemanticDom(root, { route: '/servos', compact: true, since_hash: d1.hash });
  assert.equal(d2.unchanged, true);
  assert.equal(d2.hash, d1.hash);
});

test('actOnSemanticDom respects disabled controls and executes clicks/selects', () => {
  globalThis.Event = class Event { constructor(type) { this.type = type; } };
  const btn = makeEl({ attrs: { 'data-armature-id': 'servos.action.soft_stand' }, disabled: false });
  const dis = makeEl({ attrs: { 'data-armature-id': 'servos.calib.all' }, disabled: true });
  const root = makeRoot([btn, dis]);

  assert.equal(actOnSemanticDom(root, 'servos.calib.all').ok, false);
  const ok = actOnSemanticDom(root, 'servos.action.soft_stand');
  assert.equal(ok.ok, true);
  assert.equal(btn._clicked, true);
});
