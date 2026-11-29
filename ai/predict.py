import os
import threading

import joblib

from ai.features import extract_features

MODEL_PATH = "ai/password_strength_model.pkl"

STRENGTH_LABELS = {
    0: "Very Weak",
    1: "Weak",
    2: "Average",
    3: "Strong",
    4: "Very Strong"
}

# The model is loaded once and reused (previously it was re-read from disk on
# every call). Behaviour and return value of predict_password_strength() are
# unchanged.
_MODEL = None
_LOCK = threading.Lock()


def _resolve_model_path():
    if os.path.exists(MODEL_PATH):
        return MODEL_PATH
    return os.path.join(os.path.dirname(os.path.abspath(__file__)),
                        "password_strength_model.pkl")


def model_available():
    return os.path.exists(_resolve_model_path())


def is_model_loaded():
    return _MODEL is not None


def _get_model():
    global _MODEL
    if _MODEL is None:
        with _LOCK:
            if _MODEL is None:
                try:
                    model = joblib.load(_resolve_model_path())
                except FileNotFoundError as exc:
                    raise RuntimeError("Password-strength model is missing. Restore the bundled model file.") from exc
                except Exception as exc:
                    raise RuntimeError("Password-strength model is unreadable or incompatible.") from exc
                if not callable(getattr(model, "predict", None)) or not callable(getattr(model, "predict_proba", None)):
                    raise RuntimeError("Password-strength model is incompatible with the expected prediction interface.")
                feature_count = getattr(model, "n_features_in_", None)
                if feature_count is not None and feature_count != 7:
                    raise RuntimeError("Password-strength model is incompatible with the expected seven features.")
                _MODEL = model
    return _MODEL


def predict_password_strength(password):

    model = _get_model()

    features = extract_features(password)

    try:
        prediction = model.predict([features])[0]
        probabilities = model.predict_proba([features])[0]
    except Exception as exc:
        raise RuntimeError("Password-strength model is incompatible or failed during prediction.") from exc

    if prediction not in STRENGTH_LABELS:
        raise RuntimeError("Password-strength model returned an unsupported strength label.")

    confidence = float(max(probabilities) * 100)

    return {
        "level": STRENGTH_LABELS[prediction],
        "confidence": round(confidence, 2)
    }
