/**
 * Splash "UPSmoke": el wordmark se forma desde una nube de partículas y luego
 * se disipa. Canvas 2D puro, sin dependencias. Ver DESIGN.md §6.1.
 *
 * El texto se dibuja en un canvas offscreen, se muestrean sus píxeles y cada
 * muestra se convierte en una partícula con un sprite radial cacheado.
 */

import { BRAND, BRAND_GRADIENT } from "@/lib/brand";

const FONT_STACK = 'Sora, ui-sans-serif, system-ui, sans-serif';
const TAU = Math.PI * 2;
const CONVERGE_MS = 760;
const SETTLE_MS = 1180;
const DISSOLVE_MS = 1780;
const FADE_AT_MS = 1560;
const END_AT_MS = 1990;

type Particle = {
  tx: number;
  ty: number;
  dx: number;
  dy: number;
  driftX: number;
  rise: number;
  size: number;
  alpha: number;
  delay: number;
  dissolveDelay: number;
  phase: number;
  sway: number;
  sprite: HTMLCanvasElement;
};

type BuiltSplash = {
  ctx: CanvasRenderingContext2D;
  particles: Particle[];
  width: number;
  height: number;
};

export type SmokeSplashHandle = { cancel: () => void };

export function runSmokeSplash(
  canvas: HTMLCanvasElement,
  callbacks: { onFade?: () => void; onDone?: () => void } = {},
): SmokeSplashHandle {
  let cancelled = false;
  let frame = 0;

  const onVisibility = () => {
    if (document.hidden) finish();
  };

  function cleanup() {
    if (frame) cancelAnimationFrame(frame);
    frame = 0;
    document.removeEventListener("visibilitychange", onVisibility);
  }

  function finish() {
    if (cancelled) return;
    cancelled = true;
    cleanup();
    callbacks.onDone?.();
  }

  void (async () => {
    // La fuente debe existir para muestrear la forma correcta. Si tarda
    // demasiado, seguimos con el fallback del sistema: nunca bloqueamos.
    await waitForFont();
    if (cancelled) return;

    let built: BuiltSplash | null = null;
    try {
      built = buildParticles(canvas);
    } catch {
      built = null;
    }
    if (!built) {
      finish();
      return;
    }

    const { ctx, particles, width, height } = built;
    document.addEventListener("visibilitychange", onVisibility);

    let faded = false;
    const startedAt = performance.now();

    const tick = (now: number) => {
      if (cancelled) return;
      const elapsed = now - startedAt;

      if (!faded && elapsed >= FADE_AT_MS) {
        faded = true;
        callbacks.onFade?.();
      }
      if (elapsed >= END_AT_MS) {
        finish();
        return;
      }

      ctx.clearRect(0, 0, width, height);

      for (let i = 0; i < particles.length; i += 1) {
        const p = particles[i];
        let x = p.tx;
        let y = p.ty;
        let alpha = p.alpha;
        let size = p.size;

        if (elapsed < CONVERGE_MS) {
          const appear = (elapsed - p.delay) / (CONVERGE_MS * 0.72);
          const k = easeOutCubic(clamp01(appear));
          x = p.tx + p.dx * (1 - k);
          y = p.ty + p.dy * (1 - k) - (1 - k) * 16;
          alpha = p.alpha * k;
          size = p.size * (1 + (1 - k) * 1.9);
        } else if (elapsed < SETTLE_MS) {
          const sway = Math.sin(elapsed * 0.0026 + p.phase);
          x = p.tx + sway * p.sway;
          y = p.ty + Math.cos(elapsed * 0.0021 + p.phase) * 0.9;
          alpha = p.alpha * (0.9 + 0.1 * sway);
        } else {
          const kd = clamp01(
            (elapsed - SETTLE_MS - p.dissolveDelay) / (DISSOLVE_MS - SETTLE_MS),
          );
          const eased = kd * kd;
          x = p.tx + Math.sin(p.phase + kd * 4) * 12 * kd + p.driftX * kd;
          y = p.ty - p.rise * eased - 120 * kd * kd;
          alpha = p.alpha * Math.pow(1 - kd, 1.4);
          size = p.size * (1 + kd * 2.6);
        }

        if (alpha <= 0.003) continue;

        const diameter = size * 1.55;
        ctx.globalAlpha = Math.min(1, alpha);
        ctx.drawImage(
          p.sprite,
          x - diameter / 2,
          y - diameter / 2,
          diameter,
          diameter,
        );
      }

      ctx.globalAlpha = 1;
      frame = requestAnimationFrame(tick);
    };

    frame = requestAnimationFrame(tick);
  })();

  return {
    cancel() {
      cancelled = true;
      cleanup();
    },
  };
}

