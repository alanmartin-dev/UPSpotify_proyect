import { create } from "zustand";
import { persist } from "zustand/middleware";
import type { Track } from "@/services/types";

type LibraryState = {
  /** Canciones guardadas, indexadas por id. */
  tracks: Record<string, Track>;
  toggle: (track: Track) => void;
  clear: () => void;
};

export const useLibraryStore = create<LibraryState>()(
  persist(
    (set) => ({
      tracks: {},
      toggle: (track) =>
        set((state) => {
          const next = { ...state.tracks };
          if (next[track.id]) {
            delete next[track.id];
          } else {
            next[track.id] = track;
          }
          return { tracks: next };
        }),
      clear: () => set({ tracks: {} }),
    }),
    { name: "upspotify:library" },
  ),
);
