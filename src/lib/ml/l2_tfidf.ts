/**
 * RemediAide 2.0 — edge Layer 2 (D-29b): bilingual TF-IDF (word 1–2 + char_wb 3–5) + multinomial logistic regression,
 * a TypeScript port of sklearn's TfidfVectorizer.transform + LogisticRegression.decision_function with int8 weights.
 * Trained on MAP (MIT) + MAP-ID (MIT) only, so the artefact contains no Eedi data and is committed to the repo.
 * Parity with Python is tested on 500 sentences (top-3 identical ≥ 99%, D-29b).
 */
import { gunzipSync } from 'node:zlib';
import { readFileSync } from 'node:fs';

export interface TfidfArtifact {
  format: string;
  classes: string[];
  word: { terms: string[]; idf: number[] };
  char: { terms: string[]; idf: number[] };
  n_features: number;
  W_int8_b64: string;
  scale: number[];
  bias: number[];
  temperature: number;
  candidates: Record<string, string[]>;
  config: Record<string, number>;
}

export interface L2Output {
  probs: number[];                    // over classes, candidate-masked, temperature-scaled
  cat3: [number, number, number];     // Correct, Misconception, Neither
  label: string;                      // misconception part of the top class ("NA" when not a misconception)
  topClass: string;
  prob: number;
  pTrueMisc: number;
  top3: string[];
}

const WORD_CHAR = new RegExp('[\\p{L}\\p{N}_]', 'u');
const MULTI_SPACE = new RegExp('\\s\\s+', 'gu');
const SPLIT_WS = new RegExp('[\\s\\u001c-\\u001f\\u0085]+', 'u');

/** sklearn token_pattern (?u)\b\w\w+\b == maximal runs of word characters with length ≥ 2 (code points). */
export function wordTokens(text: string): string[] {
  const out: string[] = [];
  let cur: string[] = [];
  for (const ch of Array.from(text)) {
    if (WORD_CHAR.test(ch)) cur.push(ch);
    else {
      if (cur.length >= 2) out.push(cur.join(''));
      cur = [];
    }
  }
  if (cur.length >= 2) out.push(cur.join(''));
  return out;
}

export function wordNgrams(text: string): string[] {
  const toks = wordTokens(text.toLowerCase());
  const out = [...toks];
  for (let i = 0; i + 1 < toks.length; i++) out.push(`${toks[i]} ${toks[i + 1]}`);
  return out;
}

/** sklearn _char_wb_ngrams (min_n=3, max_n=5) on the lower-cased text. Python str.split() whitespace. */
export function charWbNgrams(text: string, minN = 3, maxN = 5): string[] {
  const doc = text.toLowerCase().replace(MULTI_SPACE, ' ');
  const words = doc.split(SPLIT_WS).filter((w) => w.length > 0);
  const out: string[] = [];
  for (const w0 of words) {
    const w = Array.from(` ${w0} `);
    const L = w.length;
    for (let n = minN; n <= maxN; n++) {
      let offset = 0;
      out.push(w.slice(offset, offset + n).join(''));
      while (offset + n < L) {
        offset += 1;
        out.push(w.slice(offset, offset + n).join(''));
      }
      if (offset === 0) break; // short word counted once
    }
  }
  return out;
}

export class TfidfL2 {
  readonly classes: string[];
  private readonly wordIdx: Map<string, number>;
  private readonly charIdx: Map<string, number>;
  private readonly W: Int8Array;
  private readonly F: number;
  private readonly cat: string[];

  constructor(private readonly a: TfidfArtifact) {
    this.classes = a.classes;
    this.wordIdx = new Map(a.word.terms.map((t, i) => [t, i]));
    this.charIdx = new Map(a.char.terms.map((t, i) => [t, i]));
    const buf = Buffer.from(a.W_int8_b64, 'base64');
    this.W = new Int8Array(buf.buffer, buf.byteOffset, buf.byteLength);
    this.F = a.n_features;
    if (this.W.length !== this.F * a.classes.length) throw new Error('l2 tfidf: weight size mismatch');
    this.cat = a.classes.map((c) => c.split(':')[0].split('_').slice(1).join('_'));
  }

