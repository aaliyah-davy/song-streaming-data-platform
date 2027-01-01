SELECT 
    (SELECT SUM(amt_paid) FROM gold.payouts) AS correct_amt_paid_sum,
    SUM(amt_overpaid) AS amt_overpaid_sum,
    ROUND((SUM(amt_overpaid) / (SELECT SUM(amt_paid) FROM gold.payouts)) * 100, 2) AS pct_overpaid
FROM gold.payout_errors;