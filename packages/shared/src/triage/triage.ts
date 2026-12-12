/**
 * Deterministic, explainable triage (triage-v1). The backend is authoritative;
 * phones run the same rules to show a *local estimate* while offline.
 * Weights live in data/rules/triage.json and are shared with the Python port.
 */
import rules from '../../../../data/rules/triage.json';
import type { TriageFactor, TriageResult } from '../types/domain';
import type { AlertSeverity, IncidentType, Priority, VerificationStatus } from '../types/enums';

interface FactorRule {
  code: string;
  label: string;
  weight: number;
  perUnit?: number;
  maxUnits?: number;
  severityBonus?: Record<string, number>;
}

export interface TriageInput {
  type: IncidentType;
  isSos?: boolean;
  peopleAffected?: number;
  injured?: number;
  criticalMedical?: boolean;
  trapped?: boolean;
  vulnerable?: boolean;
  isolated?: boolean;
  hazardSeverity?: AlertSeverity | null;
  hazardName?: string | null;
  reportedAt?: string | number | null;
  verification?: VerificationStatus;
  now?: number;
}

const FACTORS = new Map<string, FactorRule>((rules.factors as FactorRule[]).map((f) => [f.code, f]));
const TYPE_FACTORS = rules.typeFactors as Record<string, string[]>;
export const TRIAGE_ENGINE = rules.version;
export const TRIAGE_THRESHOLDS = rules.thresholds as { P1: number; P2: number };

export function triage(input: TriageInput): TriageResult {
  const factors: TriageFactor[] = [];
  const applied = new Set<string>();
  const add = (code: string, points: number, labelOverride?: string) => {
    const f = FACTORS.get(code);
    if (!f || applied.has(code) || points === 0) return;
    applied.add(code);
    factors.push({ code, label: labelOverride ?? f.label, points });
  };

  for (const code of TYPE_FACTORS[input.type] ?? []) add(code, FACTORS.get(code)?.weight ?? 0);
  if (input.isSos) add('SOS', FACTORS.get('SOS')!.weight);
  if (input.trapped) add('TRAPPED', FACTORS.get('TRAPPED')!.weight);
  if (input.criticalMedical) add('CRITICAL_INJURY', FACTORS.get('CRITICAL_INJURY')!.weight);

  const injured = Math.max(0, Math.floor(input.injured ?? 0));
  if (injured > 0) {
    const f = FACTORS.get('INJURED')!;
    const extra = Math.min(injured - 1, f.maxUnits ?? 0) * (f.perUnit ?? 0);
    add('INJURED', f.weight + extra, `${injured} injured`);
  }
  const people = Math.max(0, Math.floor(input.peopleAffected ?? 0));
  if (people > 0) {
    const f = FACTORS.get('PEOPLE_AFFECTED')!;
    add(
      'PEOPLE_AFFECTED',
      f.weight + Math.min(people, f.maxUnits ?? 0) * (f.perUnit ?? 0),
      `${people} people affected`,
    );
  }
  if (input.hazardSeverity) {
    const f = FACTORS.get('IN_HAZARD_ZONE')!;
    const bonus = f.severityBonus?.[input.hazardSeverity] ?? 0;
    add(
      'IN_HAZARD_ZONE',
      f.weight + bonus,
      `inside ${input.hazardSeverity.toLowerCase()} hazard zone${input.hazardName ? ` (${input.hazardName})` : ''}`,
    );
  }
  if (input.vulnerable) add('VULNERABLE', FACTORS.get('VULNERABLE')!.weight);
  if (input.isolated) add('ISOLATED', FACTORS.get('ISOLATED')!.weight);

  if (input.reportedAt != null) {
    const now = input.now ?? Date.now();
    const t = typeof input.reportedAt === 'number' ? input.reportedAt : Date.parse(input.reportedAt);
    const ageMin = (now - t) / 60000;
    if (ageMin <= 15) add('FRESH', FACTORS.get('FRESH')!.weight);
    else if (ageMin > 360 && (input.verification ?? 'UNVERIFIED') === 'UNVERIFIED')
      add('STALE', FACTORS.get('STALE')!.weight);
  }

  const score = factors.reduce((s, f) => s + f.points, 0);
  factors.sort((a, b) => b.points - a.points);
  return { priority: priorityForScore(score), score, factors, engine: TRIAGE_ENGINE };
}

export function priorityForScore(score: number): Priority {
  if (score >= TRIAGE_THRESHOLDS.P1) return 'P1';
  if (score >= TRIAGE_THRESHOLDS.P2) return 'P2';
  return 'P3';
}

/** "+ critical injury  + trapped people ..." style explanation. */
export function explainTriage(r: TriageResult, max = 5): string[] {
  return r.factors
    .filter((f) => f.points > 0)
    .slice(0, max)
    .map((f) => `+ ${f.label}`);
}
