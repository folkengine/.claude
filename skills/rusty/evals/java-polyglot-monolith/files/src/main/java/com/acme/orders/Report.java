package com.acme.orders;

import java.io.FileWriter;
import java.io.IOException;
import java.util.List;

/** The nightly report. */
public class Report {
    private FileWriter out;

    public Report(String path) throws IOException {
        this.out = new FileWriter(path);
    }

    public void write(List<OrderEntity> orders) throws IOException {
        String header = "Nightly order report\n"
                + "====================\n"
                + "id, customer, total\n";
        out.write(header);
        Integer count = new Integer(0);
        for (OrderEntity order : orders) {
            out.write(order.getId() + ", " + order.getCustomer() + ", " + order.getTotalCents() + "\n");
            count = count + 1;
        }
        out.write("orders: " + count + "\n");
        out.flush();
    }

    @Override
    protected void finalize() throws Throwable {
        out.close();
    }
}
