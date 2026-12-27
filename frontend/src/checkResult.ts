import type { DraftCheck } from './aiChat';
import type { TrialVector, SystemFields } from './vectorTrial';
import type { QRResult } from './qrTrial';
import type { Geometry, VectorChoices } from './VectorGeometry';

type Detail = { caption: string; action: string };
type Frame = Detail & { rows: string[][]; changed: number[] };
export type Substitution = {
  state: 'equality' | 'deduction' | 'consistent'; index?: number;
  rows: { formula: string; calculation: string; equal: boolean }[];
};
export type MathWork = {
  kind: 'math'; title: string; source: string; answer: string; reason: string; carried: boolean;
  frames: Frame[]; split: number; details: Detail[];
  issue?: boolean;
  vector?: TrialVector;
  qrTrial?: QRResult;
  equationTrial?: { values: string; matches: boolean[]; unique: boolean | null; claim: string; inline?: Substitution };
  partialTrial?: { values: string; missing: string[]; feasible: boolean; forced: string[]; variable: string[];
    remaining: number | null; originalFree: number | null; conflict: number[]; inconsistent: boolean };
  system?: SystemFields;
  geometry?: Geometry;
  fit?: { input: string; operation: string };
  eigen?: { matrix: string; values: string[] };
  qr?: { rank:number; factors:string[]; columns:{start:number; direction:number}[]; skipped:number[] };
};
type MatrixInput = { label: string; entries: string[][]; rows: number; columns: number };
export type MatrixChoices = (MatrixInput & { kind: 'matrix'; actions: string[] }) |
  { kind: 'fit'; input: string; operands: MatrixInput[]; actions: string[]; source?: string[] } |
  { kind: 'pair'; operands: MatrixInput[]; compatible: boolean; actions: string[] };
export type NextHint = { kind: 'hint'; title:string; action:string; prompt:string; line:number };
export type Result = MathWork | MatrixChoices | VectorChoices | NextHint |
  { kind: 'draft'; check: DraftCheck } | { kind: 'unsupported' };
export type CheckBody = ({ question: string; previous?: string | string[] } |
  { context: { exercise_id: string; steps: string[] } }) & { hint?:true };

export type Props = {
  body: CheckBody;
  worksheet?: import('./worksheetRows').Worksheet;
  sample: (s: string) => void;
  calculate: (operation?: string, source?: string, preserve?: boolean) => void;
  canReselect: boolean;
  editor: {
    open: boolean;
    formId: string;
    start: () => void;
    verify: (question: string) => void;
  };
};

export type DetailProps = Pick<Props, 'editor' | 'calculate'> & {
  result: MathWork | MatrixChoices | VectorChoices;
};

export function isPair(result: MathWork) {
  return /,\\quad [AB]=/.test(result.source);
}
