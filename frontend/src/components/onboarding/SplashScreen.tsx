import { useEffect, useState } from "react";
import { LogoMark } from "@/components/ui/LogoMark";
import { markSplashShown, shouldShowSplash } from "@/lib/splash";

const FAILSAFE_MS = 800;

/**
 * Overlay de arranque «UPSweep». Vive fuera del router: la app ya está montada
 * debajo y el barrido la revela de izquierda a derecha. Ver DESIGN.md §6.1.
 */
export function SplashScreen() {
  // Se decide en el inicializador para que StrictMode no lo cancele.
  const [visible, setVisible] = useState(() => shouldShowSplash());

  useEffect(() => {
    if (!visible) return;
    markSplashShown();

    // Red de seguridad: si la animación no dispara su fin, nunca tapa la app.
    const failsafe = window.setTimeout(() => setVisible(false), FAILSAFE_MS);
    return () => window.clearTimeout(failsafe);
  }, [visible]);

  if (!visible) return null;

  return (
    <div
      role="status"
      aria-live="polite"
      className="fixed inset-0 z-[100] overflow-hidden"
    >
      {/* Cortina de tinta: la marca viaja montada en ella y el borde de luz
          revela la app a su paso. */}
      <div
        aria-hidden="true"
        className="splash-wipe__panel"
        onAnimationEnd={(event) => {
          if (event.animationName === "splash-panel-out") setVisible(false);
        }}
      >
        <div className="splash-wipe__skin">
          <div className="splash-glow" />
          <div className="splash-grid" />
          <div className="splash-vignette" />
        </div>
        <div className="splash-wipe__beam" />
      </div>

      <div className="splash-wipe__brand" aria-hidden="true">
        <LogoMark className="brand-glow h-24 w-24 sm:h-28 sm:w-28" />
        <span className="splash-wipe__word wordmark text-gradient">UPSPOTIFY</span>
      </div>

      <span className="sr-only">Cargando UPSpotify</span>
    </div>
  );
}
