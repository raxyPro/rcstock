import StockMaster as sm
import GoalsMaster as gm
import TradeBook as tb
import TaskMaster as tm
import nsedata as nse
import HomePage as hp

def getGoalMaster():
    return gm.GoalMaster()

def getStockMaster():
    return sm.StockMaster()

def getTradeBook():
    return tb.TradeBook()

def getTaskMaster():
    return tm.TaskMaster()

def getNse():
    return nse.raxNSE()

def getHomePage():
    return hp.HomePage()
