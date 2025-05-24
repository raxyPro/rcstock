#this trading is based on breeze
class clsTrading:
    def __init__(self):
        pass
    def enterTrade(self,action,ic_code,exp_dt,qty,eprice):
        print(action,ic_code,exp_dt,qty,eprice)

if __name__=="__main__":
    otrd = clsTrading()
    otrd.enterTrade(action="Buy",ic_code="ORAFIN",exp_dt="2024-10-31",qty=100,eprice=460.00)
