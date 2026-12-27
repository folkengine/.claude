package com.acme.orders;

import java.util.Comparator;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

/** In-memory index of open orders. */
public class OrderIndex {
    private Map<Long, OrderEntity> byId = new HashMap<>();

    public void rebuild(List<OrderEntity> orders) {
        Map<Long, OrderEntity> fresh = new HashMap<>(orders.size());
        for (OrderEntity order : orders) {
            fresh.put(order.getId(), order);
        }
        byId = fresh;
    }

    /** Customer names for the dashboard. The caller only reads the list. */
    public List<String> customers() {
        return byId.values().stream()
                .map(OrderEntity::getCustomer)
                .distinct()
                .collect(Collectors.toList());
    }

    /** The biggest orders first. */
    public List<OrderEntity> largest(int limit) {
        List<OrderEntity> all = byId.values().stream()
                .filter(order -> order.getTotalCents() > 0)
                .collect(Collectors.toList());
        all.sort(Comparator.comparingLong(OrderEntity::getTotalCents).reversed());
        return all.subList(0, Math.min(limit, all.size()));
    }

    public OrderEntity newest(List<OrderEntity> ordered) {
        return ordered.get(ordered.size() - 1);
    }
}
