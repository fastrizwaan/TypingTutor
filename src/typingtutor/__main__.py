"""Starts the app, or with --sentences [count] prints some sentences to read."""
import sys


def main():
    if "--sentences" not in sys.argv:
        from .app import main as run
        return run()
    from .course import DIGITS, LETTERS, MARKS, folder
    from .writer import Writer
    writer = Writer(LETTERS + MARKS + DIGITS, True, more_words=[folder() / "words"])
    for _ in range(int(sys.argv[2]) if len(sys.argv) > 2 else 20):
        print(writer.sentence())


if __name__ == "__main__":
    sys.exit(main())
