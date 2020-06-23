import codecs
def dofile():
    f = open("ecorec.txt")
    t=0
    for x in f:
        t=t+1
        print(t)
        #print(x)
 
f = codecs.open('unicode.rst', encoding='utf-8')
for line in f:
    print repr(line)