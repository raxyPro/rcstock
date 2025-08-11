SHOW ENGINE INNODB STATUS;
SHOW VARIABLES LIKE 'log_bin_log_size';

FLUSH LOGS;

select count(*) from tblfo;

CREATE USER user1 IDENTIFIED BY '512';
GRANT SELECT ON stockdata.tblfo TO user1;