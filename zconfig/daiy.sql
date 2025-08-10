#select distinct dt from tblcm order by dt desc limit 10;
#select @m=max(dt) from tblfo;
select * from tblfo order by pl desc limit 10;
select * from fo1 where opn>0 and  opt='CE' order by pl desc limit 10;
select * from tblfodates order by expdt desc, dt desc;

SHOW PROCESSLIST;
kill 9;
tblfo
select *,((cls-ma200)/ma200) * 100 as ma200dist from tblbhav where dt='2024-10-22' ;


select * from tblfo where id > 700000 limit 1000;
select * from tblfo where sym='NIFTY';

select * from tblfo where sym='DIXON' and stk='14000' and dt='2024-10-25' and expdt='2024-10-31'