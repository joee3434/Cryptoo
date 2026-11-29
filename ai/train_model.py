import pandas as pd
import joblib

from sklearn.model_selection import train_test_split
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix
)

from ai.features import extract_features

# Load cleaned dataset
data = pd.read_csv("data/clean_passwords.csv")

# Select balanced sample
sampled_data = (
    data.groupby("Strength_Level", group_keys=False)
    .sample(n=100_000, random_state=42)
    .reset_index(drop=True)
)

# Extract features
X = sampled_data["Password"].apply(
    extract_features
).tolist()

y = sampled_data["Strength_Level"]

# Split dataset
X_train, X_test, y_train, y_test = train_test_split(
    X,
    y,
    test_size=0.20,
    random_state=42,
    stratify=y
)

# Create model
model = RandomForestClassifier(
    n_estimators=100,
    random_state=42,
    n_jobs=-1,
    class_weight="balanced"
)

# Train model
print("Training started...")

model.fit(X_train, y_train)

print("Training completed!")

# Evaluate model
predictions = model.predict(X_test)

print("\nAccuracy:")
print(accuracy_score(y_test, predictions))

print("\nClassification Report:")
print(classification_report(y_test, predictions))

print("\nConfusion Matrix:")
print(confusion_matrix(y_test, predictions))

# Save model
joblib.dump(model, "ai/password_strength_model.pkl")

print("\nModel saved successfully!")
