from collections import OrderedDict 
import datetime
import pystock_conf as pConf

#OrderedDict([('instrument_token', 544844550), ('exchange_token', '2128299'), ('tradingsymbol', 'EURINR20AUG79.2500CE'), ('name', 'EURINR'), ('last_price', 0.0), ('expiry', datetime.date(2020, 8, 27)), ('strike', 79.25), ('tick_size', 0.0025), ('lot_size', 1), ('instrument_type', 'CE'), ('segment', 'BCD-OPT'), ('exchange', 'BCD')])
#dict=OrderedDict([('instrument_token', 544838918), ('exchange_token', '2128277'), ('tradingsymbol', 'EURINR20AUG79.2500PE'), ('name', 'EURINR'), ('last_price', 0.0), ('expiry', datetime.date(2020, 8, 27)), ('strike', 79.25), ('tick_size', 0.0025), ('lot_size', 1), ('instrument_type', 'PE'), ('segment', 'BCD-OPT'), ('exchange', 'BCD')])
#print(dict)
#for x in dict:
#    print(x)
#print(f"Symbol = {dict['tradingsymbol']} Name={dict['name']}")
#read the file
'''
CREATE TABLE `inst` (
  `id` int(11) NOT NULL,
  `instrument_token` int(11) NOT NULL,
  `exchange_token` int(11) NOT NULL,
  `tradingsymbol` varchar(50) NOT NULL,
  `name` varchar(255) NOT NULL,
  `last_price` decimal(10,0) NOT NULL,
  `expiry` varchar(10) NOT NULL,
  `strike` int(11) NOT NULL,
  `tick_size` int(11) NOT NULL,
  `lot_size` int(11) NOT NULL,
  `instrument_type` varchar(2) NOT NULL,
  `segment` varchar(255) NOT NULL,
  `exchange` varchar(255) NOT NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

instrument_token
exchange_token
tradingsymbol
name
last_price
expiry
strike
tick_size
lot_size
instrument_type
segment
exchange
'''

mydb = pConf.getMSCon()
con = mydb.cursor()  
#con.execute("truncate table inst")
#mydb.commit()

f=open('kite_inst.txt','r')
i = 0
r = 0
for d in f:
    #print(d)
    #print(type(d))
    #dict = json.loads(d) 
    dict  = eval(d)
    #print(dict)
    #print(type(dict))
    it=dict['instrument_token']
    et=dict['exchange_token']
    ts=dict['tradingsymbol']
    nm=dict['name']
    nm=nm.replace("'","~")
    lp=dict['last_price']
    ex=dict['expiry']
    st=dict['strike']
    tss=dict['tick_size']
    ls=dict['lot_size']
    itt=dict['instrument_type']
    seg=dict['segment']
    exc=dict['exchange']

    sql = f"""
    insert into inst(instrument_token, exchange_token, tradingsymbol, 
    name,last_price,expiry,strike,tick_size,lot_size,instrument_type,segment,exchange)
    values({it},{et},'{ts}','{nm}',{lp},'{ex}',{st},{tss},{ls},'{itt}','{seg}','{exc}')
    """
    try:
        con.execute(sql)
        mydb.commit()
        r = r + 1
        print (f"update {r}")
    except Exception as e:
        if "Duplicate" in str(e):
            r = r + 1
            print (f"update {r}")
            pass
        else:
            print(sql)
            print(str(e))
        


    #if t=="CE" and n!="" :
    #    print(f"Symbol = {s} Name={n} Type={t} , {it} , {et} , {l} , {exc} , {seg}")
    
f.close()
mydb.commit()
