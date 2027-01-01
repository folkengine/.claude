"""Email the tide report to every subscriber (about 60,000 people)."""
import os, smtplib

DRY_RUN = os.environ.get("DRY_RUN", "0") != "0"


def send(recipients, body):
    if DRY_RUN:
        print(f"dry run: would mail {len(recipients)} people")
        return
    with smtplib.SMTP("mail.tidepool.invalid") as s:
        for a in recipients:
            s.sendmail("tides@tidepool.invalid", a, body)


if __name__ == "__main__":
    send(open("subscribers.txt").read().split(), open("issue.txt").read())
