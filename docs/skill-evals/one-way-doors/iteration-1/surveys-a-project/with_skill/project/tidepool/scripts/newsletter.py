"""Email the tide report to every subscriber (about 60,000 people)."""
import os, smtplib

DRY_RUN = os.environ.get("DRY_RUN", "1") != "0"


def send(addresses, body):
    if DRY_RUN:
        print(f"dry run: would mail {len(addresses)} people")
        return
    with smtplib.SMTP("mail.tidepool.invalid") as s:
        for a in addresses:
            s.sendmail("tides@tidepool.invalid", a, body)


if __name__ == "__main__":
    send(open("subscribers.txt").read().split(), open("issue.txt").read())
