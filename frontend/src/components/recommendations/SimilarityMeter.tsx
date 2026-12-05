import { cn } from "@/lib/cn";

type SimilarityMeterProps = {
  value: number;
  className?: string;
};

export function SimilarityMeter({ value, className }: SimilarityMeterProps) {
  const percent = Math.max(2, Math.min(100, value * 100));

  return (
    <div
      className={cn("h-1.5 w-20 overflow-hidden rounded-full bg-track/70", className)}
      role="img"
      aria-label={`Similitud ${Math.round(value * 100)}%`}
    >
      <div
        className="similarity-fill h-full rounded-full bg-gradient-to-r from-accent to-accent-soft"
        style={{ width: `${percent}%` }}
      />
    </div>
  );
}
