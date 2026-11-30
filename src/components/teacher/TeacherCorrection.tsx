'use client';

/**
 * D-36 "Koreksi label" (behind NEXT_PUBLIC_FF_TEACHER_CORRECTION). The teacher picks the correct quadrant for one
 * student x question (KC) and may add a short note; the server stores it with the model output at that moment.
 */
import React, { useState } from 'react';
import { CORRECTION_LABELS, NOTE_MAX, type CorrectionLabel } from '@/lib/ml/corrections';

export const CORRECTION_TEXT: Record<CorrectionLabel, string> = {
  PAHAM_KONSEP: 'Paham',
  LUCKY_GUESS: 'Tebakan beruntung',
  MISKONSEPSI: 'Miskonsepsi',
  TIDAK_PAHAM: 'Tidak paham',
};

export function CorrectionCell({
  sessionId, studentId, kcId, current, onSaved,
}: {
  sessionId: string;
  studentId: string;
  kcId: string;
  current?: string;
  onSaved: (teacherLabel: string, agree: boolean) => void;
}) {
  const [open, setOpen] = useState(false);
  const [label, setLabel] = useState<CorrectionLabel | ''>('');
  const [note, setNote] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function save() {
    if (!label) return;
    setBusy(true);
    setError(null);
    try {
      const res = await fetch('/api/teacher-corrections', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ sessionId, studentId, kcId, teacherLabel: label, note: note.trim() || null }),
      });
      const j = await res.json().catch(() => null);
      if (!res.ok || !j?.success) throw new Error(j?.error?.message ?? `HTTP ${res.status}`);
      onSaved(label, Boolean(j.data?.agree));
      setOpen(false);
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Gagal menyimpan.');
    } finally {
      setBusy(false);
    }
  }

  if (!open) {
    return (
      <span className="inline-flex items-center gap-1">
        {current && (
          <span className="rounded bg-emerald-50 px-1.5 py-0.5 text-[11px] text-emerald-800" data-testid="correction-current">
            guru: {CORRECTION_TEXT[current as CorrectionLabel] ?? current}
          </span>
        )}
        <button type="button" onClick={() => setOpen(true)} className="rounded border px-1.5 py-0.5 text-[11px] hover:bg-gray-50">
          {current ? 'Ubah koreksi' : 'Koreksi label'}
        </button>
      </span>
    );
  }
  return (
    <span className="inline-flex flex-wrap items-center gap-1" role="group" aria-label="Koreksi label">
      <select aria-label="Label yang benar" value={label} onChange={(e) => setLabel(e.target.value as CorrectionLabel)}
        className="rounded border px-1 py-0.5 text-[11px]">
        <option value="">Label yang benar…</option>
        {CORRECTION_LABELS.map((q) => <option key={q} value={q}>{CORRECTION_TEXT[q]}</option>)}
      </select>
      <input aria-label="Catatan (opsional)" value={note} maxLength={NOTE_MAX} onChange={(e) => setNote(e.target.value)}
        placeholder="catatan singkat (tanpa nama siswa)" className="w-48 rounded border px-1 py-0.5 text-[11px]" />
      <button type="button" disabled={!label || busy} onClick={save}
        className="rounded bg-emerald-700 px-2 py-0.5 text-[11px] font-semibold text-white disabled:opacity-50">
        {busy ? 'Menyimpan…' : 'Simpan'}
      </button>
      <button type="button" onClick={() => setOpen(false)} className="rounded border px-1.5 py-0.5 text-[11px]">Batal</button>
      {error && <span role="alert" className="text-[11px] text-red-700">{error}</span>}
    </span>
  );
}

export function CorrectionSummary({ n, agreePct }: { n: number; agreePct: number | null }) {
  return (
    <p className="rounded-md border border-emerald-200 bg-emerald-50 px-3 py-2 text-sm text-emerald-900" data-testid="correction-summary">
      <strong>{n} koreksi</strong>
      {agreePct != null ? `, ${agreePct}% setuju dengan model` : ''}. Koreksi dicatat dan dipakai ulang untuk menyesuaikan
      ambang tunda dan bobot Miskonsepsi dengan aturan D-36 (minimal 30 koreksi).
    </p>
  );
}
