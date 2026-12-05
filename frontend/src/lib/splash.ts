const SESSION_KEY = "upspotify:splash";

/**
 * El splash es un ritual de arranque: una vez por sesión de pestaña.
 * `?nosplash=1` lo omite (debug/capturas) y `?splash=always` lo fuerza.
 */
export function shouldShowSplash() {
  if (typeof window === "undefined") return false;

  const params = new URLSearchParams(window.location.search);
  if (params.has("nosplash")) return false;

  // El flag de debug gana incluso a reduced-motion: es una decisión explícita
  // para revisar la animación, no el comportamiento por defecto.
  if (params.get("splash") === "always") return true;

  if (window.matchMedia?.("(prefers-reduced-motion: reduce)").matches) {
    return false;
  }

  // Automatización (CI, capturas): no bloquea la app.
  if (navigator.webdriver) return false;

  try {
    if (window.sessionStorage.getItem(SESSION_KEY) === "1") return false;
  } catch {
    return false;
  }

  return true;
}

export function markSplashShown() {
  try {
    window.sessionStorage.setItem(SESSION_KEY, "1");
  } catch {
    // Sesión no disponible (modo privado estricto): no pasa nada.
  }
}
