use stockdata;

drop table tblStockMaster;

CREATE TABLE tblStockMaster (
    id INT AUTO_INCREMENT PRIMARY KEY,
    nseCode VARCHAR(10),
    bseCode VARCHAR(10),
    stkName VARCHAR(100),
    stkInd VARCHAR(100),
    UNIQUE KEY idx_nse_bse (nseCode, bseCode)
);
    

