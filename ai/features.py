import string


def extract_features(password):
    """Extract numerical features from a password."""

    if not isinstance(password, str) or not password:
        raise ValueError("Password cannot be empty.")

    features = [
        len(password),
        sum(c.isupper() for c in password),
        sum(c.islower() for c in password),
        sum(c.isdigit() for c in password),
        sum(c in string.punctuation for c in password),
        len(set(password)),
        sum(c.isspace() for c in password),
    ]

    return features
