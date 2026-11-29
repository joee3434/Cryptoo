import pandas as pd
import glob

frames = []

for file in glob.glob("data/*.csv"):
    df = pd.read_csv(file, usecols=["Password", "Strength_Level"])

    df = df.dropna(subset=["Password", "Strength_Level"])

    frames.append(df)

data = pd.concat(frames, ignore_index=True)

# Count different labels for each password
label_counts = data.groupby("Password")["Strength_Level"].nunique()

conflicts = label_counts[label_counts > 1]

print("Total records:", len(data))
print("Unique passwords:", data["Password"].nunique())
print("Passwords with conflicting labels:", len(conflicts))

print("\nSample conflicting passwords:")
print(conflicts.head(10))
