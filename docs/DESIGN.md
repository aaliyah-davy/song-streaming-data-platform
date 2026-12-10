# Design notes

## What this is
A data pipeline that models real (ListenBrainz) and simulated song streaming events from multiple sources, transforms them into useful and discoverable tables with intuitive schemas for downstream analytics and simple recommendations. Impact visualized with dashboards for listeners, artists, and countries.

## Why I built it
To construct a fully end-to-end pipeline that's built like a production system. Music streaming platforms rely on multiple data formats to operate, each of which requires both low-latency and batched updates for reliability. Users need their playlists up-to-date and available right after creating/changing/deleting, artists need their payments to accurately reflect their streams, etc. All cases need to be robust to server and client failures-- data shouldn't be duplicated or missing, plays should be recorded exactly once. Bad data gets sent to a dead letter queue.

The real listening history comes from ListenBrainz (its API and data dumps), and the track catalog comes from a CSV dataset. I built my own simulator because real listening data doesn't include skips, play durations or locations, and it can't produce failures on demand, so creating one myself lets me inject failures on purpose to test pipeline reliability. The simulator also replays real ListenBrainz listens through the same pipeline. I built the APIs locally in version 1 then used API keys and HTTPS in AWS. Security and reliability of connections are two of the most pertinent factors when designing and implementing data pipelines. I generated dashboards to demonstrate the impact of the pipeline on relevant business questions that may drive a company's goals, direction, and self-assessment.

## Questions it answers

Questions marked **(v1)** are the headline questions defined in METRICS.md.

### Listeners
1. What is this listener's most streamed artist? **(v1)**
2. Which artists and genre did this listener stream the most this year?
3. Who are their top 5 most listened to artists?
4. Which artists might this listener like based on their listening history?

### Artists
1. How many listeners does this artist have per month?
2. How much simulated revenue did this artist earn from streams this month? **(v1)**
3. Which countries do most of their streams come from?

### Countries and Genres
1. What are the top 5 most popular genres in a given country?
2. What are the top ten trending songs this week in this country?
3. Which artists are most popular in this country?

### Platform-Wide
1. What are the top 5 trending songs this week? **(v1)**
2. Which genres are most streamed on the platform?
3. Which playlists are trending?
4. Who are the top 10 most streamed artists?
5. How long on average does a listener play music on the platform?

### Pipeline Health
1. How wrong would payouts be without deduplication? **(v1)**
2. Are there duplicate events? If so how many?
3. How does this pipeline handle late data, bad data, or crashes?
4. Are consumers able to pick back up where they left off?

## Design Questions
1. What's the partition key and how are events distributed across partitions? (The collector decides the topic: valid events go to `events.user`, invalid ones to `events.dlq`.)
2. How many brokers used and how *could* this pipeline scale out with an increase in listeners?

## Key definitions
See METRICS.md.

## Tools

| Purpose | Tool |
|---|---|
| Language | Python |
| APIs | FastAPI |
| Event streaming | Kafka |
| Database | PostgreSQL |
| Transformations | dbt |
| Data quality checks | Great Expectations, dbt tests |
| Running locally | Docker |
| Production | AWS |
| Dashboard | Metabase |


## Roadmap

**Version 1**
- Python producer and consumer
- Save events to Postgres without duplicates
- Simulator, collector API, and real music data
- First dashboard
- Test: crash the consumer and show counts stay correct

**Version 2**
- Full dbt models and data quality checks
- Pipeline health dashboard
- More realistic listening patterns

**Version 3**
- Live listener profiles
- AI assistant that answers questions about the data
- Deploy to AWS


## How the data flows

### Version 1: end-to-end pipeline

```mermaid
flowchart LR
    subgraph sources["Sources"]
        lb["ListenBrainz<br/>API + data dumps"]
        csv["Track catalog<br/>CSV"]
        sim["Simulator<br/>simulate + replay"]
    end

    loader["Batch loader"]
    catalog["Catalog API"]
    collector["Collector API"]

    subgraph kafka["Kafka"]
        events["events.user"]
        dlq["events.dlq"]
    end

    consumer["Consumer"]

    subgraph pg["Postgres"]
        raw["raw"]
        silver["silver<br/>SQL views"]
        gold["gold<br/>SQL views"]
    end

    dash["Metabase dashboard"]

    lb --> loader
    csv --> loader
    loader --> raw
    raw --> catalog --> sim
    sim -->|"POST /events"| collector
    collector -->|"valid"| events
    collector -->|"invalid"| dlq
    events --> consumer --> raw
    raw --> silver --> gold --> dash
```

