use stockdata;

drop table tblCashBhav;


CREATE TABLE tblCashBhav (


    id INT AUTO_INCREMENT PRIMARY KEY,
    nseCode VARCHAR(10) NOT NULL,
    bhavDt DATE NOT NULL,
    opn decimal(10,2),
    hgh decimal(10,2),
    low decimal(10,2),
    cls decimal(10,2),
    adjcls decimal(10,2),
    vol decimal(18,2), -- Adjust the precision and scale as needed
    UNIQUE KEY idx_nse_dt (nseCode, bhavDt)
);

select * from tblCashBhav;