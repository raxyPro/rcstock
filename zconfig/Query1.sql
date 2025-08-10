#truncate tabl tblfo;

select count(*) from tblfo ;

SELECT sym,cash,stk,opt,opn,cls,lot, oi,notrn,pl,dis
FROM tblfo
WHERE expdt = '2024-10-31' 
  AND opt = 'CE'
  AND opn > 0 
  AND oi > 0 
  AND opn > cls
  and notrn>1000
  and stk>cash
order by pl desc;

select * from tblfo where cash=0;