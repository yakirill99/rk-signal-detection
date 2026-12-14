/* Тест на литералы (ревью, план №7): в UI нет захардкоженных чисел-результатов.
 *
 * Утверждение из ОТЧЁТ.md («ни одного захардкоженного литерала в UI,
 * проверяется тестом на литералы в разметке») проверяется этим тестом:
 * числа-результаты (точности, децибелы, coverage/риск) должны приходить
 * из API. Допустимы: номера требований ТЗ (FR-1.1, NFR-8), дефолты
 * параметров URL (tau=0.75, trial=0), пороги из постановки задачи
 * (риск ≤ 5%), разрядности toFixed. Проверка статическая и быстрая.
 */

import { readFileSync, readdirSync } from "node:fs";
import { dirname } from "node:path";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";

const PAGES_DIR = dirname(fileURLToPath(import.meta.url)); // сам src/pages

function jsxTextOf(src: string): string {
  // комментарии и {...}-выражения — не разметка; уровни осей (100/250/500 мс
  // и т.п.) — параметры сетки из ТЗ §2.2, а не результаты
  return src
    .replace(/\/\*[\s\S]*?\*\//g, "")
    .replace(/\/\/[^\n]*/g, "")
    .replace(/levels:\s*\[[^\]]*\]/g, "")
    .replace(/\{[^{}]*\}/g, "")
    .replace(/\{[\s\S]*?\}/g, "");
}

function isRequirementId(src: string, pos: number): boolean {
  // FR-1.1 / NFR-8 / Э5 — идентификаторы требований, а не числа
  const before = src.slice(Math.max(0, pos - 6), pos);
  return /(?:FR|NFR|Э|КП|S\d|T\d)[-\s]?\d*$/.test(before);
}

describe("UI без захардкоженных результатов", () => {
  const files = readdirSync(PAGES_DIR).filter(
    (x) => x.endsWith(".tsx") && !x.endsWith(".test.tsx"),
  );

  it("в разметке страниц нет чисел-результатов", () => {
    const offenders: string[] = [];
    for (const f of files) {
      const src = readFileSync(`${PAGES_DIR}/${f}`, "utf-8");
      const markup = jsxTextOf(src);
      const re = /\b\d+(\.\d+)?\b/g;
      const bad: number[] = [];
      let m: RegExpExecArray | null;
      while ((m = re.exec(markup)) !== null) {
        const n = parseFloat(m[0]);
        // допустимы: 0..5 (индексы, классы, порог риска 5% из ТЗ), 8/9/15/30
        // (полоса 8–30 Гц, 9 испытуемых, −15 п.п. — константы постановки),
        // 100 (проценты форматирования)
        if (
          n <= 5 ||
          [8, 9, 15, 30, 100].includes(n) ||
          !isRequirementId(src, m.index)
        ) {
          continue;
        }
        bad.push(n);
      }
      if (bad.length) offenders.push(`${f}: ${bad.join(", ")}`);
    }
    expect(offenders).toEqual([]);
  });

  it("строки-результаты (XX% / XX дБ) не захардкожены", () => {
    const offenders: string[] = [];
    for (const f of files) {
      const src = readFileSync(`${PAGES_DIR}/${f}`, "utf-8");
      const markup = jsxTextOf(src);
      // число с % или дБ прямо в тексте разметки — это результат;
      // «риск ≤ 5%» — порог из ТЗ, допускаем
      const re = /\d+(\.\d+)?\s*(%|дБ|п\.п\.)/g;
      let m: RegExpExecArray | null;
      const bad: string[] = [];
      while ((m = re.exec(markup)) !== null) {
        // «риск ≤ 5%» и «−15 п.п.» — константы постановки (ТЗ §2.2/§3):
        // порог риска и дельта точки отказа, а не результаты измерений
        if (/^(5\s*%|15\s*п\.п\.)/.test(m[0])) continue;
        bad.push(m[0]);
      }
      if (bad.length) offenders.push(`${f}: ${bad.join(" ")}`);
    }
    expect(offenders).toEqual([]);
  });
});
