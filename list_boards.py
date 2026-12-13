"""
Prints your Pinterest boards and their IDs, so you can set DEFAULT_BOARD_ID
in .env. Run after pinterest_auth.py:

    python list_boards.py
"""

from pinterest_client import list_boards


def main():
    boards = list_boards()
    if not boards:
        print(
            "No boards found. Create at least one board on Pinterest first "
            "(you need somewhere for pins to go)."
        )
        return

    print(f"\nFound {len(boards)} board(s):\n")
    for b in boards:
        print(f"  {b['id']}   {b['name']!r}")
    print(
        "\nCopy one of these IDs into DEFAULT_BOARD_ID in .env as a fallback "
        "board. The auto-poster will still try to pick the best-matching "
        "board for each pin on its own."
    )


if __name__ == "__main__":
    main()
