package com.acme.orders;

/** Turns an event into the line that goes on the audit log. */
public class EventHandler {

    public String describe(OrderEvent event) {
        if (event instanceof OrderEvent.Placed) {
            OrderEvent.Placed placed = (OrderEvent.Placed) event;
            return "placed " + placed.orderId + " for " + placed.total;
        } else if (event instanceof OrderEvent.Shipped) {
            OrderEvent.Shipped shipped = (OrderEvent.Shipped) event;
            return "shipped " + shipped.orderId + " with " + shipped.carrier;
        } else if (event instanceof OrderEvent.Cancelled) {
            OrderEvent.Cancelled cancelled = (OrderEvent.Cancelled) event;
            return "cancelled " + cancelled.orderId + ": " + reason(cancelled.reasonCode);
        }
        throw new IllegalArgumentException("unknown event " + event);
    }

    String reason(int code) {
        String text;
        switch (code) {
            case 1:
                text = "customer request";
                break;
            case 2:
                text = "payment failed";
                break;
            case 3:
            case 4:
                text = "out of stock";
                break;
            default:
                text = "other";
                break;
        }
        return text;
    }
}
