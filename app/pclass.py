import TaskMaster as tm
import config_rc as conf
"""
class car:
    modal="James"
    def setModal(self,m):
        self.modal = m

c = car()
#c.setModal("Honda")
print(c.modal)
"""
f=open(conf.daily_token_file)
print(f.read())
f.close()
"""
x = tm.TaskMaster()
print(x)
print(x.Test())
"""