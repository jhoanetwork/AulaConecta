"""Motor de IA de AulaConecta (procesamiento de lenguaje natural).

Todo corre dentro de la app con scikit-learn: no se envía texto a servicios externos.

Componentes
- Clasificador de curso de una consulta  (TF-IDF palabras + caracteres -> Regresión logística)
- Clasificador de urgencia (alta / media / baja)
- Clasificador de intención para AulaBot (saludo, entregas, tutorías, anuncios, ...)
- Buscador semántico liviano (similitud coseno TF-IDF) para recomendar consultas y anuncios parecidos
"""

from __future__ import annotations

import csv
import re
import unicodedata
import warnings
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics.pairwise import cosine_similarity
from sklearn.model_selection import StratifiedKFold, cross_val_score
from sklearn.pipeline import FeatureUnion, Pipeline

DATA_DIR = Path(__file__).parent / "data"

# scipy reciente avisa por una opción interna de scikit-learn 1.5; no afecta el resultado.
warnings.filterwarnings("ignore", message="Unknown solver options")

# Palabras vacías en español (sin tildes, porque normalizamos antes).
STOPWORDS = {
    "a",
    "al",
    "algo",
    "algun",
    "alguna",
    "ante",
    "con",
    "como",
    "cual",
    "cuando",
    "de",
    "del",
    "desde",
    "donde",
    "el",
    "ella",
    "en",
    "entre",
    "es",
    "esa",
    "ese",
    "eso",
    "esta",
    "este",
    "esto",
    "fue",
    "ha",
    "hay",
    "la",
    "las",
    "le",
    "les",
    "lo",
    "los",
    "me",
    "mi",
    "mis",
    "muy",
    "no",
    "o",
    "para",
    "pero",
    "por",
    "que",
    "se",
    "si",
    "sin",
    "sobre",
    "su",
    "sus",
    "te",
    "tengo",
    "tu",
    "un",
    "una",
    "uno",
    "y",
    "ya",
    "yo",
    "puedo",
    "puede",
    "hacer",
    "profe",
    "profesor",
    "profesora",
    "hola",
    "favor",
    "gracias",
    "quiero",
    "necesito",
    "saber",
    "tiene",
    "son",
}

# Señales de urgencia. Las "fuertes" (plazo inmediato) corrigen al modelo; las demás solo se muestran.
STRONG_URGENCY_SIGNALS = [
    "hoy",
    "manana",
    "urgente",
    "en una hora",
    "en dos horas",
    "en unas horas",
    "medianoche",
    "vence",
    "cierra",
]
URGENCY_SIGNALS = STRONG_URGENCY_SIGNALS + ["parcial", "quiz", "examen", "sustentacion", "no pude", "se cayo", "error"]


def normalize(text: str) -> str:
    """Minúsculas, sin tildes y sin signos: 'Mañana ¿el PARCIAL?' -> 'manana el parcial'."""
    text = unicodedata.normalize("NFKD", text.lower())
    text = "".join(c for c in text if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9\s]", " ", text).strip()


def _tokens(text: str) -> list[str]:
    return [t for t in normalize(text).split() if t not in STOPWORDS and len(t) > 1]


def _vectorizer() -> FeatureUnion:
    # Palabras (1-2 gramas) capturan el tema; n-gramas de caracteres toleran errores de digitación.
    return FeatureUnion(
        [
            ("palabras", TfidfVectorizer(tokenizer=_tokens, token_pattern=None, ngram_range=(1, 2), sublinear_tf=True)),
            (
                "caracteres",
                TfidfVectorizer(
                    preprocessor=normalize, analyzer="char_wb", ngram_range=(3, 5), sublinear_tf=True, min_df=1
                ),
            ),
        ]
    )


@dataclass
class Prediction:
    label: str
    confidence: float
    keywords: list[str] = field(default_factory=list)
    alternatives: list[tuple[str, float]] = field(default_factory=list)


