from lxml import html
from lxml import etree  
import requests
from bs4 import BeautifulSoup
import pandas as pd

page = requests.get('http://localhost/p/rcpro.in/autoJobs/news1.htm')
tree = html.fromstring(page.content)

def isLineText(l):
    ret = True
    if l.lstrip().startswith("<") == True:
        ret = False
    if l.lstrip().startswith("function") == True:
        ret = False
    if l.lstrip().startswith("var") == True:
        ret = False
    if l.lstrip().startswith("(function") == True:
        ret = False
    if l.lstrip().startswith(".") == True:
        ret = False
    if l.lstrip().startswith("All news") == True:
        ret = False
    if l.lstrip().startswith("Next") == True:
        ret = False
    if l.lstrip().startswith("Sign in") == True:
        ret = False
    if l.lstrip().startswith("Settings") == True:
        ret = False
    if l.lstrip().startswith("Privacy") == True:
        ret = False
    if l.lstrip().startswith("Terms") == True:
        ret = False

    return ret

def most_frequent(List): 
    for i in List: 
        print(i,List.count(i))
    l = []
    d_c = ""
    for child in new_releases:
        #print(child.get("class"))
        s = child.get("class")
        if s is not None:
            if (len(s.split(" "))==4):
                l.append(child.get("class"))
                d_c = child.get("class")
                print(child.get("class"))
                break
    #we now get the d_c
    print(d_c)
    print(root)            
    
if __name__ == "__main__":    
    root = html.parse("http://localhost/p/rcpro.in/autoJobs/news1.htm").getroot()
    new_releases = root.xpath('//div')
    l = []
    d_c = ""
    for child in new_releases:
        #print(child.get("class"))
        s = child.get("class")
        if s is not None:
            if (len(s.split(" "))==4):
                l.append(child.get("class"))
                d_c = child.get("class")
                #print(child.get("class"))
                break
    print(d_c)
    print(root)  
    f = open("news1.htm","r")          
    ln = f.readlines()
    start_proc = False
    news_ctr = 0
    news_det_ctr = 0 
    for l in ln: 
        if d_c in l:
            start_proc = True
            news_ctr += 1
            news_det_ctr = 0 
            continue
        if start_proc == True:
            if news_det_ctr == 0:
                print("Getting news " , news_ctr)
                news_det_ctr += 1
            else:
                if isLineText(l) == True:
                    if news_det_ctr == 1: 
                        title = l
                        print("Title:",l)
                    if news_det_ctr == 2: 
                        Source = l
                        print("Source:",l)
                    if news_det_ctr == 3: 
                        time1 = l
                        print("Time:",l)
                    if news_det_ctr == 4: 
                        desc1 = l
                        print("Desc:",l)

                    news_det_ctr += 1
                    



if __name__ == "__main1__":    
    root = html.parse("http://localhost/p/rcpro.in/autoJobs/news1.htm").getroot()
    #print(help(root))


    c =root[0]
    #print(help(c))
    print(c.get("class"))
    new_releases = root.xpath('//div')
    l = []
    d_c = ""
    for child in new_releases:
        #print(child.get("class"))
        s = child.get("class")
        if s is not None:
            if (len(s.split(" "))==4):
                l.append(child.get("class"))
                d_c = child.get("class")
                print(child.get("class"))
                break

    news=root.find_class(d_c)

#//*[@id="main"]/div[3]/div/div[1]/a
#//*[@id="main"]/div[3]/div
#//*[@id="main"]/div[4]/div
#//*[@id="main"]/div[4]/div/div[1]/a
#/html/body/div/div[4]/div/div[1]/a

    for n in news:
        #print(n[1].get("class"))
        
        #a = n.find('a')
        #print(a)
        if len(n) >=3:
           n1 = n.find('div')
           n2 = n1.find('a')
           print(n2)
           #print(n2.get("ref"))
           if n2 is None:
               pass
           else:
               print(n2.get("href"))
               print(n2.text_content)
               print(n2.body)
           #print(help(n2))
        #for n1 in n:
        #    print(n1.tag)
            

#    print (type(l))
#    df = pd.DataFrame(l) 
#    print(df.count())
    #most_frequent(l)
    l1=1
    if (l1==0):
        for child in root:
            print(child.tag)
            for chd1 in child:
                print("-->",chd1.tag)
                for chd2 in chd1:
                    print("---->",chd2.get("class"))

if __name__ == "__main1__":
    #element = root.get_element_by_tagname("div")
    print (html.tostring(element))


    for t in tree:
        print(t)
    #print(tree.toString())


    soup = BeautifulSoup(page.content, 'lxml')
    #,class_="ZINbbc xpd O9g5cc uUPGi"
    lst = soup.find_all('div')
    i=0
    for l in lst:        
        print(i,l)
        i +=1
        if (i==1): break
    #print(type(list(soup.children)))
    #i=0
    #lst = list(soup.children)[1]

    #lst1 =  lst.find_all('div',class_="BNeawe UPmit AP7Wnd")
    #print(lst1)

    #soup = BeautifulSoup(str1, 'lxml')
    #print(soup.prettify())
    #frm1 = soup.find(id="knowledge-finance-wholepage__entity-summary")
    #print(help(frm1))
    #f = open("news1.htm","w+")
    #f.write(soup.prettify())
    #f.write(frm1.text)
    #f.write(help(frm1))
