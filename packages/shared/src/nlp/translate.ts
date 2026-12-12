/**
 * Offline translation fallback: whole-phrase dictionary replacement for the
 * demo vocabulary (longest phrase first). It is deliberately limited - UIs must
 * label the output as "dictionary translation" so nobody mistakes it for a full MT.
 */
import lexicon from '../../../../data/rules/lexicon.json';
import type { Language } from '../types/enums';

const DICT = lexicon.translations as unknown as Record<string, Record<string, string>>;

export interface TranslationResult {
  text: string;
  engine: string;
  coverage: number;
  target: Language;
}

export function dictionaryTranslate(text: string, target: Language): TranslationResult {
  const table = DICT[target] ?? {};
  const entries = Object.entries(table)
    .filter(([k]) => k !== 'note')
    .sort((a, b) => b[0].length - a[0].length);
  let out = text;
  let replacedChars = 0;
  for (const [src, dst] of entries) {
    const re = new RegExp(escapeRe(src), 'gi');
    out = out.replace(re, (m) => {
      replacedChars += m.length;
      return dst;
    });
  }
  return {
    text: out,
    engine: 'dictionary-v1',
    coverage: text.length ? Math.min(1, replacedChars / text.length) : 0,
    target,
  };
}

function escapeRe(s: string): string {
  return s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
}
