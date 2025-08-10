use stockdata;

select * from tbl_row_data where sym='Nifty';

update tbl_row_data set key1='LiveOptionChain 31-Oct-24';
delete from tbl_row_data where id=83;

select * from tblfo order by id desc;
#delete from tblfo where dt='2024-10-04';
select dt,count(*) from tblfo group by dt;


select * from tblstockmaster;

select * from  tbl_row_data;

select * from tblstockmaster where ic_code is not null;

select * from tblstockmaster where nsecode in (select ncode from tblgroup where grp='NiftyFOtblgroup');


select * from tblstockmaster where nsecode is not null and ic_code is null limit 100;

select distinct sym from tblfo where dt='2024-10-03';

insert into tblgroup (ncode,grp) select distinct sym,'NiftyFO' from tblfo where dt=(select max(dt) from tblfo);
select * from tblgroup;

select ic_code from tblstockmaster where nsecode in(select ncode from tblgroup where grp='Nifty50');

select grp,count(*) from tblgroup group by grp;

select  distinct expdt , from tblfo where sym='Nifty' and dt=(select max(dt) from tblfo);

select distinct expdt from tblfo where sym='Nifty';