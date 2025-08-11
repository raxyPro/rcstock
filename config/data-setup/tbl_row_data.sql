use stockdata;
drop table tbl_row_data;

CREATE TABLE `tbl_row_data` 
(
  `id` int NOT NULL AUTO_INCREMENT,
  `src` varchar(10) DEFAULT NULL,
  `dt` date DEFAULT NULL,
  `tm` date DEFAULT NULL,
  `sym` varchar(10) DEFAULT NULL,
  `dtkey` varchar(20) DEFAULT NULL,
  `dtval` longtext,
  `ic_code` varchar(6) DEFAULT NULL,
  PRIMARY KEY (`id`)
) ;
