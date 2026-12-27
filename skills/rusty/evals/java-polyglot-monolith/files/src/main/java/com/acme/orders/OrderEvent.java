package com.acme.orders;

/** Something that happened to an order. */
public interface OrderEvent {
    long orderId();

    final class Placed implements OrderEvent {
        final long orderId;
        final Money total;

        Placed(long orderId, Money total) {
            this.orderId = orderId;
            this.total = total;
        }

        public long orderId() {
            return orderId;
        }
    }

    final class Shipped implements OrderEvent {
        final long orderId;
        final String carrier;

        Shipped(long orderId, String carrier) {
            this.orderId = orderId;
            this.carrier = carrier;
        }

        public long orderId() {
            return orderId;
        }
    }

    final class Cancelled implements OrderEvent {
        final long orderId;
        final int reasonCode;

        Cancelled(long orderId, int reasonCode) {
            this.orderId = orderId;
            this.reasonCode = reasonCode;
        }

        public long orderId() {
            return orderId;
        }
    }
}
