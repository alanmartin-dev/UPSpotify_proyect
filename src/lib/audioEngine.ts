class AudioEngine {
  readonly el: HTMLAudioElement;

  onTime?: (ms: number) => void;
  onDuration?: (ms: number) => void;
  onEnd?: () => void;
  onPlayStateChange?: (playing: boolean) => void;

  constructor() {
    this.el = new Audio();
    this.el.preload = "metadata";

    this.el.addEventListener("timeupdate", () => {
      this.onTime?.(this.el.currentTime * 1000);
    });

    this.el.addEventListener("loadedmetadata", () => {
      if (Number.isFinite(this.el.duration)) {
        this.onDuration?.(this.el.duration * 1000);
      }
    });

    this.el.addEventListener("ended", () => this.onEnd?.());
    this.el.addEventListener("play", () => this.onPlayStateChange?.(true));
    this.el.addEventListener("pause", () => this.onPlayStateChange?.(false));
  }

  load(src: string) {
    if (this.el.src === src) return;
    this.el.src = src;
    this.el.load();
  }

  async play() {
    try {
      await this.el.play();
    } catch {
      // El navegador puede bloquear el autoplay; el usuario puede reintentar.
    }
  }

  pause() {
    this.el.pause();
  }

  seek(ms: number) {
    if (!Number.isFinite(this.el.duration)) return;
    this.el.currentTime = Math.min(this.el.duration, Math.max(0, ms / 1000));
  }

  setVolume(volume: number) {
    this.el.volume = Math.min(1, Math.max(0, volume));
  }

  setMuted(muted: boolean) {
    this.el.muted = muted;
  }
}

export const audioEngine = new AudioEngine();
