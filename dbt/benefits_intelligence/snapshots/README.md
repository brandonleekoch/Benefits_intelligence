The source-aligned warehouse already preserves recorded events and versions. Dimensions derive
business intervals from that evidence. Use an observation-time dbt snapshot only for a future
mutable source whose previous observations are unavailable, and label its observation clock separately.
