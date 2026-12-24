import csv
import sys


def load(path):
    with open(path, newline="") as f:
        return list(csv.DictReader(f))


def main():
    for row in load(sys.argv[1]):
        print(row["title"])


if __name__ == "__main__":
    main()
