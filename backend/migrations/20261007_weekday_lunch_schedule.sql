ALTER TABLE subscriptions
  ADD COLUMN IF NOT EXISTS weekday_lunch_only TINYINT(1) NOT NULL DEFAULT 0,
  ADD COLUMN IF NOT EXISTS breakfast_location ENUM('RESTAURANT','DELIVERY') NULL DEFAULT NULL,
  ADD COLUMN IF NOT EXISTS lunch_location ENUM('RESTAURANT','DELIVERY') NULL DEFAULT NULL,
  ADD COLUMN IF NOT EXISTS dinner_location ENUM('RESTAURANT','DELIVERY') NULL DEFAULT NULL;

ALTER TABLE subscriptions
  ADD COLUMN IF NOT EXISTS delivery_rate_per_meal DECIMAL(10,2) NOT NULL DEFAULT 300.00,
  ADD COLUMN IF NOT EXISTS delivery_amount DECIMAL(10,2) NOT NULL DEFAULT 0.00,
  ADD COLUMN IF NOT EXISTS balance_due DECIMAL(10,2) NOT NULL DEFAULT 0.00,
  ADD COLUMN IF NOT EXISTS balance_month DATE NULL DEFAULT NULL;

UPDATE subscriptions s
INNER JOIN customers c ON c.customer_id = s.customer_id
SET s.delivery_amount = s.delivery_rate_per_meal * (
  (s.selected_breakfast = 1 AND COALESCE(s.breakfast_location, c.meal_location) = 'DELIVERY') +
  (s.selected_lunch = 1 AND COALESCE(s.lunch_location, c.meal_location) = 'DELIVERY') +
  (s.selected_dinner = 1 AND COALESCE(s.dinner_location, c.meal_location) = 'DELIVERY')
)
WHERE s.delivery_amount = 0;

UPDATE subscriptions
SET balance_month = DATE_SUB(CURDATE(), INTERVAL DAYOFMONTH(CURDATE()) - 1 DAY)
WHERE balance_month IS NULL;
