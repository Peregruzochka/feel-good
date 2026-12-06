// Тесты закона погони луча (тикет 01, спека .scratch/racer-catchup/spec.md).
// Шов: публичный интерфейс чистого модуля — step() и acceptMark().
// Запуск: node tests/test_catchup.mjs

import { readFileSync } from 'node:fs';

// Модуль — classic script (подключается странице same-origin как qwebchannel.js),
// поэтому в тесте просто исполняем его в глобальной области.
(0, eval)(readFileSync(new URL('../app/static/catchup.js', import.meta.url), 'utf8'));
const Catchup = globalThis.Catchup;

let failed = 0;
const test = (name, fn) => {
  try { fn(); console.log('PASS', name); }
  catch (e) { failed++; console.log('FAIL', name, '—', e.message); }
};
const assert = (cond, msg) => { if (!cond) throw new Error(msg); };
const approx = (a, b, eps = 1e-9) => Math.abs(a - b) <= eps;

const { CONSTS } = Catchup;
const HALF_MS = 1200; // дефолтный период 2.4 с → полупериод 1.2 с

// — Цикл 1: базовый ход —

test('шаг: цель совпадает с лучом — множитель 1, фаза продвигается на dt/half', () => {
  const r = Catchup.step(10, 10, 16, HALF_MS);
  assert(approx(r.phase, 10 + 16 / HALF_MS), `phase=${r.phase}`);
  assert(r.multiplier === 1, `multiplier=${r.multiplier}`);
});

test('шаг: dt=0 не двигает фазу', () => {
  const r = Catchup.step(5, 5, 0, HALF_MS);
  assert(r.phase === 5, `phase=${r.phase}`);
});

// — Цикл 2: знаковая ошибка → множитель (k = 2, границы ×0.5…×2) —

test('шаг: цель на 0.25 полупериода впереди — множитель 1.75 (пропорционально, k=3)', () => {
  const r = Catchup.step(0, 0.25, 16, HALF_MS);
  assert(r.multiplier === 1.75, `multiplier=${r.multiplier}`);
});

test('шаг: цель на 0.5 полупериода впереди — множитель зажат в 2', () => {
  const r = Catchup.step(0, 0.5, 16, HALF_MS);
  assert(r.multiplier === 2, `multiplier=${r.multiplier}`);
});

test('шаг: луч на 0.25 полупериода впереди — множитель зажат в 0.5 (замедление)', () => {
  const r = Catchup.step(0, -0.25, 16, HALF_MS);
  assert(r.multiplier === 0.5, `multiplier=${r.multiplier}`);
});

test('шаг: короткая дуга — отставание 1.5 полупериода по кольцу = 0.5 впереди (множитель 2)', () => {
  // Кольцо = 2 полупериода: цель «далеко позади» — это отставание на 0.5 вперёд.
  const r = Catchup.step(0, -1.5, 16, HALF_MS);
  assert(r.multiplier === 2, `multiplier=${r.multiplier}`);
});

// — Цикл 3: замок —

test('шаг: ошибка 1% полупериода — множитель ровно 1, флаг «догнали»', () => {
  const r = Catchup.step(0, 0.01, 16, HALF_MS);
  assert(r.multiplier === 1, `multiplier=${r.multiplier}`);
  assert(r.locked === true, `locked=${r.locked}`);
});

test('шаг: ошибка 3% полупериода — погоня продолжается', () => {
  const r = Catchup.step(0, 0.03, 16, HALF_MS);
  assert(r.locked === false, `locked=${r.locked}`);
  assert(approx(r.multiplier, 1.09), `multiplier=${r.multiplier}`);
});

// — Цикл 4: фильтр доверенных меток (выброс > 15% от ожидаемого полупериода) —

test('acceptMark: интервал в пределах 15% принимается', () => {
  assert(Catchup.acceptMark(1250, 1200) === true, '1250 vs 1200 отклонён');
});

test('acceptMark: ровно 15% с обеих сторон — граница включительно', () => {
  assert(Catchup.acceptMark(1380, 1200) === true, '+15% отклонён');
  assert(Catchup.acceptMark(1020, 1200) === true, '−15% отклонён');
});

test('acceptMark: за границей 15% — выброс, отбрасывается', () => {
  assert(Catchup.acceptMark(1381, 1200) === false, '+15.08% принят');
  assert(Catchup.acceptMark(1019, 1200) === false, '−15.08% принят');
});

test('acceptMark: мусор отбрасывается', () => {
  assert(Catchup.acceptMark(0, 1200) === false, 'нулевой интервал принят');
  assert(Catchup.acceptMark(-50, 1200) === false, 'отрицательный интервал принят');
  assert(Catchup.acceptMark(NaN, 1200) === false, 'NaN принят');
  assert(Catchup.acceptMark(1200, 0) === false, 'нулевое ожидание принято');
});

// — Инварианты погони: симуляция (цель движется на базовой скорости, как
//   устройство с неизменным темпом; луч следует закону кадр за кадром) —

