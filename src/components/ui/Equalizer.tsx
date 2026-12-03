import { cn } from "@/lib/cn";

/** Barras animadas que marcan la canción que está sonando. */
export function Equalizer({ className }: { className?: string }) {
  return (
    <span className={cn("flex h-3.5 items-end gap-[2px]", className)} aria-hidden="true">
      {[0, 1, 2, 3].map((index) => (
        <span
          key={index}
          className="eq-bar w-[3px] rounded-full bg-current"
          style={{ animationDelay: `${index * 130}ms` }}
        />
      ))}
    </span>
  );
}
