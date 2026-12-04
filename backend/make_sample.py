"""Genera un dataset SINTÉTICO (letras inventadas, sin derechos de autor) para probar el pipeline sin internet.
Uso: python make_sample.py   →  data/sample/songs.csv y data/sample/eval_queries.csv
Las cifras de evaluación sobre estos datos NO sirven para el informe: úsalo solo para validar que todo funciona."""
import csv
import random
from pathlib import Path

R = random.Random(7)
BANK = {
    "rock": {"es": "guitarra carretera rebelde ruido fuego libertad motor tormenta distorsion trueno".split(),
             "en": "guitar highway rebel thunder fire freedom engine storm riot amplifier".split()},
    "hiphop": {"es": "barrio calle rima microfono dinero esquina batalla asfalto pandilla concreto".split(),
               "en": "street rhyme microphone hustle money corner battle block concrete gang".split()},
    "electronic": {"es": "pista luces sintetizador bailar pulso neon madrugada frecuencia vibrar club".split(),
                   "en": "synth dance neon pulse lights floor bass drop tempo club music".split()},
    "pop": {"es": "corazon amor verano sonrisa besos sueno playa carino musica abrazo".split(),
            "en": "heart love summer smile kiss dream beach darling music forever".split()},
}
COMMON = {"es": "vida tiempo mundo siempre hoy cielo noche".split(), "en": "life time world always today sky night".split()}
TPL = {"es": ["{a} y {b} en el {c}", "no hay {a} sin {b}", "{a} {a} {b}", "siento {a} en mi {c}", "{a} {b} {c} {d}"],
       "en": ["{a} and {b} in the {c}", "no {a} without {b}", "{a} {a} {b}", "I feel {a} in my {c}", "{a} {b} {c} {d}"]}
ARTISTS = {g: {lg: [f"{n} {g.title()} {lg.upper()}" for n in ("Alfa", "Beta", "Gama", "Delta", "Sigma")] for lg in ("es", "en")} for g in BANK}

songs, queries = [], []
for genre, langs in BANK.items():
    for lang, words in langs.items():
        other = [w for g, l in BANK.items() if g != genre for w in l[lang]]
        for n in range(30):
            mine = R.sample(words, 4)
            pool = mine + COMMON[lang] + ([R.choice(other)] if R.random() < 0.3 else [])
            lines = []
            for _ in range(8):
                a, b, c, d = (R.choice(pool) for _ in range(4))
                lines.append(R.choice(TPL[lang]).format(a=a, b=b, c=c, d=d))
            title = " ".join(R.sample(mine, 2)).title()
            songs.append(dict(title=title, artist=R.choice(ARTISTS[genre][lang]), genre=genre, lang=lang,
                              lyrics="\n".join(lines)))
        for _ in range(3):
            queries.append(dict(query=" ".join(R.sample(words, 2)), genre=genre))

out = Path(__file__).parent / "data" / "sample"
out.mkdir(parents=True, exist_ok=True)
for name, rows in (("songs.csv", songs), ("eval_queries.csv", queries)):
    with open(out / name, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
print(f"{len(songs)} canciones y {len(queries)} consultas en {out}")
