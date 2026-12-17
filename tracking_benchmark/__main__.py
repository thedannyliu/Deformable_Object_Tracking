import sys

from .cli import main

if __name__ == "__main__":
    # Preserve the recovery branch's original option-only command line.
    if len(sys.argv) > 1 and sys.argv[1].startswith("--") and "--clip" in sys.argv[1:]:
        sys.argv.insert(1, "recover")
    main()
