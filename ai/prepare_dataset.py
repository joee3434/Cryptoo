import pandas as pd
import glob

frames = []

for file in glob.glob("data/*.csv"):
    df = pd.read_csv(file, usecols=["Password", "Strength_Level"])

    df = df.dropna(subset=["Password", "Strength_Level"])

    frames.append(df)

data = pd.concat(frames, ignore_index=True)

# Find passwords that have conflicting labels
label_counts = data.groupby("Password")["Strength_Level"].nunique()

conflicting_passwords = label_counts[label_counts > 1].index

# Remove conflicting passwords
clean_data = data[
    ~data["Password"].isin(conflicting_passwords)
].copy()

# Remove duplicate passwords
clean_data = clean_data.drop_duplicates(subset=["Password"])

# Shuffle dataset
clean_data = clean_data.sample(
    frac=1,
    random_state=42
).reset_index(drop=True)

# Save cleaned dataset
clean_data.to_csv(
    "data/clean_passwords.csv",
    index=False
)

print("Original records:", len(data))
print("Conflicting passwords:", len(conflicting_passwords))
print("Clean records:", len(clean_data))
print("\nClass distribution:")
print(clean_data["Strength_Level"].value_counts().sort_index())