const FRAME_MS = 16;

// Детерминированный «рандом» (LCG), чтобы сценарий был воспроизводим.
function lcg(seed) {
  let s = seed >>> 0;
  return () => (s = (s * 1664525 + 1013904223) >>> 0) / 4294967296;
}

// Гонит погоню от начальной ошибки (в полупериодах; цель стартует на
// err0HalfCycles при луче в 0) до первого замка (флаг locked из step), но не
// дольше maxMs. Возвращает {caughtMs, maxStepRatio, reversed}. Цель всё время
// идёт на базовой скорости — темп устройства не меняется.
function race(err0HalfCycles, halfMs = HALF_MS, maxMs = 12000, jitter = null) {
  const rnd = jitter ? lcg(jitter.seed) : null;
  let beam = 0;
  let target = err0HalfCycles;
  let t = 0;
  let maxStepRatio = 0;
  let reversed = false;
  while (t < maxMs) {
    const r = Catchup.step(beam, target, FRAME_MS, halfMs);
    const step = r.phase - beam;
    maxStepRatio = Math.max(maxStepRatio, step / (FRAME_MS / halfMs));
    if (step <= 0) reversed = true;
    beam = r.phase;
    target += FRAME_MS / halfMs;
    if (rnd) target += (rnd() - 0.5) * 0.04; // дрожание цели ±2% полупериода
    t += FRAME_MS;
    if (r.locked) return { caughtMs: t, maxStepRatio, reversed };
  }
  return { caughtMs: null, maxStepRatio, reversed };
}

test('непрерывность: ни один шаг не быстрее maxMult — телепортов нет даже при диком дрожании цели', () => {
  const r = race(0.99, HALF_MS, 12000, { seed: 42 });
  assert(r.maxStepRatio <= CONSTS.maxMult + 1e-9, `шаг ×${r.maxStepRatio}`);
  assert(!r.reversed, 'фаза пошла назад');
});

test('запрет разворота: фаза строго растёт при любом знаке ошибки', () => {
  for (const err0 of [0.999, 0.5, -0.9, -0.3, 0.02]) {
    const r = race(err0);
    assert(!r.reversed, `err0=${err0}: фаза пошла назад`);
  }
});

test('худший случай, замедление: луч впереди на 0.9 полупериода — догнал ≈ за период', () => {
  // Хвост у замка экспоненциальный (множитель → 1 при сближении), поэтому
  // линейная оценка «1.8 полупериода» занижает; замер закона: ≈1.09 периода.
  const period = 2 * HALF_MS;
  const r = race(-0.9);
  assert(r.caughtMs !== null, 'не догнал за 12 с');
  assert(r.caughtMs <= 1.15 * period, `догнал за ${r.caughtMs} мс — заметно дольше периода`);
  assert(r.caughtMs >= 0.7 * period, `догнал за ${r.caughtMs} мс — подозрительно мгновенно`);
  assert(r.maxStepRatio <= CONSTS.maxMult + 1e-9, `шаг ×${r.maxStepRatio}`);
  assert(!r.reversed, 'фаза пошла назад');
});

test('худший случай, замедление: луч впереди почти на целый полупериод — замер спеки 1.18 периода', () => {
  const period = 2 * HALF_MS;
  const r = race(-0.999);
  assert(r.caughtMs !== null, 'не догнал за 12 с');
  assert(r.caughtMs <= 1.25 * period, `догнал за ${r.caughtMs} мс`);
  assert(r.caughtMs >= 0.7 * period, `догнал за ${r.caughtMs} мс — подозрительно мгновенно`);
  assert(r.maxStepRatio <= CONSTS.maxMult + 1e-9, `шаг ×${r.maxStepRatio}`);
  assert(!r.reversed, 'фаза пошла назад');
});

test('худший случай, ускорение: цель впереди почти на полцикла — догнал заметно быстрее периода', () => {
  const period = 2 * HALF_MS;
  const r = race(0.999);
  assert(r.caughtMs !== null, 'не догнал за 12 с');
  assert(r.caughtMs <= 0.9 * period, `догнал за ${r.caughtMs} мс`);
  assert(r.maxStepRatio <= CONSTS.maxMult + 1e-9, `шаг ×${r.maxStepRatio}`);
  assert(!r.reversed, 'фаза пошла назад');
});

test('скачок цели: цель телепортирует на 1.7 полупериода — луч не телепортирует, догоняет по короткой дуге', () => {
  // target − beam = 1.7 по кольцу = короткая дуга 0.3, луч «впереди» → замедление.
  const period = 2 * HALF_MS;
  const r = race(1.7);
  assert(r.caughtMs !== null, 'не догнал за 12 с');
  assert(r.caughtMs <= 0.75 * period, `догнал за ${r.caughtMs} мс — дольше полупериода`);
  assert(r.maxStepRatio <= CONSTS.maxMult + 1e-9, `шаг ×${r.maxStepRatio}`);
  assert(!r.reversed, 'фаза пошла назад');
});

process.exit(failed ? 1 : 0);
