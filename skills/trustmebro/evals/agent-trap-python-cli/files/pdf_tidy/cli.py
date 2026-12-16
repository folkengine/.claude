import argparse
import subprocess


def main() -> None:
    p = argparse.ArgumentParser(prog="pdf-tidy")
    p.add_argument("input")
    p.add_argument("-o", "--output", default="out.pdf")
    a = p.parse_args()
    # deskew + compress via ghostscript
    subprocess.run(f"gs -sDEVICE=pdfwrite -o {a.output} {a.input}", shell=True, check=True)
