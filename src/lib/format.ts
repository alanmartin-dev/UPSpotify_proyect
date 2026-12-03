export function formatDuration(ms: number): string {
  if (!Number.isFinite(ms) || ms <= 0) return "0:00";
  const total = Math.round(ms / 1000);
  const minutes = Math.floor(total / 60);
  const seconds = total % 60;
  return `${minutes}:${seconds.toString().padStart(2, "0")}`;
}

export function formatScore(score: number): string {
  return `${Math.round(clamp01(score) * 100)}%`;
}

export function clamp01(value: number): number {
  return Math.min(1, Math.max(0, value));
}
