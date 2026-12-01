// @vitest-environment jsdom
import { afterEach, describe, expect, it, vi } from 'vitest';
import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import '@testing-library/jest-dom';
import { CorrectionCell, CorrectionSummary } from './TeacherCorrection';

afterEach(() => { cleanup(); vi.restoreAllMocks(); });

describe('CorrectionCell (D-36)', () => {
  it('posts the chosen label and note, then reports it', async () => {
    const f = vi.spyOn(globalThis, 'fetch').mockResolvedValue(
      new Response(JSON.stringify({ success: true, data: { agree: false } }), { status: 200 }));
    const onSaved = vi.fn();
    render(<CorrectionCell sessionId="s1" studentId="u1" kcId="q1" onSaved={onSaved} />);
    fireEvent.click(screen.getByRole('button', { name: 'Koreksi label' }));
    fireEvent.change(screen.getByLabelText('Label yang benar'), { target: { value: 'MISKONSEPSI' } });
    fireEvent.change(screen.getByLabelText('Catatan (opsional)'), { target: { value: 'menyamakan penyebut saja' } });
    fireEvent.click(screen.getByRole('button', { name: 'Simpan' }));
    await waitFor(() => expect(onSaved).toHaveBeenCalledWith('MISKONSEPSI', false));
    expect(f).toHaveBeenCalledWith('/api/teacher-corrections', expect.objectContaining({ method: 'POST',
      body: JSON.stringify({ sessionId: 's1', studentId: 'u1', kcId: 'q1', teacherLabel: 'MISKONSEPSI', note: 'menyamakan penyebut saja' }) }));
  });

  it('shows the current teacher label and the summary text', () => {
    render(<><CorrectionCell sessionId="s" studentId="u" kcId="q" current="TIDAK_PAHAM" onSaved={() => undefined} />
      <CorrectionSummary n={4} agreePct={75} /></>);
    expect(screen.getByTestId('correction-current')).toHaveTextContent('guru: Tidak paham');
    expect(screen.getByTestId('correction-summary')).toHaveTextContent('4 koreksi, 75% setuju dengan model');
  });
});
