# reference https://www.pythonforbeginners.com/system/python-sys-argv
from GoogleNews import GoogleNews
import sys

str="Nifty Target Price"
if (len(sys.argv)>1):
    str = sys.argv[1]

googlenews = GoogleNews()
googlenews.search(str)
print(type(googlenews.result()))

nw=googlenews.result()
print(len(nw))
d=nw[1]
#print(d)

for d in nw:
    print (d["title"])
    #for x in d:
    #    print(x + "-----" + d[x])

# print(googlenews.getlinks())

# file=open("goog.htm","w+")
# for i in (0, len(nw)):
    # print(nw[i])
    # file.write(nw[i])
# file.close()

