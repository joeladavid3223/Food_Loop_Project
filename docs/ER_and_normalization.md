# FoodLoop: ER Diagram and Normalization

## ER diagram (Mermaid; paste into mermaid.live or draw.io to export an image)
```mermaid
erDiagram
  DONOR ||--o{ FOOD_ITEM : lists
  FOOD_CATEGORY ||--o{ FOOD_ITEM : classifies
  FOOD_CATEGORY ||--o{ FOOD_REQUEST : "is asked in"
  RECIPIENT ||--o{ FOOD_REQUEST : makes
  FOOD_ITEM ||--o{ RESERVATION : "is reserved by"
  FOOD_REQUEST ||--o{ RESERVATION : "is covered by"
  RESERVATION ||--o| DELIVERY : "is fulfilled by"
  VOLUNTEER ||--o{ DELIVERY : performs
  FOOD_ITEM ||--o{ WASTE_RECORD : "may become"
  DONOR { int donor_id PK
          varchar name
          enum type
          varchar phone UK
          decimal latitude
          decimal longitude }
  RECIPIENT { int recipient_id PK
              varchar name
              enum type
              decimal capacity_kg }
  FOOD_ITEM { int item_id PK
              int donor_id FK
              int category_id FK
              decimal quantity_total
              decimal quantity_available
              datetime expiry_at
              enum status }
  FOOD_REQUEST { int request_id PK
                 int recipient_id FK
                 int category_id FK
                 decimal qty_needed
                 enum urgency
                 enum status }
  RESERVATION { int reservation_id PK
                int item_id FK
                int request_id FK
                decimal quantity
                datetime hold_until
                enum status }
  DELIVERY { int delivery_id PK
             int reservation_id FK
             int volunteer_id FK
             enum status }
```
FOOD_ITEM and FOOD_REQUEST have a many-to-many relationship (one request can be served by several items, one item can serve several requests). RESERVATION is the associating entity and carries its own attributes (quantity, hold time, status).
`audit_log` is a standalone log table written only by triggers.

## Normalization
- **1NF**: every column is atomic. There are no repeating groups or multi-valued fields. Items, reservations and deliveries are separate rows instead of lists.
- **2NF**: every table has a single-column surrogate key, so no non-key attribute depends on part of a key.
- **3NF**: no transitive dependencies. Examples:
  - Donor city, address and coordinates live in `donor`, not in `food_item`.
  - Category shelf life and storage type live in `food_category`, not in `food_item`.
  - Recipient details live in `recipient`, not in `food_request`.
  - Volunteer details live in `volunteer`, not in `delivery`.
- **BCNF**: every determinant is a candidate key. `donor.phone`, `recipient.phone`, `volunteer.phone` and `food_category.name` are unique candidate keys.
- Deliberate design choices: `quantity_available` is a maintained counter on `food_item`, updated only by triggers. This keeps stock checks O(1) and lets row locks serialize competing reservations.

## Integrity rules enforced in the database
| Rule | Mechanism |
|---|---|
| Expiry after preparation, quantities positive, available <= total | CHECK constraints |
| Cannot list or reserve expired food | triggers `trg_item_bi`, `trg_res_bi` |
| Cannot reserve more than available or wrong category | trigger `trg_res_bi` |
| No duplicate live reservation of one item for one request | UNIQUE on generated column `live_key` |
| Closed reservations and deliveries cannot be reopened | triggers `trg_res_bu`, `trg_delivery_bu` |
| Stock, request and item status stay consistent | AFTER triggers + `sync_request_status`, `sync_after_delivery` |
| Expired stock becomes waste automatically | event `ev_expire_items` (hourly) + `expire_items()` |
| Lapsed holds return to stock | event `ev_release_lapsed_holds` (every 5 minutes) |
| No double-booking under concurrency | `SELECT ... FOR UPDATE` in `match_request` |
