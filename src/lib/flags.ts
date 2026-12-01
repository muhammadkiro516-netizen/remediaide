/**
 * Feature flags (build-time). Next.js only inlines NEXT_PUBLIC_* when written literally as
 * `process.env.NEXT_PUBLIC_...`, so each flag reads its variable literally (an env object cannot be passed around).
 * Every flag is OFF unless explicitly set to "1" — production does not set them (CAC final rule: new features only on preview).
 */
export function isOn(value: string | undefined): boolean {
  return value === '1';
}

export function teacherCorrectionEnabled(): boolean {
  return isOn(process.env.NEXT_PUBLIC_FF_TEACHER_CORRECTION);
}
