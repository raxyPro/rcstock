import StockMaster as sm
import GoalsMaster as gm
import TradeBook as tb
import TaskMaster as tm


def getGoalMaster():
    return gm.GoalMaster()

def getStockMaster():
    return sm.StockMaster()

def getTradeBook():
    return tb.TradeBook()

def getTaskMaster():
    return tm.TaskMaster()
