-- Run ONCE as MySQL root (e.g. in MySQL Workbench or: mysql -u root -p < db\setup_user.sql)
-- Replace CHANGE_ME with the password you put in market\.env (DB_PASS).
CREATE DATABASE IF NOT EXISTS rcstock CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE USER IF NOT EXISTS 'raxst'@'localhost' IDENTIFIED BY 'CHANGE_ME';
GRANT ALL PRIVILEGES ON rcstock.* TO 'raxst'@'localhost';
FLUSH PRIVILEGES;
