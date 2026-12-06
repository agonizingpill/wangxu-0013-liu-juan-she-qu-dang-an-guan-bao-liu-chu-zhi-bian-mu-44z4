"""Learn retention categories from bilingual count-encoded catalog descriptions."""
import re
from unicodedata import normalize

from sklearn.feature_extraction.text import CountVectorizer
from sklearn.naive_bayes import MultinomialNB


TERM = re.compile(r"[a-z0-9]+|[\u3400-\u9fff]+")


def terms(text: str) -> list[str]:
    words = TERM.findall(normalize("NFKC", text).casefold())
    output = []
    for word in words:
        if word.isascii() or len(word) == 1:
            output.append(word)
        else:
            output.extend(word[index:index + 2] for index in range(len(word) - 1))
    return output


def assess(description: str, examples: list[dict]) -> dict:
    encoder = CountVectorizer(tokenizer=terms, token_pattern=None, lowercase=False)
    features = encoder.fit_transform([row["description"] for row in examples])
    model = MultinomialNB(alpha=1).fit(features, [row["category"] for row in examples])
    encoded = encoder.transform([description])
    probabilities = model.predict_proba(encoded)[0]
    scores = {str(category): float(p) for category, p in zip(model.classes_, probabilities, strict=True)}
    category = max(scores, key=scores.get)
    return {
        "category": category,
        "confidence": scores[category],
        "scores": scores,
        "matched_terms": int(encoded.nnz),
    }
