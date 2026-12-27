package com.acme.orders;

import java.io.IOException;
import java.io.InputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

/** Asks each supplier for stock. Every call blocks on the network: see docs/PERF.md. */
public class SupplierClient {
    private final ExecutorService pool = Executors.newFixedThreadPool(200);

    public List<String> stockFor(List<String> supplierUrls) throws InterruptedException, ExecutionException {
        List<Future<String>> pending = new ArrayList<>();
        for (String url : supplierUrls) {
            pending.add(pool.submit(() -> fetch(url)));
        }
        List<String> replies = new ArrayList<>();
        for (Future<String> reply : pending) {
            replies.add(reply.get());
        }
        return replies;
    }

    private String fetch(String address) throws IOException {
        HttpURLConnection connection = (HttpURLConnection) new URL(address).openConnection();
        connection.setConnectTimeout(2000);
        connection.setReadTimeout(5000);
        try (InputStream body = connection.getInputStream()) {
            return new String(body.readAllBytes());
        }
    }
}
