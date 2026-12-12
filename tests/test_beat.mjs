// Тесты биения индикатора подключения (спека .scratch/connection-indicator/spec.md).
// Шов: публичный интерфейс чистого модуля — pulse().
// Запуск: node tests/test_beat.mjs

import { readFileSync } from 'node:fs';

// Модуль — classic script (подключается странице same-origin как catchup.js),
// поэтому в тесте просто исполняем его в глобальной области.
(0, eval)(readFileSync(new URL('../app/static/beat.js', import.meta.url), 'utf8'));
const Beat = globalThis.Beat;

let failed = 0;
const test = (name, fn) => {
  try { fn(); console.log('PASS', name); }
  catch (e) { failed++; console.log('FAIL', name, '—', e.message); }
};
const assert = (cond, msg) => { if (!cond) throw new Error(msg); };
const approx = (a, b, eps = 1e-9) => Math.abs(a - b) <= eps;

const HALF_MS = 1200; // дефолтный период 2.4 с → полупериод 1.2 с

// — Цикл 1: вспышка на экстремумах —

test('вспышка: на экстремуме (любом конце свинга) амплитуда полная', () => {
  assert(Beat.pulse(0, HALF_MS) === 1, `p(0)=${Beat.pulse(0, HALF_MS)}`);
  assert(Beat.pulse(1, HALF_MS) === 1, `p(1)=${Beat.pulse(1, HALF_MS)}`);
  assert(Beat.pulse(3, HALF_MS) === 1, `p(3)=${Beat.pulse(3, HALF_MS)}`);
});

test('симметрия: оба экстремума бьются одинаково', () => {
  assert(Beat.pulse(0.25, HALF_MS) === Beat.pulse(1.25, HALF_MS), 'половины свинга разные');
});

// — Цикл 2: спад внутри свинга —

test('спад: внутри свинга амплитуда монотонно гаснет к другому экстремуму', () => {
  const amps = [0.1, 0.3, 0.5, 0.7, 0.9].map((p) => Beat.pulse(p, HALF_MS));
  assert(amps.every((v, i) => i === 0 || v < amps[i - 1]), amps.join(','));
});

test('к другому экстремуму вспышка потрачена почти до нуля', () => {
  assert(Beat.pulse(0.99, HALF_MS) < 0.001, `p(0.99)=${Beat.pulse(0.99, HALF_MS)}`);
});

// — Цикл 3: гашение на быстрых темпах —

test('гашение: полупериод 600 мс — ещё полная вспышка, короче — пропорционально тише', () => {
  assert(Beat.pulse(0, 600) === 1, `p(0, 600)=${Beat.pulse(0, 600)}`);
  assert(approx(Beat.pulse(0, 300), 0.5), `p(0, 300)=${Beat.pulse(0, 300)}`);
  assert(approx(Beat.pulse(0, 120), 0.2), `p(0, 120)=${Beat.pulse(0, 120)}`);
});

test('стробоскопа нет: на быстром темпе амплитуда мала на всём свинге', () => {
  for (let p = 0; p < 1; p += 0.1) {
    assert(Beat.pulse(p, 120) <= 0.2 + 1e-9, `p=${p}: ${Beat.pulse(p, 120)}`);
  }
});

test('мусор: плохая фаза или полупериод — вспышки нет', () => {
  assert(Beat.pulse(NaN, HALF_MS) === 0, 'NaN-фаза дала вспышку');
  assert(Beat.pulse(Infinity, HALF_MS) === 0, 'бесконечная фаза дала вспышку');
  assert(Beat.pulse(0.5, 0) === 0, 'нулевой полупериод дал вспышку');
  assert(Beat.pulse(0.5, -5) === 0, 'отрицательный полупериод дал вспышку');
  assert(Beat.pulse(0.5, NaN) === 0, 'NaN-полупериод дал вспышку');
});

process.exit(failed ? 1 : 0);
