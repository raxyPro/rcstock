import pandas as pd
class clsTradeSABO:
    dft = None
    cdf = None
    pdf = None
    errMsg = ""
    def __init__(self):
        pass
    def test(self):
        return "hi"
    
    def gen_trades(self, expdt,dt, ncode):
        #print(expdt,dt,ncode)
        #Login - iterate tblfo for expdt and dt conditions and then for each stock get top 5 liquid CE and PE Strike
        import pystock_conf as pc
        import pandas as pd
        #sql=f"select cls from tblbhav where dt='{dt}' and ncode='{ncode}'"
        #res,df=pc.getDF(sql)
        
        cols="sym,expdt,dt,opt,stk,cash,opn,lst,tvol,oprem,cprem,pl,lot"
        liquid_cond="opn>0 and hgh>0 and low>0 and cls>0"
        sql=f"select {cols} from tblfo where expdt='{expdt}' and dt='{dt}' and sym='{ncode}' and {liquid_cond} "    
        top_n=7
        res,cdf = pc.getDF(sql +f" and stk>cash and  opt='CE' order by stk  limit {top_n}")
        res,pdf = pc.getDF(sql +f" and cash>stk and opt='PE' order by stk desc limit {top_n}")
        cashp=cdf.iloc[0]['cash']
        self.cdf=cdf
        self.pdf=pdf
        #print(ncode,len(cdf),len(pdf))
        if len(cdf)<top_n or len(pdf)<top_n:   
            self.errMsg=f"Not enough data for SABO Deals {ncode} Expiry {expdt} on {dt}" 
            return False
        #   print(pdf.head())
        #exit(1)
        #df=df['stk'].to_list()
        #return sql
        #from itertools import permutations 
        #lstk=df['stk'].unique().tolist()
        #perm=permutations(lstk,4)
        #return str(list(perm))
        #exit(1)
        
        lot=cdf.iloc[0]['lot']
        cdf['atm_dist'] = ((cdf['stk'] - cdf['cash'])/cdf['cash']*100)
        pdf['atm_dist'] = ((pdf['cash'] - pdf['stk'])/pdf['stk']*100)


        f_cls='lst'
        rec1=cdf.query("stk>cash").sort_values(by='stk').head(1).iloc[0]
        cstk_s=rec1['stk']
        cstk_sp=rec1[f_cls]
        rec1=pdf.query("cash>stk").sort_values(by='stk',ascending=False ).head(1).iloc[0]
        pstk_s=rec1['stk']
        pstk_sp=rec1[f_cls]
        #print(cstk_s,pstk_s,cstk_sp,pstk_sp)

        #cstk_s=cdf.query("atm_dist>0").sort_values(by='stk').head(1).iloc[0]['stk']
        #pstk_s=pdf.query("atm_dist<0").sort_values(by='stk').head(1).iloc[0]['stk']
        #print(cdf.query("atm_dist<0").sort_values(by='stk').head(2))

        #--generating Trades
        ltrd=[]
        for i in range(1 , top_n):
            dtrd={}
            dtrd['sym']=ncode
            dtrd['expdt']=expdt
            dtrd['dt']=dt
            dtrd['cashp']=cashp
            dtrd['cstk_s']=cstk_s 
            dtrd['cstk_sp']=cstk_sp
            dtrd['pstk_s']=pstk_s
            dtrd['pstk_sp']=pstk_sp
            cstk_b=cdf.iloc[i]['stk']
            cstk_bp=cdf.iloc[i][f_cls]
            pstk_b=pdf.iloc[i]['stk']
            pstk_bp=pdf.iloc[i][f_cls]
            #print(cstk_s,pstk_s,cstk_sp,pstk_sp)
            #print(cstk_b,pstk_b,cstk_bp,pstk_bp)   
            #exit(1) 
            dtrd['cstk_b']=cstk_b
            dtrd['cstk_bp']=cstk_bp
            dtrd['pstk_b']=pstk_b
            dtrd['pstk_bp']=pstk_bp

        
            l_ce=(cstk_b-cstk_s)+cstk_bp-cstk_sp
            l_pe=(pstk_s-pstk_b)+pstk_bp-pstk_sp

            #dtrd['l_ce']=l_ce * lot
            #dtrd['l_pe']=l_pe * lot

            p_call=cstk_sp-cstk_bp
            p_put=pstk_sp-pstk_bp

            if l_ce - p_put > l_pe-p_call:
                dtrd['max_loss']=(l_ce - p_put) * lot
            else:
                dtrd['max_loss']=(l_pe-p_call) * lot

            dtrd['max_gain']=(p_call + p_put) * lot        
            ltrd.append(dtrd)

        
        dft = pd.DataFrame(ltrd)
        dft['max_loss']=dft['max_loss'].astype(float)
        dft['max_gain']=dft['max_gain'].astype(float)
        dft['risk_reward'] = (dft['max_gain']/dft['max_loss']).apply(lambda x: '{:,.2f}'.format(x))
        dft['max_loss'] = dft['max_loss'].apply(lambda x: '{:,.0f}'.format(x))
        dft['max_gain'] = dft['max_gain'].apply(lambda x: '{:,.0f}'.format(x))
        self.dft=dft
        return True
    def getBestTrade(self):
        #print(type(self.dft.head(1)))
        return self.dft.head(1)
if __name__ == "__main__":
    obj=clsTradeSABO()
    obj.gen_trades('2024-10-31','2024-10-25','DIXON')
    print(obj.test())
    #print(obj.gen_trades1('2021-09-30','NIFTY','2021-10-07'))
    