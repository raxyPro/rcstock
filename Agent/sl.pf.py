import streamlit as st
st.set_page_config(page_title="Portfolio Review",layout="wide")

import agent_pf as apf

st.title("Portfolio P/L — Streamlit")

df=apf.getpf()
cols=['brk','ic','name','qty','avg','ltp','inv','pl','plper','ldt']
df=df[cols].copy()
df1=df[df['brk']=='ic-73']
df2=df[df['brk']=='ic-95']
df3=df[df['brk']=='sbi']
st.header("ICICI Securities - Rampal")
st.dataframe(df1, use_container_width=True)
st.header("ICICI Securities - Rita")  

st.dataframe(df2, use_container_width=True)
st.header("SBI Securities")

st.dataframe(df3, use_container_width=True)
