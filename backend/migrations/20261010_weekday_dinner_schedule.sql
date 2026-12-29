ALTER TABLE subscriptions
  ADD COLUMN IF NOT EXISTS weekday_dinner_only TINYINT(1) NOT NULL DEFAULT 0;

UPDATE subscriptions
SET weekday_dinner_only = 1
WHERE subscription_id = 51
  AND customer_id = 54
  AND selected_dinner = 1;
