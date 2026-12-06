// Закон погони луча (racer catch-up): луч никогда не телепортирует — коррекция
// фазы идёт временной сменой скорости (×0.5…×2) без смены направления, пока луч
// не догонит целевую фазу по доверенным меткам. Решения — в
// .scratch/racer-catchup/spec.md; константы подобраны на grilling 2026-12-06.
//
// Единицы: фазы — в полупериодах (monotonically растущие вещественные), полный
// цикл качания = 2 полупериода («кольцо»); dtMs и halfMs — миллисекунды.
// Модуль — classic script без зависимостей: страница подключает его same-origin
// (как qwebchannel.js), тесты исполняют тем же файлом в Node.
(function (global) {
  'use strict';

  // Все настраиваемые константы закона — в одном месте.
  var CONSTS = {
    k: 3,              // жёсткость погони: множитель = 1 + k·ошибка.
                       // 3, не 2: у пропорционального закона у порога замка
                       // экспоненциальный хвост; при k=2 худший случай (~полцикла
                       // назад) занял 1.27 периода, k=3 укладывает его в ~1.1
                       // периода — как обещано в спеке
    minMult: 0.5,      // нижняя граница множителя (замедление)
    maxMult: 2,        // верхняя граница множителя (ускорение)
    lockFraction: 0.02, // порог «догнали»: доля полупериода
    outlierFraction: 0.15 // порог выброса метки: доля от ожидаемого полупериода
  };

  // Знаковая ошибка «цель минус луч» по короткой дуге кольца, в полупериодах:
  // положительная — цель впереди (ускоряемся), отрицательная — луч впереди
  // (замедляемся). Диапазон [−1, 1).
  function errorOf(beam, target) {
    var e = ((target - beam) % 2 + 2) % 2;
    if (e > 1) e -= 2;
    return e;
  }

  // Один кадр закона: новая фаза луча, множитель скорости, флаг «догнали».
  function step(beam, target, dtMs, halfMs, consts) {
    var c = consts || CONSTS;
    var err = errorOf(beam, target);
    var locked = Math.abs(err) < c.lockFraction;
    var mult = locked ? 1 : Math.min(c.maxMult, Math.max(c.minMult, 1 + c.k * err));
    var progress = dtMs > 0 ? (mult * dtMs) / halfMs : 0;
    return { phase: beam + progress, multiplier: mult, locked: locked };
  }

  // Фильтр доверенных меток: интервал между соседними метками, отклоняющийся
  // от ожидаемого полупериода более чем на outlierFraction, — выброс.
  function acceptMark(intervalMs, expectedHalfMs, consts) {
    var c = consts || CONSTS;
    if (!isFinite(intervalMs) || intervalMs <= 0) return false;
    if (!isFinite(expectedHalfMs) || expectedHalfMs <= 0) return false;
    return Math.abs(intervalMs - expectedHalfMs) / expectedHalfMs <= c.outlierFraction;
  }

  global.Catchup = { CONSTS: CONSTS, errorOf: errorOf, step: step, acceptMark: acceptMark };
})(typeof globalThis !== 'undefined' ? globalThis : this);
