### Notes

Type of data: quarterly time-series
metrics:
- metric name: [Crude oil, Feedstocks] (some metrics have categories import vs export.)
- value: [float]
- unit: "thous"
- time metrics: [year, quarter, start/end timestamps]

### a. Table usage from a business perspective
**Describe the typical read queries you expect (e.g., time-range queries, filtering by
specific columns) and how your design optimizes for these patterns.**

*We can expect time based queries:*
```sql
/* Time based queries */
WHERE period_start >= x
WHERE period_start BETWEEN <start_date> AND <end_date>
/* Metric based */
WHERE metric_name = 'Crude Oil'

/* Stats: conditional aggregation; candidate for pre-aggregation/materialization if reused often */
SUM(value) FILTER (
  WHERE period_start BETWEEN <start_date> AND <end_date>
    AND metric_name = 'Crude Oil'
) AS crude_oil_value

/* OPTIMISATIONS
I'm providing postgres/snowflake variants, because I have less experience with Snowflake as opposed to postgres.
so I'm just stating my understanding.

For speeding up range-based lookups:
Postgres:
- B-tree index on period_start for simple time filters
- Composite B-tree index on (metric_name, period_start) for metric + time filters
- BRIN on period_start for very large append-only time-series tables
- GiST only for true period_start/period_end overlap queries using range types

Snowflake:
- partition pruning for time filters
- clustering on (metric_name, TO_DATE(period_start)) if scans are expensive

For scaling:
- Postgres: indexing + partitioning by period_start/date bucket
- Snowflake: clustering/materialization/pre-aggregation where needed
*/
```
### b. Write Patterns:
**Explain how frequently new data will be written to the table and any strategies to handle high write throughput (e.g., batch writes, upserts).**

A healthy primary postgres database can handle on the order of 10k writes/s to a table.
Using COPY From with a temporary table make guarantees consistency and keeps infrastructure light.

For higher throughput with better infrastructure something like Kafka as a buffer + downstream consumers (SnowPipe/TimescaleDB)

For this problem as per requirements: *The script should be scheduled to run daily to check for any new
files, ensuring that the latest data is always available to the analyst.* 
We can honestly just upsert the whole table on every pull with the latest data once a day and keep
historical files as an audit trail.


### c. Concurrency:
**Discuss how you would handle concurrent reads and writes, ensuring data consistency and performance.**
To protect a system against overwrites we would require an idempotency key such as <metric_name>_<date> 
and a versioning key derived from the source workbook modified timestamp. Source files are archived using
`energy_trends_quarterly_kt_YYYYMMDDTHHMMSSZ.xlsx`, which keeps versions orderable and auditable. This permits
the system to reject source files for an entry that are older than a previously processed source version.

For read performance, if eventual consistency is acceptable then read-replicas can be used.
Primary db reads should be used where consistent/fresh reads are important.


### d. Deduplication and Upserts:
**Explain your approach to managing deduplication and upserts.**
I mentioned this is **c**. An idempotency business key provides duplication protection.
upserts are performed when a source version is more recent than the current entry. Newer government releases can
restate historical periods, so matched business keys are updated from the newer full workbook snapshot.

### e. Define Structure: 
**The data schema should be structured in a way that is optimized for a table**

```
quarterly_kt_energy_trends
- metric_name: str [Crude oil, Feedstocks]
- metric_code: str <compound code for metric e.g.<country><parent_metric><metric_name> gb.import.crude_oil/gb.export.crude_oil>
- value: float
- year: int
- quarter: int
- start_date: date
- end_date: date
- country: "iso-code"
- updated_at: date-time <set when the row is inserted or updated in the table>
- created_at: date-time <set when the row is first inserted into the table>
- version: str <source workbook modified timestamp in YYYYMMDDTHHMMSSZ format>
- source_file: str <archived source workbook path>
- id: <year>-<quater>-<metric_code>
```

In this submission the local Delta table is stored at `db/quarterly_kt_energy_trends`.
The table data itself is parquet, partitioned by `year`, with Delta transaction logs
under `_delta_log`.
