SELECT * FROM tblfiles;
select dt,count(*) from tblfo group by dt;
insert into tblfiles(fname,idate,recs) values ('BhavCopy_NSE_FO_0_0_0_20241003_F_0000.csv','2024-10-04',31453);

select sym,stk,opt,stk,cls,oi,tval , opn, cls ,notrn from tblfo where expdt='2024-10-31' and sym='NIFTY';
select sym,sum(tval)  from tblfo where expdt='2024-10-31'  group by sym order by sum(tval) desc limit 30;

SELECT CONCAT(nsecode, ' ', ic_code) FROM tblstockmaster WHERE nsecode IN (SELECT DISTINCT sym FROM tblfo WHERE expdt = '{expdt}')