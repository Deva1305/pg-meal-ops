-- Database schema export. No resident or transaction data is included.
SET FOREIGN_KEY_CHECKS=0;
CREATE TABLE `customers` (
  `customer_id` int NOT NULL AUTO_INCREMENT,
  `customer_code` varchar(20) COLLATE utf8mb4_unicode_ci NOT NULL,
  `full_name` varchar(100) COLLATE utf8mb4_unicode_ci NOT NULL,
  `phone` varchar(15) COLLATE utf8mb4_unicode_ci NOT NULL,
  `email` varchar(100) COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `pg_name` varchar(100) COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `room_number` varchar(20) COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `address` text COLLATE utf8mb4_unicode_ci,
  `food_type` enum('VEG','NON_VEG') COLLATE utf8mb4_unicode_ci NOT NULL,
  `meal_location` enum('RESTAURANT','DELIVERY') COLLATE utf8mb4_unicode_ci NOT NULL DEFAULT 'RESTAURANT',
  `status` enum('ACTIVE','INACTIVE') COLLATE utf8mb4_unicode_ci NOT NULL DEFAULT 'ACTIVE',
  `created_at` timestamp NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` timestamp NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`customer_id`),
  UNIQUE KEY `customer_code` (`customer_code`)
) ENGINE=InnoDB  DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE `meal_plans` (
  `plan_id` int NOT NULL AUTO_INCREMENT,
  `plan_name` varchar(100) COLLATE utf8mb4_unicode_ci NOT NULL,
  `meals_per_day` int NOT NULL,
  `veg_price` decimal(10,2) NOT NULL,
  `non_veg_price` decimal(10,2) NOT NULL,
  `includes_breakfast` tinyint(1) DEFAULT '0',
  `includes_lunch` tinyint(1) DEFAULT '0',
  `includes_dinner` tinyint(1) DEFAULT '0',
  `status` enum('ACTIVE','INACTIVE') COLLATE utf8mb4_unicode_ci DEFAULT 'ACTIVE',
  `created_at` timestamp NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` timestamp NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`plan_id`)
) ENGINE=InnoDB  DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE `menu` (
  `menu_id` int NOT NULL AUTO_INCREMENT,
  `day_of_week` enum('MONDAY','TUESDAY','WEDNESDAY','THURSDAY','FRIDAY','SATURDAY','SUNDAY') COLLATE utf8mb4_unicode_ci NOT NULL,
  `meal_type` enum('BREAKFAST','LUNCH','DINNER') COLLATE utf8mb4_unicode_ci NOT NULL,
  `menu_name` varchar(255) COLLATE utf8mb4_unicode_ci NOT NULL,
  `food_type` enum('VEG','NON_VEG','BOTH') COLLATE utf8mb4_unicode_ci DEFAULT 'BOTH',
  `is_active` tinyint(1) DEFAULT '1',
  `created_at` timestamp NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` timestamp NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`menu_id`),
  UNIQUE KEY `unique_day_meal` (`day_of_week`,`meal_type`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE `pg_locations` (
  `pg_id` int NOT NULL AUTO_INCREMENT,
  `pg_name` varchar(100) COLLATE utf8mb4_unicode_ci NOT NULL,
  `address` text COLLATE utf8mb4_unicode_ci NOT NULL,
  `area` varchar(100) COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `city` varchar(100) COLLATE utf8mb4_unicode_ci DEFAULT 'Chennai',
  `pincode` varchar(10) COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `contact_person` varchar(100) COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `contact_phone` varchar(15) COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `created_at` timestamp NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` timestamp NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`pg_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE `sample_meals` (
  `sample_meal_id` int NOT NULL AUTO_INCREMENT,
  `full_name` varchar(100) COLLATE utf8mb4_unicode_ci NOT NULL,
  `phone` varchar(15) COLLATE utf8mb4_unicode_ci NOT NULL,
  `sample_date` date NOT NULL,
  `meal_type` enum('BREAKFAST','LUNCH','DINNER') COLLATE utf8mb4_unicode_ci NOT NULL,
  `food_type` enum('VEG','NON_VEG') COLLATE utf8mb4_unicode_ci NOT NULL,
  `meal_location` enum('RESTAURANT','DELIVERY') COLLATE utf8mb4_unicode_ci NOT NULL DEFAULT 'RESTAURANT',
  `pg_name` varchar(100) COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `room_number` varchar(20) COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `delivery_address` text COLLATE utf8mb4_unicode_ci,
  `status` enum('REQUESTED','CONFIRMED','PREPARED','DELIVERED','SERVED','CANCELLED') COLLATE utf8mb4_unicode_ci DEFAULT 'REQUESTED',
  `notes` text COLLATE utf8mb4_unicode_ci,
  `created_at` timestamp NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` timestamp NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`sample_meal_id`)
) ENGINE=InnoDB  DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE `users` (
  `user_id` int NOT NULL AUTO_INCREMENT,
  `full_name` varchar(100) COLLATE utf8mb4_unicode_ci NOT NULL,
  `username` varchar(50) COLLATE utf8mb4_unicode_ci NOT NULL,
  `password_hash` varchar(255) COLLATE utf8mb4_unicode_ci NOT NULL,
  `role` enum('ADMIN','MANAGER','KITCHEN','DELIVERY','ACCOUNTANT') COLLATE utf8mb4_unicode_ci NOT NULL DEFAULT 'KITCHEN',
  `phone` varchar(15) COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `email` varchar(100) COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `status` enum('ACTIVE','INACTIVE') COLLATE utf8mb4_unicode_ci DEFAULT 'ACTIVE',
  `last_login` datetime DEFAULT NULL,
  `created_at` timestamp NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` timestamp NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`user_id`),
  UNIQUE KEY `username` (`username`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE `kitchen_preparation` (
  `preparation_id` int NOT NULL AUTO_INCREMENT,
  `preparation_date` date NOT NULL,
  `meal_type` enum('BREAKFAST','LUNCH','DINNER') COLLATE utf8mb4_unicode_ci NOT NULL,
  `veg_restaurant_count` int DEFAULT '0',
  `veg_delivery_count` int DEFAULT '0',
  `non_veg_restaurant_count` int DEFAULT '0',
  `non_veg_delivery_count` int DEFAULT '0',
  `total_veg_count` int DEFAULT '0',
  `total_non_veg_count` int DEFAULT '0',
  `total_meal_count` int DEFAULT '0',
  `preparation_status` enum('PENDING','PREPARING','READY','COMPLETED') COLLATE utf8mb4_unicode_ci DEFAULT 'PENDING',
  `prepared_by` int DEFAULT NULL,
  `notes` text COLLATE utf8mb4_unicode_ci,
  `created_at` timestamp NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` timestamp NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`preparation_id`),
  UNIQUE KEY `unique_preparation` (`preparation_date`,`meal_type`),
  KEY `fk_preparation_user` (`prepared_by`),
  CONSTRAINT `fk_preparation_user` FOREIGN KEY (`prepared_by`) REFERENCES `users` (`user_id`)
) ENGINE=InnoDB  DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE `subscriptions` (
  `subscription_id` int NOT NULL AUTO_INCREMENT,
  `customer_id` int NOT NULL,
  `plan_id` int NOT NULL,
  `start_date` date NOT NULL,
  `end_date` date NOT NULL,
  `food_type` enum('VEG','NON_VEG') COLLATE utf8mb4_unicode_ci NOT NULL,
  `selected_breakfast` tinyint(1) DEFAULT '0',
  `selected_lunch` tinyint(1) DEFAULT '0',
  `weekday_lunch_only` tinyint(1) NOT NULL DEFAULT '0',
  `weekday_dinner_only` tinyint(1) NOT NULL DEFAULT '0',
  `breakfast_location` enum('RESTAURANT','DELIVERY') COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `lunch_location` enum('RESTAURANT','DELIVERY') COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `dinner_location` enum('RESTAURANT','DELIVERY') COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `delivery_rate_per_meal` decimal(10,2) NOT NULL DEFAULT '300.00',
  `delivery_amount` decimal(10,2) NOT NULL DEFAULT '0.00',
  `balance_due` decimal(10,2) NOT NULL DEFAULT '0.00',
  `balance_month` date DEFAULT NULL,
  `selected_dinner` tinyint(1) DEFAULT '0',
  `monthly_amount` decimal(10,2) NOT NULL,
  `status` enum('ACTIVE','EXPIRED','CANCELLED','PAUSED') COLLATE utf8mb4_unicode_ci DEFAULT 'ACTIVE',
  `notes` text COLLATE utf8mb4_unicode_ci,
  `created_at` timestamp NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` timestamp NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`subscription_id`),
  KEY `fk_subscription_customer` (`customer_id`),
  KEY `fk_subscription_plan` (`plan_id`),
  CONSTRAINT `fk_subscription_customer` FOREIGN KEY (`customer_id`) REFERENCES `customers` (`customer_id`),
  CONSTRAINT `fk_subscription_plan` FOREIGN KEY (`plan_id`) REFERENCES `meal_plans` (`plan_id`)
) ENGINE=InnoDB  DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE `absences` (
  `absence_id` int NOT NULL AUTO_INCREMENT,
  `customer_id` int NOT NULL,
  `subscription_id` int NOT NULL,
  `start_date` date NOT NULL,
  `end_date` date NOT NULL,
  `breakfast_absent` tinyint(1) DEFAULT '0',
  `lunch_absent` tinyint(1) DEFAULT '0',
  `dinner_absent` tinyint(1) DEFAULT '0',
  `reason` varchar(255) COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `status` enum('ACTIVE','CANCELLED') COLLATE utf8mb4_unicode_ci DEFAULT 'ACTIVE',
  `created_at` timestamp NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` timestamp NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`absence_id`),
  KEY `fk_absence_customer` (`customer_id`),
  KEY `fk_absence_subscription` (`subscription_id`),
  CONSTRAINT `fk_absence_customer` FOREIGN KEY (`customer_id`) REFERENCES `customers` (`customer_id`),
  CONSTRAINT `fk_absence_subscription` FOREIGN KEY (`subscription_id`) REFERENCES `subscriptions` (`subscription_id`)
) ENGINE=InnoDB  DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE `daily_meals` (
  `daily_meal_id` int NOT NULL AUTO_INCREMENT,
  `customer_id` int NOT NULL,
  `subscription_id` int NOT NULL,
  `meal_date` date NOT NULL,
  `meal_type` enum('BREAKFAST','LUNCH','DINNER') COLLATE utf8mb4_unicode_ci NOT NULL,
  `food_type` enum('VEG','NON_VEG') COLLATE utf8mb4_unicode_ci NOT NULL,
  `meal_location` enum('RESTAURANT','DELIVERY') COLLATE utf8mb4_unicode_ci NOT NULL,
  `status` enum('PLANNED','SERVED','ABSENT','CANCELLED') COLLATE utf8mb4_unicode_ci DEFAULT 'PLANNED',
  `delivery_address` text COLLATE utf8mb4_unicode_ci,
  `delivery_pg_name` varchar(100) COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `delivery_room_number` varchar(20) COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `notes` text COLLATE utf8mb4_unicode_ci,
  `created_at` timestamp NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` timestamp NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`daily_meal_id`),
  UNIQUE KEY `unique_customer_meal` (`customer_id`,`meal_date`,`meal_type`),
  KEY `fk_daily_subscription` (`subscription_id`),
  CONSTRAINT `fk_daily_customer` FOREIGN KEY (`customer_id`) REFERENCES `customers` (`customer_id`),
  CONSTRAINT `fk_daily_subscription` FOREIGN KEY (`subscription_id`) REFERENCES `subscriptions` (`subscription_id`)
) ENGINE=InnoDB  DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE `meal_change_requests` (
  `change_id` int NOT NULL AUTO_INCREMENT,
  `customer_id` int NOT NULL,
  `subscription_id` int NOT NULL,
  `change_date` date NOT NULL,
  `meal_type` enum('BREAKFAST','LUNCH','DINNER') COLLATE utf8mb4_unicode_ci NOT NULL,
  `food_type` enum('VEG','NON_VEG') COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `meal_location` enum('RESTAURANT','DELIVERY') COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `reason` varchar(255) COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `status` enum('ACTIVE','CANCELLED') COLLATE utf8mb4_unicode_ci DEFAULT 'ACTIVE',
  `created_at` timestamp NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` timestamp NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`change_id`),
  UNIQUE KEY `unique_meal_change` (`customer_id`,`change_date`,`meal_type`),
  KEY `fk_change_subscription` (`subscription_id`),
  CONSTRAINT `fk_change_customer` FOREIGN KEY (`customer_id`) REFERENCES `customers` (`customer_id`),
  CONSTRAINT `fk_change_subscription` FOREIGN KEY (`subscription_id`) REFERENCES `subscriptions` (`subscription_id`)
) ENGINE=InnoDB  DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE `payments` (
  `payment_id` int NOT NULL AUTO_INCREMENT,
  `customer_id` int NOT NULL,
  `subscription_id` int NOT NULL,
  `payment_date` date NOT NULL,
  `amount` decimal(10,2) NOT NULL,
  `payment_method` enum('CASH','UPI','CARD','BANK_TRANSFER','OTHER') COLLATE utf8mb4_unicode_ci NOT NULL,
  `transaction_reference` varchar(100) COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `payment_status` enum('SUCCESS','PENDING','FAILED','REFUNDED') COLLATE utf8mb4_unicode_ci DEFAULT 'SUCCESS',
  `notes` text COLLATE utf8mb4_unicode_ci,
  `created_at` timestamp NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` timestamp NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`payment_id`),
  KEY `fk_payment_customer` (`customer_id`),
  KEY `fk_payment_subscription` (`subscription_id`),
  CONSTRAINT `fk_payment_customer` FOREIGN KEY (`customer_id`) REFERENCES `customers` (`customer_id`),
  CONSTRAINT `fk_payment_subscription` FOREIGN KEY (`subscription_id`) REFERENCES `subscriptions` (`subscription_id`)
) ENGINE=InnoDB  DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE `deliveries` (
  `delivery_id` int NOT NULL AUTO_INCREMENT,
  `daily_meal_id` int DEFAULT NULL,
  `sample_meal_id` int DEFAULT NULL,
  `customer_id` int DEFAULT NULL,
  `delivery_date` date NOT NULL,
  `meal_type` enum('BREAKFAST','LUNCH','DINNER') COLLATE utf8mb4_unicode_ci NOT NULL,
  `pg_name` varchar(100) COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `room_number` varchar(20) COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `delivery_address` text COLLATE utf8mb4_unicode_ci,
  `delivery_status` enum('PENDING','PACKED','OUT_FOR_DELIVERY','DELIVERED','FAILED','CANCELLED') COLLATE utf8mb4_unicode_ci DEFAULT 'PENDING',
  `delivery_person` varchar(100) COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `delivered_at` datetime DEFAULT NULL,
  `notes` text COLLATE utf8mb4_unicode_ci,
  `created_at` timestamp NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` timestamp NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`delivery_id`),
  KEY `fk_delivery_daily_meal` (`daily_meal_id`),
  KEY `fk_delivery_customer` (`customer_id`),
  KEY `fk_delivery_sample_meal` (`sample_meal_id`),
  CONSTRAINT `fk_delivery_customer` FOREIGN KEY (`customer_id`) REFERENCES `customers` (`customer_id`),
  CONSTRAINT `fk_delivery_daily_meal` FOREIGN KEY (`daily_meal_id`) REFERENCES `daily_meals` (`daily_meal_id`),
  CONSTRAINT `fk_delivery_sample_meal` FOREIGN KEY (`sample_meal_id`) REFERENCES `sample_meals` (`sample_meal_id`)
) ENGINE=InnoDB  DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE `meal_attendance` (
  `attendance_id` int NOT NULL AUTO_INCREMENT,
  `daily_meal_id` int NOT NULL,
  `customer_id` int NOT NULL,
  `attendance_date` date NOT NULL,
  `meal_type` enum('BREAKFAST','LUNCH','DINNER') COLLATE utf8mb4_unicode_ci NOT NULL,
  `attendance_status` enum('SERVED','ABSENT','CANCELLED') COLLATE utf8mb4_unicode_ci NOT NULL DEFAULT 'SERVED',
  `marked_by` int DEFAULT NULL,
  `marked_at` datetime DEFAULT CURRENT_TIMESTAMP,
  `notes` text COLLATE utf8mb4_unicode_ci,
  PRIMARY KEY (`attendance_id`),
  UNIQUE KEY `unique_attendance` (`daily_meal_id`),
  KEY `fk_attendance_customer` (`customer_id`),
  KEY `fk_attendance_user` (`marked_by`),
  CONSTRAINT `fk_attendance_customer` FOREIGN KEY (`customer_id`) REFERENCES `customers` (`customer_id`),
  CONSTRAINT `fk_attendance_daily_meal` FOREIGN KEY (`daily_meal_id`) REFERENCES `daily_meals` (`daily_meal_id`),
  CONSTRAINT `fk_attendance_user` FOREIGN KEY (`marked_by`) REFERENCES `users` (`user_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

SET FOREIGN_KEY_CHECKS=1;
