"""Refund an order. usage: refund.py <order-id> <pence>"""
import json, sys, urllib.request


def refund(order_id, pence):
    body = json.dumps({"order": order_id, "amount": pence}).encode()
    return urllib.request.urlopen("https://pay.tidepool.invalid/refunds", body)


if __name__ == "__main__":
    refund(sys.argv[1], int(sys.argv[2]))
