# Practice 4 · Part C · Autonomy, Distribution, Heterogeneity (A/D/H) Worksheet

**Name:** Suhejb Musliu

- **Autonomy:** A0 tight integration · A1 semi-autonomous · A2 total isolation (fully autonomous)
- **Distribution:** D0 not distributed · D1 client–server · D2 peer-to-peer (fully distributed)
- **Heterogeneity:** H0 homogeneous · H1 heterogeneous

| # | System | A | D | H | Justification |
|---|---|---|---|---|---|
| 1 | A single PostgreSQL server used by a web application | A0 | D0 | H0 | One DBMS holds all the data and is the only component, so there is nothing to be autonomous from and nothing distributed. The web app is just a client of one server (calling it D1 is arguable, but no data is spread over sites). |
| 2 | Our `ddb_global` lab setup (two PostgreSQL sites behind postgres_fdw) | A1 | D1 | H0 | Each site is a complete database that can be used on its own (I inserted directly into `bal.customer`) and only agreed to be read through a foreign-data wrapper. That makes it semi-autonomous. `ddb_global` acts as a client that sends Remote SQL to two servers, and all three are PostgreSQL 16. |
| 3 | PostgreSQL + Citus, one table sharded over 4 worker nodes | A0 | D2 | H0 | The coordinator plans every query and owns the metadata, and workers are not used as independent databases, so integration is tight. The table's shards are spread over all nodes that store and process data, and every node runs PostgreSQL + Citus. |
| 4 | A MongoDB sharded cluster | A0 | D2 | H0 | The shards, config servers and `mongos` routers form one logical database with one shard key and one balancer, so no shard serves its own applications. The data is spread over many shards, and all are MongoDB. |
| 5 | Apache Cassandra with 6 peer nodes in 2 data centres | A0 | D2 | H0 | All six nodes are identical peers on one token ring with no master: any node can coordinate a request, and data is partitioned and replicated across both data centres. It is one homogeneous system under one schema. |
| 6 | Trino querying a MySQL sales database, a PostgreSQL HR database and Parquet files in S3 | A2 | D1 | H1 | The sources do not know Trino exists and keep their own schemas, users and transactions (a multidatabase system). Trino is a client that pulls data from three independent servers or stores. Three different data models and engines make it heterogeneous. |
| 7 | University library system (Oracle) + student system (SQL Server) behind a federated view layer, without changing either system | A1 | D1 | H1 | It is a classic federated database. Both systems keep running their own applications and control their own data, but they export a part of their schema to the federation layer (semi-autonomous; A2 is defensible because neither system was changed). The view layer is a client of two servers from different vendors. |
| 8 | Google Spanner | A0 | D2 | H0 | One globally distributed DBMS with one schema, one SQL dialect and externally consistent transactions. Data is split into splits that are replicated with Paxos across zones and continents, and every node runs the same Spanner software. |
