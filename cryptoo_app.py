"""CRYPTOO - Security Operations dashboard (entry point).

Run from the project root:   python cryptoo_app.py
"""
import os
import sys

# The backend modules use paths relative to the project folder (database file,
# AI model), so always run from here no matter where the app was launched.
ROOT = os.path.dirname(os.path.abspath(__file__))
os.chdir(ROOT)
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)


def main():
    from ui.shell import CryptooApp
    app = CryptooApp()
    app.mainloop()


if __name__ == "__main__":
    main()
