import { useEffect, useRef, useState } from "react";
import { cn } from "@/lib/cn";
import { runSmokeSplash } from "@/lib/smokeSplash";
import { markSplashShown, shouldShowSplash } from "@/lib/splash";

/**
 * Overlay de arranque. Vive fuera del router: solo se monta una vez por sesión
 * y la app ya está renderizada debajo. Ver DESIGN.md §6.1.
 */
export function SplashScreen() {
  // Se decide en el inicializador para que StrictMode no lo cancele.
  const [visible, setVisible] = useState(() => shouldShowSplash());
  const [leaving, setLeaving] = useState(false);
  const canvasRef = useRef<HTMLCanvasElement>(null);

  useEffect(() => {
    if (!visible) return;
    markSplashShown();

    const canvas = canvasRef.current;
    if (!canvas) {
      setVisible(false);
      return;
    }

    const handle = runSmokeSplash(canvas, {
      onFade: () => setLeaving(true),
      onDone: () => setVisible(false),
    });

    // Red de seguridad: si algo se atasca, el overlay nunca tapa la app.
    const failsafe = window.setTimeout(() => setVisible(false), 2600);

    return () => {
      handle.cancel();
      window.clearTimeout(failsafe);
    };
  }, [visible]);

  if (!visible) return null;

  return (
    <div
      role="status"
      aria-live="polite"
      className={cn(
        "fixed inset-0 z-[100] overflow-hidden bg-ink transition-opacity duration-[420ms]",
        leaving ? "pointer-events-none opacity-0" : "opacity-100",
      )}
      style={{ transitionTimingFunction: "var(--ease-out)" }}
    >
      <div className="splash-glow" aria-hidden="true" />
      <canvas ref={canvasRef} className="h-full w-full" aria-hidden="true" />
      <span className="sr-only">Cargando UPSpotify</span>
    </div>
  );
}
