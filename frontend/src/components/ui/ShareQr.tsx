import { useEffect, useState } from "react";
import { createPortal } from "react-dom";
import { Check, Copy, QrCode, X } from "lucide-react";
import QRCode from "qrcode";
import { cn } from "@/lib/cn";

/**
 * Dirección a la que apunta el QR.
 * - VITE_PUBLIC_URL (si está): la URL pública (servidor o túnel). Sirve aunque presentes desde localhost.
 * - Si no: la dirección con la que abriste la app.
 */
function joinUrl(): string {
  const configured = (import.meta.env.VITE_PUBLIC_URL as string | undefined)?.trim();
  return (configured || window.location.origin).replace(/\/+$/, "");
}

const LOCAL_HOST = /^https?:\/\/(localhost|127\.0\.0\.1|\[::1\])(:\d+)?$/;

/** Botón «Únete con QR» + ventana grande para proyectar y que el público entre desde el celular. */
export function ShareQr({ compact = false }: { compact?: boolean }) {
  const [open, setOpen] = useState(false);

  return (
    <>
      <button
        type="button"
        onClick={() => setOpen(true)}
        aria-label="Mostrar código QR para unirse"
        title="Mostrar código QR para unirse"
        className={cn(
          "inline-flex cursor-pointer items-center justify-center gap-2 rounded-xl border border-line/70 text-sm font-medium text-muted transition hover:border-accent/50 hover:bg-elevated/70 hover:text-fg active:scale-95",
          compact ? "h-9 w-9 rounded-full lg:hidden" : "h-9 w-full px-3",
        )}
      >
        <QrCode className="h-4 w-4" aria-hidden="true" />
        {!compact && <span>Únete con QR</span>}
      </button>
      {open && createPortal(<QrDialog onClose={() => setOpen(false)} />, document.body)}
    </>
  );
}

function QrDialog({ onClose }: { onClose: () => void }) {
  const url = joinUrl();
  const isLocal = LOCAL_HOST.test(url);
  const isHttps = url.startsWith("https://");
  const [src, setSrc] = useState<string | null>(null);
  const [copied, setCopied] = useState(false);

  useEffect(() => {
    // Negro sobre blanco siempre: es lo que mejor leen las cámaras, sin importar el tema.
    QRCode.toDataURL(url, { width: 900, margin: 2, errorCorrectionLevel: "M", color: { dark: "#000000", light: "#FFFFFF" } })
      .then(setSrc)
      .catch(() => setSrc(null));
  }, [url]);

  useEffect(() => {
    const onKey = (event: KeyboardEvent) => event.key === "Escape" && onClose();
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);

  const copy = async () => {
    try {
      await navigator.clipboard.writeText(url);
      setCopied(true);
      window.setTimeout(() => setCopied(false), 1800);
    } catch {
      /* sin permiso de portapapeles: el enlace igual está escrito en pantalla */
    }
  };

  return (
    <div
      className="fixed inset-0 z-50 grid place-items-center overflow-y-auto bg-ink/85 p-4 backdrop-blur-sm"
      onClick={onClose}
    >
      <div
        role="dialog"
        aria-modal="true"
        aria-labelledby="qr-title"
        className="reveal-up relative w-full max-w-md rounded-3xl border border-line bg-surface p-6 text-center shadow-2xl sm:p-8"
        onClick={(event) => event.stopPropagation()}
      >
        <button
          type="button"
          onClick={onClose}
          aria-label="Cerrar"
          autoFocus
          className="absolute right-3 top-3 grid h-9 w-9 cursor-pointer place-items-center rounded-full text-muted transition hover:bg-elevated hover:text-fg"
        >
          <X className="h-4 w-4" />
        </button>

        <p className="text-[11px] font-semibold uppercase tracking-[0.22em] text-accent">UPSpotify</p>
        <h2 id="qr-title" className="mt-1 font-display text-2xl font-semibold sm:text-3xl">
          Únete desde tu celular
        </h2>
        <p className="mt-1 text-sm text-muted">Abre la cámara y apunta al código.</p>

        <div className="mx-auto mt-5 aspect-square w-full max-w-[min(22rem,70vh)] overflow-hidden rounded-2xl bg-white p-3">
          {src ? (
            <img src={src} alt={`Código QR que abre ${url}`} className="h-full w-full [image-rendering:pixelated]" />
          ) : (
            <div className="h-full w-full animate-pulse rounded-xl bg-slate-200" />
          )}
        </div>

        <button
          type="button"
          onClick={copy}
          className="mx-auto mt-4 inline-flex max-w-full cursor-pointer items-center gap-2 rounded-full px-3 py-1.5 text-sm font-medium text-accent transition hover:bg-accent/10"
        >
          <span className="truncate">{url.replace(/^https?:\/\//, "")}</span>
          {copied ? <Check className="h-4 w-4 shrink-0" /> : <Copy className="h-4 w-4 shrink-0" />}
          <span className="sr-only">{copied ? "Enlace copiado" : "Copiar enlace"}</span>
        </button>

        {isLocal ? (
          <p className="mt-3 rounded-xl bg-signal/10 px-3 py-2 text-xs leading-snug text-signal">
            Este QR apunta a <b>localhost</b>: en otro celular no abrirá nada. Publica la app (o abre un
            túnel) y pon esa dirección en <code>VITE_PUBLIC_URL</code>.
          </p>
        ) : (
          !isHttps && (
            <p className="mt-3 text-xs leading-snug text-muted">
              Sin https la app abre, pero el celular no dejará usar el micrófono.
            </p>
          )
        )}
      </div>
    </div>
  );
}
