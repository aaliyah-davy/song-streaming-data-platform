import os

import altair as alt
import pandas as pd
import streamlit as st

from pathlib import Path

st.set_page_config(page_title='Music Analytics', layout='wide')

conn = st.connection('postgresql', type='sql', url=os.environ['DASHBOARD_DATABASE_URL'])

ROOT_DIR = Path(__file__).resolve().parent.parent.parent
questions_path = ROOT_DIR / 'sql' / 'questions'


def to_float(df, columns):
    for column in columns:
        df[column] = df[column].astype(float)
    return df


st.header('Top 10 Artist Payouts')

artist_payouts_path = questions_path / '01_artist_payouts.sql'
artist_payouts_query = artist_payouts_path.read_text()

ap_df = conn.query(artist_payouts_query, ttl=600)
ap_df = to_float(ap_df, ['amt_paid_last_2_weeks'])

ap_chart = (
    alt.Chart(ap_df.head(10))
    .mark_bar()
    .encode(
        x=alt.X('amt_paid_last_2_weeks:Q', title='Payout Last Two Weeks ($)'),
        y=alt.Y('artist:N', sort='-x', title='Artist(s)'),
        tooltip=[
            alt.Tooltip('artist:N', title='Artist(s)'),
            alt.Tooltip('amt_paid_last_2_weeks:Q', title='Payout', format='$,.2f'),
        ],
    )
)
st.altair_chart(ap_chart, use_container_width=True)

artist_search = st.text_input('Look up an artist')
if artist_search:
    ap_results = ap_df[ap_df['artist'].str.contains(artist_search, case=False, regex=False, na=False)]
else:
    ap_results = ap_df

st.dataframe(
    ap_results.rename(columns={
        'artist': 'Artist(s)',
        'amt_paid_last_2_weeks': 'Payout Last Two Weeks ($)',
    }),
    hide_index=True,
    column_config={
        'Payout Last Two Weeks ($)': st.column_config.NumberColumn(format='$%.2f'),
    },
)

st.divider()

st.header('Top 5 Trending Songs This Week')

trending_songs_path = questions_path / '02_trending_songs.sql'
trending_songs_query = trending_songs_path.read_text()

ts_df = conn.query(trending_songs_query, ttl=600)
ts_df = to_float(ts_df, ['pct_increase'])
ts_df['label'] = ts_df['song'] + ' — ' + ts_df['artist']

week_names = {'last_week_total': 'This week', 'week_prior_total': 'Prior week'}
week_order = ['This week', 'Prior week']

ts_long = ts_df.melt(
    id_vars='label',
    value_vars=['last_week_total', 'week_prior_total'],
    var_name='week',
    value_name='streams',
)
ts_long['week'] = ts_long['week'].map(week_names)

ts_chart = (
    alt.Chart(ts_long)
    .mark_bar()
    .encode(
        x=alt.X('streams:Q', title='Streams'),
        y=alt.Y('label:N', sort=ts_df['label'].tolist(), title=None),
        yOffset=alt.YOffset('week:N', sort=week_order),
        color=alt.Color('week:N', sort=week_order, title=None),
        tooltip=[
            alt.Tooltip('label:N', title='Song'),
            alt.Tooltip('week:N', title='Week'),
            alt.Tooltip('streams:Q', title='Streams'),
        ],
    )
)

ts_table = pd.DataFrame({
    'Song': ts_df['label'],
    'Increase (streams)': ts_df['raw_diff_total'],
    'Change': ts_df['pct_increase'].apply(lambda pct: 'new' if pd.isna(pct) else f'{pct:+.2f}%'),
})

chart_col, table_col = st.columns([2, 1])
with chart_col:
    st.altair_chart(ts_chart, use_container_width=True)
with table_col:
    st.dataframe(ts_table, hide_index=True)

st.divider()

st.header('User Most Streamed Artists')

most_streamed_artist_path = questions_path / '03_most_streamed_artist.sql'
most_streamed_artist_query = most_streamed_artist_path.read_text()

msa_df = conn.query(most_streamed_artist_query, ttl=600)

msa_chart = (
    alt.Chart(msa_df.head(20))
    .mark_bar()
    .encode(
        x=alt.X('user_stream_count:Q', title='Streams of Their Top Artist'),
        y=alt.Y('user_id:N', sort='-x', title='User'),
        color=alt.Color('artist:N', title='Top Artist'),
        tooltip=[
            alt.Tooltip('user_id:N', title='User'),
            alt.Tooltip('artist:N', title='Top Artist'),
            alt.Tooltip('user_stream_count:Q', title='Streams'),
        ],
    )
)
st.altair_chart(msa_chart, use_container_width=True)

user_search = st.text_input('Look up a user ID')
if user_search:
    msa_results = msa_df[msa_df['user_id'].str.contains(user_search, case=False, regex=False)]
else:
    msa_results = msa_df

st.dataframe(
    msa_results.rename(columns={
        'user_id': 'User',
        'artist': 'Top Artist',
        'user_stream_count': 'Streams',
    }),
    hide_index=True,
)

st.divider()

st.header('Payout Errors')

payout_errors_path = questions_path / '04_payout_errors.sql'
payout_errors_query = payout_errors_path.read_text()

pe_df = conn.query(payout_errors_query, ttl=600)
pe_df = to_float(pe_df, ['correct_amt_paid_sum', 'amt_overpaid_sum', 'pct_overpaid'])

correct_total = pe_df.loc[0, 'correct_amt_paid_sum']
overpaid_total = pe_df.loc[0, 'amt_overpaid_sum']
pct_overpaid = pe_df.loc[0, 'pct_overpaid']

correct_col, overpaid_col, pct_col = st.columns(3)
correct_col.metric('Correct payouts', f'${correct_total:,.2f}')
overpaid_col.metric('Overpaid without deduplication', f'${overpaid_total:,.2f}')
pct_col.metric('Payouts would be too high by', f'{pct_overpaid:.2f}%')

pe_long = pd.DataFrame({
    'part': ['Correct payouts', 'Overpayment'],
    'amount': [correct_total, overpaid_total],
})

pe_chart = (
    alt.Chart(pe_long)
    .mark_bar()
    .encode(
        x=alt.X('amount:Q', stack=True, title='Dollars'),
        color=alt.Color('part:N', sort=['Correct payouts', 'Overpayment'], title=None),
        order=alt.Order('part:N', sort='ascending'),
        tooltip=[
            alt.Tooltip('part:N', title='Part'),
            alt.Tooltip('amount:Q', title='Amount', format='$,.2f'),
        ],
    )
    .properties(height=80)
)
st.altair_chart(pe_chart, use_container_width=True)