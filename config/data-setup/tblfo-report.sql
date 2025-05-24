use stockdata;
select * from tblbhav where dt>='2024-10-09' order by ncode;
select * from tblbhav where vol=0;
select * from tblbhav where dt>='2024-10-10' ;
select *,((stk+cls-cash) / cash ) * 100 as tmp from fotoday where opt='CE' and oprem>3000 order by stk;

select * from tblfo where dt='2024-01-01' and stk>cash and sym in (select ncode from tblgroup where grp='Nifty50') order by sym,stk;

select * from tblfo where dt='2024-01-05';

select * from tblfiles ;
delete from tblfiles where id>=20;

select expdt,count(distinct dt) from tblfo where sym not like '%FTY%' group by expdt ;

select year(dt), month(dt),count(distinct dt) from tblfo where sym not like '%FTY%' group by year(dt),month(dt);