  static fromFile(path: string): TfidfL2 {
    const raw = readFileSync(path);
    const json = path.endsWith('.gz') ? gunzipSync(raw).toString('utf8') : raw.toString('utf8');
    return new TfidfL2(JSON.parse(json) as TfidfArtifact);
  }

  /** Sparse TF-IDF features: sublinear tf × idf, L2-normalised per vectorizer, then concatenated (word, char). */
  features(text: string): Map<number, number> {
    const out = new Map<number, number>();
    const block = (grams: string[], idx: Map<string, number>, idf: number[], offset: number) => {
      const cnt = new Map<number, number>();
      for (const g of grams) {
        const j = idx.get(g);
        if (j !== undefined) cnt.set(j, (cnt.get(j) ?? 0) + 1);
      }
      let norm = 0;
      const vals: [number, number][] = [];
      cnt.forEach((c, j) => {
        const v = (1 + Math.log(c)) * idf[j];
        vals.push([j, v]);
        norm += v * v;
      });
      norm = Math.sqrt(norm);
      if (norm > 0) for (const [j, v] of vals) out.set(offset + j, v / norm);
    };
    block(wordNgrams(text), this.wordIdx, this.a.word.idf, 0);
    block(charWbNgrams(text), this.charIdx, this.a.char.idf, this.a.word.terms.length);
    return out;
  }

  logits(text: string): number[] {
    const x = this.features(text);
    const K = this.classes.length;
    const z = new Array<number>(K).fill(0);
    for (let k = 0; k < K; k++) {
      let s = 0;
      const base = k * this.F;
      x.forEach((v, j) => { s += this.W[base + j] * v; });
      z[k] = s * this.a.scale[k] + this.a.bias[k];
    }
    return z;
  }

  predict(text: string, questionId: string | number, isCorrect: boolean): L2Output {
    const z = this.logits(text);
    const allowed = this.a.candidates[`${questionId}|${isCorrect ? 'True' : 'False'}`];
    const ok = this.classes.map((c) => (allowed ? allowed.includes(c) : true));
    if (!ok.some(Boolean)) ok.fill(true);
    const T = this.a.temperature;
    let mx = -Infinity;
    z.forEach((v, k) => { if (ok[k]) mx = Math.max(mx, v / T); });
    const e = z.map((v, k) => (ok[k] ? Math.exp(v / T - mx) : 0));
    const s = e.reduce((a, b) => a + b, 0);
    const probs = e.map((v) => v / s);
    const cat3: [number, number, number] = [0, 0, 0];
    let pTrueMisc = 0;
    probs.forEach((p, k) => {
      const c = this.cat[k];
      if (c === 'Correct') cat3[0] += p;
      else if (c === 'Misconception') cat3[1] += p;
      else cat3[2] += p;
      if (this.classes[k].startsWith('True_Misconception')) pTrueMisc += p;
    });
    // stable descending order (numpy argsort(-p, kind="stable"))
    const order = probs.map((p, k) => [p, k] as const).sort((a, b) => b[0] - a[0] || a[1] - b[1]).map(([, k]) => k);
    const top = order[0];
    return { probs, cat3, label: this.classes[top].split(':').slice(1).join(':'), topClass: this.classes[top],
             prob: probs[top], pTrueMisc, top3: order.slice(0, 3).map((k) => this.classes[k]) };
  }
}

/** Model input template (ml/src/remediaide_ml/l2/tfidf.py build_text). */
export function buildText(question: string, answer: string, isCorrect: boolean, explanation: string, lang: 'id' | 'en' = 'id'): string {
  if (lang === 'en') return `Question: ${question} [SEP] Answer: ${answer} (${isCorrect ? 'correct' : 'incorrect'}) [SEP] Explanation: ${explanation}`;
  return `Soal: ${question} [SEP] Jawaban: ${answer} (${isCorrect ? 'benar' : 'salah'}) [SEP] Alasan: ${explanation}`;
}
