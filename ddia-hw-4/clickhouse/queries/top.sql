SELECT user_id, sum(amount) AS purchased
FROM events
WHERE event_type = 'purchase'
GROUP BY user_id
ORDER BY purchased DESC, user_id
LIMIT 10;
