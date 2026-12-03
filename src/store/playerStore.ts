import { create } from "zustand";
import { audioEngine } from "@/lib/audioEngine";
import type { Track } from "@/services/types";

const VOLUME_KEY = "upspotify:volume";

function readInitialVolume(): number {
  try {
    const raw = window.localStorage.getItem(VOLUME_KEY);
    if (raw === null) return 0.8;
    const stored = Number(raw);
    if (Number.isFinite(stored) && stored >= 0 && stored <= 1) return stored;
  } catch {
    // localStorage puede no estar disponible; usamos el valor por defecto.
  }
  return 0.8;
}

type PlayerState = {
  current: Track | null;
  queue: Track[];
  isPlaying: boolean;
  progressMs: number;
  durationMs: number;
  volume: number;
  muted: boolean;

  playTrack: (track: Track, queue?: Track[]) => void;
  toggle: () => void;
  next: () => void;
  prev: () => void;
  seek: (ms: number) => void;
  setVolume: (volume: number) => void;
  toggleMute: () => void;
};

export const usePlayerStore = create<PlayerState>((set, get) => {
  const start = (track: Track, queue: Track[]) => {
    set({
      current: track,
      queue,
      // `isPlaying` se confirma con el evento `play`: así no mentimos si el
      // navegador rechaza reproducir.
      isPlaying: false,
      progressMs: 0,
      durationMs: track.durationMs,
      muted: false,
    });

    // Sin audio reproducible la fila se muestra pero no suena.
    if (!track.previewUrl) return;

    audioEngine.load(track.previewUrl);
    audioEngine.seek(0);
    audioEngine.setVolume(get().volume);
    audioEngine.setMuted(false);
    void audioEngine.play().then((started) => {
      if (!started) set({ isPlaying: false });
    });
  };

  audioEngine.onTime = (progressMs) => set({ progressMs });
  audioEngine.onDuration = (durationMs) => set({ durationMs });
  audioEngine.onEnd = () => get().next();
  audioEngine.onPlayStateChange = (isPlaying) => set({ isPlaying });

  return {
    current: null,
    queue: [],
    isPlaying: false,
    progressMs: 0,
    durationMs: 0,
    volume: readInitialVolume(),
    muted: false,

    playTrack: (track, queue) => {
      const state = get();
      if (state.current?.id === track.id) {
        state.toggle();
        return;
      }
      const nextQueue = queue?.length ? queue : state.queue.length ? state.queue : [track];
      start(track, nextQueue);
    },

    toggle: () => {
      const { current, queue } = get();
      if (!current) {
        const first = queue[0];
        if (first) start(first, queue);
        return;
      }
      if (!current.previewUrl) return;
      if (audioEngine.el.paused) {
        void audioEngine.play().then((started) => {
          if (!started) set({ isPlaying: false });
        });
      } else {
        audioEngine.pause();
      }
    },

    next: () => {
      const { queue, current } = get();
      if (!queue.length) return;
      const index = current ? queue.findIndex((track) => track.id === current.id) : -1;
      start(queue[(index + 1) % queue.length], queue);
    },

    prev: () => {
      const { queue, current } = get();
      if (!queue.length) return;
      const index = current ? queue.findIndex((track) => track.id === current.id) : 0;
      start(queue[(index - 1 + queue.length) % queue.length], queue);
    },

    seek: (ms) => {
      audioEngine.seek(ms);
      set({ progressMs: Math.max(0, ms) });
    },

    setVolume: (volume) => {
      const next = Math.min(1, Math.max(0, volume));
      audioEngine.setVolume(next);
      audioEngine.setMuted(false);
      set({ volume: next, muted: false });
      try {
        window.localStorage.setItem(VOLUME_KEY, String(next));
      } catch {
        // Sin persistencia disponible.
      }
    },

    toggleMute: () => {
      const next = !get().muted;
      audioEngine.setMuted(next);
      set({ muted: next });
    },
  };
});