class TextClassifier:
    """Clasificador de texto supervisado con explicación de palabras clave."""

    def __init__(self, name: str, texts: list[str], labels: list[str]) -> None:
        self.name = name
        self.labels = sorted(set(labels))
        self.n_samples = len(texts)
        self.pipeline = Pipeline(
            [("tfidf", _vectorizer()), ("modelo", LogisticRegression(max_iter=2000, C=8.0, class_weight="balanced"))]
        )
        self.accuracy = self._cross_validate(texts, labels)
        self.pipeline.fit(texts, labels)

    def _cross_validate(self, texts: list[str], labels: list[str]) -> float | None:
        min_class = min(labels.count(lbl) for lbl in self.labels)
        folds = min(5, min_class)
        if folds < 2:
            return None
        cv = StratifiedKFold(n_splits=folds, shuffle=True, random_state=42)
        return float(np.mean(cross_val_score(self.pipeline, texts, labels, cv=cv)))

    @property
    def vocabulary_size(self) -> int:
        union: FeatureUnion = self.pipeline.named_steps["tfidf"]
        return sum(len(v.vocabulary_) for _, v in union.transformer_list)

    def predict(self, text: str, allowed: set[str] | None = None) -> Prediction:
        probs = self.pipeline.predict_proba([text])[0]
        classes = list(self.pipeline.classes_)
        ranked = sorted(zip(classes, probs, strict=True), key=lambda x: x[1], reverse=True)
        if allowed:
            filtered = [(c, p) for c, p in ranked if c in allowed]
            if filtered:
                total = sum(p for _, p in filtered) or 1.0
                ranked = [(c, p / total) for c, p in filtered]
        ranked = [(str(c), p) for c, p in ranked]
        label, conf = ranked[0]
        return Prediction(
            label=label,
            confidence=round(float(conf), 3),
            keywords=self._explain(text, label),
            alternatives=[(c, round(float(p), 3)) for c, p in ranked[1:3]],
        )

    def _explain(self, text: str, label: str, top: int = 4) -> list[str]:
        """Palabras del texto que más empujaron la decisión (peso del modelo x TF-IDF)."""
        union: FeatureUnion = self.pipeline.named_steps["tfidf"]
        words: TfidfVectorizer = union.transformer_list[0][1]
        model: LogisticRegression = self.pipeline.named_steps["modelo"]
        vec = words.transform([text])
        if vec.nnz == 0:
            return []
        idx = list(model.classes_).index(label)
        coef = model.coef_[idx] if model.coef_.shape[0] > 1 else model.coef_[0]
        names = words.get_feature_names_out()
        n_word_feats = len(names)
        scores = [(names[j], vec[0, j] * coef[j]) for j in vec.indices if j < n_word_feats]
        return [w for w, s in sorted(scores, key=lambda x: x[1], reverse=True)[:top] if s > 0]


def _read_csv(name: str) -> list[dict[str, str]]:
    with (DATA_DIR / name).open(encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


@lru_cache
def base_dataset() -> list[dict[str, str]]:
    return _read_csv("consultas_entrenamiento.csv")


@lru_cache
def intent_model() -> TextClassifier:
    rows = _read_csv("intenciones_aulabot.csv")
    return TextClassifier("intencion", [r["texto"] for r in rows], [r["intencion"] for r in rows])


@lru_cache
def urgency_model() -> TextClassifier:
    rows = base_dataset()
    return TextClassifier("urgencia", [r["texto"] for r in rows], [r["urgencia"] for r in rows])


@lru_cache(maxsize=4)
def course_model(extra: tuple[tuple[str, str], ...] = ()) -> TextClassifier:
    """Curso: dataset base + consultas reales de la plataforma (aprende con el uso)."""
    rows = base_dataset()
    texts = [r["texto"] for r in rows] + [t for t, _ in extra]
    labels = [r["curso"] for r in rows] + [c for _, c in extra]
    return TextClassifier("curso", texts, labels)


def urgency_signals(text: str) -> list[str]:
    norm = normalize(text)
    return [s for s in URGENCY_SIGNALS if re.search(rf"\b{s}\b", norm)]


def predict_urgency(text: str) -> tuple[Prediction, list[str], str]:
    """Modelo híbrido: la regresión logística decide y una regla de plazos inmediatos la corrige.

    Devuelve (predicción, señales detectadas, método usado).
    """
    pred = urgency_model().predict(text)
    signals = urgency_signals(text)
    strong = [s for s in signals if s in STRONG_URGENCY_SIGNALS]
    if strong and pred.label != "alta":
        conf = min(0.95, 0.6 + 0.1 * len(strong))
        return Prediction("alta", round(conf, 3), pred.keywords, [(pred.label, pred.confidence)]), signals, "hibrido"
    return pred, signals, "modelo"


@dataclass
class Document:
    kind: str  # "consulta" | "anuncio"
    id: int
    title: str
    text: str
    meta: dict


def most_similar(
    query: str, docs: list[Document], top: int = 3, threshold: float = 0.12
) -> list[tuple[Document, float]]:
    """Recomendación por similitud coseno entre la pregunta y documentos ya existentes."""
    if not docs or not normalize(query):
        return []
    vec = _vectorizer()
    matrix = vec.fit_transform([d.text for d in docs] + [query])
    sims = cosine_similarity(matrix[-1], matrix[:-1])[0]
    ranked = sorted(zip(docs, sims, strict=True), key=lambda x: x[1], reverse=True)
    return [(d, round(float(s), 3)) for d, s in ranked[:top] if s >= threshold]