function buildParticles(canvas: HTMLCanvasElement): BuiltSplash | null {
  const rect = canvas.getBoundingClientRect();
  const width = Math.max(1, Math.round(rect.width));
  const height = Math.max(1, Math.round(rect.height));
  const dpr = Math.min(window.devicePixelRatio || 1, 2);

  canvas.width = Math.round(width * dpr);
  canvas.height = Math.round(height * dpr);

  const ctx = canvas.getContext("2d", { alpha: true });
  if (!ctx) return null;
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);

  const narrow = width < 640;
  const base = narrow
    ? clamp(width * 0.4, 100, 160)
    : clamp(width * 0.17, 140, 244);
  const sub = Math.round(base * 0.56);

  const off = document.createElement("canvas");
  off.width = width;
  off.height = height;
  const octx = off.getContext("2d");
  if (!octx) return null;

  const cx = width / 2;
  const lineGap = Math.round(base * 0.12);
  const capHeight = base * 0.74;
  const subCapHeight = sub * 0.78;
  const blockHeight = capHeight + lineGap + subCapHeight;
  const upBaseline = height / 2 - blockHeight / 2 + capHeight;
  const subBaseline = upBaseline + lineGap + subCapHeight;

  octx.textAlign = "center";
  octx.textBaseline = "alphabetic";

  octx.font = `700 ${Math.round(base)}px ${FONT_STACK}`;
  const upWidth = octx.measureText("UP").width;
  octx.font = `600 ${sub}px ${FONT_STACK}`;
  const subWidth = octx.measureText("Spotify").width;
  const maxWidth = Math.max(upWidth, subWidth);

  const gradient = octx.createLinearGradient(
    cx - maxWidth / 2,
    0,
    cx + maxWidth / 2,
    0,
  );
  gradient.addColorStop(0, BRAND_GRADIENT[0]);
  gradient.addColorStop(0.55, BRAND_GRADIENT[1]);
  gradient.addColorStop(1, BRAND_GRADIENT[2]);

  octx.font = `700 ${Math.round(base)}px ${FONT_STACK}`;
  octx.fillStyle = gradient;
  octx.fillText("UP", cx, upBaseline);

  octx.font = `600 ${sub}px ${FONT_STACK}`;
  octx.fillStyle = BRAND.fg;
  octx.fillText("Spotify", cx, subBaseline);

  const bounds = {
    left: Math.max(0, Math.floor(cx - maxWidth / 2 - 6)),
    top: Math.max(0, Math.floor(upBaseline - base * 0.82)),
  };
  const right = Math.min(width, Math.ceil(cx + maxWidth / 2 + 6));
  const bottom = Math.min(height, Math.ceil(subBaseline + sub * 0.32));

  const sampleWidth = right - bounds.left;
  const sampleHeight = bottom - bounds.top;
  if (sampleWidth <= 0 || sampleHeight <= 0) return null;

  const data = octx.getImageData(bounds.left, bounds.top, sampleWidth, sampleHeight).data;
  const stride = 1;
  const samples: { x: number; y: number; r: number; g: number; b: number }[] = [];

  for (let row = 0; row < sampleHeight; row += stride) {
    for (let col = 0; col < sampleWidth; col += stride) {
      const index = (row * sampleWidth + col) * 4;
      if (data[index + 3] < 80) continue;
      samples.push({
        x: bounds.left + col,
        y: bounds.top + row,
        r: data[index],
        g: data[index + 1],
        b: data[index + 2],
      });
    }
  }

  if (samples.length === 0) return null;

  const target = narrow ? 2400 : 4600;
  const rand = mulberry32(narrow ? 1337 : 4242);

  if (samples.length > target) {
    for (let i = samples.length - 1; i > 0; i -= 1) {
      const j = Math.floor(rand() * (i + 1));
      const tmp = samples[i];
      samples[i] = samples[j];
      samples[j] = tmp;
    }
    samples.length = target;
  }

  const sprites = new Map<string, HTMLCanvasElement>();
  const particles: Particle[] = samples.map((sample) => {
    const key = `${sample.r >> 4}-${sample.g >> 4}-${sample.b >> 4}`;
    let sprite = sprites.get(key);
    if (!sprite) {
      sprite = createSprite(sample.r, sample.g, sample.b);
      sprites.set(key, sprite);
    }

    const angle = rand() * TAU;
    const distance = 50 + rand() * 140;

    return {
      tx: sample.x,
      ty: sample.y,
      dx: Math.cos(angle) * distance,
      dy: Math.sin(angle) * distance * 0.65,
      driftX: (rand() - 0.5) * 30,
      rise: 70 + rand() * 120,
      size: 3.1 + rand() * 2.6,
      alpha: 0.5 + rand() * 0.34,
      delay: rand() * CONVERGE_MS * 0.3,
      dissolveDelay: rand() * 240,
      phase: rand() * TAU,
      sway: 0.7 + rand() * 1.3,
      sprite,
    };
  });

  return { ctx, particles, width, height };
}

function createSprite(r: number, g: number, b: number) {
  const size = 32;
  const sprite = document.createElement("canvas");
  sprite.width = size;
  sprite.height = size;
  const ctx = sprite.getContext("2d");
  if (!ctx) return sprite;

  const radius = size / 2;
  const gradient = ctx.createRadialGradient(radius, radius, 0, radius, radius, radius);
  gradient.addColorStop(0, `rgba(${r}, ${g}, ${b}, 0.98)`);
  gradient.addColorStop(0.35, `rgba(${r}, ${g}, ${b}, 0.6)`);
  gradient.addColorStop(0.7, `rgba(${r}, ${g}, ${b}, 0.18)`);
  gradient.addColorStop(1, `rgba(${r}, ${g}, ${b}, 0)`);

  ctx.fillStyle = gradient;
  ctx.fillRect(0, 0, size, size);
  return sprite;
}

function waitForFont(timeoutMs = 420) {
  if (typeof document === "undefined" || !("fonts" in document)) {
    return Promise.resolve();
  }
  const loaded = document.fonts.load(`700 100px ${FONT_STACK}`).catch(() => undefined);
  const timeout = new Promise<void>((resolve) => setTimeout(resolve, timeoutMs));
  return Promise.race([loaded.then(() => undefined), timeout]);
}

function clamp(value: number, min: number, max: number) {
  return Math.min(max, Math.max(min, value));
}

function clamp01(value: number) {
  return clamp(value, 0, 1);
}

function easeOutCubic(value: number) {
  return 1 - Math.pow(1 - value, 3);
}

function mulberry32(seed: number) {
  return () => {
    seed |= 0;
    seed = (seed + 0x6d2b79f5) | 0;
    let t = Math.imul(seed ^ (seed >>> 15), 1 | seed);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}