### Version 2: dbt, data quality, and scheduling

```mermaid
flowchart LR
    subgraph sources["Sources"]
        lb["ListenBrainz<br/>API + data dumps"]
        csv["Track catalog<br/>CSV"]
        sim["Simulator<br/>simulate + replay<br/>personas + daily patterns"]
    end

    loader["Batch loader"]
    catalog["Catalog API"]
    collector["Collector API"]

    subgraph kafka["Kafka"]
        events["events.user"]
        dlq["events.dlq"]
    end

    consumer["Consumer"]
    dlqloader["DLQ loader"]

    subgraph pg["Postgres"]
        raw["raw"]
        silver["silver"]
        gold["gold<br/>star schema + marts"]
        mon["monitoring<br/>lag, duplicates, DLQ"]
    end

    gx["Great Expectations<br/>raw data checks"]
    dbt["dbt<br/>models + tests + snapshots"]
    orch["Airflow or Dagster<br/>every 15 min + daily"]
    dash["Business dashboard"]
    health["Pipeline health dashboard"]
    ci["GitHub Actions CI"]

    lb --> loader
    csv --> loader
    loader --> raw
    raw --> catalog --> sim
    sim -->|"POST /events"| collector
    collector -->|"valid"| events
    collector -->|"invalid"| dlq
    events --> consumer --> raw
    consumer --> mon
    dlq --> dlqloader --> raw
    orch -.->|"1. check"| gx
    orch -.->|"2. transform"| dbt
    orch -.->|"daily ListenBrainz refresh"| loader
    gx -.-> raw
    raw --> dbt --> silver --> gold
    gold --> dash
    mon --> health
    gold --> health
    ci -.->|"tests every push"| dbt

    classDef new fill:#fde68a,stroke:#b45309,color:#000
    class dlqloader,mon,gx,dbt,orch,health,ci new
```

### Version 3: production on AWS, live profiles, and AI

```mermaid
flowchart LR
    subgraph sources["External sources"]
        lb["ListenBrainz<br/>API + data dumps"]
        csv["Track catalog<br/>CSV"]
    end

    subgraph aws["AWS, built with Terraform"]
        subgraph ecs["ECS Fargate"]
            loader["Batch loader"]
            sim["Simulator<br/>simulate + replay"]
            collector["Collector API<br/>API key + HTTPS"]
            consumer["Consumer"]
            catalog["Catalog API"]
            orch["Orchestrator<br/>dbt + Great Expectations"]
            mcp["MCP server<br/>read-only tools"]
        end

        subgraph kafka["Kafka: MSK or EC2"]
            events["events.user<br/>Avro"]
            dlq["events.dlq"]
            registry["Schema Registry"]
        end

        subgraph rds["RDS Postgres"]
            raw["raw"]
            gold["silver + gold"]
            serving["serving<br/>live listener activity + playlists"]
            recs["recommendations"]
        end

        s3["S3<br/>raw event archive"]
        secrets["Secrets Manager"]
        cw["CloudWatch<br/>logs + alarms"]
    end

    dash["Dashboards"]
    ai["AI assistant"]

    lb --> loader
    csv --> loader
    loader --> raw
    raw --> catalog --> sim
    sim --> collector
    collector -->|"valid"| events
    collector -->|"invalid"| dlq
    collector -.-> registry
    events --> consumer
    consumer --> raw
    consumer -->|"every event"| serving
    consumer --> s3
    orch --> gold
    gold --> recs
    gold --> dash
    serving --> dash
    recs --> dash
    gold --> mcp
    mcp <--> ai
    secrets -.-> ecs
    cw -.-> ecs

    classDef new fill:#fde68a,stroke:#b45309,color:#000
    class registry,serving,recs,s3,secrets,cw,mcp,ai new
```