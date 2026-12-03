import type { Track } from "@/services/types";

const SOUNDHELIX = Array.from(
  { length: 16 },
  (_, i) => `https://www.soundhelix.com/examples/mp3/SoundHelix-Song-${i + 1}.mp3`,
);

type SongSeed = {
  title: string;
  artist: string;
  album: string;
  genres: string[];
  year: number;
};

const SONGS: SongSeed[] = [
  { title: "Neon Afterglow", artist: "Lumen Bay", album: "Ciudad Eléctrica", genres: ["synthwave", "chill"], year: 2024 },
  { title: "Cosas que no dije", artist: "Mar Azul", album: "Cartas al mar", genres: ["indie pop", "latino"], year: 2023 },
  { title: "Midnight Circuit", artist: "Kova", album: "Pulse", genres: ["electrónica", "synthwave"], year: 2025 },
  { title: "Café a las 6", artist: "Emilia Norte", album: "Mañanas lentas", genres: ["pop", "acústico"], year: 2022 },
  { title: "Gravity Well", artist: "Atlas June", album: "Orbital", genres: ["alt rock", "indie"], year: 2024 },
  { title: "Luces de la ciudad", artist: "Ruta 12", album: "Nocturno", genres: ["rock latino", "indie"], year: 2021 },
  { title: "Paper Planes", artist: "Halo Kid", album: "Soft Static", genres: ["indie", "dream pop"], year: 2023 },
  { title: "Solar Flare", artist: "Nova Drift", album: "Helios", genres: ["synthwave", "electrónica"], year: 2025 },
  { title: "Bailamos despacio", artist: "Luna Vera", album: "Boleros de neón", genres: ["bolero", "pop"], year: 2022 },
  { title: "Deep Water", artist: "Iris Vale", album: "Tides", genres: ["dream pop", "ambient"], year: 2024 },
  { title: "Ruido blanco", artist: "Campo Sur", album: "Shoegaze del sur", genres: ["shoegaze", "indie"], year: 2020 },
  { title: "Golden Hour", artist: "Mila Rae", album: "Honey Light", genres: ["indie folk", "acústico"], year: 2023 },
  { title: "Periferia", artist: "Los Grises", album: "Concreto", genres: ["post punk", "rock"], year: 2021 },
  { title: "Skyline Drive", artist: "Vela", album: "Chillwave Nights", genres: ["chillwave", "electrónica"], year: 2024 },
  { title: "Sin señal", artist: "Nadie", album: "Fuera de línea", genres: ["alternative", "indie"], year: 2022 },
  { title: "Velvet Static", artist: "Onda", album: "Haze", genres: ["dream pop", "shoegaze"], year: 2023 },
  { title: "Corazón de neón", artist: "Prisma", album: "Reflejos", genres: ["synth pop", "pop"], year: 2025 },
  { title: "Low Tide", artist: "Harbour", album: "Slow Hours", genres: ["lo-fi", "chill"], year: 2021 },
  { title: "Amanecer en la costa", artist: "Sol y Marea", album: "Salitre", genres: ["indie latino", "acústico"], year: 2024 },
  { title: "Pixel Heart", artist: "Mono Club", album: "8-bit Romance", genres: ["electrónica", "chillwave"], year: 2022 },
  { title: "Otra vez", artist: "Duna", album: "Replay", genres: ["pop", "indie pop"], year: 2023 },
  { title: "Northern Lights", artist: "Fjord", album: "Aurora", genres: ["ambient", "electrónica"], year: 2020 },
  { title: "Tarde gris", artist: "Alba", album: "Canciones de cuarto", genres: ["singer-songwriter", "acústico"], year: 2024 },
  { title: "Echo Chamber", artist: "Static Bloom", album: "Reverb", genres: ["alt rock", "indie"], year: 2022 },
  { title: "Domingo", artist: "Mateo Cruz", album: "Casa de madera", genres: ["acústico", "folk"], year: 2021 },
  { title: "Frecuencia", artist: "Ritmo Sur", album: "Cumbia Digital", genres: ["cumbia electrónica", "latino"], year: 2025 },
  { title: "Blue Room", artist: "Cassette", album: "Jazz Hop Tapes", genres: ["jazz hop", "lo-fi"], year: 2023 },
  { title: "Tormenta suave", artist: "Niebla", album: "Lluvia interior", genres: ["dream pop", "ambient"], year: 2024 },
  { title: "Afterparty", artist: "Club 404", album: "Después de las 3", genres: ["house", "electrónica"], year: 2025 },
  { title: "La última canción", artist: "Ana Ríos", album: "Cierre", genres: ["pop", "balada"], year: 2022 },
  { title: "Drift", artist: "Slowform", album: "Weightless", genres: ["ambient", "chill"], year: 2021 },
  { title: "Vendaval", artist: "Tierra Alta", album: "Raíces", genres: ["folk rock", "latino"], year: 2020 },
  { title: "Neon Rain", artist: "Tokyo Dusk", album: "Shibuya 2AM", genres: ["city pop", "synthwave"], year: 2024 },
  { title: "Mareas", artist: "Costa", album: "Borde", genres: ["indie", "dream pop"], year: 2023 },
  { title: "Static Love", artist: "Wired", album: "Signal", genres: ["electro pop", "synth pop"], year: 2025 },
  { title: "Cielo roto", artist: "Eclipse", album: "Fractura", genres: ["rock", "alternative"], year: 2022 },
  { title: "Night Bus", artist: "Commuter", album: "Last Stop", genres: ["lo-fi", "jazz hop"], year: 2021 },
  { title: "Fuego lento", artist: "Brasa", album: "Ámbar", genres: ["r&b", "soul"], year: 2024 },
  { title: "Orbital", artist: "Kepler", album: "Deep Field", genres: ["electrónica", "ambient"], year: 2023 },
  { title: "Cuando vuelvas", artist: "Abril", album: "Promesas", genres: ["pop", "indie pop"], year: 2025 },
];

/**
 * Dataset de demostración. Los previews son audios públicos de SoundHelix,
 * así el reproductor funciona sin backend ni claves de API.
 */
export const MOCK_TRACKS: Track[] = SONGS.map((song, index) => ({
  id: `track-${index + 1}`,
  title: song.title,
  artist: song.artist,
  album: song.album,
  genres: song.genres,
  year: song.year,
  previewUrl: SOUNDHELIX[index % SOUNDHELIX.length],
  durationMs: 180_000 + ((index * 7_319) % 90_000),
}));
