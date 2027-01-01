"""JK Voice entry point. Double-click launcher uses this file."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from app.main import main

if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
