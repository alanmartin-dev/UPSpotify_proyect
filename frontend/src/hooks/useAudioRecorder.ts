import { useCallback, useEffect, useRef, useState } from "react";

/** Más no ayuda: los previews de la medición son de 30 s y Whisper procesa ventanas de 30 s. */
export const MAX_RECORDING_SECONDS = 30;

/**
 * Sin el procesado de voz del navegador. Chrome/Edge/Firefox activan por defecto la cancelación de eco,
 * la supresión de ruido y el control de ganancia: sirven para una llamada, pero tratan la música como
 * ruido y la atenúan, y Whisper recibe el canto recortado.
 */
const MUSIC_CONSTRAINTS: MediaTrackConstraints = {
  echoCancellation: false,
  noiseSuppression: false,
  autoGainControl: false,
  channelCount: 1,
};

/**
 * Graba el micrófono con MediaRecorder (webm/opus en Chrome y Firefox) y entrega el audio al detener.
 * `elapsed` cuenta los segundos; a los MAX_RECORDING_SECONDS se detiene solo.
 */
export function useAudioRecorder(onRecorded: (audio: Blob, filename: string) => void) {
  const [recording, setRecording] = useState(false);
  const [elapsed, setElapsed] = useState(0);
  const [error, setError] = useState<string | null>(null);
  const recorderRef = useRef<MediaRecorder | null>(null);
  const callbackRef = useRef(onRecorded);
  const supported =
    typeof window !== "undefined" &&
    typeof window.MediaRecorder !== "undefined" &&
    Boolean(navigator.mediaDevices?.getUserMedia);

  useEffect(() => {
    callbackRef.current = onRecorded;
  }, [onRecorded]);

  useEffect(() => () => recorderRef.current?.stop(), []);

  useEffect(() => {
    if (!recording) return;
    const startedAt = Date.now();
    setElapsed(0);
    const timer = window.setInterval(() => {
      const seconds = Math.floor((Date.now() - startedAt) / 1000);
      setElapsed(seconds);
      if (seconds >= MAX_RECORDING_SECONDS) {
        recorderRef.current?.stop();
        recorderRef.current = null;
      }
    }, 250);
    return () => window.clearInterval(timer);
  }, [recording]);

  /** true si empezó a grabar. */
  const start = useCallback(async (): Promise<boolean> => {
    setError(null);
    try {
      let stream: MediaStream;
      try {
        stream = await navigator.mediaDevices.getUserMedia({ audio: MUSIC_CONSTRAINTS });
      } catch (err) {
        // Algún navegador rechaza las restricciones: se reintenta con la configuración por defecto.
        if (err instanceof DOMException && err.name === "OverconstrainedError") {
          stream = await navigator.mediaDevices.getUserMedia({ audio: true });
        } else {
          throw err;
        }
      }
      const recorder = new MediaRecorder(stream);
      const chunks: Blob[] = [];
      recorder.ondataavailable = (event) => {
        if (event.data.size) chunks.push(event.data);
      };
      recorder.onstop = () => {
        stream.getTracks().forEach((track) => track.stop());
        setRecording(false);
        const type = recorder.mimeType || "audio/webm";
        const ext = type.includes("ogg") ? "ogg" : type.includes("mp4") ? "m4a" : "webm";
        if (chunks.length) callbackRef.current(new Blob(chunks, { type }), `microfono.${ext}`);
      };
      recorder.start();
      recorderRef.current = recorder;
      setRecording(true);
      return true;
    } catch {
      setError("No se pudo usar el micrófono (permiso denegado o sin micrófono).");
      return false;
    }
  }, []);

  const stop = useCallback(() => {
    recorderRef.current?.stop();
    recorderRef.current = null;
  }, []);

  return { supported, recording, elapsed, error, start, stop };
}
