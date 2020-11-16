def dataframe_experiment():
  df=pd.DataFrame(columns=['id','iccode','qty','bprice','sDate'])

  for r in dss:  
    ic = r['iccode']
    df1=df.loc[df['iccode'] == ic]
    
    if df1.empty == True:
      print("Record Inserted ", ic)
      df=df.append(r,ignore_index=True)
    else:
      print("Record found ", ic)
      df1['iccode']='RAMPAL'
      print(df1['iccode'])
      #print(df[df1.])
      #print(df1.loc)
  print(df)

  '''
  
    ds={}
    ic=r['iccode']
    q=r['qty']
    p=r['bprice']
    ds['ic']=ic
    ds['q']=q
    ds['p']=p
    df.append(ds,ignore_index=True)
    cpf.append(ds)
  print(df)
  '''  
  '''
  df = pd.DataFrame(dss)
  df.set_index('iccode')
  print(df.index)
  exit(1)
  df1 = pd.DataFrame(columns=['iccode','qty','bprice'])
  print(df1)
  print(type(df.loc[1]))
  df1.append(df.loc[1])
  print(df1)
  for r in df.iterrows():
    print (type(r))
    #df1.append(df[1])


  for i in df.index: 
     print(df.loc[i]['iccode']) 
  
  if not res:
    print("error ")
    exit(0)
  for r in dss:  
    ds={}
    ic=r['iccode']
    q=r['qty']
    p=r['bprice']
    ds['ic']=ic
    ds['q']=q
    ds['p']=p
    cpf.append(ds)

    #print(ds)
  fl = open("pfdata.txt","w+")
  fl.writelines(["%s\n" % item  for item in cpf])
  fl.close()
  print(cpf)
  '''
