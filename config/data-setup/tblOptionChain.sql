use stockdata;

drop table tblOptionChain;

CREATE TABLE tblOptionChain (

    id INT AUTO_INCREMENT PRIMARY KEY,
    ncode VARCHAR(10) NOT NULL,
    edt DATE NOT NULL,
    bhavdt DATETIME NOT NULL,
    stk decimal(10,2) NOT Null,
    opn decimal(10,2),
    hgh decimal(10,2),
    low decimal(10,2),
    cls decimal(10,2),
    oi decimal(12,2), 
    chg_oi decimal(12,2), 
    lot bigint,
    prem decimal(10,2),
    dis decimal(10,2),
    -- Adjust the precision and scale as needed
    UNIQUE KEY idx_oc_d1t (ncode, edt,bhavdt)
);

select * from tblOptionChain;