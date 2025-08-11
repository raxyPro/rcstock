#select * from tblgroup where grp='Dixon';
insert into tblgroup(ncode,grp) values ('HAL','HAL');
#delete from tbl_rep_Data where repname='getAOPReport';
select * from tbl_rep_data where grp='OneStock' and key1='DLF1' and expdt='2024-07-25';

select * from tbl_rep_data where expdt='2024-09-26' and key1='AARTIIND-1';

select expdt,key1,sum(pl_tot) as total from tbl_rep_data where key1 like '%-%' group by expdt,key1 order by key1;

select  key1,sum(pl_tot) as total from tbl_rep_data where key1 like '%-%' group by key1 order by key1;

