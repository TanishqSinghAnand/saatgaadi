/**
 * Rule-based incident extraction (the deterministic fallback when no LLM is
 * configured, and the offline parser on phones). Supports English, Hindi and
 * Punjabi (native script and common romanisation) via data/rules/lexicon.json.
 */
import lexicon from '../../../../data/rules/lexicon.json';
import { triage } from '../triage/triage';
import type { AiExtraction } from '../types/domain';
import type { AlertSeverity, IncidentType, RoadClaim } from '../types/enums';

const TYPES = lexicon.types as Record<string, string[]>;
const TYPE_PRIORITY = lexicon.typePriority as IncidentType[];
const NUMBERS = lexicon.numbers as Record<string, number>;
const DIGITS = lexicon.digits as Record<string, string>;

export const RULES_ENGINE = `rules:${lexicon.version}`;

export function detectLanguage(text: string): 'en' | 'hi' | 'pa' {
  if (/[਀-੿]/.test(text)) return 'pa';
  if (/[ऀ-ॿ]/.test(text)) return 'hi';
  return 'en';
}

export function normalizeText(text: string): string {
  let t = text.toLowerCase();
  for (const [k, v] of Object.entries(DIGITS)) t = t.split(k).join(v);
  return t
    .replace(/[’`]/g, "'")
    .replace(/[^\p{L}\p{M}\p{N}'\s-]/gu, ' ')
    .replace(/\s+/g, ' ')
    .trim();
}

const hasAny = (t: string, words: string[]) => words.find((w) => t.includes(w.toLowerCase())) ?? null;

function tokenValue(tok: string | undefined): number | null {
  if (!tok) return null;
  if (/^\d{1,4}$/.test(tok)) return Number(tok);
  return NUMBERS[tok] ?? null;
}

/** Find a count immediately preceding (within `window` tokens) any of the anchor words. */
function countNear(tokens: string[], anchors: string[], window = 3): { value: number; cue: string } | null {
  let best: { value: number; cue: string } | null = null;
  const anchorSet = anchors.map((a) => a.toLowerCase());
  tokens.forEach((tok, i) => {
    if (!anchorSet.some((a) => (a.includes(' ') ? false : tok.startsWith(a)))) return;
    for (let k = 1; k <= window; k++) {
      const v = tokenValue(tokens[i - k]);
      if (v !== null) {
        if (!best || v > best.value) best = { value: v, cue: tokens.slice(i - k, i + 1).join(' ') };
        break;
      }
    }
  });
  return best;
}

export interface ExtractOptions {
  now?: number;
  isSos?: boolean;
  hazardSeverity?: AlertSeverity | null;
}

export function extractIncident(text: string, opts: ExtractOptions = {}): AiExtraction {
  const language = detectLanguage(text);
  const t = normalizeText(text);
  const tokens = t.split(' ');
  const reasons: string[] = [];

  const matched: IncidentType[] = [];
  for (const type of TYPE_PRIORITY) {
    const cue = hasAny(t, TYPES[type] ?? []);
    if (cue) {
      matched.push(type);
      reasons.push(`"${cue}" -> ${type}`);
    }
  }
  const primary: IncidentType = matched[0] ?? 'OTHER';
  const secondaryTypes = matched.slice(1);

  const people = countNear(tokens, [...lexicon.people, 'family', 'families'], 3);
  const familyOf = /family of (\w+)/.exec(t);
  let peopleAffected: number | null = people?.value ?? null;
  if (familyOf) {
    const v = tokenValue(familyOf[1]);
    if (v !== null && v > (peopleAffected ?? 0)) peopleAffected = v;
  }
  if (people) reasons.push(`"${people.cue}" -> ${people.value} people`);

  const injuredCue = hasAny(t, lexicon.injured);
  let injured: number | null = null;
  if (injuredCue) {
    // "one person is badly injured" -> the count within 4 tokens before the injury word; default 1.
    injured = countNear(tokens, lexicon.injured, 4)?.value ?? 1;
    reasons.push(`"${injuredCue}" -> ${injured} injured`);
  }
  const criticalCue = hasAny(t, lexicon.critical);
  if (criticalCue) reasons.push(`"${criticalCue}" -> critical medical`);
  const vulnerableCue = hasAny(t, lexicon.vulnerable);
  if (vulnerableCue) reasons.push(`"${vulnerableCue}" -> vulnerable person`);
  const isolatedCue = hasAny(t, lexicon.isolated);
  if (isolatedCue) reasons.push(`"${isolatedCue}" -> isolated`);

  let roadClaim: RoadClaim | null = null;
  const roadRelated =
    primary === 'FLOODED_ROAD' ||
    primary === 'ROAD_BLOCKAGE' ||
    /\b(road|marg|path|bridge|underpass|sadak|rasta|highway|nh\d*)\b/.test(t);
  if (roadRelated) {
    const openCue = hasAny(t, lexicon.roadOpen);
    const blockedCue = hasAny(t, lexicon.roadBlocked);
    if (openCue && !/still blocked|not open/.test(t)) roadClaim = 'OPEN';
    else if (blockedCue || primary === 'FLOODED_ROAD') roadClaim = 'BLOCKED';
    if (roadClaim) reasons.push(`road reported ${roadClaim}`);
  }

  const sector = /(?:sector|sec|सेक्टर|ਸੈਕਟਰ)\s*-?\s*(\d{1,3}\s?[a-z]?)\b/.exec(t);
  const locationHint = sector ? `Sector ${sector[1]!.replace(/\s/g, '').toUpperCase()}` : null;

  const trapped = matched.includes('PERSON_TRAPPED');
  const tri = triage({
    type: primary,
    isSos: opts.isSos,
    peopleAffected: peopleAffected ?? 0,
    injured: injured ?? 0,
    criticalMedical: Boolean(criticalCue),
    trapped,
    vulnerable: Boolean(vulnerableCue),
    isolated: Boolean(isolatedCue),
    hazardSeverity: opts.hazardSeverity ?? null,
    reportedAt: opts.now ?? Date.now(),
    now: opts.now,
  });

  const signals = reasons.length;
  const confidence = Math.min(0.9, primary === 'OTHER' ? 0.2 : 0.4 + 0.1 * signals);
  return {
    engine: RULES_ENGINE,
    type: primary,
    secondaryTypes,
    peopleAffected,
    injured,
    criticalMedical: Boolean(criticalCue),
    trapped,
    vulnerable: Boolean(vulnerableCue),
    isolated: Boolean(isolatedCue),
    roadClaim,
    locationHint,
    language,
    suggestedPriority: tri.priority,
    reasons,
    confidence: Math.round(confidence * 100) / 100,
  };
}
