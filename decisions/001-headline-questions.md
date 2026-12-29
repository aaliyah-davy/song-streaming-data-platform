# Rationale Behind METRICS.md "Headliner" Questions (Real-World Relevance)

1. How much did an artist earn from streams over the past two weeks?
   
Of the users of this simulated platform, artists are most sensitive to stream counts and subsequent revenue generated. Artists have stake in how often a user plays a song and for what duration. In a real-world scenario, their revenue is one of the major factors deciding whether or not they stay on the platform, as well as the exposure that comes from, for example, recommendations and trending analytics that showcase their short-term popularity or growth. 

Song streaming platforms like Spotify make licensing agreements typically with the artist's label that are based on net revenue and royalty pools after subtracting costs (taxes, billing, fees, etc.). Artist revenue brings attention to one of the major business questions that factor into real-world relationships between an on-demand streaming service and a legal entity licensed to distribute recordings on said service. In the context of this project, this complex metric is reduced to a fixed per-stream rate that approximates the revenue pool available to rights holders.

2. What are the top 5 trending songs this week?

Artist visibility especially for lesser known or independent artists often relies on recommendations or trending pages. These rankings not only help underground artists but also well-established artists to track their new releases, latest successes, or overall popularity. This platform-wide metric remains relevant to real-world business questions so that internal stakeholders know which songs and ultimately artists are driving interactions on their streaming platform. This project aims to answer questions like these with a simpler implementation that still brings attention to the pertinence of data to a company's growth and down-the-line projections for user/customer/subscriber retention.

3. What is a given listener's most streamed artist?

Listeners are equally important stakeholders in their own data. When a user has experiences relevant to their interests, retention rates benefit. Spotify's *Wrapped* events answer this question and is often described in system design write-ups as Reverse ETL, taking user listening events throughout the year on the platform, running analytics and aggregations, and pushing them back to the user on app with shareable cards. This project, however, answers this question in one direction (no Reverse ETL) but it remains relevant to cases like user experience that reflect real-world implementations.

4. How wrong would payouts be without deduplication?

To answer this question, analogous to a dead letter queue, a "duplicates" event table would need to be generated to keep track of duplicates blocked from entering raw.user_events. Something like raw.user_duplicates. This would be valuable to know when designing data systems to ensure that each piece of a system is necessary and serves decision-making with a single ground truth. Without deduplication, every duplicate event would overpay an artist and this question answers by how much. 

Ultimately, with a fixed per-stream rate, that payment comes from the platform itself, so the company would be losing money to a missing piece in data system design; with royalty pools, the artist with duplicates would take money from other artists. To companies in early stages of "data maturity" (Fundamentals of Data Engineering), it's good to be aware of the cost of poor design and the benefits of spending time on proper structuring and implementations.
