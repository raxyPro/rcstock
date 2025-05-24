#ALTER table tblfo drop column premp ;
ALTER table tblfo add column pp decimal(4,2) after lot;

DROP VIEW if EXISTS focall;
create view focall as
select * from tblfo where dt='2024-10-10' and stk>cash and sym in (select ncode from tblgroup where grp='Nifty50') order by sym,stk;


DROP VIEW IF EXISTS fotoday;

CREATE VIEW fotoday AS
SELECT 
    tblfo.sym,    
    tblfo.expdt,    
    tblfo.stk,    
    tblfo.opt,    
    tblfo.opn,    
    tblfo.cls,    
    tblfo.cash,    
    tblfo.notrn,    
    tblfo.dis,    
    tblfo.pl,    
    tblfo.oprem,    
    tblfo.cprem,    
    tblfo.lot,   
    tblbhav.opn as 'copen' ,
    tblbhav.cls as 'ccls',
    (tblbhav.cls-tblbhav.opn) as cash_move,
	(tblfo.cls-tblfo.opn) as option_move
FROM 
    tblfo
JOIN 
    tblbhav ON tblfo.sym = tblbhav.ncode and tblfo.dt = tblbhav.dt and tblbhav.intv='d'
WHERE 
    tblfo.oprem > 0 AND 
    tblfo.cprem > 0 AND 
    tblfo.expdt = '2024-10-31' AND 
    tblfo.dt = '2024-10-10';
    
    
    
