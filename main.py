"""Jarvis Entry Point."""

from src.core.assistant import Assistant


def main() -> None:
    jarvis = Assistant()
    jarvis.run()


if __name__ == "__main__":
    main()
