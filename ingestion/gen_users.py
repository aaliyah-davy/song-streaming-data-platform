import hashlib, psycopg, os, random, datetime, hmac, sys
from dotenv import load_dotenv

load_dotenv()
POSTGRES_USER = os.getenv('POSTGRES_USER')
POSTGRES_PASSWORD = os.getenv('POSTGRES_PASSWORD')
POSTGRES_DB = os.getenv('POSTGRES_DB')
POSTGRES_PORT = os.getenv('POSTGRES_PORT')
POSTGRES_HOST = os.getenv('POSTGRES_HOST')
USER_ID_SALT = os.getenv('USER_ID_SALT')
if not USER_ID_SALT:
    sys.exit('USER_ID_SALT not set in .env')
key = USER_ID_SALT.encode('utf-8')

conninfo = f'dbname={POSTGRES_DB} user={POSTGRES_USER} password={POSTGRES_PASSWORD} host={POSTGRES_HOST} port={POSTGRES_PORT}'

# COUNTRY_WEIGHTS = {
#     'United States': 35, 'United Kingdom': 12, 'Canada': 10, 'Germany': 8, 'China': 7, 'France': 6,
#     'Australia': 5, 'India': 5, 'South Korea': 4, 'Brazil': 4, 'Japan': 4, 'Mexico': 3,
#     'Spain': 2, 'Italy': 2, 'Netherlands': 2, 'Jamaica': 2, 'Sweden': 1, 'Singapore': 1,
# }
COUNTRY_WEIGHTS = {
    'US': 35, 'GB': 12, 'CA': 10, 'DE': 8, 'CN': 7, 'FR': 6,
    'AU': 5, 'IN': 5, 'KR': 4, 'BR': 4, 'JP': 4, 'MX': 3,
    'ES': 2, 'IT': 2, 'NL': 2, 'JM': 2, 'SE': 1, 'SG': 1,
}

countries = list(COUNTRY_WEIGHTS.keys())
country_weights = list(COUNTRY_WEIGHTS.values())
plans = ['Free', 'Premium', 'Premium_Family']
plan_weights = [30, 50, 20]

# Reproducibility
random.seed(42)

with psycopg.connect(conninfo) as conn, conn.cursor() as cur:
    # For idempotency, instead of ON CONFLICT DO NOTHING
    # Complete refresh; it allows for replacing old values with new values in the table
    cur.execute('DELETE FROM raw.listenbrainz_user_map;')
    cur.execute('DELETE FROM raw.users;')

    # Load user_name in order 
    cur.execute('SELECT DISTINCT user_name FROM raw.listenbrainz_listens ORDER BY user_name;')
    rows = cur.fetchall()

    # Map ListenBrainz users to hash user_id
    records_user_map = [
        (f'u_lb_{hmac.new(key, user_name.encode("utf-8"), hashlib.sha256).hexdigest()[:10]}',
         user_name,
         )
        for (user_name,) in rows
    ]
    cur.executemany('''
        INSERT INTO raw.listenbrainz_user_map (user_id, user_name) 
        VALUES (%s, %s)
        ''',
        records_user_map,
    )

    # Add ListenBrainz users to user table
    selected_countries = random.choices(countries, weights=country_weights, k=len(rows))
    plan_tier = random.choices(plans, weights=plan_weights, k=len(rows))
    records_users_lb = [
        (user_id,'listenbrainz', country, plan, 
         datetime.date(2026, 12, 30) - datetime.timedelta(days=random.randint(0, 730)),
         )
        for (user_id,_),country,plan in zip(records_user_map,selected_countries,plan_tier)
    ]
    cur.executemany('''
        INSERT INTO raw.users (user_id, origin, home_country, plan_tier, signup_date) 
        VALUES (%s, %s, %s, %s, %s)
        ''',
        records_users_lb,
    )

    # Generate 5_000 simulated users
    sim_users = [f'u_sim_{n:05d}' for n in range(1,5_001)]
    selected_countries = random.choices(countries, weights=country_weights, k=5_000)
    plan_tier = random.choices(plans, weights=plan_weights, k=5_000)
    records_users_sim = [
        (user_id,'simulated', country, plan, 
         datetime.date(2026, 12, 30) - datetime.timedelta(days=random.randint(0, 730)),
         )
        for user_id,country,plan in zip(sim_users,selected_countries,plan_tier)
    ]
    cur.executemany('''
            INSERT INTO raw.users (user_id, origin, home_country, plan_tier, signup_date) 
            VALUES (%s, %s, %s, %s, %s)
            ''',
            records_users_sim,
    )

    # Summary
    print('\nUsers by origin:')
    cur.execute('SELECT origin, COUNT(*) FROM raw.users GROUP BY origin ORDER BY origin;')
    for origin, n in cur.fetchall():
        print(f'  {origin:<14} {n:>6,}')

    print('\nTop countries:')
    cur.execute('''
        SELECT home_country, COUNT(*),
               round(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 1) AS pct
        FROM raw.users
        GROUP BY home_country
        ORDER BY COUNT(*) DESC
        LIMIT 5;
    ''')
    for country, n, pct in cur.fetchall():
        print(f'  {country:<16} {n:>6,}  ({pct}%)')

    print('\nPlans:')
    cur.execute('''
        SELECT plan_tier, COUNT(*),
               round(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 1) AS pct
        FROM raw.users
        GROUP BY plan_tier
        ORDER BY plan_tier;
    ''')
    for plan, n, pct in cur.fetchall():
        print(f'  {plan:<16} {n:>6,}  ({pct}%)')

    cur.execute('SELECT COUNT(*) FROM raw.listenbrainz_user_map;')
    print(f'\nListenBrainz users mapped: {cur.fetchone()[0]:,}')


