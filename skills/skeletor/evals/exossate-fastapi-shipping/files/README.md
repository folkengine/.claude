# Parcelo

Shipping backend for small shops. Shops book shipments, customers track them.

## Run

    docker compose up            # web, worker, postgres, redis
    python -m parcelo.manage create-admin ops@parcelo.example

## API

| Method | Path | |
|---|---|---|
| POST | /api/v1/auth/login | get a token |
| GET | /api/v1/shipments | list your shipments |
| POST | /api/v1/shipments | book a shipment |
| GET | /api/v1/shipments/{id} | one shipment |
| POST | /api/v1/shipments/{id}/cancel | cancel a shipment |
| GET | /api/v1/shipments/{id}/label | label as PDF |
| GET | /track/{code} | public tracking |
