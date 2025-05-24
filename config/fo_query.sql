SELECT sym,cash,stk,opt,opn,cls,lot, oi,notrn, ((opn - cls) / opn) * 100 AS `PL`,((cash - stk) / cash) * 100 AS `dis`
FROM tblfo
WHERE expdt = '2024-10-31' 
  AND opt = 'PE'
  AND opn > 0 
  AND oi > 0 
  AND opn > cls
  and stk<cash
  and notrn>1000
order by dis desc;

select * from tblfo where dis>15 and notrn>1000;

select * from tblfo where sym='NIFTY' order by stk,opt;

