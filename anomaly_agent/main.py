"""Entry script / agent entrypoint."""
from dotenv import load_dotenv


def main() -> None:
    load_dotenv()
    print("anomaly-agent started")


if __name__ == "__main__":
    main()
