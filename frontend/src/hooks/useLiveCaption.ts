import { useCallback, useEffect, useRef } from "react";
import { getRecognitionCtor, type RecognitionLike } from "@/hooks/useSpeechRecognition";

/**
 * Subtítulos en vivo mientras se graba: la Web Speech API del navegador (Chrome / Edge) va
 * entregando lo que oye, para que el usuario vea las palabras y sepa cuándo parar.
 * Es solo una guía visual: la búsqueda usa la transcripción de Whisper en el servidor.
 */
export function useLiveCaption(onText: (text: string) => void, lang = "es-ES") {
  const recognitionRef = useRef<RecognitionLike | null>(null);
  const activeRef = useRef(false);
  const callbackRef = useRef(onText);
  const supported = Boolean(getRecognitionCtor());

  useEffect(() => {
    callbackRef.current = onText;
  }, [onText]);

  const stop = useCallback(() => {
    activeRef.current = false;
    recognitionRef.current?.stop();
    recognitionRef.current = null;
  }, []);

  useEffect(() => stop, [stop]);

  const start = useCallback(() => {
    const Ctor = getRecognitionCtor();
    if (!Ctor) return;
    activeRef.current = true;
    let before = ""; // lo mostrado en sesiones anteriores (Chrome corta la sesión tras un silencio)
    let shown = "";

    const open = () => {
      const recognition = new Ctor();
      recognition.lang = lang;
      recognition.interimResults = true;
      recognition.continuous = true;
      recognition.onresult = (event) => {
        const heard = Array.from(event.results, (result) => result[0]?.transcript ?? "").join(" ");
        shown = `${before} ${heard}`.replace(/\s+/g, " ").trim();
        callbackRef.current(shown);
      };
      recognition.onerror = () => undefined; // sin subtítulos no pasa nada: la grabación sigue
      recognition.onend = () => {
        if (!activeRef.current) return;
        before = shown; // se reabre y lo nuevo se agrega a lo que ya se ve
        open();
      };
      try {
        recognition.start();
        recognitionRef.current = recognition;
      } catch {
        activeRef.current = false;
      }
    };
    open();
  }, [lang]);

  return { supported, start, stop };
}
